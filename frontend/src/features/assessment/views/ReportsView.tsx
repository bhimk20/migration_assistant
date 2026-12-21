import { useState } from "react";

import { useAssessmentContext, useAssessmentFetch } from "../hooks/useAssessmentContext";
import { fmtDate } from "../lib/labels";
import type { AssessmentRun } from "../types";
import { ReportView } from "../components/AssessmentView";
import {
  DataTable,
  DispositionBadge,
  Loading,
  PageHeader,
  Panel,
  StatusBadge,
} from "../components/common";

export function ReportsView() {
  const { programId } = useAssessmentContext();
  const [all, setAll] = useState(false);
  const [sel, setSel] = useState<string | null>(null);
  const { data, loading } = useAssessmentFetch<AssessmentRun[]>(
    programId ? "/assessments" : null,
    { program_id: programId, include_superseded: all },
  );
  if (loading) return <Loading />;

  return (
    <div className="space-y-4">
      <PageHeader
        title="Reports"
        subtitle="Application assessment reports (26 sections with one-page executive summary). Export as PDF, Excel workbook or structured JSON."
      />
      <label className="text-sm flex items-center gap-2 text-ink">
        <input
          type="checkbox"
          checked={all}
          onChange={(e) => setAll(e.target.checked)}
          data-testid="include-superseded"
        />
        Include superseded versions
      </label>
      <DataTable
        testId="reports-table"
        rows={data ?? []}
        onRowClick={(r) => setSel(r.id)}
        empty="No assessments yet"
        columns={[
          {
            key: "app_name",
            label: "Application",
            render: (r) => (
              <span className="font-medium text-cobalt" data-testid={`report-row-${r.app_code}`}>
                {r.app_name}
              </span>
            ),
          },
          { key: "version", label: "Version", render: (r) => `v${r.version}` },
          { key: "status", label: "Status", render: (r) => <StatusBadge status={r.status} /> },
          {
            key: "d",
            label: "Disposition",
            render: (r) => (
              <DispositionBadge
                value={r.human_decision?.disposition || r.agents?.disposition?.primary}
              />
            ),
          },
          {
            key: "created_at",
            label: "Generated",
            render: (r) => <span className="text-xs">{fmtDate(r.created_at)}</span>,
          },
        ]}
      />
      {sel && (
        <Panel title="Report preview">
          <ReportView runId={sel} />
        </Panel>
      )}
    </div>
  );
}
