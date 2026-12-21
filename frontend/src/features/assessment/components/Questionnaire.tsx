import { useEffect, useState } from "react";
import { Check, FileText, ShieldCheck } from "lucide-react";

import { assessmentPost, assessmentPut } from "../api";
import { useAssessmentContext } from "../hooks/useAssessmentContext";
import { fmtDate, show, SOURCE_LABEL } from "../lib/labels";
import type { AnswerRecord, AssessmentApplication, QuestionDef, QuestionnaireTemplate } from "../types";
import { Badge, Button, Input, StatusBadge, Textarea } from "./common";

export const NA = "Not Applicable";
export const TBC = "Unknown / To Be Confirmed";

export function FieldInput({
  q,
  value,
  onChange,
  testId,
  disabled,
}: {
  q: QuestionDef;
  value: any;
  onChange: (v: any) => void;
  testId?: string;
  disabled?: boolean;
}) {
  const v = value ?? "";
  const cls =
    "h-9 w-full rounded-md border border-border bg-surface px-2 text-sm text-ink focus:outline-none focus:ring-2 focus:ring-cobalt/25";
  if (typeof v === "string" && [NA, TBC].includes(v)) {
    return (
      <div className="flex items-center gap-2">
        <Badge tone="neutral">{v}</Badge>
        {!disabled && (
          <button type="button" className="text-xs text-cobalt hover:underline" onClick={() => onChange("")}>
            clear
          </button>
        )}
      </div>
    );
  }
  if (q.type === "longtext") {
    return (
      <Textarea
        rows={2}
        value={String(v)}
        disabled={disabled}
        onChange={(e) => onChange(e.target.value)}
        testId={testId}
      />
    );
  }
  if (q.type === "yesno") {
    return (
      <select
        className={cls}
        value={String(v)}
        disabled={disabled}
        onChange={(e) => onChange(e.target.value)}
        data-testid={testId}
      >
        <option value="">—</option>
        <option>Yes</option>
        <option>No</option>
      </select>
    );
  }
  if (q.type === "single") {
    return (
      <select
        className={cls}
        value={String(v)}
        disabled={disabled}
        onChange={(e) => onChange(e.target.value)}
        data-testid={testId}
      >
        <option value="">—</option>
        {(q.options ?? []).map((o) => (
          <option key={o}>{o}</option>
        ))}
      </select>
    );
  }
  if (q.type === "multi") {
    const arr: string[] = Array.isArray(v) ? v : v ? [String(v)] : [];
    return (
      <div className="flex flex-wrap gap-3" data-testid={testId}>
        {(q.options ?? []).map((o) => (
          <label key={o} className="text-sm flex items-center gap-1 text-ink">
            <input
              type="checkbox"
              disabled={disabled}
              checked={arr.includes(o)}
              onChange={(e) =>
                onChange(e.target.checked ? [...arr, o] : arr.filter((x) => x !== o))
              }
            />
            {o}
          </label>
        ))}
      </div>
    );
  }
  const typeMap: Record<string, string> = { numeric: "number", date: "date", url: "url" };
  return (
    <Input
      type={typeMap[q.type] || "text"}
      value={String(v)}
      disabled={disabled}
      onChange={(e) => onChange(e.target.value)}
      testId={testId}
    />
  );
}

