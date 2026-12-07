import { Plus } from "lucide-react";
import { AzureServiceIcon } from "@/features/estimator/components/icons/AzureServiceIcon";
import type { Component } from "@/features/estimator/types";
import {
  COMPONENT_CATEGORIES,
  COMPONENT_TYPE_META,
  formatComponentSummary,
  formatMonthlyCost,
  type ComponentCategory,
} from "../spec/componentMeta";

export interface ComponentCostBadge {
  cost: number;
  unpriced: boolean;
}

export interface ComponentSidebarProps {
  components: Component[];
  selectedId: string | null;
  onSelectComponent: (id: string) => void;
  onAddComponent: () => void;
  costByComponentId?: Record<string, ComponentCostBadge>;
}

export function ComponentSidebar({
  components,
  selectedId,
  onSelectComponent,
  onAddComponent,
  costByComponentId,
}: ComponentSidebarProps) {
  const grouped: Record<ComponentCategory, Component[]> = {
    Compute: [],
    Data: [],
    "Edge & Network": [],
  };

  for (const comp of components) {
    const category = COMPONENT_TYPE_META[comp.type].category;
    grouped[category].push(comp);
  }

  return (
    <aside
      aria-label="Architecture components"
      className="w-[264px] shrink-0 border-r border-border bg-surface flex flex-col min-h-0"
    >
      <div className="px-3 py-2.5 border-b border-border flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="text-xs font-semibold text-ink">Components</span>
          <span className="rounded bg-surface-subtle px-1.5 py-0.5 font-mono text-[11px] tabular-nums text-ink-muted">
            {components.length}
          </span>
        </div>
        <button
          type="button"
          onClick={onAddComponent}
          className="h-7 px-2 rounded border border-border bg-canvas hover:bg-surface-subtle text-xs font-medium text-ink inline-flex items-center gap-1 transition-colors"
        >
          <Plus className="h-3.5 w-3.5 text-cobalt" aria-hidden="true" />
          <span>Add component</span>
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-2 space-y-4">
        {components.length === 0 ? (
          <div className="px-2 py-6 text-center text-xs text-ink-muted">
            No components yet. Add a component to start modeling.
          </div>
        ) : (
          COMPONENT_CATEGORIES.map((category) => {
            const items = grouped[category];
            if (items.length === 0) return null;

            return (
              <section key={category} aria-label={category}>
                <div className="px-2 pb-1 flex items-center justify-between">
                  <span className="text-[11px] font-medium text-ink-muted">
                    {category}
                  </span>
                  <span className="font-mono text-[11px] tabular-nums text-ink-muted">
                    {items.length}
                  </span>
                </div>
                <ul className="space-y-1">
                  {items.map((comp) => {
                    const isSelected = comp.id === selectedId;
                    const costInfo = costByComponentId?.[comp.id];
                    const meta = COMPONENT_TYPE_META[comp.type];

                    return (
                      <li key={comp.id}>
                        <button
                          type="button"
                          onClick={() => onSelectComponent(comp.id)}
                          aria-current={isSelected ? "true" : undefined}
                          className={`w-full text-left rounded px-2.5 py-2 border transition-colors ${
                            isSelected
                              ? "bg-cobalt/8 border-cobalt/50"
                              : "bg-surface border-transparent hover:bg-canvas hover:border-border"
                          }`}
                        >
                          <div className="flex items-start justify-between gap-2">
                            <div className="flex items-start gap-2 min-w-0">
                              <AzureServiceIcon
                                component={comp}
                                size={20}
                                className="mt-0.5 shrink-0"
                              />
                              <div className="min-w-0">
                                <div className="text-xs font-medium text-ink truncate">
                                  {comp.name || comp.id}
                                </div>
                                <div className="font-mono text-[11px] text-ink-muted truncate">
                                  {comp.id} · {meta.label}
                                </div>
                              </div>
                            </div>

                            {costInfo && (
                              <span
                                className={`shrink-0 rounded px-1.5 py-0.5 font-mono text-[11px] tabular-nums ${
                                  costInfo.unpriced
                                    ? "bg-amber-tint text-amber-warn"
                                    : "bg-surface-subtle text-ink"
                                }`}
                              >
                                {costInfo.unpriced
                                  ? "Unpriced"
                                  : formatMonthlyCost(costInfo.cost)}
                              </span>
                            )}
                          </div>
                          <div className="mt-1 font-mono text-[11px] tabular-nums text-ink-secondary truncate">
                            {formatComponentSummary(comp)}
                          </div>
                        </button>
                      </li>
                    );
                  })}
                </ul>
              </section>
            );
          })
        )}
      </div>

      <div className="p-2 border-t border-border bg-canvas/60">
        <button
          type="button"
          onClick={onAddComponent}
          className="w-full h-8 rounded border border-dashed border-border hover:border-cobalt/60 hover:bg-surface text-xs font-medium text-ink-secondary hover:text-cobalt inline-flex items-center justify-center gap-1.5 transition-colors"
        >
          <Plus className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Add component</span>
        </button>
      </div>
    </aside>
  );
}
