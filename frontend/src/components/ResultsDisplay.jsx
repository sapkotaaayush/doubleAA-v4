// ResultsDisplay v4 — handles the new QuestionResult / SubAnswerResult schema.
// Each question card shows combined score, then per-sub-question detail sections.
// Each sub-section has: intent badge, score, overall assessment, why-this-score,
// breakdown bars, per-parameter collapsible, action plan, and reference answer.

import { cn } from "@/lib/utils";

function renderInlineBold(text) {
  return (text || "").split(/(\*\*[^*]+\*\*)/g).map((part, i) =>
    part.startsWith("**") && part.endsWith("**")
      ? <strong key={i} className="font-semibold text-foreground">{part.slice(2, -2)}</strong>
      : <span key={i}>{part}</span>
  );
}

const BAND_STYLES = {
  excellent: { bar: "bg-band-excellent", text: "text-band-excellent", pill: "bg-band-excellent text-white", border: "border-l-[hsl(var(--band-excellent))]" },
  good:      { bar: "bg-band-good",      text: "text-band-good",      pill: "bg-band-good text-white",      border: "border-l-[hsl(var(--band-good))]" },
  average:   { bar: "bg-band-average",   text: "text-band-average",   pill: "bg-band-average text-white",   border: "border-l-[hsl(var(--band-average))]" },
  weak:      { bar: "bg-band-weak",      text: "text-band-weak",      pill: "bg-band-weak text-white",      border: "border-l-[hsl(var(--band-weak))]" },
};

const PRIORITY_STYLES = {
  high:   { border: "border-l-[hsl(var(--band-weak))]",    pill: "bg-band-weak text-white" },
  medium: { border: "border-l-[hsl(var(--band-average))]", pill: "bg-band-average text-white" },
  low:    { border: "border-l-muted-foreground",             pill: "bg-muted text-muted-foreground" },
};

const INTENT_COLORS = {
  list:        "bg-blue-100 text-blue-800",
  define:      "bg-purple-100 text-purple-800",
  recall:      "bg-indigo-100 text-indigo-800",
  explain:     "bg-green-100 text-green-800",
  compare:     "bg-amber-100 text-amber-800",
  analyze:     "bg-orange-100 text-orange-800",
  demonstrate: "bg-red-100 text-red-800",
};

const SOURCE_LABELS = {
  "instructor-provided": { label: "Instructor-provided reference", color: "text-band-excellent" },
  "from-pdf":            { label: "Reference from PDF",            color: "text-band-good" },
  "ai-generated":        { label: "AI-generated reference (llama3.2)", color: "text-accent" },
  "unavailable":         { label: "No reference answer available", color: "text-muted-foreground" },
};

