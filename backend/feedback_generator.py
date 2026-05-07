"""
Feedback generator — v4.

Key changes from v3:
  1. All feedback items are filtered through `active_parameters(intent)` so
     parameters with 0% weight (e.g. reasoning on a list question) never
     appear in output regardless of their engine score.
  2. A `model_answer_info` section is included in every result showing the
     source (instructor-provided / from-pdf / ai-generated / unavailable)
     and the reference text itself (shown to the student for educational value).
  3. TTR/lexical-diversity penalty produces a dedicated warning when applied.
  4. Feedback language is intent-aware — "add contrast markers" only appears
     on compare questions, "add reasoning markers" only on explain/analyze.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from scorer import COMPONENT_LABELS, active_parameters, rank_impact


_BAND_EXCELLENT = 85
_BAND_GOOD = 70
_BAND_AVG = 55


def generate_feedback(
    engine_outputs: Dict[str, Any],
    components: Dict[str, float],
    weights_used: Dict[str, float],
    final_score: float,
    intent: str,
    model_answer_info: Optional[Dict] = None,
    diversity_info: Optional[Dict] = None,
) -> Dict[str, Any]:
    """
    Build the full feedback payload for a single sub-question result.
    """
    active = set(active_parameters(intent))
    overall = _overall_assessment(final_score, components, intent)
    why = _why_this_score(components, weights_used, engine_outputs, final_score, active)
    per_param = _per_parameter_narrative(components, engine_outputs, active, intent)
    plan = _action_plan(components, weights_used, engine_outputs, final_score, active, intent)

    return {
        "overall_assessment": overall,
        "why_this_score": why,
        "per_parameter": per_param,
        "action_plan": plan,
        "model_answer_info": model_answer_info or {"source": "unavailable", "text": None, "model": None},
        "diversity_warning": _diversity_warning(diversity_info),
        "intent": intent,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Overall assessment
# ─────────────────────────────────────────────────────────────────────────────

def _overall_assessment(score: float, components: Dict[str, float], intent: str) -> str:
    top = _top_components(components, n=2)
    bottom = _bottom_components(components, n=2)

    intent_label = {
        "list": "enumeration",
        "define": "definition",
        "recall": "factual recall",
        "explain": "explanation",
        "compare": "comparison",
        "analyze": "analysis",
        "demonstrate": "code/demonstration",
    }.get(intent, "response")

    if score >= 90:
        return (
            f"Excellent {intent_label}. Your answer scored {score:.0f}/100 and demonstrates "
            f"strong {_join_labels(top)}, with no serious deficiencies across the active "
            f"quality parameters. This is a near-complete answer."
        )
    if score >= _BAND_EXCELLENT:
        return (
            f"Strong {intent_label}. Your answer scored {score:.0f}/100. "
            f"{_join_labels(top).capitalize()} are strong; "
            f"{_join_labels(bottom[:1])} is the main area trailing behind."
        )
    if score >= _BAND_GOOD:
        return (
            f"Solid but improvable {intent_label}. Your answer scored {score:.0f}/100. "
            f"The strongest signals are {_join_labels(top)}; the weakest are {_join_labels(bottom)}. "
            f"The core ideas are present but coverage or depth is incomplete."
        )
    if score >= _BAND_AVG:
        return (
            f"Partial {intent_label}. Your answer scored {score:.0f}/100. "
            f"Significant gaps remain — particularly in {_join_labels(bottom)}. "
            f"The answer has merit but is thin or misses key points."
        )
    return (
        f"This {intent_label} needs substantial revision. It scored {score:.0f}/100, "
        f"with the most serious gaps in {_join_labels(bottom)}. "
        f"Review the reference answer and try to cover all expected points."
    )


# ─────────────────────────────────────────────────────────────────────────────
# Why this score
# ─────────────────────────────────────────────────────────────────────────────

def _why_this_score(
    components: Dict[str, float],
    weights_used: Dict[str, float],
    engine_outputs: Dict[str, Any],
    final_score: float,
    active: set,
) -> Dict[str, str]:
    contributions: List[tuple[str, float, float]] = []
    for key, score_pct in components.items():
        if key not in active:
            continue
        weight_pct = weights_used.get(key, 0.0)
        contribution = (score_pct / 100.0) * weight_pct
        loss = weight_pct - contribution
        contributions.append((key, contribution, loss))

    strengths = sorted(
        [c for c in contributions if components[c[0]] >= _BAND_GOOD],
        key=lambda kv: kv[1], reverse=True
    )[:3]
    weaknesses = sorted(
        [c for c in contributions if components[c[0]] < _BAND_GOOD],
        key=lambda kv: kv[2], reverse=True
    )[:3]

    return {
        "strengths_paragraph": _strengths_para(strengths, components, engine_outputs),
        "weaknesses_paragraph": _weaknesses_para(weaknesses, components, engine_outputs),
    }


def _strengths_para(
    strengths: List[tuple],
    components: Dict[str, float],
    engine_outputs: Dict[str, Any],
) -> str:
    if not strengths:
        return "No parameter reached the 'good' band (70+). The answer did not earn meaningful credit in any evaluated dimension."
    pieces = ["Your score was lifted primarily by:"]
    for key, contribution, _ in strengths:
        label = COMPONENT_LABELS[key]
        score = components[key]
        detail = _strength_detail(key, score, engine_outputs)
        pieces.append(f" **{label}** ({score:.0f}/100, contributing ~{contribution:.1f} points) — {detail}")
    return "  ".join(pieces)


def _weaknesses_para(
    weaknesses: List[tuple],
    components: Dict[str, float],
    engine_outputs: Dict[str, Any],
) -> str:
    if not weaknesses:
        return "No parameter fell below the 'good' band (70+). There are no significant weaknesses pulling the score down."
    pieces = ["The score was held back by:"]
    for key, _, loss in weaknesses:
        label = COMPONENT_LABELS[key]
        score = components[key]
        detail = _weakness_detail(key, score, engine_outputs)
        pieces.append(f" **{label}** ({score:.0f}/100, costing ~{loss:.1f} points) — {detail}")
    return "  ".join(pieces)


# ─────────────────────────────────────────────────────────────────────────────
# Per-parameter narrative
# ─────────────────────────────────────────────────────────────────────────────

def _per_parameter_narrative(
    components: Dict[str, float],
    engine_outputs: Dict[str, Any],
    active: set,
    intent: str,
) -> List[Dict[str, Any]]:
    rows = []
    for key, score in components.items():
        if key not in active:
            continue
        band = _band_name(score)
        explanation = _parameter_explanation(key, score, engine_outputs, intent)
        rows.append({
            "key": key,
            "label": COMPONENT_LABELS.get(key, key),
            "score": score,
            "band": band,
            "explanation": explanation,
        })
    rows.sort(key=lambda r: r["score"])
    return rows


def _parameter_explanation(key: str, score: float, outputs: Dict, intent: str) -> str:
    if key == "semantic":
        sim = outputs.get("semantic", {}).get("similarity", 0.0)
        if score >= _BAND_EXCELLENT:
            return f"Cosine similarity to the reference answer is {sim:.2f} — your answer covers the core concepts well."
        if score >= _BAND_GOOD:
            return f"Cosine similarity is {sim:.2f}. Mostly aligned with expected response but some conceptual ground is not fully covered."
        if score >= _BAND_AVG:
            return f"Cosine similarity is only {sim:.2f}. Key concepts are present but the answer drifts from the expected meaning."
        return f"Cosine similarity is {sim:.2f} — the answer diverges substantially from what is expected. Re-read the question carefully."

    if key == "completeness":
        c = outputs.get("completeness", {})
        covered = len(c.get("covered_points", []))
        missing = len(c.get("missing_points", []))
        total = covered + missing
        if total == 0:
            return "Completeness could not be measured — no reference answer available."
        if score >= _BAND_EXCELLENT:
            return f"You covered {covered} of {total} key points from the reference answer — nearly complete."
        return f"You covered {covered} of {total} expected key points. {missing} point{'s are' if missing != 1 else ' is'} missing."

    if key == "reasoning":
        r = outputs.get("reasoning", {})
        markers = r.get("reasoning_marker_count", 0)
        words = r.get("word_count", 0)
        density = r.get("density_per_100_words", 0)
        if score >= _BAND_EXCELLENT:
            return f"Strong reasoning: {markers} explanation marker(s) across {words} words ({density} per 100 words). You explain *why*, not just *what*."
        if score >= _BAND_AVG:
            return f"Moderate reasoning: {markers} marker(s) in {words} words. The answer states facts but under-explains the connections between them."
        return (
            f"Thin reasoning: only {markers} explanation marker(s) in {words} words. "
            f"Add 'because', 'therefore', 'this means that', 'as a result' to justify your claims."
        )

    if key == "originality":
        o = outputs.get("originality", {})
        verb = o.get("verbatim_fraction", 0.0)
        pct = int(verb * 100)
        if score >= _BAND_EXCELLENT:
            return f"Written in your own words — only {pct}% phrase overlap with the reference (normal technical term reuse)."
        if score >= _BAND_AVG:
            return f"{pct}% of your phrases appear verbatim in the reference answer. Rephrase these sections."
        return f"{pct}% of your phrasing is copied verbatim from the reference. Express the ideas in your own words."

    if key == "consistency":
        c = outputs.get("contradiction", {})
        n = len(c.get("contradictions", []))
        if n == 0:
            return "No internal contradictions detected — your claims are logically self-consistent."
        return f"{n} pair(s) of sentences appear to contradict each other. Review your answer for self-consistency."

    if key == "keyword":
        k = outputs.get("keyword", {})
        covered = len(k.get("covered", []))
        missing_kw = len(k.get("missing", []))
        total = covered + missing_kw
        if total == 0:
            return "Keyword coverage could not be measured."
        if score >= _BAND_EXCELLENT:
            return f"Used {covered} of {total} expected domain terms from the reference answer."
        return f"Used {covered} of {total} expected domain terms. {missing_kw} technical term(s) absent."

    if key == "question_fit":
        s = outputs.get("structure", {})
        detected = s.get("detected_intent", intent)
        shape = s.get("expected_shape", "")
        if score >= _BAND_EXCELLENT:
            return f"Good format match for a '{detected}' question — {shape.lower()}."
        if score >= _BAND_AVG:
            return f"Partial format match. Expected shape for '{detected}': {shape.lower()}. Your answer partially follows it."
        return f"Format mismatch. This is a '{detected}' question — expected: {shape.lower()}."

    if key == "grammar":
        g = outputs.get("grammar", {})
        issues = g.get("issue_count", 0)
        words = g.get("word_count", 0)
        if issues == 0 and words > 0:
            return f"Clean writing — no grammar or spelling issues detected in {words} words."
        return f"{issues} grammar/spelling issue(s) found in {words} words. Proofread before submitting."

    if key == "redundancy":
        o = outputs.get("originality", {})
        pairs = o.get("redundant_pairs", [])
        if not pairs:
            return "No redundant sentences — each sentence adds new information."
        return f"{len(pairs)} sentence pair(s) highly similar to something said earlier. Trim repetition."

    if key == "relevance":
        sem = outputs.get("semantic", {})
        offtopic = sem.get("offtopic_sentences", [])
        if not offtopic:
            return "Every sentence is relevant to the question and reference answer."
        return f"{len(offtopic)} sentence(s) appear off-topic or filler. Remove them to tighten the answer."

    if key == "readability":
        r = outputs.get("readability", {})
        flesch = r.get("flesch_score", 0)
        avg_sent = r.get("avg_sentence_length", 0)
        assess = r.get("assessment", "")
        return f"Flesch Reading Ease = {flesch:.1f} (avg sentence length: {avg_sent:.1f} words). {assess}"

    if key == "example":
        k = outputs.get("keyword", {})
        n = k.get("example_count", 0)
        if n == 0:
            return "No concrete examples used. This type of question benefits from at least one illustration."
        return f"{n} example(s) used — helps illustrate your points effectively."

    return f"Score: {score:.0f}/100."


# ─────────────────────────────────────────────────────────────────────────────
# Action plan
# ─────────────────────────────────────────────────────────────────────────────

def _action_plan(
    components: Dict[str, float],
    weights_used: Dict[str, float],
    engine_outputs: Dict[str, Any],
    final_score: float,
    active: set,
    intent: str,
) -> List[Dict[str, Any]]:
    # Only rank active parameters
    active_components = {k: v for k, v in components.items() if k in active}
    active_weights = {k: v for k, v in weights_used.items() if k in active}
    ranked = rank_impact(active_components, active_weights)
    plan = []

    for key, impact in ranked:
        if impact < 0.01:
            continue
        gain = round(impact * 100, 1)
        action = _action_for(key, components.get(key, 0.0), engine_outputs, intent)
        if not action:
            continue
        priority = "high" if gain >= 5 else ("medium" if gain >= 2 else "low")
        plan.append({
            "priority": priority,
            "parameter": COMPONENT_LABELS.get(key, key),
            "action": action,
            "estimated_gain": gain,
        })

    if not plan and final_score >= 90:
        plan.append({
            "priority": "low",
            "parameter": "Polish",
            "action": "The answer is already strong. Review once for typographical polish and submit.",
            "estimated_gain": 0.0,
        })

    return plan[:8]


def _action_for(key: str, score: float, outputs: Dict, intent: str) -> str:
    if key == "completeness":
        missing = outputs.get("completeness", {}).get("missing_points", [])
        if missing:
            head = _trunc(missing[0], 90)
            extras = len(missing) - 1
            return f"Cover this missing point: \"{head}\"" + (f" (and {extras} more)" if extras else "")
        return "Expand the answer to cover more of the expected key points."

    if key == "semantic":
        return "Re-read the question and reference answer — realign your answer with the core expected content."

    if key == "reasoning":
        if intent in ("explain", "analyze"):
            return "For each claim you make, state *why* it is true. Use 'because', 'therefore', 'this leads to', 'as a result'."
        return "Add brief justifications or connections between the items you mention."

    if key == "originality":
        v = int(outputs.get("originality", {}).get("verbatim_fraction", 0) * 100)
        return f"Rewrite the ~{v}% of your answer that mirrors the reference verbatim. Use your own phrasing."

    if key == "consistency":
        contras = outputs.get("contradiction", {}).get("contradictions", [])
        if contras:
            a = _trunc(contras[0].get("sentence_a", ""), 60)
            b = _trunc(contras[0].get("sentence_b", ""), 60)
            return f"Reconcile: \"{a}\" vs \"{b}\"."
        return "Review your argument for internal consistency."

    if key == "keyword":
        missing = outputs.get("keyword", {}).get("missing", [])
        if missing:
            terms = ", ".join(f"'{m}'" for m in missing[:5])
            return f"Incorporate these domain terms: {terms}."
        return "Use more of the technical vocabulary relevant to this topic."

    if key == "question_fit":
        detected = outputs.get("structure", {}).get("detected_intent", intent)
        shape = outputs.get("structure", {}).get("expected_shape", "").lower()
        return f"Restructure your answer to match a '{detected}' question: {shape}."

    if key == "grammar":
        issues = outputs.get("grammar", {}).get("issues", [])
        if issues:
            first = issues[0]
            return f"Proofread — e.g., near \"{_trunc(first.get('context', ''), 40)}\": {first.get('message', 'review this phrase')}"
        return "Proofread for grammar and spelling."

    if key == "redundancy":
        pairs = outputs.get("originality", {}).get("redundant_pairs", [])
        if pairs:
            a = _trunc(pairs[0].get("sentence_a", ""), 60)
            return f"Trim: the idea in \"{a}\" is repeated elsewhere. Each sentence should add new information."
        return "Remove sentences that duplicate ideas already stated."

    if key == "relevance":
        off = outputs.get("semantic", {}).get("offtopic_sentences", [])
        if off:
            return f"Cut {len(off)} off-topic/filler sentence(s) starting with \"{_trunc(off[0], 60)}\"."
        return "Remove filler or tangential content."

    if key == "readability":
        r = outputs.get("readability", {})
        flesch = r.get("flesch_score", 50)
        if flesch < 30:
            return "Break up very long sentences — the prose is too dense for exam context."
        if flesch > 70:
            return "Use more precise technical vocabulary — the writing is too simplistic."
        return "Polish sentence structure for better flow."

    if key == "example":
        return "Add at least one concrete example (e.g., 'for instance, ...') to illustrate your point."

    return ""


# ─────────────────────────────────────────────────────────────────────────────
# TTR diversity warning
# ─────────────────────────────────────────────────────────────────────────────

def _diversity_warning(diversity_info: Optional[Dict]) -> Optional[Dict]:
    if not diversity_info or not diversity_info.get("penalized"):
        return None
    ttr = diversity_info.get("ttr", 0.0)
    unique = int(ttr * diversity_info.get("word_count", 0))
    total = diversity_info.get("word_count", 0)
    pct = diversity_info.get("suppression_pct", 0.0)
    return {
        "applied": True,
        "message": (
            f"Your overall score was reduced by {pct:.1f}% due to low lexical diversity — "
            f"{unique} unique words out of {total} total (TTR: {ttr:.2f}). "
            "Avoid repeating the same terms and use varied technical vocabulary."
        ),
        "ttr": ttr,
        "suppression_pct": pct,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _strength_detail(key: str, score: float, outputs: Dict) -> str:
    if key == "semantic":
        sim = outputs.get("semantic", {}).get("similarity", 0)
        return f"answer aligns closely with reference (cosine {sim:.2f})"
    if key == "completeness":
        c = outputs.get("completeness", {})
        total = len(c.get("covered_points", [])) + len(c.get("missing_points", []))
        return f"covered {len(c.get('covered_points', []))}/{total} expected key points"
    if key == "reasoning":
        return f"strong use of explanation markers ({outputs.get('reasoning', {}).get('reasoning_marker_count', 0)} instances)"
    if key == "originality":
        return "written in your own words"
    if key == "consistency":
        return "claims are logically self-consistent"
    if key == "keyword":
        covered = len(outputs.get("keyword", {}).get("covered", []))
        return f"used {covered} expected domain terms"
    if key == "question_fit":
        intent = outputs.get("structure", {}).get("detected_intent", "")
        return f"answer shape matches the '{intent}' question type"
    if key == "grammar":
        return "clean grammar and spelling"
    if key == "redundancy":
        return "each sentence contributes new information"
    if key == "relevance":
        return "every sentence is relevant"
    if key == "readability":
        return f"readability in academic band (Flesch {outputs.get('readability', {}).get('flesch_score', 0):.0f})"
    if key == "example":
        return f"used {outputs.get('keyword', {}).get('example_count', 0)} example(s)"
    return "performs well"


def _weakness_detail(key: str, score: float, outputs: Dict) -> str:
    if key == "semantic":
        sim = outputs.get("semantic", {}).get("similarity", 0)
        return f"answer drifts from expected (cosine only {sim:.2f})"
    if key == "completeness":
        missing = len(outputs.get("completeness", {}).get("missing_points", []))
        return f"{missing} expected key point(s) not addressed"
    if key == "reasoning":
        return "few explanation markers — reads as assertions rather than argument"
    if key == "originality":
        v = int(outputs.get("originality", {}).get("verbatim_fraction", 0) * 100)
        return f"{v}% copied verbatim from the reference"
    if key == "consistency":
        return f"{len(outputs.get('contradiction', {}).get('contradictions', []))} contradiction(s) detected"
    if key == "keyword":
        missing = len(outputs.get("keyword", {}).get("missing", []))
        return f"{missing} expected domain term(s) not used"
    if key == "question_fit":
        intent = outputs.get("structure", {}).get("detected_intent", "")
        return f"answer shape does not match '{intent}' question type"
    if key == "grammar":
        n = outputs.get("grammar", {}).get("issue_count", 0)
        return f"{n} grammar/spelling issue(s)"
    if key == "redundancy":
        return "some sentences repeat ideas already stated"
    if key == "relevance":
        n = len(outputs.get("semantic", {}).get("offtopic_sentences", []))
        return f"{n} off-topic/filler sentence(s)"
    if key == "readability":
        return outputs.get("readability", {}).get("assessment", "outside academic band")
    if key == "example":
        return "no concrete examples used"
    return "underperforms"


def _band_name(score: float) -> str:
    if score >= _BAND_EXCELLENT: return "excellent"
    if score >= _BAND_GOOD:      return "good"
    if score >= _BAND_AVG:       return "average"
    return "weak"


def _top_components(components: Dict[str, float], n: int) -> List[str]:
    return [k for k, _ in sorted(components.items(), key=lambda kv: kv[1], reverse=True)[:n]]


def _bottom_components(components: Dict[str, float], n: int) -> List[str]:
    return [k for k, _ in sorted(components.items(), key=lambda kv: kv[1])[:n]]


def _join_labels(keys: List[str]) -> str:
    labels = [COMPONENT_LABELS.get(k, k).lower() for k in keys]
    if not labels:   return ""
    if len(labels) == 1: return labels[0]
    if len(labels) == 2: return f"{labels[0]} and {labels[1]}"
    return ", ".join(labels[:-1]) + f", and {labels[-1]}"


def _trunc(text: str, max_len: int) -> str:
    text = text.strip()
    if len(text) <= max_len: return text
    return text[:max_len - 1].rstrip() + "…"
