import { AlertCircle, ArrowRight, Loader2 } from "lucide-react";
import { CollapsibleSection } from "@/shared/ui/CollapsibleSection";
import type {
  ApplicationBomResponse,
  BomResourceItem,
  NeutralRegion,
} from "../../types";

export interface BomPanelProps {
  data?: ApplicationBomResponse;
  includeRetired: boolean;
  region: NeutralRegion;
  isLoading: boolean;
  isOpeningSpec: boolean;
  error?: Error | null;
  specError?: string | null;
  onToggleIncludeRetired: (include: boolean) => void;
  onRegionChange: (region: NeutralRegion) => void;
  onOpenInEstimator: () => void;
}

const REGION_OPTIONS: { value: NeutralRegion; label: string }[] = [
  { value: "ca-central", label: "Canada Central (ca-central)" },
  { value: "ca-east", label: "Canada East (ca-east)" },
  { value: "us-east", label: "US East (us-east)" },
  { value: "us-west", label: "US West (us-west)" },
  { value: "eu-west", label: "EU West (eu-west)" },
  { value: "eu-central", label: "EU Central (eu-central)" },
  { value: "ap-south", label: "AP South (ap-south)" },
  { value: "ap-southeast", label: "AP Southeast (ap-southeast)" },
];

function SizingValue({ value }: { value: number | null | undefined }) {
  if (value === null || value === undefined) {
    return <span className="text-amber-warn font-medium">Unresolved</span>;
  }
  return <span className="font-mono tabular-nums text-ink">{value}</span>;
}

function summarizeEvidence(evidence: Record<string, unknown>): string {
  const sources = new Set<string>();
  for (const val of Object.values(evidence ?? {})) {
    if (val && typeof val === "object" && "source" in val) {
      const s = (val as { source?: unknown }).source;
      if (typeof s === "string" && s) sources.add(s);
    }
  }
  if (sources.size > 0) return Array.from(sources).join(", ");
  const keys = Object.keys(evidence ?? {});
  return keys.length > 0 ? keys.slice(0, 3).join(", ") : "—";
}

function hasPriceableResource(items: BomResourceItem[]): boolean {
  return items.some(
    (item) =>
      (item.cpu !== null && item.ram_gb !== null) ||
      (item.allocated_cpu != null && item.allocated_ram_gb != null),
  );
}

