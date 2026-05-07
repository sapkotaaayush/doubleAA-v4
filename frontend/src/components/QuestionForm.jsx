// QuestionForm v4.
// Each question card may have multiple sub-questions (split by intent).
// Each sub-question gets its own labelled textarea + optional model answer input.
// The × remove button works at the question level (removes all sub-questions together).

import { ChevronDown, ChevronUp, X } from "lucide-react";
import { useState } from "react";
import { Input } from "@/components/ui/Input";
import { Textarea } from "@/components/ui/Textarea";
import { Win98Button } from "@/components/ui/Win98Button";
import { sanitizeAnswer, sanitizeSingleLine } from "@/lib/sanitize";
import { cn } from "@/lib/utils";

const INTENT_COLORS = {
  list:        "bg-blue-100 text-blue-800",
  define:      "bg-purple-100 text-purple-800",
  recall:      "bg-indigo-100 text-indigo-800",
  explain:     "bg-green-100 text-green-800",
  compare:     "bg-amber-100 text-amber-800",
  analyze:     "bg-orange-100 text-orange-800",
  demonstrate: "bg-red-100 text-red-800",
};

const INTENT_HINT = {
  list:        "List — enumerate all relevant items",
  define:      "Define — concise definition",
  recall:      "Recall — state all components / methods / stages",
  explain:     "Explain — describe with reasoning and examples",
  compare:     "Compare — address both sides with contrast markers",
  analyze:     "Analyze — evaluate with supported claims",
  demonstrate: "Demonstrate — write code or step-by-step solution",
};

function IntentBadge({ intent }) {
  return (
    <span
      className={cn(
        "inline-block px-2 py-0.5 rounded text-[0.6rem] font-mono uppercase tracking-[0.12em]",
        INTENT_COLORS[intent] || "bg-muted text-muted-foreground"
      )}
      title={INTENT_HINT[intent]}
    >
      {intent}
    </span>
  );
}