export function EvidencePopover({
  evidence = [],
  testId,
}: {
  evidence?: Array<Record<string, any>>;
  testId?: string;
}) {
  const [open, setOpen] = useState(false);
  if (!evidence.length) return <span className="text-xs text-ink-muted">No evidence</span>;
  return (
    <div className="relative inline-block">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="text-xs text-cobalt inline-flex items-center gap-1 hover:underline"
        data-testid={testId}
      >
        <FileText className="h-3 w-3" />
        {evidence.length} source{evidence.length > 1 ? "s" : ""}
      </button>
      {open && (
        <div className="absolute left-0 top-6 z-30 w-80 rounded-lg border border-border bg-surface p-3 shadow-lg text-xs space-y-2">
          {evidence.map((e, i) => (
            <div key={i} className="border-b last:border-0 border-border/60 pb-2 last:pb-0">
              <p className="font-medium text-ink">
                {e.document_name}
                {e.document_version ? ` (v${e.document_version})` : ""}
              </p>
              <p className="text-ink-muted">
                {e.location} · {e.method || "manual"}{" "}
                {e.extracted_at ? `· ${fmtDate(e.extracted_at)}` : ""}
              </p>
              {e.excerpt && (
                <p className="mt-1 bg-canvas rounded p-1.5 font-mono text-[11px] text-ink-secondary break-words">
                  {e.excerpt}
                </p>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function QuestionRow({
  app,
  template,
  q,
  answer,
  onSaved,
}: {
  app: AssessmentApplication;
  template: QuestionnaireTemplate;
  q: QuestionDef;
  answer?: AnswerRecord;
  onSaved: () => void;
}) {
  const { can, notify } = useAssessmentContext();
  const [val, setVal] = useState<any>(answer?.value ?? "");
  const [comments, setComments] = useState(answer?.comments || "");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    setVal(answer?.value ?? "");
    setComments(answer?.comments || "");
  }, [answer]);

  const dirty = show(val) !== show(answer?.value ?? "") || comments !== (answer?.comments || "");
  const editable = can("answer.edit");

  const save = async (value: any = val) => {
    setBusy(true);
    try {
      await assessmentPut(`/applications/${app.id}/answers`, {
        template_key: template.key,
        question_key: q.key,
        value: value === "" ? null : value,
        comments,
      });
      onSaved();
      notify(`${q.label} saved`);
    } catch (e) {
      notify(e instanceof Error ? e.message : "Failed to save", "error");
    } finally {
      setBusy(false);
    }
  };

  const validate = async () => {
    try {
      await assessmentPost(`/applications/${app.id}/answers/${q.key}/validate`);
      onSaved();
      notify("Marked validated");
    } catch (e) {
      notify(e instanceof Error ? e.message : "Validation failed", "error");
    }
  };

  const missing =
    q.required &&
    (answer?.value === undefined ||
      answer?.value === null ||
      answer?.value === "" ||
      answer?.value === TBC);

  return (
    <div
      className={`grid md:grid-cols-[minmax(200px,280px)_1fr_auto] gap-3 py-3 border-b border-border/60 ${
        missing ? "bg-amber-tint/50 px-2 rounded" : ""
      }`}
      data-testid={`question-${q.key}`}
    >
      <div>
        <p className="text-sm font-medium text-ink">
          {q.label}
          {q.required && <span className="text-crimson"> *</span>}
        </p>
        <p className="text-[11px] text-ink-muted font-mono">
          {q.key} · {q.type}
        </p>
        {answer && (
          <div className="flex flex-wrap gap-1 mt-1">
            <Badge
              tone={
                answer.source_type === "extracted"
                  ? "info"
                  : answer.source_type === "architect_validated"
                    ? "success"
                    : "neutral"
              }
            >
              {SOURCE_LABEL[answer.source_type] || answer.source_type}
            </Badge>
            <StatusBadge status={answer.validation_status} />
          </div>
        )}
      </div>
      <div className="space-y-2">
        <FieldInput
          q={q}
          value={val}
          onChange={setVal}
          disabled={!editable}
          testId={`answer-${q.key}-input`}
        />
        {editable && (
          <Input
            placeholder="Additional comments"
            value={comments}
            onChange={(e) => setComments(e.target.value)}
            className="h-8 text-xs"
            testId={`answer-${q.key}-comments`}
          />
        )}
        <div className="flex items-center gap-3 text-[11px] text-ink-muted">
          <EvidencePopover evidence={answer?.evidence} testId={`answer-${q.key}-evidence`} />
          {answer?.updated_by && (
            <span>
              Updated by {answer.updated_by} · {fmtDate(answer.updated_at)}
            </span>
          )}
        </div>
      </div>
      {editable && (
        <div className="flex md:flex-col gap-1.5 items-start">
          <Button
            size="sm"
            disabled={!dirty || busy}
            onClick={() => void save()}
            testId={`answer-${q.key}-save`}
          >
            <Check className="h-3.5 w-3.5" />
            Save
          </Button>
          <Button
            size="sm"
            variant="ghost"
            className="h-7"
            onClick={() => void save(NA)}
            testId={`answer-${q.key}-na`}
          >
            N/A
          </Button>
          <Button
            size="sm"
            variant="ghost"
            className="h-7"
            onClick={() => void save(TBC)}
            testId={`answer-${q.key}-tbc`}
          >
            TBC
          </Button>
          {can("extraction.validate") &&
            answer &&
            answer.validation_status !== "validated" &&
            answer.value != null && (
              <Button
                size="sm"
                variant="outline"
                className="h-7"
                onClick={() => void validate()}
                testId={`answer-${q.key}-validate`}
              >
                <ShieldCheck className="h-3 w-3" />
                Validate
              </Button>
            )}
        </div>
      )}
    </div>
  );
}

export function QuestionnaireForm({
  app,
  template,
  answers,
  onSaved,
}: {
  app: AssessmentApplication;
  template: QuestionnaireTemplate;
  answers: AnswerRecord[];
  onSaved: () => void;
}) {
  const [onlyMissing, setOnlyMissing] = useState(false);
  const byKey = Object.fromEntries((answers ?? []).map((a) => [a.question_key, a]));
  const answered = template.questions.filter(
    (q) => byKey[q.key]?.value != null && byKey[q.key]?.value !== "",
  ).length;
  const qs = onlyMissing
    ? template.questions.filter(
        (q) =>
          byKey[q.key]?.value == null ||
          byKey[q.key]?.value === "" ||
          byKey[q.key]?.value === TBC,
      )
    : template.questions;

  return (
    <div>
      <div className="flex items-center justify-between mb-2">
        <p className="text-xs text-ink-muted" data-testid="questionnaire-progress">
          {answered} of {template.questions.length} answered · version {template.current_version}
        </p>
        <label className="text-xs flex items-center gap-1.5 text-ink-secondary">
          <input
            type="checkbox"
            checked={onlyMissing}
            onChange={(e) => setOnlyMissing(e.target.checked)}
            data-testid="show-missing-only"
          />
          Show incomplete only
        </label>
      </div>
      {qs.map((q) => (
        <QuestionRow
          key={q.key}
          app={app}
          template={template}
          q={q}
          answer={byKey[q.key]}
          onSaved={onSaved}
        />
      ))}
    </div>
  );
}