export function BomPanel({
  data,
  includeRetired,
  region,
  isLoading,
  isOpeningSpec,
  error,
  specError,
  onToggleIncludeRetired,
  onRegionChange,
  onOpenInEstimator,
}: BomPanelProps) {
  if (isLoading) {
    return (
      <div className="flex items-center justify-center gap-2 py-16 text-xs text-ink-muted">
        <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
        <span>Building bill of materials…</span>
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded border border-crimson/30 bg-crimson/5 p-4 flex items-start gap-2.5 text-xs">
        <AlertCircle className="h-4 w-4 text-crimson shrink-0 mt-0.5" aria-hidden="true" />
        <div>
          <p className="font-semibold text-crimson">Failed to load Cost BOM</p>
          <p className="text-ink-secondary mt-0.5">{error.message}</p>
        </div>
      </div>
    );
  }

  if (!data) return null;

  const canOpenEstimator =
    hasPriceableResource(data.dedicated_resources) ||
    hasPriceableResource(data.shared_resources);

  return (
    <div className="space-y-5">
      {/* Action bar */}
      <div className="rounded border border-border bg-surface px-4 py-3 flex flex-wrap items-center justify-between gap-3">
        <label className="inline-flex items-center gap-2 text-xs text-ink-secondary cursor-pointer select-none">
          <input
            type="checkbox"
            checked={includeRetired}
            onChange={(e) => onToggleIncludeRetired(e.target.checked)}
            className="rounded border-border text-cobalt focus:ring-cobalt"
          />
          <span>Include retired servers</span>
        </label>

        <div className="flex items-center gap-2">
          <label htmlFor="bom-region" className="text-xs text-ink-muted">
            Target region
          </label>
          <select
            id="bom-region"
            value={region}
            onChange={(e) => onRegionChange(e.target.value as NeutralRegion)}
            className="h-8 rounded border border-border bg-canvas px-2.5 text-xs text-ink focus:border-cobalt focus:outline-none"
          >
            {REGION_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>

          <button
            type="button"
            onClick={onOpenInEstimator}
            disabled={!canOpenEstimator || isOpeningSpec}
            className="h-8 px-3.5 rounded bg-cobalt hover:bg-cobalt-hover text-white text-xs font-medium inline-flex items-center gap-1.5 disabled:opacity-50"
          >
            {isOpeningSpec ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
            ) : (
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            <span>Open in Cost Estimator</span>
          </button>
        </div>
      </div>

      {specError && (
        <div className="rounded border border-crimson/30 bg-crimson/5 px-4 py-2.5 text-xs text-crimson">
          {specError}
        </div>
      )}

      {/* Unresolved sizing warning */}
      {data.unresolved_sizing.length > 0 && (
        <CollapsibleSection
          variant="card"
          tone="warning"
          title={`Unresolved Sizing (${data.unresolved_sizing.length})`}
          subtitle="Missing values are never substituted with zero"
          defaultOpen
          contentClassName="px-4 py-2"
        >
          <div className="divide-y divide-amber-warn/15 text-xs">
            {data.unresolved_sizing.map((item) => (
              <div
                key={item.resource_id}
                className="py-1.5 flex items-baseline justify-between gap-4"
              >
                <div>
                  <span className="font-mono font-medium text-ink">{item.hostname}</span>
                  <span className="text-ink-secondary ml-2">
                    Missing: {item.missing_fields.join(", ")}
                  </span>
                </div>
                <span className="text-[11px] text-ink-muted">{item.reason}</span>
              </div>
            ))}
          </div>
        </CollapsibleSection>
      )}

      {/* Dedicated Resources */}
      <CollapsibleSection
        variant="card"
        title="Dedicated Resources"
        count={data.dedicated_resources.length}
        defaultOpen
      >
        {data.dedicated_resources.length === 0 ? (
          <p className="px-4 py-6 text-xs text-ink-muted">No dedicated servers.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-canvas text-[11px] font-medium text-ink-muted border-b border-border">
                <tr>
                  <th className="px-4 py-2">Hostname</th>
                  <th className="px-4 py-2">Component</th>
                  <th className="px-4 py-2 text-right">vCPU</th>
                  <th className="px-4 py-2 text-right">RAM (GB)</th>
                  <th className="px-4 py-2 text-right">Disk (GB)</th>
                  <th className="px-4 py-2">Status</th>
                  <th className="px-4 py-2">Sizing Sources</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/60">
                {data.dedicated_resources.map((item) => (
                  <tr key={item.resource_id} className="hover:bg-canvas/60">
                    <td className="px-4 py-2.5 font-mono font-medium text-ink">
                      {item.hostname}
                    </td>
                    <td className="px-4 py-2.5 text-ink-secondary">
                      {[item.component_type, item.technology].filter(Boolean).join(" · ") || "—"}
                    </td>
                    <td className="px-4 py-2.5 text-right">
                      <SizingValue value={item.cpu} />
                    </td>
                    <td className="px-4 py-2.5 text-right">
                      <SizingValue value={item.ram_gb} />
                    </td>
                    <td className="px-4 py-2.5 text-right">
                      <SizingValue value={item.disk_gb} />
                    </td>
                    <td className="px-4 py-2.5 text-ink-secondary">{item.status}</td>
                    <td className="px-4 py-2.5 font-mono text-[11px] text-ink-muted">
                      {summarizeEvidence(item.source_evidence)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </CollapsibleSection>

      {/* Shared Resources (1/N) */}
      <CollapsibleSection
        variant="card"
        title="Shared Resources (1/N Estimated Allocation)"
        subtitle={
          <>
            Allocated proportionally across distinct current applications and flagged{" "}
            <span className="font-mono">shared_allocation</span>.
          </>
        }
        count={data.shared_resources.length}
        defaultOpen
      >
        {data.shared_resources.length === 0 ? (
          <p className="px-4 py-6 text-xs text-ink-muted">
            No shared infrastructure allocated to this application.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-canvas text-[11px] font-medium text-ink-muted border-b border-border">
                <tr>
                  <th className="px-4 py-2">Hostname</th>
                  <th className="px-4 py-2 text-right">Share</th>
                  <th className="px-4 py-2">Allocation Flag</th>
                  <th className="px-4 py-2 text-right">Alloc. vCPU</th>
                  <th className="px-4 py-2 text-right">Alloc. RAM (GB)</th>
                  <th className="px-4 py-2 text-right">Alloc. Disk (GB)</th>
                  <th className="px-4 py-2">Sizing Sources</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/60">
                {data.shared_resources.map((item) => (
                  <tr key={item.resource_id} className="hover:bg-canvas/60">
                    <td className="px-4 py-2.5 font-mono font-medium text-ink">
                      {item.hostname}
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums text-ink-secondary">
                      {item.distinct_app_count ? `1/${item.distinct_app_count}` : item.allocation_share ?? "—"}
                    </td>
                    <td className="px-4 py-2.5 font-mono text-[11px] text-amber-warn">
                      {item.allocation_flag ?? "shared_allocation"}
                    </td>
                    <td className="px-4 py-2.5 text-right">
                      <SizingValue value={item.allocated_cpu} />
                    </td>
                    <td className="px-4 py-2.5 text-right">
                      <SizingValue value={item.allocated_ram_gb} />
                    </td>
                    <td className="px-4 py-2.5 text-right">
                      <SizingValue value={item.allocated_disk_gb} />
                    </td>
                    <td className="px-4 py-2.5 font-mono text-[11px] text-ink-muted">
                      {summarizeEvidence(item.source_evidence)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </CollapsibleSection>

      {/* Compact metadata footer */}
      <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-ink-muted px-1">
        <span>
          Sizing precedence:{" "}
          <span className="font-mono">{data.sizing_precedence.join(" → ")}</span>
        </span>
        <span>
          Accepted migration groups: {data.accepted_migration_groups.length} (proposed groups
          excluded until architect approval)
        </span>
      </div>
    </div>
  );
}
