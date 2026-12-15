import { useEffect, useRef, useState, type ChangeEvent } from "react";
import { AlertCircle, Check, Download, Loader2, Save, Upload, Wand2 } from "lucide-react";
import type { ArchitectureSpec } from "@/features/estimator/types";

export interface JsonSpecEditorProps {
  spec: ArchitectureSpec;
  onApply: (spec: ArchitectureSpec) => void;
  onExport: () => void;
  onSaveToStore?: (spec: ArchitectureSpec) => void;
  saveLabel?: string;
  isSaving?: boolean;
  saveError?: string | null;
}

function validateParsedSpec(value: unknown): string | null {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    return "Root value must be a JSON object.";
  }
  const obj = value as Record<string, unknown>;
  if (typeof obj.name !== "string" || obj.name.trim().length === 0) {
    return 'Field "name" must be a non-empty string.';
  }
  if (typeof obj.region !== "string" || obj.region.trim().length === 0) {
    return 'Field "region" must be a valid region string.';
  }
  if (!Array.isArray(obj.components) || obj.components.length === 0) {
    return 'Field "components" must be a non-empty array.';
  }
  return null;
}

export function JsonSpecEditor({
  spec,
  onApply,
  onExport,
  onSaveToStore,
  saveLabel = "Save to SQLite",
  isSaving = false,
  saveError = null,
}: JsonSpecEditorProps) {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const serialized = JSON.stringify(spec, null, 2);
  const [text, setText] = useState<string>(serialized);
  const [error, setError] = useState<string | null>(null);
  const [justApplied, setJustApplied] = useState(false);

  useEffect(() => {
    setText(JSON.stringify(spec, null, 2));
    setError(null);
  }, [spec]);

  const parseAndValidate = (raw: string): ArchitectureSpec | null => {
    try {
      const parsed: unknown = JSON.parse(raw);
      const structuralError = validateParsedSpec(parsed);
      if (structuralError) {
        setError(structuralError);
        return null;
      }
      setError(null);
      return parsed as ArchitectureSpec;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Invalid JSON syntax.");
      return null;
    }
  };

  const handleChange = (next: string) => {
    setText(next);
    setJustApplied(false);
    parseAndValidate(next);
  };

  const handleFormat = () => {
    const parsed = parseAndValidate(text);
    if (!parsed) return;
    setText(JSON.stringify(parsed, null, 2));
  };

  const handleImportFile = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    try {
      const content = await file.text();
      setText(content);
      setJustApplied(false);
      const parsed = parseAndValidate(content);
      if (parsed) {
        setText(JSON.stringify(parsed, null, 2));
      }
    } catch {
      setError("Could not read the selected JSON file.");
    }
  };

  const handleApply = () => {
    const parsed = parseAndValidate(text);
    if (!parsed) return;
    onApply(parsed);
    setJustApplied(true);
    window.setTimeout(() => setJustApplied(false), 1500);
  };

  const handleSave = () => {
    if (!onSaveToStore) return;
    const parsed = parseAndValidate(text);
    if (!parsed) return;
    onSaveToStore(parsed);
  };

  const isDirty = text !== serialized;
  const displayedError = error ?? saveError;

  return (
    <div className="rounded border border-border bg-surface flex flex-col">
      <div className="px-4 py-2.5 border-b border-border flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-xs font-semibold text-ink">Architecture JSON</h3>
          <p className="text-[11px] text-ink-muted">
            Edit or import raw JSON directly, apply to preview pricing, or save to SQLite
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <input
            ref={fileInputRef}
            type="file"
            accept=".json,application/json"
            onChange={(e) => void handleImportFile(e)}
            className="sr-only"
            aria-label="Import architecture JSON file"
          />
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            className="h-7 px-2.5 rounded border border-border bg-surface hover:bg-canvas text-xs font-medium text-ink-secondary hover:text-ink inline-flex items-center gap-1.5"
          >
            <Upload className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Import JSON</span>
          </button>

          <button
            type="button"
            onClick={handleFormat}
            disabled={Boolean(error)}
            className="h-7 px-2.5 rounded border border-border bg-surface hover:bg-canvas text-xs font-medium text-ink-secondary hover:text-ink inline-flex items-center gap-1.5 disabled:opacity-40 disabled:pointer-events-none"
          >
            <Wand2 className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Format</span>
          </button>

          <button
            type="button"
            onClick={onExport}
            className="h-7 px-2.5 rounded border border-border bg-surface hover:bg-canvas text-xs font-medium text-ink-secondary hover:text-ink inline-flex items-center gap-1.5"
          >
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Export JSON</span>
          </button>

          <button
            type="button"
            onClick={handleApply}
            disabled={Boolean(error) || !isDirty}
            className="h-7 px-3 rounded border border-border bg-surface hover:bg-canvas text-xs font-medium text-ink inline-flex items-center gap-1.5 disabled:opacity-40 disabled:pointer-events-none"
          >
            {justApplied && <Check className="h-3.5 w-3.5 text-emerald-save" aria-hidden="true" />}
            <span>{justApplied ? "Applied" : "Apply"}</span>
          </button>

          {onSaveToStore && (
            <button
              type="button"
              onClick={handleSave}
              disabled={Boolean(error) || isSaving}
              className="h-7 px-3 rounded bg-cobalt hover:bg-cobalt-hover text-white text-xs font-medium inline-flex items-center gap-1.5 disabled:opacity-40 disabled:pointer-events-none"
            >
              {isSaving ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
              ) : (
                <Save className="h-3.5 w-3.5" aria-hidden="true" />
              )}
              <span>{saveLabel}</span>
            </button>
          )}
        </div>
      </div>

      {displayedError && (
        <div
          role="alert"
          className="px-4 py-2 border-b border-crimson/20 bg-crimson/5 flex items-center gap-2 text-xs text-crimson"
        >
          <AlertCircle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span className="font-mono text-[11px]">{displayedError}</span>
        </div>
      )}

      <div className="p-3">
        <label htmlFor="json-spec-textarea" className="sr-only">
          Architecture specification JSON
        </label>
        <textarea
          id="json-spec-textarea"
          value={text}
          onChange={(e) => handleChange(e.target.value)}
          spellCheck={false}
          rows={20}
          className="w-full rounded border border-border bg-canvas p-3 font-mono text-xs leading-relaxed text-ink focus:border-cobalt focus:outline-none resize-y"
        />
      </div>
    </div>
  );
}