function SubResultSection({ sub, isOnly }) {
  const labels = sub.component_labels || {};
  const maInfo = sub.feedback?.model_answer_info || {};
  const divWarn = sub.feedback?.diversity_warning;
  const sourceInfo = SOURCE_LABELS[maInfo.source] || SOURCE_LABELS["unavailable"];

  return (
    <div className={cn("pt-5", !isOnly && "border-t border-border mt-5")}>
      {/* Sub-question header */}
      <div className="flex items-start justify-between gap-3 mb-3 flex-wrap">
        <div className="flex items-center gap-2 flex-wrap">
          <span className={cn(
            "inline-block px-2 py-0.5 rounded text-[0.6rem] font-mono uppercase tracking-[0.12em]",
            INTENT_COLORS[sub.intent] || "bg-muted text-muted-foreground"
          )}>
            {sub.intent}
          </span>
          <span className="font-display text-base leading-snug">{sub.sub_question_text}</span>
        </div>
        <div className="text-right shrink-0">
          <div className="font-display text-3xl leading-none">{Math.round(sub.final_score)}</div>
          <div className="font-mono text-[0.6rem] uppercase tracking-[0.15em] text-accent mt-0.5">
            {sub.grade}
          </div>
          {sub.diversity_modifier < 1.0 && (
            <div className="font-mono text-[0.6rem] text-band-weak mt-0.5">
              TTR ×{sub.diversity_modifier.toFixed(2)}
            </div>
          )}
        </div>
      </div>

      {/* Diversity warning */}
      {divWarn?.applied && (
        <div className="mb-3 bg-band-weak/10 border border-band-weak/30 rounded-md px-3 py-2 text-xs text-band-weak">
          ⚠ {divWarn.message}
        </div>
      )}

      {/* Overall assessment */}
      <div className="bg-muted/50 border-l-2 border-accent rounded-r-md px-4 py-3 mb-5 font-display text-base leading-relaxed">
        {sub.feedback.overall_assessment}
      </div>

      {/* Why this score */}
      <div className="grid md:grid-cols-2 gap-3 mb-6">
        <div className="bg-background border border-border border-t-2 border-t-[hsl(var(--band-excellent))] rounded-md p-4">
          <div className="label-caps !text-band-excellent mb-2">What lifted your score</div>
          <p className="text-sm leading-relaxed text-muted-foreground">
            {renderInlineBold(sub.feedback.why_this_score?.strengths_paragraph)}
          </p>
        </div>
        <div className="bg-background border border-border border-t-2 border-t-[hsl(var(--band-weak))] rounded-md p-4">
          <div className="label-caps !text-band-weak mb-2">What held your score back</div>
          <p className="text-sm leading-relaxed text-muted-foreground">
            {renderInlineBold(sub.feedback.why_this_score?.weaknesses_paragraph)}
          </p>
        </div>
      </div>

      {/* Score breakdown */}
      <div className="mb-6">
        <div className="label-caps mb-3 pb-2 border-b border-border">Score breakdown</div>
        <div className="space-y-1.5">
          {Object.entries(sub.components || {}).map(([key, value]) => (
            <div key={key} className="grid grid-cols-[180px_1fr_40px] gap-3 items-center">
              <div className="font-mono text-[0.68rem] uppercase tracking-wider text-muted-foreground truncate">
                {labels[key] || key}
              </div>
              <div className="h-1 bg-border rounded-full overflow-hidden">
                <div className="h-full bg-accent rounded-full transition-all duration-500"
                  style={{ width: `${value}%` }} />
              </div>
              <div className="font-mono text-xs text-right">{Math.round(value)}</div>
            </div>
          ))}
        </div>
      </div>

      {/* Per-parameter collapsible */}
      {sub.feedback.per_parameter?.length > 0 && (
        <details className="group mb-6">
          <summary className="label-caps cursor-pointer list-none pb-2 border-b border-border flex items-center justify-between hover:text-accent transition-colors">
            <span>Per-parameter ({sub.feedback.per_parameter.length})</span>
            <span className="group-open:rotate-180 transition-transform">▾</span>
          </summary>
          <div className="mt-4 space-y-3">
            {sub.feedback.per_parameter.map((row) => {
              const style = BAND_STYLES[row.band] || BAND_STYLES.weak;
              return (
                <div key={row.key} className={cn(
                  "bg-background rounded-r-md px-4 py-3 border-l-[3px]", style.border
                )}>
                  <div className="flex items-center gap-3 mb-1.5 flex-wrap">
                    <span className="font-mono text-xs uppercase tracking-wider flex-1">{row.label}</span>
                    <span className="font-mono text-sm">{Math.round(row.score)}/100</span>
                    <span className={cn("font-mono text-[0.6rem] uppercase tracking-[0.15em] px-2 py-0.5 rounded-sm", style.pill)}>
                      {row.band}
                    </span>
                  </div>
                  <p className="text-sm text-muted-foreground leading-relaxed">{row.explanation}</p>
                </div>
              );
            })}
          </div>
        </details>
      )}

      {/* Action plan */}
      {sub.feedback.action_plan?.length > 0 && (
        <div className="mb-6">
          <div className="label-caps mb-3 pb-2 border-b border-border">Action plan</div>
          <div className="space-y-3">
            {sub.feedback.action_plan.map((a, i) => {
              const style = PRIORITY_STYLES[a.priority] || PRIORITY_STYLES.low;
              return (
                <div key={i} className={cn("bg-card border border-border rounded-md px-4 py-3 border-l-[3px]", style.border)}>
                  <div className="flex items-center gap-2 mb-1.5 flex-wrap">
                    <span className={cn("font-mono text-[0.6rem] uppercase tracking-[0.15em] px-2 py-0.5 rounded-sm", style.pill)}>
                      {a.priority}
                    </span>
                    <span className="font-mono text-xs uppercase tracking-wider flex-1 truncate">{a.parameter}</span>
                    {a.estimated_gain > 0 && (
                      <span className="font-mono text-xs text-band-excellent">+{a.estimated_gain.toFixed(1)} pts</span>
                    )}
                  </div>
                  <p className="text-sm text-muted-foreground leading-relaxed">{a.action}</p>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Reference answer */}
      <details className="group">
        <summary className={cn(
          "label-caps cursor-pointer list-none flex items-center gap-2 hover:text-accent transition-colors",
          sourceInfo.color
        )}>
          <span className="group-open:rotate-180 transition-transform">▾</span>
          {sourceInfo.label}
        </summary>
        <div className="mt-3 bg-muted/40 border border-border rounded-md px-4 py-3 text-sm text-muted-foreground leading-relaxed whitespace-pre-wrap">
          {maInfo.text
            ? maInfo.text
            : "No reference answer was available for this sub-question. Install and start Ollama (ollama serve) to enable AI-generated references."}
        </div>
      </details>
    </div>
  );
}

function QuestionResultCard({ result, index }) {
  const isMulti = result.sub_results?.length > 1;
  return (
    <article className="bg-card border border-border rounded-lg p-6 md:p-8 mb-6">
      <header className="flex flex-col md:flex-row md:items-start md:justify-between gap-4 pb-4 mb-2 border-b border-border">
        <div className="flex-1 min-w-0">
          <div className="label-caps mb-1">Q{String(index + 1).padStart(2, "0")}</div>
          <h2 className="font-display text-lg leading-snug break-words">{result.question_text}</h2>
        </div>
        <div className="text-left md:text-right shrink-0">
          <div className="font-display text-5xl leading-none">{Math.round(result.combined_score)}</div>
          <div className="font-mono text-xs uppercase tracking-[0.2em] text-accent mt-1">{result.grade}</div>
          {isMulti && (
            <div className="font-mono text-[0.6rem] text-muted-foreground mt-1">
              avg of {result.sub_results.length} parts
            </div>
          )}
        </div>
      </header>

      {(result.sub_results || []).map((sub, i) => (
        <SubResultSection
          key={sub.sub_question_id}
          sub={sub}
          isOnly={result.sub_results.length === 1}
        />
      ))}
    </article>
  );
}

export default function ResultsDisplay({ results, onReset, showReset = true }) {
  const avg = results.reduce((s, r) => s + (r.combined_score ?? r.final_score ?? 0), 0) / Math.max(1, results.length);
  return (
    <div>
      <div className="label-caps mb-6 flex items-center gap-3">
        <span className="inline-block w-6 h-px bg-accent" />
        Results · average {avg.toFixed(1)} / 100 · {results.length} question{results.length === 1 ? "" : "s"}
      </div>
      {results.map((r, idx) => (
        <QuestionResultCard key={r.question_id || idx} result={r} index={idx} />
      ))}
      {showReset && onReset && (
        <div className="flex justify-end">
          <button type="button" onClick={onReset}
            className="font-mono text-xs uppercase tracking-[0.15em] text-muted-foreground hover:text-accent transition-colors">
            ← Start over
          </button>
        </div>
      )}
    </div>
  );
}
