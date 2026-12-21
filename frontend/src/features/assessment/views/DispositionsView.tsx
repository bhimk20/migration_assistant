import { useAssessmentContext, useAssessmentFetch } from "../hooks/useAssessmentContext";
import { fmtDate, PROVIDER } from "../lib/labels";
import type { AssessmentRun } from "../types";
import {
  DataTable,
  DispositionBadge,
  Loading,
  PageHeader,
  StatusBadge,
  Synthetic,
} from "../components/common";

export function DispositionsView() {
  const { programId, openAssessmentDetail } = useAssessmentContext();
  const { data, loading } = useAssessmentFetch<Array<AssessmentRun & { synthetic?: boolean }>>(
    programId ? "/assessments" : null,
    { program_id: programId },
  );
  if (loading) return <Loading />;

  return (
    <div>
      <PageHeader
        title="Disposition & recommendations"
        subtitle="Current (non-superseded) assessment per application. AI recommendations and architect decisions are stored separately."
      />
      <DataTable
        testId="dispositions-table"
        rows={data ?? []}
        onRowClick={(r) => openAssessmentDetail(r.id)}
        empty="No assessments yet"
        columns={[
          {
            key: "app_name",
            label: "Application",
            render: (r) => (
              <span className="font-medium text-cobalt inline-flex items-center gap-1.5">
                {r.app_name} {r.synthetic && <Synthetic />}
              </span>
            ),
          },
          { key: "version", label: "Ver.", render: (r) => `v${r.version}` },
          { key: "status", label: "Status", render: (r) => <StatusBadge status={r.status} /> },
          {
            key: "ai",
            label: "AI disposition",
            render: (r) => (
              <div className="flex flex-col gap-1">
                <DispositionBadge value={r.agents?.disposition?.primary} />
                <span className="text-[11px] text-ink-muted">
                  alt: {r.agents?.disposition?.alternative || "—"}
                </span>
              </div>
            ),
          },
          {
            key: "h",
            label: "Architect decision",
            render: (r) => <DispositionBadge value={r.human_decision?.disposition} />,
          },
          {
            key: "cloud",
            label: "Cloud (AI)",
            render: (r) =>
              `${(r.agents?.cloud?.preferred && PROVIDER[r.agents.cloud.preferred]) || "—"} / alt ${
                (r.agents?.cloud?.alternative && PROVIDER[r.agents.cloud.alternative]) || "—"
              }`,
          },
          {
            key: "platform",
            label: "Platform (AI)",
            render: (r) => r.agents?.platform?.selected?.service || "—",
          },
          {
            key: "completeness_pct",
            label: "Complete",
            right: true,
            render: (r) => `${r.completeness_pct}%`,
          },
          { key: "conf", label: "Confidence", render: (r) => r.confidence?.level },
          {
            key: "created_at",
            label: "Run",
            render: (r) => <span className="text-xs">{fmtDate(r.created_at)}</span>,
          },
        ]}
      />
    </div>
  );
}
