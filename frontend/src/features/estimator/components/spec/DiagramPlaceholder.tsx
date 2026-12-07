import { ArrowRight, GitBranch, Info } from "lucide-react";
import type { ArchitectureSpec, Component } from "@/features/estimator/types";
import {
  COMPONENT_TYPE_META,
  formatComponentSummary,
  formatMonthlyCost,
  type ComponentCategory,
} from "./componentMeta";

export interface DiagramPlaceholderProps {
  spec: ArchitectureSpec;
  costByComponentId?: Record<string, { cost: number; unpriced: boolean }>;
  onSelectComponent?: (id: string) => void;
}

const TIER_ORDER: ComponentCategory[] = [
  "Edge & Network",
  "Compute",
  "Data",
];

export function DiagramPlaceholder({
  spec,
  costByComponentId,
  onSelectComponent,
}: DiagramPlaceholderProps) {
  const byTier: Record<ComponentCategory, Component[]> = {
    "Edge & Network": [],
    Compute: [],
    Data: [],
  };

  for (const comp of spec.components) {
    byTier[COMPONENT_TYPE_META[comp.type].category].push(comp);
  }

  const nameById = new Map(
    spec.components.map((c) => [c.id, c.name || c.id])
  );
  const connections = spec.connections ?? [];

  return (
    <div className="space-y-4">
      <div className="rounded border border-border bg-surface px-4 py-3 flex items-start gap-2.5">
        <Info className="h-4 w-4 text-cobalt shrink-0 mt-0.5" aria-hidden="true" />
        <div className="text-xs text-ink-secondary leading-relaxed">
          <span className="font-semibold text-ink">Topology preview</span> —
          Structured tier view of <span className="font-mono">{spec.name}</span>{" "}
          ({spec.region}, {spec.environment ?? "prod"}). Interactive React Flow
          canvas editing is planned for Phase 2.
        </div>
      </div>

      <div className="space-y-3">
        {TIER_ORDER.map((tier) => {
          const items = byTier[tier];
          if (items.length === 0) return null;

          return (
            <section
              key={tier}
              aria-label={`${tier} tier`}
              className="rounded border border-border bg-surface p-3.5 space-y-2.5"
            >
              <div className="flex items-center justify-between">
                <h3 className="text-xs font-semibold text-ink-secondary">
                  {tier}
                </h3>
                <span className="font-mono text-[11px] tabular-nums text-ink-muted">
                  {items.length} {items.length === 1 ? "node" : "nodes"}
                </span>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5">
                {items.map((comp) => {
                  const meta = COMPONENT_TYPE_META[comp.type];
                  const costInfo = costByComponentId?.[comp.id];

                  return (
                    <button
                      key={comp.id}
                      type="button"
                      onClick={() => onSelectComponent?.(comp.id)}
                      className={`text-left rounded border border-border bg-canvas/60 p-3 transition-colors ${
                        onSelectComponent
                          ? "hover:border-cobalt/60 hover:bg-surface cursor-pointer"
                          : "cursor-default"
                      }`}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <div className="text-xs font-semibold text-ink truncate">
                            {comp.name || comp.id}
                          </div>
                          <div className="font-mono text-[11px] text-ink-muted truncate">
                            {comp.id} · {meta.label}
                          </div>
                        </div>

                        {costInfo && (
                          <span
                            className={`shrink-0 rounded px-1.5 py-0.5 font-mono text-[11px] tabular-nums ${
                              costInfo.unpriced
                                ? "bg-amber-tint text-amber-warn"
                                : "bg-surface text-ink border border-border"
                            }`}
                          >
                            {costInfo.unpriced
                              ? "Unpriced"
                              : `${formatMonthlyCost(costInfo.cost)}/mo`}
                          </span>
                        )}
                      </div>

                      <div className="mt-2 font-mono text-[11px] tabular-nums text-ink-secondary truncate">
                        {formatComponentSummary(comp)}
                      </div>
                    </button>
                  );
                })}
              </div>
            </section>
          );
        })}
      </div>

      <section
        aria-label="Topology connections"
        className="rounded border border-border bg-surface p-3.5 space-y-2"
      >
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-1.5 text-xs font-semibold text-ink-secondary">
            <GitBranch className="h-3.5 w-3.5 text-ink-muted" aria-hidden="true" />
            <span>Directed connections</span>
          </div>
          <span className="font-mono text-[11px] tabular-nums text-ink-muted">
            {connections.length}
          </span>
        </div>

        {connections.length === 0 ? (
          <p className="text-xs text-ink-muted">
            No connections defined in this architecture.
          </p>
        ) : (
          <div className="flex flex-wrap gap-2">
            {connections.map((conn, idx) => (
              <div
                key={`${conn.from}->${conn.to}-${idx}`}
                className="inline-flex items-center gap-1.5 rounded border border-border bg-canvas px-2.5 py-1 font-mono text-[11px] text-ink"
              >
                <span>{nameById.get(conn.from) ?? conn.from}</span>
                <ArrowRight
                  className="h-3 w-3 text-cobalt shrink-0"
                  aria-hidden="true"
                />
                <span>{nameById.get(conn.to) ?? conn.to}</span>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