export default function QuestionForm({ questions, onSubmit, submitting }) {
  // answers[questionId][subQuestionId] = string
  const [answers, setAnswers] = useState(() => {
    const m = {};
    questions.forEach((q) => {
      m[q.id] = {};
      (q.sub_questions || [{ id: q.id + "_s1", text: q.text, intent: "explain" }]).forEach(
        (sq) => { m[q.id][sq.id] = ""; }
      );
    });
    return m;
  });

  // userModelAnswers[questionId][subQuestionId] = string (user override)
  const [userModelAnswers, setUserModelAnswers] = useState(() => {
    const m = {};
    questions.forEach((q) => {
      m[q.id] = {};
      (q.sub_questions || []).forEach((sq) => { m[q.id][sq.id] = ""; });
    });
    return m;
  });

  const [expandedModel, setExpandedModel] = useState({});  // key: `${qid}_${sqid}`
  const [pendingRemoval, setPendingRemoval] = useState(null);
  const [activeQuestions, setActiveQuestions] = useState(questions);

  const setAnswer = (qid, sqid, text) =>
    setAnswers((a) => ({ ...a, [qid]: { ...a[qid], [sqid]: text } }));

  const setUserModel = (qid, sqid, text) =>
    setUserModelAnswers((m) => ({ ...m, [qid]: { ...m[qid], [sqid]: text } }));

  const toggleModel = (key) =>
    setExpandedModel((e) => ({ ...e, [key]: !e[key] }));

  const confirmRemove = (qid) => {
    setActiveQuestions((qs) => qs.filter((q) => q.id !== qid));
    setPendingRemoval(null);
  };

  const handleSubmit = () => {
    const submissions = activeQuestions.map((q) => {
      const subQs = q.sub_questions?.length
        ? q.sub_questions
        : [{ id: q.id + "_s1", text: q.text, intent: "explain" }];

      return {
        question_id: q.id,
        question_text: sanitizeSingleLine(q.text, 5000),
        sub_answers: subQs.map((sq) => ({
          sub_question_id: sq.id,
          sub_question_text: sanitizeSingleLine(sq.text, 5000),
          intent: sq.intent || "explain",
          student_answer: sanitizeAnswer(answers[q.id]?.[sq.id] || ""),
          model_answer: userModelAnswers[q.id]?.[sq.id]
            ? sanitizeAnswer(userModelAnswers[q.id][sq.id])
            : null,
          model_answer_from_pdf: q.model_answer || null,
        })),
      };
    });
    onSubmit(submissions);
  };

  const hasAnyAnswer = activeQuestions.some((q) =>
    Object.values(answers[q.id] || {}).some((v) => v.trim().length > 0)
  );

  if (activeQuestions.length === 0) {
    return (
      <div className="border border-border rounded-lg p-10 text-center bg-card">
        <p className="text-muted-foreground mb-2">All questions have been removed.</p>
        <p className="text-sm text-muted-foreground/70">Refresh to start over.</p>
      </div>
    );
  }

  return (
    <div>
      <div className="label-caps mb-6 flex items-center gap-3">
        <span className="inline-block w-6 h-px bg-accent" />
        {activeQuestions.length} question{activeQuestions.length === 1 ? "" : "s"}
        {activeQuestions.length !== questions.length && (
          <span className="text-[0.6rem] opacity-60">
            ({questions.length - activeQuestions.length} removed)
          </span>
        )}
      </div>

      <div className="divide-y divide-border">
        {activeQuestions.map((q, qIdx) => {
          const subQs = q.sub_questions?.length
            ? q.sub_questions
            : [{ id: q.id + "_s1", text: q.text, intent: "explain" }];
          const isMulti = subQs.length > 1;
          const isPending = pendingRemoval === q.id;

          return (
            <div key={q.id} className="py-7 first:pt-0">
              {/* Question header */}
              {isPending ? (
                <div className="flex items-center gap-3 mb-4 bg-muted/60 border border-border rounded-md px-3 py-2">
                  <span className="text-sm">Remove this question from the analysis?</span>
                  <div className="ml-auto flex gap-2">
                    <Win98Button type="button" variant="destructive"
                      onClick={() => confirmRemove(q.id)} className="h-7 min-w-0 px-3">
                      Yes
                    </Win98Button>
                    <Win98Button type="button"
                      onClick={() => setPendingRemoval(null)} className="h-7 min-w-0 px-3">
                      Cancel
                    </Win98Button>
                  </div>
                </div>
              ) : (
                <div className="flex items-start justify-between gap-3 mb-3">
                  <div className="font-mono text-[0.7rem] uppercase tracking-[0.2em] text-accent">
                    Q{String(qIdx + 1).padStart(2, "0")}
                  </div>
                  <button type="button" onClick={() => setPendingRemoval(q.id)}
                    aria-label="Remove question"
                    className="text-muted-foreground hover:text-destructive transition-colors p-1 -m-1">
                    <X className="h-4 w-4" />
                  </button>
                </div>
              )}

              {isMulti && (
                <p className="font-display text-lg leading-snug mb-5 text-foreground">
                  {q.text}
                </p>
              )}

              {/* Sub-questions */}
              <div className={cn("space-y-6", isMulti && "pl-4 border-l-2 border-border")}>
                {subQs.map((sq, sqIdx) => {
                  const modelKey = `${q.id}_${sq.id}`;
                  const isModelOpen = expandedModel[modelKey];

                  return (
                    <div key={sq.id}>
                      {/* Sub-question label + intent badge */}
                      <div className="flex items-start gap-2 mb-2 flex-wrap">
                        {isMulti && (
                          <span className="font-mono text-[0.65rem] text-muted-foreground mt-0.5">
                            Part {sqIdx + 1}
                          </span>
                        )}
                        <IntentBadge intent={sq.intent} />
                      </div>

                      <div className={cn(
                        "font-display leading-snug mb-3",
                        isMulti ? "text-base" : "text-lg"
                      )}>
                        {sq.text}
                      </div>

                      <Textarea
                        placeholder={`Write your ${sq.intent} here…`}
                        value={answers[q.id]?.[sq.id] || ""}
                        onChange={(e) => setAnswer(q.id, sq.id, e.target.value)}
                        disabled={submitting}
                        maxLength={20000}
                      />

                      {/* Model answer toggle */}
                      <button type="button" onClick={() => toggleModel(modelKey)}
                        className="mt-2 flex items-center gap-1 text-xs font-mono uppercase tracking-wider text-muted-foreground hover:text-accent transition-colors">
                        {isModelOpen
                          ? <ChevronUp className="h-3.5 w-3.5" />
                          : <ChevronDown className="h-3.5 w-3.5" />}
                        Reference answer
                      </button>

                      {isModelOpen && (
                        <div className="mt-2 space-y-2">
                          {q.model_answer && (
                            <div className="text-xs bg-muted/60 border-l-2 border-accent/60 px-3 py-2 rounded-r-sm text-muted-foreground">
                              <span className="font-mono uppercase tracking-wider text-[0.65rem] text-accent">From PDF: </span>
                              {q.model_answer}
                            </div>
                          )}
                          <Input
                            placeholder="Optional: type a reference answer to use for scoring (leave blank to use AI-generated)"
                            value={userModelAnswers[q.id]?.[sq.id] || ""}
                            onChange={(e) => setUserModel(q.id, sq.id, e.target.value)}
                            disabled={submitting}
                            maxLength={20000}
                          />
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          );
        })}
      </div>

      <div className="mt-8 flex justify-end">
        <Win98Button type="button" onClick={handleSubmit}
          disabled={submitting || !hasAnyAnswer} className="min-w-[160px]">
          {submitting ? "Analyzing…" : "Analyze answers"}
        </Win98Button>
      </div>
    </div>
  );
}
