import { AlertCircle, Loader2 } from "lucide-react";
import type {
  ApplicationComponentsResponse,
  DecomposedComponent,
} from "@/features/dependency/types";

export interface ComponentsPanelProps {
  data?: ApplicationComponentsResponse;
  isLoading: boolean;
  error?: Error | null;
}

const CANONICAL_TIERS = [
  "Web",
  "Application",
  "Database",
  "Batch",
  "Integration",
  "Shared platform",
];

export function ComponentsPanel({ data, isLoading, error }: ComponentsPanelProps) {
  if (isLoading) {
    return (
      <div className="flex items-center justify-center gap-2 py-16 text-xs text-ink-muted">
        <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
        <span>Loading technical components…</span>
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded border border-crimson/30 bg-crimson/5 p-4 flex items-start gap-2.5 text-xs">
        <AlertCircle className="h-4 w-4 text-crimson shrink-0 mt-0.5" aria-hidden="true" />
        <div>
          <p className="font-semibold text-crimson">Failed to load components</p>
          <p className="text-ink-secondary mt-0.5">{error.message}</p>
        </div>
      </div>
    );
  }

  if (!data) return null;

  const orderedTiers = [
    ...CANONICAL_TIERS,
    ...Object.keys(data.components_by_tier).filter((t) => !CANONICAL_TIERS.includes(t)),
  ];

  const rows: { tier: string; item: DecomposedComponent }[] = [];
  for (const tier of orderedTiers) {
    for (const item of data.components_by_tier[tier] ?? []) {
      rows.push({ tier, item });
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between text-xs text-ink-secondary">
        <p>
          Rule-based infrastructure decomposition. <strong className="text-ink">Candidate</strong>{" "}
          classifications require architect validation; retired servers are excluded.
        </p>
        <span className="font-mono text-ink-muted tabular-nums shrink-0 ml-4">
          {data.total_components} component(s)
        </span>
      </div>

      <section className="rounded border border-border bg-surface overflow-hidden">
        {rows.length === 0 ? (
          <p className="px-4 py-8 text-center text-xs text-ink-muted">
            No components classified for this application.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-canvas text-[11px] font-medium text-ink-muted border-b border-border">
                <tr>
                  <th className="px-4 py-2">Tier</th>
                  <th className="px-4 py-2">Technology</th>
                  <th className="px-4 py-2">Resource ID</th>
                  <th className="px-4 py-2">Validation</th>
                  <th className="px-4 py-2">Rule ID</th>
                  <th className="px-4 py-2">Evidence</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/60">
                {rows.map(({ tier, item }) => {
                  const isConfirmed = item.validation_status.toLowerCase() === "confirmed";
                  return (
                    <tr key={item.component_id} className="hover:bg-canvas/60">
                      <td className="px-4 py-2.5 font-medium text-ink">
                        <span>{tier}</span>
                        {item.is_shared && (
                          <span className="ml-2 text-[10px] font-medium text-amber-warn">
                            (Shared)
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-2.5 text-ink-secondary">
                        {item.technology || "Unspecified"}
                      </td>
                      <td className="px-4 py-2.5 font-mono text-[11px] text-ink-secondary">
                        {item.resource_id ?? "—"}
                      </td>
                      <td className="px-4 py-2.5">
                        <span className="inline-flex items-center gap-1.5 text-ink-secondary">
                          <span
                            className={`h-1.5 w-1.5 rounded-full ${
                              isConfirmed ? "bg-emerald-save" : "bg-amber-warn"
                            }`}
                          />
                          {item.validation_status}
                        </span>
                      </td>
                      <td className="px-4 py-2.5 font-mono text-[11px] text-ink-muted">
                        {item.rule_id}
                      </td>
                      <td className="px-4 py-2.5 font-mono text-[11px] text-ink-muted">
                        {item.evidence_source}: {item.evidence_reference}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
