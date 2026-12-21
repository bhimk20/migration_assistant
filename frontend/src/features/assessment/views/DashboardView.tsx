import { useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { useAssessmentContext, useAssessmentFetch } from "../hooks/useAssessmentContext";
import { PROVIDER } from "../lib/labels";
import {
  DataTable,
  DispositionBadge,
  Loading,
  NativeSelect,
  PageHeader,
  Panel,
  Stat,
  StatusBadge,
  Synthetic,
} from "../components/common";

const FILTERS: Array<[string, string]> = [
  ["business_unit", "Business unit"],
  ["owner", "Application owner"],
  ["technology", "Technology"],
  ["criticality", "Criticality"],
  ["disposition", "Disposition"],
  ["target_cloud", "Target cloud"],
  ["status", "Assessment status"],
];

function Chart({
  data,
  label = (n: string) => n,
}: {
  data: Array<{ name: string; value: number }>;
  label?: (n: string) => string;
}) {
  return (
    <ResponsiveContainer width="100%" height={220}>
      <BarChart
        data={data.map((d) => ({ ...d, name: label(d.name) }))}
        layout="vertical"
        margin={{ left: 10, right: 16 }}
      >
        <CartesianGrid horizontal={false} stroke="#dde2e9" />
        <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11 }} />
        <YAxis type="category" dataKey="name" width={130} tick={{ fontSize: 11 }} />
        <Tooltip />
        <Bar dataKey="value" fill="#1d4ed8" radius={[0, 3, 3, 0]} barSize={16} />
      </BarChart>
    </ResponsiveContainer>
  );
}

export function DashboardView() {
  const { programId, openAppDetail } = useAssessmentContext();
  const [filters, setFilters] = useState<Record<string, string | undefined>>({});
  const { data, loading, error } = useAssessmentFetch<any>("/dashboard", {
    program_id: programId || undefined,
    ...filters,
  });

  if (loading && !data) return <Loading />;
  if (error) {
    return (
      <p className="text-sm text-crimson" data-testid="dashboard-error">
        {error}
      </p>
    );
  }
  if (!data) return null;

  const k = data.kpis;
  const appCols = [
    {
      key: "name",
      label: "Application",
      render: (a: any) => (
        <button
          type="button"
          className="text-cobalt font-medium hover:underline text-left"
          onClick={() => openAppDetail(a.id)}
        >
          {a.name}
        </button>
      ),
    },
    { key: "status", label: "Status", render: (a: any) => <StatusBadge status={a.status} /> },
    {
      key: "disposition",
      label: "Disposition",
      render: (a: any) => <DispositionBadge value={a.human_disposition || a.disposition} />,
    },
    { key: "dependency_count", label: "Dependencies", right: true },
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        title="Portfolio dashboard"
        subtitle="Assessment progress and recommendation mix for the selected migration program. Scores and dispositions are decision support, not approvals."
      />
      <div className="flex flex-wrap gap-2" data-testid="dashboard-filters">
        {FILTERS.map(([key, label]) => (
          <NativeSelect
            key={key}
            testId={`filter-${key}`}
            value={filters[key] || ""}
            placeholder={`All · ${label}`}
            onChange={(v) => setFilters((f) => ({ ...f, [key]: v || undefined }))}
            options={(data.filters?.[key] || []).map((v: string) => ({
              value: v,
              label: key === "target_cloud" ? PROVIDER[v] || v : v,
            }))}
          />
        ))}
      </div>
      <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-3">
        <Stat label="Migration programs" value={k.programs} testId="kpi-programs" />
        <Stat label="Applications onboarded" value={k.applications} testId="kpi-applications" />
        <Stat label="Awaiting information" value={k.awaiting_information} testId="kpi-awaiting" />
        <Stat label="Ready for assessment" value={k.ready_for_assessment} testId="kpi-ready" />
        <Stat label="Assessed" value={k.assessed} testId="kpi-assessed" />
        <Stat
          label="Further investigation"
          value={k.needs_investigation}
          hint="Needs information or open conflicts"
          testId="kpi-investigation"
        />
      </div>
      <Panel title="Assessment progress" testId="assessment-progress">
        <div className="flex items-center gap-4">
          <div className="h-2 flex-1 rounded-full bg-surface-subtle overflow-hidden">
            <div
              className="h-full bg-cobalt transition-all"
              style={{ width: `${data.progress_pct}%` }}
            />
          </div>
          <span className="text-sm font-semibold tabular-nums w-12 text-ink">
            {data.progress_pct}%
          </span>
        </div>
        <div className="flex flex-wrap gap-2 mt-3">
          {(data.by_status || [])
            .filter((s: any) => s.value)
            .map((s: any) => (
              <span key={s.name} className="text-xs text-ink-secondary inline-flex items-center gap-1">
                <StatusBadge status={s.name} /> <span className="tabular-nums">{s.value}</span>
              </span>
            ))}
        </div>
      </Panel>
      <div className="grid lg:grid-cols-3 gap-4">
        <Panel title="By recommended disposition" testId="chart-disposition">
          <Chart
            data={data.by_disposition || []}
            label={(n) => (n === "NEEDS_INFORMATION" ? "Needs info" : n)}
          />
        </Panel>
        <Panel title="By target cloud" testId="chart-cloud">
          <Chart data={data.by_cloud || []} label={(n) => PROVIDER[n] || n} />
        </Panel>
        <Panel title="By technology" testId="chart-technology">
          <Chart data={data.by_technology || []} />
        </Panel>
      </div>
      <div className="grid lg:grid-cols-2 gap-4">
        <Panel title="Critical applications">
          <DataTable
            testId="critical-apps-table"
            columns={appCols}
            rows={data.critical_apps || []}
            empty="No critical applications"
          />
        </Panel>
        <Panel title="High dependency count (3+)">
          <DataTable
            testId="high-dependency-table"
            columns={appCols}
            rows={data.high_dependency_apps || []}
            empty="No applications with 3 or more dependencies"
          />
        </Panel>
      </div>
      <p className="text-xs text-ink-muted flex items-center gap-2">
        <Synthetic /> Demo programs and applications are synthetic and do not represent real customer
        data.
      </p>
    </div>
  );
}
