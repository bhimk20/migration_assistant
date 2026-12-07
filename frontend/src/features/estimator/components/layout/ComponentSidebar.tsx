import { useState } from "react";
import { PanelLeftClose, Plus, Search, X } from "lucide-react";
import { CollapsibleSection } from "@/shared/ui/CollapsibleSection";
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
  onCollapse?: () => void;
  costByComponentId?: Record<string, ComponentCostBadge>;
}

export function ComponentSidebar({
  components,
  selectedId,
  onSelectComponent,
  onAddComponent,
  onCollapse,
  costByComponentId,
}: ComponentSidebarProps) {
  const [searchQuery, setSearchQuery] = useState("");
  const normalizedQuery = searchQuery.trim().toLowerCase();

  const filteredComponents = normalizedQuery
    ? components.filter((comp) => {
        const meta = COMPONENT_TYPE_META[comp.type];
        return (
          comp.id.toLowerCase().includes(normalizedQuery) ||
          (comp.name ?? "").toLowerCase().includes(normalizedQuery) ||
          meta.label.toLowerCase().includes(normalizedQuery) ||
          comp.type.toLowerCase().includes(normalizedQuery)
        );
      })
    : components;

  const grouped: Record<ComponentCategory, Component[]> = {
    Compute: [],
    Data: [],
    "Edge & Network": [],
  };

  for (const comp of filteredComponents) {
    const category = COMPONENT_TYPE_META[comp.type].category;
    grouped[category].push(comp);
  }

  return (
    <aside
      aria-label="Architecture components"
      className="w-[264px] shrink-0 border-r border-border bg-surface flex flex-col min-h-0"
    >
      <div className="px-3 py-2.5 border-b border-border space-y-2">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-1.5 min-w-0">
            <span className="text-xs font-semibold text-ink shrink-0">Components</span>
            <span className="rounded bg-surface-subtle px-1.5 py-0.5 font-mono text-[11px] tabular-nums text-ink-muted shrink-0">
              {normalizedQuery
                ? `${filteredComponents.length}/${components.length}`
                : components.length}
            </span>
          </div>

          <div className="flex items-center gap-1 shrink-0">
            <button
              type="button"
              onClick={onAddComponent}
              aria-label="Add component"
              title="Add component"
              className="h-7 px-2 rounded border border-border bg-canvas hover:bg-surface-subtle text-xs font-medium text-ink inline-flex items-center gap-1 whitespace-nowrap shrink-0 transition-colors"
            >
              <Plus className="h-3.5 w-3.5 text-cobalt shrink-0" aria-hidden="true" />
              <span>Add</span>
            </button>

            {onCollapse && (
              <button
                type="button"
                onClick={onCollapse}
                aria-label="Collapse components sidebar"
                title="Collapse components sidebar"
                className="h-7 w-7 rounded text-ink-muted hover:text-ink hover:bg-surface-subtle inline-flex items-center justify-center shrink-0 transition-colors"
              >
                <PanelLeftClose className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            )}
          </div>
        </div>

        <div className="relative">
          <Search
            className="h-3.5 w-3.5 text-ink-muted absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none"
            aria-hidden="true"
          />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Filter components…"
            aria-label="Filter components by name, ID, or type"
            disabled={components.length === 0}
            className="w-full h-8 rounded border border-border bg-canvas pl-8 pr-7 text-xs text-ink placeholder:text-ink-muted focus:border-cobalt focus:outline-none disabled:opacity-50"
          />
          {searchQuery && (
            <button
              type="button"
              onClick={() => setSearchQuery("")}
              aria-label="Clear component filter"
              className="absolute right-2 top-1/2 -translate-y-1/2 text-ink-muted hover:text-ink"
            >
              <X className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          )}
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-2 space-y-3">
        {components.length === 0 ? (
          <div className="px-2 py-6 text-center text-xs text-ink-muted">
            No components yet. Add a component to start modeling.
          </div>
        ) : filteredComponents.length === 0 ? (
          <div className="px-2 py-6 text-center space-y-2">
            <p className="text-xs text-ink-secondary">No matching components</p>
            <button
              type="button"
              onClick={() => setSearchQuery("")}
              className="text-xs font-medium text-cobalt hover:underline"
            >
              Clear filter
            </button>
          </div>
        ) : (
          COMPONENT_CATEGORIES.map((category) => {
            const items = grouped[category];
            if (items.length === 0) return null;

            return (
              <CollapsibleSection
                key={category}
                title={category}
                count={items.length}
                variant="compact"
                defaultOpen
                headingLevel={3}
                contentClassName="pt-1"
              >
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
              </CollapsibleSection>
            );
          })
        )}
      </div>
    </aside>
  );
}
