import { useEffect, useId, useRef, useState, type ChangeEvent } from "react";
import {
  AlertCircle,
  FileCode2,
  Link2,
  Loader2,
  Save,
  Trash2,
  Upload,
  Wand2,
  X,
} from "lucide-react";
import type {
  ArchitectureSpec,
  Environment,
  LinkedApplicationContext,
  Region,
} from "@/features/estimator/types";

export interface ApplicationJsonModalProps {
  open: boolean;
  mode: "create" | "edit";
  initialSpec: ArchitectureSpec;
  initialApplicationId: string | null;
  recordId?: string | null;
  inventoryApps: LinkedApplicationContext[];
  isSaving: boolean;
  isDeleting?: boolean;
  serverError?: string | null;
  onClose: () => void;
  onSave: (payload: {
    spec: ArchitectureSpec;
    application_id: string | null;
    recordId?: string | null;
  }) => void;
  onDelete?: (recordId: string) => void;
}

export function buildStarterSpec(options?: {
  name?: string;
  region?: Region;
  environment?: Environment;
}): ArchitectureSpec {
  return {
    name: options?.name?.trim() || "New Cloud Application",
    description: null,
    region: options?.region ?? "us-east",
    environment: options?.environment ?? "prod",
    monthly_egress_gb: 0,
    components: [
      {
        id: "app_api",
        type: "api",
        name: "Application API",
        hosting: "app_service",
        vcpu: 2,
        ram_gb: 8,
        instances: 2,
        ha: true,
      },
      {
        id: "app_db",
        type: "sql_db",
        name: "Primary Database",
        engine: "postgresql",
        vcpu: 4,
        ram_gb: 16,
        storage_gb: 256,
        ha: true,
      },
    ],
    connections: [{ from: "app_api", to: "app_db" }],
  };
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

export function ApplicationJsonModal({
  open,
  mode,
  initialSpec,
  initialApplicationId,
  recordId = null,
  inventoryApps,
  isSaving,
  isDeleting = false,
  serverError = null,
  onClose,
  onSave,
  onDelete,
}: ApplicationJsonModalProps) {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const selectId = useId();
  const manualInputId = useId();
  const textareaId = useId();

  const [text, setText] = useState<string>(() => JSON.stringify(initialSpec, null, 2));
  const [linkedAppId, setLinkedAppId] = useState<string>(initialApplicationId ?? "");
  const [manualMode, setManualMode] = useState<boolean>(false);
  const [parseError, setParseError] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState<boolean>(false);

  useEffect(() => {
    if (!open) return;
    setText(JSON.stringify(initialSpec, null, 2));
    setLinkedAppId(initialApplicationId ?? "");
    setManualMode(
      inventoryApps.length === 0 && Boolean(initialApplicationId),
    );
    setParseError(null);
    setConfirmDelete(false);
  }, [open, initialSpec, initialApplicationId, inventoryApps.length]);

  if (!open) return null;

  const parseAndValidate = (raw: string): ArchitectureSpec | null => {
    try {
      const parsed: unknown = JSON.parse(raw);
      const structuralError = validateParsedSpec(parsed);
      if (structuralError) {
        setParseError(structuralError);
        return null;
      }
      setParseError(null);
      return parsed as ArchitectureSpec;
    } catch (err) {
      setParseError(err instanceof Error ? err.message : "Invalid JSON syntax.");
      return null;
    }
  };

  const handleTextChange = (next: string) => {
    setText(next);
    parseAndValidate(next);
  };

  const handleFormat = () => {
    const parsed = parseAndValidate(text);
    if (!parsed) return;
    setText(JSON.stringify(parsed, null, 2));
  };

  const handleLoadTemplate = () => {
    const linked = inventoryApps.find((a) => a.application_id === linkedAppId.trim());
    const envLower = (linked?.environment ?? "").toLowerCase();
    const mappedEnv: Environment =
      envLower.includes("dev") || envLower.includes("test") || envLower.includes("uat")
        ? "dev"
        : initialSpec.environment ?? "prod";
    const starter = buildStarterSpec({
      name: linked?.application_name ?? initialSpec.name,
      region: initialSpec.region,
      environment: mappedEnv,
    });
    const formatted = JSON.stringify(starter, null, 2);
    setText(formatted);
    setParseError(null);
  };

  const handleImportFile = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    try {
      const content = await file.text();
      setText(content);
      const parsed = parseAndValidate(content);
      if (parsed) {
        setText(JSON.stringify(parsed, null, 2));
      }
    } catch {
      setParseError("Could not read the selected JSON file.");
    }
  };

  const handleSubmit = () => {
    const parsed = parseAndValidate(text);
    if (!parsed) return;
    const normalizedAppId = linkedAppId.trim() || null;
    onSave({
      spec: parsed,
      application_id: normalizedAppId,
      recordId: mode === "edit" ? recordId : null,
    });
  };

  const linkedInInventory = inventoryApps.some(
    (a) => a.application_id === linkedAppId.trim(),
  );
  const displayedError = parseError ?? serverError;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="app-json-modal-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-ink/40 p-4"
    >
      <div className="w-full max-w-3xl max-h-[90vh] rounded-lg border border-border bg-surface shadow-xl flex flex-col overflow-hidden">
        {/* Header */}
        <div className="px-5 py-3.5 border-b border-border flex items-center justify-between gap-3 shrink-0">
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="h-8 w-8 rounded-md bg-cobalt/10 text-cobalt flex items-center justify-center shrink-0">
              <FileCode2 className="h-4 w-4" aria-hidden="true" />
            </div>
            <div className="min-w-0">
              <h2
                id="app-json-modal-title"
                className="text-sm font-semibold text-ink truncate"
              >
                {mode === "edit"
                  ? "Edit Application Architecture (JSON)"
                  : "Add Application Architecture (JSON)"}
              </h2>
              <p className="text-[11px] text-ink-muted">
                Saved in SQLite and preserved even if Step 1 Excel files are re-uploaded.
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="h-7 w-7 rounded-md text-ink-muted hover:text-ink hover:bg-surface-subtle inline-flex items-center justify-center shrink-0 transition-colors"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          {/* Step 1 Application Link */}
          <div className="rounded-lg border border-border bg-canvas/60 p-3.5 space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <label
                htmlFor={manualMode || inventoryApps.length === 0 ? manualInputId : selectId}
                className="inline-flex items-center gap-1.5 text-xs font-semibold text-ink"
              >
                <Link2 className="h-3.5 w-3.5 text-cobalt" aria-hidden="true" />
                <span>Link to Step 1 On-Premise Application (optional)</span>
              </label>

              {inventoryApps.length > 0 && (
                <button
                  type="button"
                  onClick={() => setManualMode((v) => !v)}
                  className="text-[11px] font-medium text-cobalt hover:underline"
                >
                  {manualMode ? "Choose from Step 1 list" : "Enter APM ID manually"}
                </button>
              )}
            </div>

            {manualMode || inventoryApps.length === 0 ? (
              <div className="space-y-1">
                <input
                  id={manualInputId}
                  type="text"
                  value={linkedAppId}
                  onChange={(e) => setLinkedAppId(e.target.value)}
                  placeholder="e.g. APM-1001 (leave blank for standalone)"
                  className="w-full h-9 rounded-md border border-border bg-surface px-2.5 font-mono text-xs text-ink focus:border-cobalt focus:outline-none"
                />
                {inventoryApps.length === 0 && (
                  <p className="text-[11px] text-ink-muted">
                    No Step 1 Excel inventory loaded yet. You can still enter an Application ID now
                    and it will link automatically once Excels are ingested.
                  </p>
                )}
              </div>
            ) : (
              <select
                id={selectId}
                value={linkedAppId}
                onChange={(e) => setLinkedAppId(e.target.value)}
                className="w-full h-9 rounded-md border border-border bg-surface px-2.5 text-xs text-ink focus:border-cobalt focus:outline-none"
              >
                <option value="">None (Standalone cloud application)</option>
                {linkedAppId.trim() && !linkedInInventory && (
                  <option value={linkedAppId.trim()}>
                    {linkedAppId.trim()} (not in current Excel inventory)
                  </option>
                )}
                {inventoryApps.map((app) => (
                  <option key={app.application_id} value={app.application_id}>
                    {app.application_id} — {app.application_name}
                    {app.environment ? ` (${app.environment})` : ""}
                  </option>
                ))}
              </select>
            )}
          </div>

          {/* JSON Editor Toolbar */}
          <div className="space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <label htmlFor={textareaId} className="text-xs font-semibold text-ink">
                Architecture JSON
              </label>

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
                  <span>Import .json</span>
                </button>
                <button
                  type="button"
                  onClick={handleLoadTemplate}
                  className="h-7 px-2.5 rounded border border-border bg-surface hover:bg-canvas text-xs font-medium text-ink-secondary hover:text-ink inline-flex items-center gap-1.5"
                >
                  <span>Starter template</span>
                </button>
                <button
                  type="button"
                  onClick={handleFormat}
                  disabled={Boolean(parseError)}
                  className="h-7 px-2.5 rounded border border-border bg-surface hover:bg-canvas text-xs font-medium text-ink-secondary hover:text-ink inline-flex items-center gap-1.5 disabled:opacity-40 disabled:pointer-events-none"
                >
                  <Wand2 className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Format</span>
                </button>
              </div>
            </div>

            {displayedError && (
              <div
                role="alert"
                className="rounded-md border border-[#fecdd3] bg-[#fff1f2] px-3 py-2 flex items-start gap-2 text-xs text-crimson"
              >
                <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" aria-hidden="true" />
                <span className="font-mono text-[11px] break-words">{displayedError}</span>
              </div>
            )}

            <textarea
              id={textareaId}
              value={text}
              onChange={(e) => handleTextChange(e.target.value)}
              spellCheck={false}
              rows={16}
              className="w-full rounded-md border border-border bg-canvas p-3 font-mono text-xs leading-relaxed text-ink focus:border-cobalt focus:outline-none resize-y"
            />
          </div>
        </div>

        {/* Footer */}
        <div className="px-5 py-3 border-t border-border bg-canvas/50 flex flex-wrap items-center justify-between gap-3 shrink-0">
          <div>
            {mode === "edit" && recordId && onDelete && (
              confirmDelete ? (
                <div className="inline-flex items-center gap-2">
                  <span className="text-xs text-crimson font-medium">Delete this architecture?</span>
                  <button
                    type="button"
                    onClick={() => onDelete(recordId)}
                    disabled={isDeleting}
                    className="h-8 px-2.5 rounded-md bg-crimson text-white text-xs font-semibold inline-flex items-center gap-1.5 disabled:opacity-50"
                  >
                    {isDeleting && <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />}
                    <span>Confirm delete</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => setConfirmDelete(false)}
                    className="h-8 px-2 rounded-md border border-border bg-surface text-xs text-ink-secondary hover:text-ink"
                  >
                    Cancel
                  </button>
                </div>
              ) : (
                <button
                  type="button"
                  onClick={() => setConfirmDelete(true)}
                  disabled={isSaving || isDeleting}
                  className="h-8 px-2.5 rounded-md border border-border bg-surface hover:bg-[#fff1f2] hover:border-[#fecdd3] text-xs font-medium text-crimson inline-flex items-center gap-1.5 transition-colors disabled:opacity-50"
                >
                  <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Delete</span>
                </button>
              )
            )}
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onClose}
              disabled={isSaving || isDeleting}
              className="h-8 px-3 rounded-md border border-border bg-surface hover:bg-canvas text-xs font-medium text-ink-secondary hover:text-ink transition-colors"
            >
              Cancel
            </button>
            <button
              type="button"
              onClick={handleSubmit}
              disabled={Boolean(parseError) || isSaving || isDeleting}
              className="h-8 px-3.5 rounded-md bg-cobalt hover:bg-cobalt-hover text-white text-xs font-semibold inline-flex items-center gap-1.5 shadow-2xs transition-colors disabled:opacity-50 disabled:pointer-events-none"
            >
              {isSaving ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
              ) : (
                <Save className="h-3.5 w-3.5" aria-hidden="true" />
              )}
              <span>{mode === "edit" ? "Save Changes" : "Save Application"}</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

