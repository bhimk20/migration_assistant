import { ArrowLeft } from "lucide-react";

import { useAssessmentContext, useAssessmentFetch } from "../hooks/useAssessmentContext";
import { fmtDate } from "../lib/labels";
import { useAssessmentStore } from "../store/assessmentStore";
import { AssessmentView } from "../components/AssessmentView";
import { Loading, PageHeader, StatusBadge, Synthetic } from "../components/common";

export function AssessmentDetailView() {
  const id = useAssessmentStore((s) => s.selectedRunId);
  const { openAppDetail } = useAssessmentContext();
  const { data: run, reload, error } = useAssessmentFetch<any>(
    id ? `/assessments/${id}` : null,
  );
  if (error) {
    return (
      <p className="text-sm text-crimson" data-testid="assessment-error">
        {error}
      </p>
    );
  }
  if (!run) return <Loading />;

  return (
    <div>
      <button
        type="button"
        onClick={() => openAppDetail(run.app_id)}
        className="text-xs text-ink-muted flex items-center gap-1 mb-2 hover:text-ink"
      >
        <ArrowLeft className="h-3 w-3" />
        {run.application.name}
      </button>
      <PageHeader
        title={
          <span className="flex items-center gap-2 flex-wrap">
            Assessment v{run.version} · {run.application.name}{" "}
            {run.application.synthetic && <Synthetic />}
          </span>
        }
        subtitle={`Run ${fmtDate(run.created_at)} by ${run.created_by}. Recommendations are evidence-linked decision support and do not constitute approval.`}
        actions={<StatusBadge status={run.status} testId="run-status" />}
      />
      {run.status === "Superseded" && (
        <p className="mb-4 text-sm bg-surface-subtle border border-border rounded p-2 text-ink-secondary">
          This version has been superseded by a newer assessment and is read-only.
        </p>
      )}
      <AssessmentView run={run} onChange={reload} />
    </div>
  );
}
