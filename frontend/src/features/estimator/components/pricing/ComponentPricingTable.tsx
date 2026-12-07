import { Fragment, useState } from "react";
import { AlertTriangle, ChevronDown, ChevronRight, Info } from "lucide-react";
import { AzureServiceIcon } from "@/features/estimator/components/icons/AzureServiceIcon";
import type { ComponentPricing } from "@/features/estimator/types";
import { PriceSourceBadge } from "./PriceSourceBadge";

export interface ComponentPricingTableProps {
  components: ComponentPricing[];
  currency?: string;
  onSelectComponent: (componentId: string) => void;
}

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

function formatUnitPrice(amount: number, currency: string): string {
  const decimals = amount > 0 && amount < 0.01 ? 5 : 4;
  try {
    return new Intl.NumberFormat("en-US", {
      style: "currency",
      currency: currency || "USD",
      minimumFractionDigits: 2,
      maximumFractionDigits: decimals,
    }).format(amount);
  } catch {
    return `$${amount.toFixed(decimals)}`;
  }
}

function formatQuantity(qty: number): string {
  return new Intl.NumberFormat("en-US", {
    maximumFractionDigits: 2,
  }).format(qty);
}

const TYPE_LABELS: Record<string, string> = {
  web: "Web App",
  api: "API Service",
  container: "Container",
  serverless: "Serverless",
  sql_db: "SQL Database",
  nosql_db: "NoSQL Database",
  cache: "Cache",
  queue: "Queue",
  object_storage: "Object Storage",
  cdn: "CDN",
  load_balancer: "Load Balancer",
  egress: "Data Egress",
};

function UnpricedBadge() {
  return (
    <span className="inline-flex items-center rounded border border-amber-warn/30 bg-amber-tint px-2 py-0.5 font-mono text-[11px] font-semibold text-amber-warn">
      Unpriced
    </span>
  );
}

