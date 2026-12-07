import { Check, RotateCcw, Sparkles } from "lucide-react";
import type { SavingsKind, SavingsOption } from "@/features/estimator/types";

export interface SavingsExplorerProps {
  savings: SavingsOption[];
  selectedSavings: Record<string, SavingsKind>;
  currency?: string;
  onToggleSaving: (componentId: string, kind: SavingsKind) => void;
  onClearSavings: () => void;
}

const SAVINGS_KIND_LABELS: Record<SavingsKind, string> = {
  reserved_1y: "1-Year Reserved",
  reserved_3y: "3-Year Reserved",
  savings_plan_1y: "1-Year Savings Plan",
  savings_plan_3y: "3-Year Savings Plan",
  spot: "Spot",
  rightsize: "Rightsize",
  dev_schedule: "Dev Schedule",
};

function formatCurrency(amount: number, currency: string): string {
  try {
    return new Intl.NumberFormat("en-US", {
      style: "currency",
      currency: currency || "USD",
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }).format(amount);
  } catch {
    return `$${amount.toFixed(2)}`;
  }
}

export function SavingsExplorer({
  savings,
  selectedSavings,
  currency = "USD",
  onToggleSaving,
  onClearSavings,
}: SavingsExplorerProps) {
  const grouped = new Map<string, SavingsOption[]>();
  for (const option of savings) {
    const existing = grouped.get(option.component_id);
    if (existing) {
      existing.push(option);
    } else {
      grouped.set(option.component_id, [option]);
    }
  }

  const activeCount = Object.keys(selectedSavings).length;

  return (
    <section
      className="rounded-lg border border-border bg-surface"
      data-testid="savings-explorer"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border px-4 py-3">
        <div className="flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-emerald-save" />
          <h3 className="text-sm font-semibold text-ink">Savings explorer</h3>
          <span className="rounded border border-border bg-surface-subtle px-1.5 py-0.5 font-mono text-[11px] font-medium text-ink-secondary tabular-nums">
            {savings.length} option{savings.length === 1 ? "" : "s"}
          </span>
        </div>

        <button
          type="button"
          onClick={onClearSavings}
          disabled={activeCount === 0}
          className="inline-flex items-center gap-1.5 rounded border border-border bg-surface px-2.5 py-1 text-xs font-medium text-ink-secondary transition-colors hover:bg-surface-subtle disabled:cursor-not-allowed disabled:opacity-45"
        >
          <RotateCcw className="h-3.5 w-3.5" />
          <span>Clear selections</span>
        </button>
      </div>

      {savings.length === 0 ? (
        <div className="px-4 py-8 text-center text-xs text-ink-muted">
          No commitment or optimization savings options are available for this
          workload.
        </div>
      ) : (
        <div className="divide-y divide-border">
          {Array.from(grouped.entries()).map(([componentId, options]) => (
            <div key={componentId} className="p-4">
              <div className="mb-2.5 flex items-center justify-between gap-2">
                <span className="font-mono text-xs font-semibold text-ink">
                  {componentId}
                </span>
                <span className="text-[11px] text-ink-muted">
                  Select up to one option
                </span>
              </div>

              <div className="grid grid-cols-1 gap-2 md:grid-cols-2 lg:grid-cols-3">
                {options.map((option) => {
                  const isSelected =
                    selectedSavings[option.component_id] === option.kind;
                  const label =
                    SAVINGS_KIND_LABELS[option.kind] ?? option.kind;

                  return (
                    <button
                      key={`${option.component_id}-${option.kind}`}
                      type="button"
                      onClick={() =>
                        onToggleSaving(option.component_id, option.kind)
                      }
                      aria-pressed={isSelected}
                      className={`flex flex-col justify-between rounded-md border p-3 text-left transition-colors ${
                        isSelected
                          ? "border-emerald-save bg-emerald-tint/60 ring-1 ring-emerald-save/30"
                          : "border-border bg-surface hover:border-cobalt/50 hover:bg-surface-subtle/40"
                      }`}
                    >
                      <div>
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs font-semibold text-ink">
                            {label}
                          </span>
                          <span
                            className={`flex h-4 w-4 items-center justify-center rounded border ${
                              isSelected
                                ? "border-emerald-save bg-emerald-save text-white"
                                : "border-border bg-surface"
                            }`}
                          >
                            {isSelected && <Check className="h-3 w-3" />}
                          </span>
                        </div>
                        <p className="mt-1 text-xs text-ink-secondary">
                          {option.description}
                        </p>
                      </div>

                      <div className="mt-3 flex items-baseline justify-between gap-2 border-t border-border/60 pt-2">
                        <span className="font-mono text-xs font-semibold text-emerald-save tabular-nums">
                          -{formatCurrency(option.monthly_savings, currency)}/mo
                        </span>
                        <span className="font-mono text-[11px] text-ink-muted tabular-nums">
                          {formatCurrency(option.monthly_cost_after, currency)}
                          /mo after
                        </span>
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
