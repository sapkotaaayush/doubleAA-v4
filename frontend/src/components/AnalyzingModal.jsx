import { useEffect, useState } from "react";
import { Dialog, DialogContent, DialogTitle, DialogDescription } from "@/components/ui/Dialog";

const STEPS = [
  "Splitting questions by intent",
  "Generating reference answers",
  "Running semantic similarity",
  "Measuring completeness",
  "Analyzing reasoning depth",
  "Checking originality",
  "Scanning for contradictions",
  "Evaluating keyword coverage",
  "Matching question-type format",
  "Grammar and spelling check",
  "Checking lexical diversity",
  "Synthesizing feedback",
];

export default function AnalyzingModal({ open }) {
  const [stepIndex, setStepIndex] = useState(0);

  useEffect(() => {
    if (!open) { setStepIndex(0); return; }
    const interval = setInterval(() => {
      setStepIndex((i) => Math.min(i + 1, STEPS.length - 1));
    }, 1100);
    return () => clearInterval(interval);
  }, [open]);

  return (
    <Dialog open={open}>
      <DialogContent
        hideClose
        className="max-w-md bg-[#0a0806] text-white border-white/10"
        onPointerDownOutside={(e) => e.preventDefault()}
        onEscapeKeyDown={(e) => e.preventDefault()}
        onInteractOutside={(e) => e.preventDefault()}
      >
        <div className="py-6 text-center">
          <div className="flex justify-center gap-2 mb-8">
            {[0, 200, 400].map((delay) => (
              <span key={delay}
                className="w-2 h-2 rounded-full bg-white animate-pulse-dot"
                style={{ animationDelay: `${delay}ms` }}
              />
            ))}
          </div>
          <DialogTitle className="text-2xl font-display mb-2">Analyzing your answers</DialogTitle>
          <DialogDescription className="text-white/60 mb-6">
            First run may take a moment while models load.
          </DialogDescription>
          <div className="font-mono text-xs uppercase tracking-[0.2em] text-white/70 min-h-[1.5rem]" aria-live="polite">
            {STEPS[stepIndex]}<span className="ml-1 opacity-60">…</span>
          </div>
          <div className="mt-6 mx-auto max-w-xs h-px bg-white/10 relative overflow-hidden rounded-full">
            <div
              className="absolute left-0 top-0 h-full bg-white/70 transition-all duration-700 ease-out"
              style={{ width: `${((stepIndex + 1) / STEPS.length) * 100}%` }}
            />
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}
