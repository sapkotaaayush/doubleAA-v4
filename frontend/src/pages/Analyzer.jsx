import { useState } from "react";
import AnalyzingModal from "@/components/AnalyzingModal";
import PDFUpload from "@/components/PDFUpload";
import QuestionForm from "@/components/QuestionForm";
import ResultsDisplay from "@/components/ResultsDisplay";
import { analyzeAnswers, ApiError, extractQuestions } from "@/lib/api";

export default function Analyzer() {
  const [stage, setStage] = useState("upload");
  const [questions, setQuestions] = useState([]);
  const [results, setResults] = useState([]);
  const [filename, setFilename] = useState("");
  const [error, setError] = useState(null);

  const reset = () => {
    setStage("upload");
    setQuestions([]);
    setResults([]);
    setFilename("");
    setError(null);
  };

  const handleFile = async (file) => {
    setError(null);
    setFilename(file.name);
    setStage("extracting");
    try {
      const qs = await extractQuestions(file);
      setQuestions(qs);
      setStage("form");
    } catch (e) {
      setError(e instanceof ApiError ? e.message : `Connection error: ${e.message}`);
      setStage("upload");
    }
  };

  const handleSubmit = async (submissions) => {
    setError(null);
    setStage("analyzing");
    try {
      const response = await analyzeAnswers({
        submissions,
        pdf_filename: filename,
        title: filename || null,
      });
      setResults(response.results);
      setStage("results");
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (e) {
      setError(e instanceof ApiError ? e.message : `Connection error: ${e.message}`);
      setStage("form");
    }
  };

  return (
    <div>
      {error && (
        <div role="alert"
          className="mb-6 bg-destructive/10 border border-destructive/40 text-destructive rounded-md px-4 py-3 text-sm">
          {error}
        </div>
      )}

      {stage === "upload" && (
        <section>
          <div className="label-caps mb-4 flex items-center gap-3">
            <span className="inline-block w-6 h-px bg-accent" />
            Step 1 · Upload
          </div>
          <PDFUpload onFile={handleFile} />
        </section>
      )}

      {stage === "extracting" && (
        <div className="text-center py-24 text-muted-foreground">
          <div className="inline-block animate-spin border-2 border-border border-t-accent rounded-full w-5 h-5 align-middle mr-3" />
          Extracting questions…
        </div>
      )}

      {stage === "form" && (
        <section>
          <QuestionForm questions={questions} onSubmit={handleSubmit} submitting={false} />
        </section>
      )}

      {stage === "results" && (
        <section>
          <ResultsDisplay results={results} onReset={reset} />
        </section>
      )}

      <AnalyzingModal open={stage === "analyzing"} />
    </div>
  );
}
