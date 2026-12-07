import {
  Bar,
  BarChart,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { ProviderResult } from "@/features/estimator/types";

export interface CostChartsProps {
  result: ProviderResult;
}

type CostCategory = "Compute" | "Data" | "Edge & Network" | "Other/Egress";

const CATEGORY_ORDER: CostCategory[] = [
  "Compute",
  "Data",
  "Edge & Network",
  "Other/Egress",
];

const CATEGORY_COLORS: Record<CostCategory, string> = {
  Compute: "#0F62FE",
  Data: "#0E7C66",
  "Edge & Network": "#4F46E5",
  "Other/Egress": "#64748B",
};

function categorizeComponent(componentType: string): CostCategory {
  switch (componentType) {
    case "web":
    case "api":
    case "container":
    case "serverless":
      return "Compute";
    case "sql_db":
    case "nosql_db":
    case "cache":
    case "queue":
    case "object_storage":
      return "Data";
    case "cdn":
    case "load_balancer":
      return "Edge & Network";
    default:
      return "Other/Egress";
  }
}

function formatCurrency(amount: number, currency: string): string {
  try {
    return new Intl.NumberFormat("en-US", {
      style: "currency",
      currency: currency || "CAD",
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }).format(amount);
  } catch {
    return `$${amount.toFixed(2)}`;
  }
}

export function CostCharts({ result }: CostChartsProps) {
  const barData = result.components
    .filter((c) => c.monthly_cost > 0)
    .sort((a, b) => b.monthly_cost - a.monthly_cost)
    .map((c) => ({
      id: c.component_id,
      label: c.component_id,
      monthly_cost: Number(c.monthly_cost.toFixed(2)),
    }));

  const omittedCount = result.components.length - barData.length;

  const categoryTotals = new Map<CostCategory, number>();
  for (const cat of CATEGORY_ORDER) {
    categoryTotals.set(cat, 0);
  }
  for (const comp of result.components) {
    if (comp.monthly_cost > 0) {
      const cat = categorizeComponent(comp.component_type);
      categoryTotals.set(cat, (categoryTotals.get(cat) ?? 0) + comp.monthly_cost);
    }
  }

  const pieData = CATEGORY_ORDER.map((cat) => ({
    name: cat,
    value: Number((categoryTotals.get(cat) ?? 0).toFixed(2)),
    color: CATEGORY_COLORS[cat],
  })).filter((d) => d.value > 0);

  const totalPieCost = pieData.reduce((sum, d) => sum + d.value, 0);

  return (
    <div
      className="grid grid-cols-1 gap-4 lg:grid-cols-2"
      data-testid="cost-charts"
    >
      {/* Horizontal BarChart: Monthly cost by component */}
      <div className="rounded-lg border border-border bg-surface p-4">
        <div className="mb-3 flex items-baseline justify-between gap-2">
          <h3 className="text-sm font-semibold text-ink">
            Monthly cost by component
          </h3>
          {omittedCount > 0 && (
            <span className="text-[11px] text-ink-muted">
              {omittedCount} unpriced / $0 omitted
            </span>
          )}
        </div>

        {barData.length === 0 ? (
          <div className="flex h-56 items-center justify-center text-xs text-ink-muted">
            No priced component costs available to chart.
          </div>
        ) : (
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={barData}
                layout="vertical"
                margin={{ top: 4, right: 16, left: 8, bottom: 4 }}
              >
                <XAxis
                  type="number"
                  tick={{ fontSize: 11, fill: "#64748B" }}
                  tickFormatter={(v: number) => `$${v}`}
                  axisLine={{ stroke: "#D8E0E8" }}
                  tickLine={false}
                />
                <YAxis
                  type="category"
                  dataKey="label"
                  width={120}
                  tick={{ fontSize: 11, fill: "#0F172A" }}
                  axisLine={{ stroke: "#D8E0E8" }}
                  tickLine={false}
                />
                <Tooltip
                  formatter={(value: number) => [
                    formatCurrency(value, result.currency),
                    "Monthly cost",
                  ]}
                  contentStyle={{
                    backgroundColor: "#FFFFFF",
                    borderColor: "#D8E0E8",
                    borderRadius: "6px",
                    fontSize: "12px",
                  }}
                />
                <Bar
                  dataKey="monthly_cost"
                  fill="#0F62FE"
                  radius={[0, 4, 4, 0]}
                  barSize={18}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>

      {/* Donut PieChart: Monthly cost by category */}
      <div className="rounded-lg border border-border bg-surface p-4">
        <div className="mb-3 flex items-baseline justify-between gap-2">
          <h3 className="text-sm font-semibold text-ink">
            Monthly cost by category
          </h3>
          <span className="font-mono text-xs text-ink-muted tabular-nums">
            {formatCurrency(totalPieCost, result.currency)}
          </span>
        </div>

        {pieData.length === 0 ? (
          <div className="flex h-56 items-center justify-center text-xs text-ink-muted">
            No category breakdown available.
          </div>
        ) : (
          <div className="flex flex-col items-center gap-4 sm:flex-row">
            <div className="h-56 w-full sm:w-1/2">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={pieData}
                    dataKey="value"
                    nameKey="name"
                    cx="50%"
                    cy="50%"
                    innerRadius={48}
                    outerRadius={76}
                    paddingAngle={2}
                  >
                    {pieData.map((entry) => (
                      <Cell key={entry.name} fill={entry.color} />
                    ))}
                  </Pie>
                  <Tooltip
                    formatter={(value: number) => [
                      formatCurrency(value, result.currency),
                      "Monthly cost",
                    ]}
                    contentStyle={{
                      backgroundColor: "#FFFFFF",
                      borderColor: "#D8E0E8",
                      borderRadius: "6px",
                      fontSize: "12px",
                    }}
                  />
                </PieChart>
              </ResponsiveContainer>
            </div>

            <div className="w-full space-y-2.5 sm:w-1/2">
              {pieData.map((entry) => {
                const pct =
                  totalPieCost > 0 ? (entry.value / totalPieCost) * 100 : 0;
                return (
                  <div
                    key={entry.name}
                    className="flex items-center justify-between gap-2 text-xs"
                  >
                    <div className="flex items-center gap-2">
                      <span
                        className="h-2.5 w-2.5 shrink-0 rounded-sm"
                        style={{ backgroundColor: entry.color }}
                      />
                      <span className="font-medium text-ink">{entry.name}</span>
                    </div>
                    <div className="flex items-center gap-2 font-mono tabular-nums">
                      <span className="text-ink">
                        {formatCurrency(entry.value, result.currency)}
                      </span>
                      <span className="w-11 text-right text-ink-muted">
                        {pct.toFixed(0)}%
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
