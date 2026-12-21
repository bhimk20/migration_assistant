import { useRef, useState } from "react";
import { AlertTriangle, Check, Download, UploadCloud, X } from "lucide-react";

import { assessmentDownload, assessmentPost, assessmentUpload } from "../api";
import { useAssessmentContext, useAssessmentFetch } from "../hooks/useAssessmentContext";
import { fmtDate, show } from "../lib/labels";
import type { DocumentItem, ExtractionItem } from "../types";
import { Badge, Button, DataTable, Loading, NativeSelect, StatusBadge } from "./common";

const ACCEPT = ".pdf,.xlsx,.xls,.docx,.doc,.csv,.txt,.json";
const CATS = ["general", "application", "database", "security", "network", "infrastructure", "operations"];

export function UploadZone({
  programId,
  appId,
  onDone,
}: {
  programId: string;
  appId?: string;
  onDone?: () => void;
}) {
  const { notify } = useAssessmentContext();
  const [over, setOver] = useState(false);
  const [busy, setBusy] = useState(false);
  const [category, setCategory] = useState("general");
  const ref = useRef<HTMLInputElement>(null);

  const send = async (files: FileList | null) => {
    if (!files || !files.length) return;
    setBusy(true);
    const fd = new FormData();
    fd.append("program_id", programId);
    if (appId) fd.append("app_id", appId);
    fd.append("category", category);
    Array.from(files).forEach((f) => fd.append("files", f));
    try {
      const res = await assessmentUpload<Array<any>>("/documents", fd);
      res.forEach((x) =>
        x.error
          ? notify(`${x.filename}: ${x.error}`, "error")
          : notify(
              `${x.document.filename}: ${x.result.fields ?? 0} fields, ${x.result.records ?? 0} records extracted${
                x.result.conflict ? `, ${x.result.conflict} conflicts` : ""
              }`,
            ),
      );
      onDone?.();
    } catch (e) {
      notify(e instanceof Error ? e.message : "Upload failed", "error");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-2">
      <div className="flex items-center gap-2 text-xs text-ink-secondary">
        Questionnaire category
        <NativeSelect
          testId="upload-category"
          value={category}
          onChange={setCategory}
          options={CATS}
        />
      </div>
      <div
        data-testid="upload-dropzone"
        onClick={() => ref.current?.click()}
        onDragOver={(e) => {
          e.preventDefault();
          setOver(true);
        }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => {
          e.preventDefault();
          setOver(false);
          void send(e.dataTransfer.files);
        }}
        className={`border-2 border-dashed rounded-lg p-7 text-center cursor-pointer transition-colors ${
          over
            ? "border-cobalt bg-cobalt/[0.05]"
            : "border-border bg-surface hover:bg-canvas"
        }`}
      >
        <UploadCloud className="h-7 w-7 mx-auto text-cobalt" />
        <p className="text-sm font-medium text-ink mt-2">
          {busy ? "Uploading and extracting…" : "Drop files here or click to browse"}
        </p>
        <p className="text-xs text-ink-muted mt-1">
          PDF, XLSX, XLS, DOCX, DOC, CSV, TXT, JSON · multiple files · content is treated as untrusted data
        </p>
        <input
          ref={ref}
          type="file"
          multiple
          accept={ACCEPT}
          className="hidden"
          data-testid="upload-file-input"
          onChange={(e) => {
            void send(e.target.files);
            e.target.value = "";
          }}
        />
      </div>
    </div>
  );
}

export function DocumentsTable({
  params,
  reloadKey,
}: {
  params: Record<string, string | undefined>;
  reloadKey?: number;
}) {
  const { notify } = useAssessmentContext();
  const { data, loading } = useAssessmentFetch<DocumentItem[]>("/documents", {
    ...params,
    _k: reloadKey,
  });
  if (loading) return <Loading />;
  return (
    <DataTable
      testId="documents-table"
      rows={data ?? []}
      empty="No documents uploaded"
      columns={[
        {
          key: "filename",
          label: "Document",
          render: (d) => (
            <div>
              <p className="font-medium break-all text-ink">{d.filename}</p>
              <p className="text-[11px] text-ink-muted">
                v{d.version} · {d.file_type.toUpperCase()} · {(d.size / 1024).toFixed(1)} KB · {d.source}
              </p>
            </div>
          ),
        },
        { key: "category", label: "Category" },
        {
          key: "uploaded",
          label: "Uploaded",
          render: (d) => (
            <div className="text-xs">
              {fmtDate(d.uploaded_at)}
              <br />
              <span className="text-ink-muted">{d.uploaded_by}</span>
            </div>
          ),
        },
        {
          key: "processing_status",
          label: "Processing",
          render: (d) => <StatusBadge status={d.processing_status} />,
        },
        {
          key: "extraction_status",
          label: "Extraction",
          render: (d) => (
            <div className="space-y-1">
              <StatusBadge status={d.extraction_status} />
              {d.extraction_message && (
                <p className="text-[11px] text-ink-muted max-w-[220px]">{d.extraction_message}</p>
              )}
              {d.injection_warnings && d.injection_warnings.length > 0 && (
                <Badge tone="warning" testId={`injection-warning-${d.id}`}>
                  <AlertTriangle className="h-3 w-3" />
                  Instruction-like text ignored
                </Badge>
              )}
            </div>
          ),
        },
        {
          key: "stats",
          label: "Results",
          render: (d) =>
            d.extraction_stats ? (
              <span className="text-xs text-ink-secondary">
                {Object.entries(d.extraction_stats)
                  .filter(([, v]) => v)
                  .map(([k, v]) => `${k.replace("_", " ")}: ${v}`)
                  .join(" · ") || "—"}
              </span>
            ) : (
              "—"
            ),
        },
        {
          key: "dl",
          label: "",
          render: (d) => (
            <Button
              size="sm"
              variant="ghost"
              testId={`download-doc-${d.id}`}
              onClick={() =>
                void assessmentDownload(`/documents/${d.id}/download`, d.filename).catch((e) =>
                  notify(e instanceof Error ? e.message : "Download failed", "error"),
                )
              }
            >
              <Download className="h-3.5 w-3.5" />
            </Button>
          ),
        },
      ]}
    />
  );
}

export function ExtractionReview({
  params,
  reloadKey,
  onChanged,
}: {
  params: Record<string, string | undefined>;
  reloadKey?: number;
  onChanged?: () => void;
}) {
  const { can, notify } = useAssessmentContext();
  const [status, setStatus] = useState("");
  const { data, loading, reload } = useAssessmentFetch<ExtractionItem[]>("/extractions", {
    ...params,
    status: status || undefined,
    _k: reloadKey,
  });

  const act = async (e: ExtractionItem, action: "accept" | "reject") => {
    const note = action === "reject" ? (window.prompt("Reason (optional)") ?? "") : "";
    try {
      await assessmentPost(`/extractions/${e.id}/${action}`, { note });
      notify(
        action === "accept"
          ? "Extracted value accepted and validated"
          : "Extraction rejected",
      );
      reload();
      onChanged?.();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Action failed", "error");
    }
  };

  return (
    <div className="space-y-3">
      <NativeSelect
        testId="extraction-status-filter"
        value={status}
        onChange={setStatus}
        placeholder="All extraction results"
        options={[
          "conflict",
          "populated",
          "duplicate",
          "accepted",
          "rejected",
          "record_created",
          "record_duplicate",
          "unassigned",
        ]}
      />
      {loading ? (
        <Loading />
      ) : (
        <DataTable
          testId="extractions-table"
          rows={data ?? []}
          empty="No extracted values"
          columns={[
            {
              key: "label",
              label: "Field",
              render: (e) => (
                <div>
                  <p className="font-medium text-ink">{e.label}</p>
                  <p className="text-[11px] font-mono text-ink-muted">{e.question_key}</p>
                </div>
              ),
            },
            {
              key: "extracted_value",
              label: "Extracted value",
              render: (e) => <span className="break-words">{show(e.extracted_value)}</span>,
            },
            {
              key: "existing_value",
              label: "Existing value",
              render: (e) =>
                e.status === "conflict" ? (
                  <span className="text-crimson font-medium">
                    {show(e.existing_value)}{" "}
                    <span className="text-[11px] text-ink-muted">
                      ({e.existing_validation_status})
                    </span>
                  </span>
                ) : (
                  show(e.existing_value)
                ),
            },
            {
              key: "source",
              label: "Source & location",
              render: (e) => (
                <div className="text-xs">
                  <p className="break-all">{e.document_name}</p>
                  <p className="text-ink-muted">{e.location}</p>
                  <p className="text-ink-muted">{e.method}</p>
                </div>
              ),
            },
            {
              key: "status",
              label: "Result",
              render: (e) => <StatusBadge status={e.status} testId={`extraction-status-${e.id}`} />,
            },
            {
              key: "act",
              label: "",
              render: (e) =>
                can("extraction.validate") &&
                ["conflict", "populated", "duplicate"].includes(e.status) &&
                !e.question_key.startsWith("record:") ? (
                  <div className="flex gap-1">
                    <Button
                      size="sm"
                      variant="outline"
                      testId={`accept-extraction-${e.id}`}
                      onClick={() => void act(e, "accept")}
                    >
                      <Check className="h-3.5 w-3.5" />
                      {e.status === "conflict" ? "Use extracted" : "Accept"}
                    </Button>
                    <Button
                      size="sm"
                      variant="ghost"
                      testId={`reject-extraction-${e.id}`}
                      onClick={() => void act(e, "reject")}
                    >
                      <X className="h-3.5 w-3.5" />
                      {e.status === "conflict" ? "Keep existing" : "Reject"}
                    </Button>
                  </div>
                ) : null,
            },
          ]}
        />
      )}
    </div>
  );
}
