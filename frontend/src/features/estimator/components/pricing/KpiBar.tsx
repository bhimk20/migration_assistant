import type { ProviderResult, SavingsKind } from "@/features/estimator/types";

export interface KpiBarProps {
  result: ProviderResult;
  selectedSavings: Record<string, SavingsKind>;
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

export function KpiBar({ result, selectedSavings }: KpiBarProps) {
  const totalMonthlyCost = result.total_monthly_cost;

  const selectedOptions = result.savings.filter(
    (opt) => selectedSavings[opt.component_id] === opt.kind,
  );
  const selectedMonthlySavings = selectedOptions.reduce(
    (sum, opt) => sum + opt.monthly_savings,
    0,
  );
  const projectedMonthlyCost = Math.max(
    0,
    totalMonthlyCost - selectedMonthlySavings,
  );
  const reductionPercent =
    totalMonthlyCost > 0
      ? (selectedMonthlySavings / totalMonthlyCost) * 100
      : 0;

  const totalComponents = result.components.length;
  const pricedComponents = result.components.filter((c) => !c.unpriced).length;
  const coveragePercent =
    totalComponents > 0 ? (pricedComponents / totalComponents) * 100 : 0;

  return (
    <div
      className="rounded-lg border border-border bg-border grid grid-cols-1 gap-px sm:grid-cols-2 xl:grid-cols-4 overflow-hidden"
      data-testid="kpi-bar"
    >
      {/* Cell 1: Estimated monthly cost */}
      <div className="bg-surface px-5 py-4">
        <div className="flex items-center justify-between gap-2">
          <span className="text-xs font-medium text-ink-muted">
            Estimated monthly cost
          </span>
          {result.unpriced_count > 0 && (
            <span className="inline-flex items-center rounded-md border border-amber-warn/25 bg-amber-tint px-1.5 py-0.5 font-mono text-[11px] font-medium text-amber-warn">
              {result.unpriced_count} unpriced
            </span>
          )}
        </div>
        <div
          className="mt-1.5 font-mono text-[26px] font-semibold tracking-tight text-ink tabular-nums leading-tight"
          data-testid="kpi-estimated-cost"
        >
          {formatCurrency(totalMonthlyCost, result.currency)}
        </div>
        <p className="mt-1 text-xs text-ink-muted">
          Baseline on-demand list estimate
        </p>
      </div>

      {/* Cell 2: Selected monthly savings */}
      <div className="bg-surface px-5 py-4">
        <div className="flex items-center justify-between gap-2">
          <span className="text-xs font-medium text-ink-muted">
            Selected monthly savings
          </span>
          {selectedMonthlySavings > 0 && (
            <span className="inline-flex items-center rounded-md border border-emerald-save/25 bg-emerald-tint px-1.5 py-0.5 font-mono text-[11px] font-medium text-emerald-save tabular-nums">
              -{reductionPercent.toFixed(1)}%
            </span>
          )}
        </div>
        <div
          className={`mt-1.5 font-mono text-[26px] font-semibold tracking-tight tabular-nums leading-tight ${
            selectedMonthlySavings > 0 ? "text-emerald-save" : "text-ink-muted"
          }`}
          data-testid="kpi-selected-savings"
        >
          {selectedMonthlySavings > 0
            ? `-${formatCurrency(selectedMonthlySavings, result.currency)}`
            : formatCurrency(0, result.currency)}
        </div>
        <p className="mt-1 text-xs text-ink-muted">
          {selectedOptions.length > 0
            ? `${selectedOptions.length} optimization${selectedOptions.length === 1 ? "" : "s"} active`
            : "Select options below to model savings"}
        </p>
      </div>

      {/* Cell 3: Projected monthly cost */}
      <div className="bg-surface px-5 py-4">
        <span className="text-xs font-medium text-ink-muted">
          Projected monthly cost
        </span>
        <div
          className="mt-1.5 font-mono text-[26px] font-semibold tracking-tight text-cobalt tabular-nums leading-tight"
          data-testid="kpi-projected-cost"
        >
          {formatCurrency(projectedMonthlyCost, result.currency)}
        </div>
        <p className="mt-1 text-xs text-ink-muted">
          {selectedOptions.length > 0
            ? "After selected commitments & sizing"
            : "Matches baseline list estimate"}
        </p>
      </div>

      {/* Cell 4: Priced coverage */}
      <div className="bg-surface px-5 py-4">
        <div className="flex items-center justify-between gap-2">
          <span className="text-xs font-medium text-ink-muted">
            Priced coverage
          </span>
          <span className="font-mono text-xs font-medium text-ink-muted tabular-nums">
            {coveragePercent.toFixed(0)}%
          </span>
        </div>
        <div
          className="mt-1.5 font-mono text-[26px] font-semibold tracking-tight text-ink tabular-nums leading-tight"
          data-testid="kpi-priced-coverage"
        >
          {pricedComponents} / {totalComponents}
        </div>
        <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-surface-subtle">
          <div
            className={`h-full rounded-full transition-all ${
              pricedComponents === totalComponents
                ? "bg-emerald-save"
                : "bg-amber-warn"
            }`}
            style={{ width: `${coveragePercent}%` }}
          />
        </div>
      </div>
    </div>
  );
}
