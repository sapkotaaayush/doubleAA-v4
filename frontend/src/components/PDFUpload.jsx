// PDF upload zone. Accepts drag-and-drop or click-to-browse.
// Lives inside a warm card matching the analyzer's editorial aesthetic.

import { FileText, Upload } from "lucide-react";
import { useRef, useState } from "react";
import { Win98Button } from "@/components/ui/Win98Button";
import { cn } from "@/lib/utils";

export default function PDFUpload({ onFile, disabled }) {
  const inputRef = useRef(null);
  const [dragging, setDragging] = useState(false);

  const handleFile = (file) => {
    if (!file) return;
    if (
      file.type !== "application/pdf" &&
      !file.name.toLowerCase().endsWith(".pdf")
    ) {
      alert("Please upload a PDF file.");
      return;
    }
    onFile(file);
  };

  const onDrop = (e) => {
    e.preventDefault();
    setDragging(false);
    if (disabled) return;
    handleFile(e.dataTransfer.files?.[0]);
  };

  return (
    <div
      className={cn(
        "relative border-2 border-dashed rounded-lg bg-card transition-colors",
        "px-6 py-12 md:py-16 text-center",
        dragging
          ? "border-accent bg-muted/50"
          : "border-border hover:border-accent/60"
      )}
      onDragOver={(e) => {
        e.preventDefault();
        if (!disabled) setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={onDrop}
    >
      <div className="inline-flex items-center justify-center w-12 h-12 rounded-full bg-muted mb-4">
        <FileText className="h-5 w-5 text-accent" strokeWidth={1.5} />
      </div>

      <h2 className="font-display text-2xl mb-1.5">Upload a question PDF</h2>
      <p className="text-sm text-muted-foreground mb-6 max-w-sm mx-auto">
        Numbered or bulleted questions work best. Include{" "}
        <span className="font-mono text-xs">Answer:</span> or{" "}
        <span className="font-mono text-xs">Model Answer:</span> lines to
        improve scoring.
      </p>

      <Win98Button
        type="button"
        onClick={() => inputRef.current?.click()}
        disabled={disabled}
      >
        <span className="flex items-center gap-2">
          <Upload className="h-3.5 w-3.5" />
          Choose file
        </span>
      </Win98Button>

      <p className="mt-4 text-xs text-muted-foreground/70 font-mono">
        or drag and drop
      </p>

      <input
        ref={inputRef}
        type="file"
        accept="application/pdf,.pdf"
        onChange={(e) => handleFile(e.target.files?.[0])}
        className="hidden"
      />
    </div>
  );
}
