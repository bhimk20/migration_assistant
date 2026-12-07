import {
  useEffect,
  useId,
  useRef,
  useState,
  type ChangeEvent,
  type DragEvent,
  type KeyboardEvent,
  type PointerEvent,
} from "react";
import {
  AlertCircle,
  CheckCircle2,
  FileSpreadsheet,
  Loader2,
  PanelRightClose,
  Play,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import { CollapsibleSection } from "@/shared/ui/CollapsibleSection";
import type {
  SourceSchemaInfo,
  SourcesStatusResponse,
  UploadSourceResult,
  UploadedSourceFile,
} from "@/features/dependency/types";

export const MIN_UPLOAD_SIDEBAR_WIDTH = 260;
export const MAX_UPLOAD_SIDEBAR_WIDTH = 640;
export const DEFAULT_UPLOAD_SIDEBAR_WIDTH = 340;
const KEYBOARD_RESIZE_STEP = 16;

function clampSidebarWidth(width: number): number {
  return Math.min(
    MAX_UPLOAD_SIDEBAR_WIDTH,
    Math.max(MIN_UPLOAD_SIDEBAR_WIDTH, Math.round(width)),
  );
}

export interface ExcelUploadSidebarProps {
  sourcesStatus?: SourcesStatusResponse;
  isLoading: boolean;
  isIngesting: boolean;
  error?: Error | null;
  width?: number;
  onWidthChange?: (width: number) => void;
  onUploadFile: (file: File) => Promise<UploadSourceResult>;
  onDeleteFile: (filename: string) => Promise<unknown>;
  onRunIngest: () => void;
  onCollapse: () => void;
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  const kb = bytes / 1024;
  if (kb < 1024) return `${kb < 10 ? kb.toFixed(1) : Math.round(kb)} KB`;
  return `${(kb / 1024).toFixed(1)} MB`;
}

function resolveSchemaLabel(
  schemas: SourceSchemaInfo[],
  sourceKey: string | null | undefined,
): string | null {
  if (!sourceKey) return null;
  return schemas.find((s) => s.source === sourceKey)?.label ?? sourceKey;
}

export function ExcelUploadSidebar({
  sourcesStatus,
  isLoading,
  isIngesting,
  error,
  width,
  onWidthChange,
  onUploadFile,
  onDeleteFile,
  onRunIngest,
  onCollapse,
}: ExcelUploadSidebarProps) {
  const fileInputId = useId();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const dragStartRef = useRef<{ startX: number; startWidth: number } | null>(null);

  const [internalWidth, setInternalWidth] = useState(DEFAULT_UPLOAD_SIDEBAR_WIDTH);
  const [isResizing, setIsResizing] = useState(false);
  const [isDragging, setIsDragging] = useState(false);
  const [uploadingCount, setUploadingCount] = useState(0);
  const [deletingFilename, setDeletingFilename] = useState<string | null>(null);
  const [uploadFeedback, setUploadFeedback] = useState<UploadSourceResult[]>([]);

  const currentWidth = clampSidebarWidth(width ?? internalWidth);

  const updateWidth = (nextWidth: number) => {
    const clamped = clampSidebarWidth(nextWidth);
    if (width === undefined) {
      setInternalWidth(clamped);
    }
    onWidthChange?.(clamped);
  };

  useEffect(() => {
    if (!isResizing) return;
    const prevUserSelect = document.body.style.userSelect;
    const prevWebkitUserSelect = (
      document.body.style as CSSStyleDeclaration & { webkitUserSelect?: string }
    ).webkitUserSelect;
    const prevCursor = document.body.style.cursor;

    document.body.style.userSelect = "none";
    (
      document.body.style as CSSStyleDeclaration & { webkitUserSelect?: string }
    ).webkitUserSelect = "none";
    document.body.style.cursor = "col-resize";

    return () => {
      document.body.style.userSelect = prevUserSelect;
      (
        document.body.style as CSSStyleDeclaration & {
          webkitUserSelect?: string;
        }
      ).webkitUserSelect = prevWebkitUserSelect ?? "";
      document.body.style.cursor = prevCursor;
    };
  }, [isResizing]);

  const endResize = () => {
    dragStartRef.current = null;
    setIsResizing(false);
  };

  const handleResizePointerDown = (e: PointerEvent<HTMLDivElement>) => {
    if (e.button !== 0) return;
    e.preventDefault();
    dragStartRef.current = { startX: e.clientX, startWidth: currentWidth };
    e.currentTarget.setPointerCapture?.(e.pointerId);
    setIsResizing(true);
  };

  const handleResizePointerMove = (e: PointerEvent<HTMLDivElement>) => {
    if (!dragStartRef.current) return;
    if (
      e.currentTarget.hasPointerCapture &&
      !e.currentTarget.hasPointerCapture(e.pointerId)
    ) {
      return;
    }
    const deltaX = dragStartRef.current.startX - e.clientX;
    updateWidth(dragStartRef.current.startWidth + deltaX);
  };

  const handleResizePointerUp = (e: PointerEvent<HTMLDivElement>) => {
    if (
      e.currentTarget.hasPointerCapture &&
      e.currentTarget.hasPointerCapture(e.pointerId)
    ) {
      e.currentTarget.releasePointerCapture(e.pointerId);
    }
    endResize();
  };

  const handleResizeKeyDown = (e: KeyboardEvent<HTMLDivElement>) => {
    switch (e.key) {
      case "ArrowLeft":
        e.preventDefault();
        updateWidth(currentWidth + KEYBOARD_RESIZE_STEP);
        break;
      case "ArrowRight":
        e.preventDefault();
        updateWidth(currentWidth - KEYBOARD_RESIZE_STEP);
        break;
      case "Home":
        e.preventDefault();
        updateWidth(MIN_UPLOAD_SIDEBAR_WIDTH);
        break;
      case "End":
        e.preventDefault();
        updateWidth(MAX_UPLOAD_SIDEBAR_WIDTH);
        break;
    }
  };

  const schemas = sourcesStatus?.schemas ?? [];
  const files = sourcesStatus?.files ?? [];

  const filesBySource = new Map<string, UploadedSourceFile[]>();
  for (const file of files) {
    const existing = filesBySource.get(file.detected_source);
    if (existing) {
      existing.push(file);
    } else {
      filesBySource.set(file.detected_source, [file]);
    }
  }

  const loadedSchemaCount = schemas.filter(
    (s) => (filesBySource.get(s.source)?.length ?? 0) > 0,
  ).length;

  const isUploading = uploadingCount > 0;

  const processFiles = async (selectedFiles: FileList | File[]) => {
    const list = Array.from(selectedFiles);
    if (list.length === 0) return;

    setUploadingCount((c) => c + list.length);
    try {
      for (const file of list) {
        try {
          const result = await onUploadFile(file);
          setUploadFeedback((prev) => [
            result,
            ...prev.filter((item) => item.filename !== result.filename),
          ]);
        } catch (err) {
          const message =
            err instanceof Error ? err.message : "Failed to upload file";
          const failureResult: UploadSourceResult = {
            accepted: false,
            filename: file.name,
            detected_source: null,
            sheet: null,
            closest_source: null,
            matched_columns: [],
            missing_columns: [],
            message,
          };
          setUploadFeedback((prev) => [
            failureResult,
            ...prev.filter((item) => item.filename !== file.name),
          ]);
        } finally {
          setUploadingCount((c) => Math.max(0, c - 1));
        }
      }
    } finally {
      // Ensure uploadingCount resets cleanly even on unexpected error
    }
  };

  const handleFileInputChange = (e: ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files.length > 0) {
      void processFiles(e.target.files);
    }
    e.target.value = "";
  };

  const handleDragOver = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    if (!isDragging) {
      setIsDragging(true);
    }
  };

  const handleDragLeave = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    if (
      e.currentTarget &&
      e.relatedTarget instanceof Node &&
      e.currentTarget.contains(e.relatedTarget)
    ) {
      return;
    }
    setIsDragging(false);
  };

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
    if (e.dataTransfer?.files && e.dataTransfer.files.length > 0) {
      void processFiles(e.dataTransfer.files);
    }
  };

  const handleDelete = async (filename: string) => {
    setDeletingFilename(filename);
    try {
      await onDeleteFile(filename);
      setUploadFeedback((prev) =>
        prev.filter((item) => item.filename !== filename),
      );
    } catch {
      // Deletion errors surface via query/mutation if needed
    } finally {
      setDeletingFilename(null);
    }
  };

  return (
    <aside
      aria-label="Excel Data Sources"
      style={{ width: `${currentWidth}px` }}
      className="relative shrink-0 border-l border-border bg-surface flex flex-col min-h-0"
    >
      <div
        role="separator"
        tabIndex={0}
        aria-orientation="vertical"
        aria-label="Resize Excel data sources sidebar"
        aria-valuemin={MIN_UPLOAD_SIDEBAR_WIDTH}
        aria-valuemax={MAX_UPLOAD_SIDEBAR_WIDTH}
        aria-valuenow={currentWidth}
        title="Drag to resize · Double-click to reset"
        onPointerDown={handleResizePointerDown}
        onPointerMove={handleResizePointerMove}
        onPointerUp={handleResizePointerUp}
        onPointerCancel={endResize}
        onLostPointerCapture={endResize}
        onKeyDown={handleResizeKeyDown}
        onDoubleClick={() => updateWidth(DEFAULT_UPLOAD_SIDEBAR_WIDTH)}
        style={{
          WebkitUserSelect: "none",
          userSelect: "none",
          touchAction: "none",
        }}
        className={`absolute inset-y-0 left-0 w-1.5 -ml-0.5 z-20 cursor-col-resize transition-colors focus-visible:outline-none focus-visible:bg-cobalt ${
          isResizing ? "bg-cobalt" : "hover:bg-cobalt/40"
        }`}
      />

      {/* Header */}
      <div className="px-4 py-2.5 border-b border-border flex items-center justify-between gap-2 shrink-0">
        <div className="flex items-center gap-2 min-w-0">
          <FileSpreadsheet
            className="h-4 w-4 text-cobalt shrink-0"
            aria-hidden="true"
          />
          <h2 className="text-xs font-semibold text-ink truncate">
            Excel Data Sources
          </h2>
          {schemas.length > 0 && (
            <span
              className={`rounded-md border px-1.5 py-0.5 font-mono text-[11px] font-medium tabular-nums shrink-0 ${
                loadedSchemaCount === schemas.length
                  ? "border-emerald-save/25 bg-emerald-tint text-emerald-save"
                  : "border-border/80 bg-surface-subtle text-ink-muted"
              }`}
            >
              {loadedSchemaCount}/{schemas.length}
            </span>
          )}
        </div>

        <button
          type="button"
          onClick={onCollapse}
          aria-label="Collapse data sources sidebar"
          title="Collapse data sources sidebar"
          className="h-7 w-7 rounded-md text-ink-muted hover:text-ink hover:bg-surface-subtle inline-flex items-center justify-center shrink-0 transition-colors focus-visible:outline-2 focus-visible:outline-cobalt"
        >
          <PanelRightClose className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>

      {/* Scrollable Body */}
      <div className="flex-1 overflow-y-auto overflow-x-hidden p-3.5 space-y-4">
        {/* Dropzone + Multi-file input */}
        <div
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
          onDrop={handleDrop}
          data-testid="excel-dropzone"
          className={`rounded-lg border border-dashed p-4 text-center transition-colors ${
            isDragging
              ? "border-cobalt bg-cobalt/[0.04]"
              : "border-border bg-canvas/70 hover:border-cobalt/50"
          }`}
        >
          <input
            ref={fileInputRef}
            id={fileInputId}
            type="file"
            accept=".xlsx,.xlsm,.csv"
            multiple
            onChange={handleFileInputChange}
            aria-label="Upload Excel or CSV source files"
            className="sr-only"
          />

          <div className="flex flex-col items-center gap-2">
            <div className="h-8 w-8 rounded-full bg-surface border border-border flex items-center justify-center text-cobalt">
              {isUploading ? (
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              ) : (
                <Upload className="h-4 w-4" aria-hidden="true" />
              )}
            </div>
            <div className="space-y-0.5">
              <p className="text-xs font-medium text-ink">
                {isUploading
                  ? `Validating ${uploadingCount} file${uploadingCount === 1 ? "" : "s"}…`
                  : "Drop Excel or CSV exports here"}
              </p>
              <p className="text-[11px] text-ink-muted leading-relaxed">
                Files are matched automatically by their column headers, not filename.
              </p>
            </div>
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              disabled={isUploading}
              className="mt-0.5 min-h-8 px-3 py-1 rounded-md border border-border bg-surface hover:bg-surface-subtle text-xs font-medium text-ink transition-colors focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-cobalt disabled:opacity-50"
            >
              Choose files…
            </button>
          </div>
        </div>

        {/* Per-upload validation feedback */}
        {uploadFeedback.length > 0 && (
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-ink-secondary">
                Upload validation
              </span>
              <button
                type="button"
                onClick={() => setUploadFeedback([])}
                className="rounded-sm text-[11px] font-medium text-ink-muted hover:text-ink focus-visible:outline-2 focus-visible:outline-cobalt"
              >
                Clear
              </button>
            </div>

            <div className="space-y-2">
              {uploadFeedback.map((item) => {
                const detectedLabel = resolveSchemaLabel(
                  schemas,
                  item.detected_source,
                );
                const closestLabel = resolveSchemaLabel(
                  schemas,
                  item.closest_source,
                );

                return item.accepted ? (
                  <div
                    key={`feedback-${item.filename}`}
                    className="rounded-lg border border-emerald-save/25 bg-emerald-tint/60 p-2.5 text-xs space-y-1"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex items-start gap-1.5 min-w-0">
                        <CheckCircle2
                          className="h-3.5 w-3.5 text-emerald-save shrink-0 mt-0.5"
                          aria-hidden="true"
                        />
                        <span className="font-mono text-[11px] font-semibold text-ink break-all">
                          {item.filename}
                        </span>
                      </div>
                      <button
                        type="button"
                        onClick={() =>
                          setUploadFeedback((prev) =>
                            prev.filter((f) => f.filename !== item.filename),
                          )
                        }
                        aria-label={`Dismiss ${item.filename}`}
                        className="rounded-sm text-ink-muted hover:text-ink shrink-0 focus-visible:outline-2 focus-visible:outline-cobalt"
                      >
                        <X className="h-3.5 w-3.5" aria-hidden="true" />
                      </button>
                    </div>
                    <div className="pl-5 text-[11px] text-ink-secondary space-y-0.5">
                      <div>
                        Matched:{" "}
                        <span className="font-medium text-emerald-save">
                          {detectedLabel}
                        </span>
                        {item.sheet && (
                          <span className="text-ink-muted">
                            {" "}
                            · Sheet <span className="font-mono">{item.sheet}</span>
                          </span>
                        )}
                      </div>
                      <div className="font-mono text-[10px] text-ink-muted tabular-nums">
                        {item.matched_columns.length} columns matched
                      </div>
                    </div>
                  </div>
                ) : (
                  <div
                    key={`feedback-${item.filename}`}
                    role="alert"
                    className="rounded-lg border border-[#fecdd3] bg-[#fff1f2] p-2.5 text-xs space-y-1.5"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex items-start gap-1.5 min-w-0">
                        <AlertCircle
                          className="h-3.5 w-3.5 text-crimson shrink-0 mt-0.5"
                          aria-hidden="true"
                        />
                        <span className="font-mono text-[11px] font-semibold text-ink break-all">
                          {item.filename}
                        </span>
                      </div>
                      <button
                        type="button"
                        onClick={() =>
                          setUploadFeedback((prev) =>
                            prev.filter((f) => f.filename !== item.filename),
                          )
                        }
                        aria-label={`Dismiss ${item.filename}`}
                        className="rounded-sm text-ink-muted hover:text-ink shrink-0 focus-visible:outline-2 focus-visible:outline-cobalt"
                      >
                        <X className="h-3.5 w-3.5" aria-hidden="true" />
                      </button>
                    </div>
                    <div className="pl-5 space-y-1.5 text-[11px]">
                      <p className="text-crimson leading-relaxed">{item.message}</p>
                      {closestLabel && (
                        <p className="text-ink-secondary">
                          Closest match:{" "}
                          <span className="font-medium text-ink">
                            {closestLabel}
                          </span>
                        </p>
                      )}
                      {item.missing_columns.length > 0 && (
                        <div className="space-y-1">
                          <span className="text-ink-muted block">
                            Missing required columns:
                          </span>
                          <div className="flex flex-wrap gap-1">
                            {item.missing_columns.map((col) => (
                              <span
                                key={col}
                                className="rounded-md border border-amber-warn/25 bg-amber-tint px-1.5 py-0.5 font-mono text-[10px] text-amber-warn"
                              >
                                {col}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {/* Required Schemas Checklist */}
        <div className="space-y-2.5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-ink-secondary">
              Required schemas
            </span>
            {schemas.length > 0 && (
              <span className="font-mono text-[11px] text-ink-muted tabular-nums">
                {loadedSchemaCount} of {schemas.length} loaded
              </span>
            )}
          </div>

          {isLoading && !sourcesStatus ? (
            <div className="flex items-center gap-2 py-4 text-xs text-ink-muted">
              <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
              <span>Loading source schemas…</span>
            </div>
          ) : error ? (
            <div
              role="alert"
              className="rounded-lg border border-[#fecdd3] bg-[#fff1f2] p-2.5 flex items-start gap-2 text-[11px] text-crimson"
            >
              <AlertCircle className="h-3.5 w-3.5 shrink-0 mt-0.5" aria-hidden="true" />
              <span>Failed to load source schemas: {error.message}</span>
            </div>
          ) : schemas.length === 0 ? (
            <p className="text-xs text-ink-muted">No source schemas reported.</p>
          ) : (
            <div className="space-y-2">
              {schemas.map((schema) => {
                const loadedFiles = filesBySource.get(schema.source) ?? [];
                const isLoaded = loadedFiles.length > 0;

                return (
                  <div
                    key={schema.source}
                    className="rounded-lg border border-border bg-canvas/50 p-3 space-y-2"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex items-start gap-2 min-w-0">
                        <span
                          className={`mt-1.5 h-2 w-2 rounded-full shrink-0 ${
                            isLoaded ? "bg-emerald-save" : "bg-ink-muted/40"
                          }`}
                          aria-hidden="true"
                        />
                        <div className="min-w-0">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <span className="text-xs font-semibold text-ink">
                              {schema.label}
                            </span>
                            {schema.allow_multiple && (
                              <span className="rounded-md bg-surface-subtle px-1.5 py-0.5 text-[10px] font-medium text-ink-muted border border-border/80">
                                Multi-file
                              </span>
                            )}
                          </div>
                          <p className="text-[11px] text-ink-muted leading-snug mt-0.5">
                            {schema.description}
                          </p>
                        </div>
                      </div>

                      <span
                        className={`shrink-0 rounded-md border px-2 py-0.5 text-[10px] font-medium ${
                          isLoaded
                            ? "border-emerald-save/25 bg-emerald-tint text-emerald-save"
                            : "border-amber-warn/25 bg-amber-tint text-amber-warn"
                        }`}
                      >
                        {isLoaded ? "Loaded" : "Missing"}
                      </span>
                    </div>

                    {loadedFiles.length > 0 && (
                      <ul className="space-y-1 pl-4">
                        {loadedFiles.map((file) => {
                          const isDeleting = deletingFilename === file.filename;
                          return (
                            <li
                              key={file.filename}
                              className="rounded-md border border-border bg-surface px-2 py-1.5 flex items-center justify-between gap-2"
                            >
                              <div className="min-w-0">
                                <div className="font-mono text-[11px] font-medium text-ink truncate" title={file.filename}>
                                  {file.filename}
                                </div>
                                <div className="text-[10px] text-ink-muted font-mono tabular-nums">
                                  {file.matched_columns_count}/
                                  {file.required_columns_count} cols ·{" "}
                                  {formatFileSize(file.size_bytes)}
                                  {file.sheet ? ` · ${file.sheet}` : ""}
                                </div>
                              </div>

                              <button
                                type="button"
                                onClick={() => void handleDelete(file.filename)}
                                disabled={isDeleting}
                                aria-label={`Remove ${file.filename}`}
                                title={`Remove ${file.filename}`}
                                className="h-6 w-6 rounded-md text-ink-muted hover:text-crimson hover:bg-[#fff1f2] inline-flex items-center justify-center shrink-0 transition-colors focus-visible:outline-2 focus-visible:outline-cobalt disabled:opacity-40"
                              >
                                {isDeleting ? (
                                  <Loader2
                                    className="h-3 w-3 animate-spin"
                                    aria-hidden="true"
                                  />
                                ) : (
                                  <Trash2
                                    className="h-3.5 w-3.5"
                                    aria-hidden="true"
                                  />
                                )}
                              </button>
                            </li>
                          );
                        })}
                      </ul>
                    )}

                    <CollapsibleSection
                      variant="compact"
                      title="Required columns"
                      count={schema.required_columns.length}
                      defaultOpen={false}
                      headingLevel={4}
                      contentClassName="pt-1.5 flex flex-wrap gap-1"
                    >
                      {schema.required_columns.map((col) => (
                        <span
                          key={col}
                          className="rounded-md border border-border/80 bg-surface px-1.5 py-0.5 font-mono text-[10px] text-ink-secondary"
                        >
                          {col}
                        </span>
                      ))}
                    </CollapsibleSection>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>

      {/* Bottom Ingest & Analyze CTA */}
      <div className="p-3 border-t border-border bg-canvas/60 shrink-0">
        <button
          type="button"
          onClick={onRunIngest}
          disabled={isIngesting || isUploading}
          className="w-full min-h-9 px-3 py-2 rounded-md bg-cobalt hover:bg-cobalt-hover text-white text-xs font-semibold shadow-2xs inline-flex items-center justify-center gap-1.5 transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cobalt disabled:opacity-50"
        >
          {isIngesting ? (
            <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
          ) : (
            <Play className="h-3.5 w-3.5" aria-hidden="true" />
          )}
          <span>{isIngesting ? "Ingesting…" : "Ingest & Analyze"}</span>
        </button>
      </div>
    </aside>
  );
}