export function ComponentPricingTable({
  components,
  currency = "USD",
  onSelectComponent,
}: ComponentPricingTableProps) {
  const [expandedIds, setExpandedIds] = useState<Set<string>>(new Set());

  const toggleExpand = (componentId: string) => {
    setExpandedIds((prev) => {
      const next = new Set(prev);
      if (next.has(componentId)) {
        next.delete(componentId);
      } else {
        next.add(componentId);
      }
      return next;
    });
  };

  return (
    <section
      className="overflow-hidden rounded-lg border border-border bg-surface"
      data-testid="component-pricing-table"
    >
      <div className="flex items-center justify-between border-b border-border px-4 py-3">
        <h3 className="text-sm font-semibold text-ink">
          Component &amp; meter breakdown
        </h3>
        <span className="font-mono text-xs text-ink-muted tabular-nums">
          {components.length} component{components.length === 1 ? "" : "s"}
        </span>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-left text-xs">
          <thead>
            <tr className="border-b border-border bg-surface-subtle/60 text-ink-secondary">
              <th className="w-9 px-3 py-2.5 font-medium" aria-label="Expand" />
              <th className="px-3 py-2.5 font-medium">Component</th>
              <th className="px-3 py-2.5 font-medium">Service &amp; SKU</th>
              <th className="px-3 py-2.5 font-medium">Category / Type</th>
              <th className="px-3 py-2.5 text-right font-medium">Meters</th>
              <th className="px-4 py-2.5 text-right font-medium">
                Monthly cost
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {components.map((component) => {
              const isExpanded = expandedIds.has(component.component_id);
              const typeLabel =
                TYPE_LABELS[component.component_type] ??
                component.component_type;

              return (
                <Fragment key={component.component_id}>
                  <tr
                    className={`transition-colors hover:bg-surface-subtle/40 ${
                      isExpanded ? "bg-surface-subtle/30" : ""
                    }`}
                  >
                    <td className="px-3 py-2.5">
                      <button
                        type="button"
                        onClick={() => toggleExpand(component.component_id)}
                        aria-expanded={isExpanded}
                        aria-label={`Toggle details for ${component.component_id}`}
                        className="flex h-6 w-6 items-center justify-center rounded text-ink-muted hover:bg-surface-subtle hover:text-ink"
                      >
                        {isExpanded ? (
                          <ChevronDown className="h-4 w-4" />
                        ) : (
                          <ChevronRight className="h-4 w-4" />
                        )}
                      </button>
                    </td>
                    <td className="px-3 py-2.5">
                      <button
                        type="button"
                        onClick={() =>
                          onSelectComponent(component.component_id)
                        }
                        className="font-mono font-semibold text-cobalt hover:underline"
                      >
                        {component.component_id}
                      </button>
                    </td>
                    <td className="px-3 py-2.5">
                      <div className="flex items-center gap-2.5">
                        <AzureServiceIcon
                          componentType={component.component_type}
                          serviceName={component.service}
                          size={20}
                        />
                        <div className="min-w-0">
                          <div className="font-medium text-ink">
                            {component.service}
                          </div>
                          <div className="font-mono text-[11px] text-ink-muted">
                            {component.sku}
                          </div>
                        </div>
                      </div>
                    </td>
                    <td className="px-3 py-2.5">
                      <span className="inline-flex items-center rounded border border-border bg-surface-subtle px-2 py-0.5 text-[11px] font-medium text-ink-secondary">
                        {typeLabel}
                      </span>
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono text-ink-secondary tabular-nums">
                      {component.items.length}
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums">
                      {component.unpriced ? (
                        component.monthly_cost > 0 ? (
                          <div className="inline-flex items-center gap-1.5">
                            <span className="font-semibold text-ink">
                              {formatCurrency(component.monthly_cost, currency)}{" "}
                              + unpriced
                            </span>
                            <UnpricedBadge />
                          </div>
                        ) : (
                          <UnpricedBadge />
                        )
                      ) : (
                        <span className="font-semibold text-ink">
                          {formatCurrency(component.monthly_cost, currency)}
                        </span>
                      )}
                    </td>
                  </tr>

                  {isExpanded && (
                    <tr className="bg-canvas/70">
                      <td colSpan={6} className="px-4 py-3">
                        <div className="space-y-3 rounded-md border border-border bg-surface p-3">
                          <div className="overflow-x-auto">
                            <table className="w-full border-collapse text-left text-xs">
                              <thead>
                                <tr className="border-b border-border text-[11px] text-ink-muted">
                                  <th className="py-1.5 pr-3 font-medium">
                                    Item
                                  </th>
                                  <th className="py-1.5 pr-3 font-medium">
                                    Meter
                                  </th>
                                  <th className="py-1.5 pr-3 text-right font-medium">
                                    Quantity
                                  </th>
                                  <th className="py-1.5 pr-3 font-medium">
                                    Unit
                                  </th>
                                  <th className="py-1.5 pr-3 text-right font-medium">
                                    Unit price
                                  </th>
                                  <th className="py-1.5 pr-3 text-right font-medium">
                                    Monthly cost
                                  </th>
                                  <th className="py-1.5 text-right font-medium">
                                    Source
                                  </th>
                                </tr>
                              </thead>
                              <tbody className="divide-y divide-border/60">
                                {component.items.map((item, idx) => {
                                  const itemUnpriced =
                                    item.unit_price === null ||
                                    item.monthly_cost === null;
                                  return (
                                    <tr key={`${item.meter}-${idx}`}>
                                      <td className="py-2 pr-3 font-medium text-ink">
                                        {item.name}
                                      </td>
                                      <td className="py-2 pr-3 font-mono text-[11px] text-ink-secondary">
                                        {item.meter}
                                      </td>
                                      <td className="py-2 pr-3 text-right font-mono text-ink tabular-nums">
                                        {formatQuantity(item.quantity)}
                                      </td>
                                      <td className="py-2 pr-3 text-ink-secondary">
                                        {item.unit}
                                      </td>
                                      <td className="py-2 pr-3 text-right font-mono tabular-nums">
                                        {item.unit_price === null ? (
                                          <UnpricedBadge />
                                        ) : (
                                          formatUnitPrice(
                                            item.unit_price,
                                            currency,
                                          )
                                        )}
                                      </td>
                                      <td className="py-2 pr-3 text-right font-mono font-medium tabular-nums">
                                        {itemUnpriced ? (
                                          <UnpricedBadge />
                                        ) : (
                                          formatCurrency(
                                            item.monthly_cost as number,
                                            currency,
                                          )
                                        )}
                                      </td>
                                      <td className="py-2 text-right">
                                        <PriceSourceBadge
                                          source={item.price_source}
                                          fetchedAt={item.fetched_at}
                                        />
                                      </td>
                                    </tr>
                                  );
                                })}
                              </tbody>
                            </table>
                          </div>

                          {(component.warnings.length > 0 ||
                            component.assumptions.length > 0) && (
                            <div className="grid grid-cols-1 gap-2 border-t border-border pt-2.5 md:grid-cols-2">
                              {component.warnings.length > 0 && (
                                <div className="rounded border border-amber-warn/25 bg-amber-tint/40 p-2.5">
                                  <div className="mb-1 flex items-center gap-1.5 text-[11px] font-semibold text-amber-warn">
                                    <AlertTriangle className="h-3.5 w-3.5" />
                                    <span>Warnings</span>
                                  </div>
                                  <ul className="list-disc space-y-0.5 pl-4 text-[11px] text-ink">
                                    {component.warnings.map((w, idx) => (
                                      <li key={idx}>{w}</li>
                                    ))}
                                  </ul>
                                </div>
                              )}
                              {component.assumptions.length > 0 && (
                                <div className="rounded border border-border bg-surface-subtle/50 p-2.5">
                                  <div className="mb-1 flex items-center gap-1.5 text-[11px] font-semibold text-ink-secondary">
                                    <Info className="h-3.5 w-3.5 text-ink-muted" />
                                    <span>Assumptions</span>
                                  </div>
                                  <ul className="list-disc space-y-0.5 pl-4 text-[11px] text-ink-secondary">
                                    {component.assumptions.map((a, idx) => (
                                      <li key={idx}>{a}</li>
                                    ))}
                                  </ul>
                                </div>
                              )}
                            </div>
                          )}
                        </div>
                      </td>
                    </tr>
                  )}
                </Fragment>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
