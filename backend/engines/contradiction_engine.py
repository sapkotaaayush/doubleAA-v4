"""
Contradiction detection engine.

Uses a pre-trained NLI (Natural Language Inference) model to classify the
relationship between every pair of sentences in the student's answer as
{entailment, neutral, contradiction}. If the contradiction probability
exceeds a threshold, the pair is flagged.

We check contradictions *within* the student's answer only — not between the
student and the model answer. A paraphrase or novel-but-correct answer is not
a contradiction, and flagging it as such would be wrong.

Note: `roberta-large-mnli` is ~1.4 GB. For a lighter footprint, swap in
`cross-encoder/nli-deberta-v3-xsmall` (~80 MB) with the same interface.
"""

from __future__ import annotations

import re
from typing import Dict, List, Tuple

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer


_MODEL_NAME = "roberta-large-mnli"
_CONTRADICTION_THRESHOLD = 0.75
_MAX_SENTENCES = 12  # cap pairwise comparisons: max 66 pairs


class ContradictionEngine:
    def __init__(self) -> None:
        self._tokenizer = AutoTokenizer.from_pretrained(_MODEL_NAME)
        self._model = AutoModelForSequenceClassification.from_pretrained(_MODEL_NAME)
        self._model.eval()
        self._device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self._model.to(self._device)

        # Label order for roberta-large-mnli: [CONTRADICTION, NEUTRAL, ENTAILMENT]
        self._contradiction_idx = self._model.config.label2id.get("CONTRADICTION", 0)

    def score(self, student: str, model: str, question: str) -> Dict:
        sentences = _split_sentences(student)[:_MAX_SENTENCES]
        if len(sentences) < 2:
            return {"score": 1.0, "contradictions": []}

        contradictions: List[Dict] = []

        # All unordered pairs.
        pairs: List[Tuple[int, int]] = [
            (i, j) for i in range(len(sentences)) for j in range(i + 1, len(sentences))
        ]

        # Batch the NLI inference for speed.
        premises = [sentences[i] for i, _ in pairs]
        hypotheses = [sentences[j] for _, j in pairs]

        probs = self._nli_batch(premises, hypotheses)
        for k, (i, j) in enumerate(pairs):
            p_contra = float(probs[k][self._contradiction_idx])
            if p_contra >= _CONTRADICTION_THRESHOLD:
                contradictions.append({
                    "sentence_a": sentences[i],
                    "sentence_b": sentences[j],
                    "probability": p_contra,
                })

        # Score = 1.0 when no contradictions; decays as fraction of pairs grows.
        score = 1.0 - min(1.0, len(contradictions) / max(1, len(pairs)) * 5.0)

        return {"score": max(0.0, score), "contradictions": contradictions}

    def _nli_batch(self, premises: List[str], hypotheses: List[str]) -> torch.Tensor:
        with torch.no_grad():
            inputs = self._tokenizer(
                premises,
                hypotheses,
                return_tensors="pt",
                truncation=True,
                padding=True,
                max_length=256,
            ).to(self._device)
            logits = self._model(**inputs).logits
            return torch.softmax(logits, dim=-1).cpu()


# ---------------------------------------------------------------------- #
# Utilities                                                              #
# ---------------------------------------------------------------------- #

_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z])")


def _split_sentences(text: str) -> List[str]:
    text = text.strip()
    if not text:
        return []
    return [p.strip() for p in _SENT_SPLIT.split(text) if p.strip()]
