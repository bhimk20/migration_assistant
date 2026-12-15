import { AlertCircle, ArrowRight, CheckCircle2, FileCode2, Loader2 } from "lucide-react";
import { CollapsibleSection } from "@/shared/ui/CollapsibleSection";
import type {
  ApplicationBomResponse,
  NeutralRegion,
} from "../../types";

export interface LinkedArchitectureSummary {
  id: string;
  name: string;
  region: string;
  environment: string;
  component_count: number;
  updated_at: string;
}

export interface BomPanelProps {
  data?: ApplicationBomResponse;
  includeRetired: boolean;
  region: NeutralRegion;
  isLoading: boolean;
  isOpeningSpec: boolean;
  error?: Error | null;
  specError?: string | null;
  savedArchitecture?: LinkedArchitectureSummary | null;
  onToggleIncludeRetired: (include: boolean) => void;
  onRegionChange: (region: NeutralRegion) => void;
  onOpenInEstimator: () => void;
  onEditArchitectureJson?: () => void;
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
    return (
      <span className="inline-flex items-center rounded-md border border-amber-warn/25 bg-amber-tint px-1.5 py-0.5 text-xs font-medium text-amber-warn">
        Unresolved
      </span>
    );
  }
  return <span className="font-mono text-xs tabular-nums text-ink">{value}</span>;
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

export function BomPanel({
  data,
  includeRetired,
  region,
  isLoading,
  isOpeningSpec,
  error,
  specError,
  savedArchitecture = null,
  onToggleIncludeRetired,
  onRegionChange,
  onOpenInEstimator,
  onEditArchitectureJson,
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
      <div
        role="alert"
        className="rounded-lg border border-[#fecdd3] bg-[#fff1f2] p-4 flex items-start gap-2.5 text-xs"
      >
        <AlertCircle className="h-4 w-4 text-crimson shrink-0 mt-0.5" aria-hidden="true" />
        <div>
          <p className="font-semibold text-crimson">Failed to load Cost BOM</p>
          <p className="text-ink-secondary mt-0.5">{error.message}</p>
        </div>
      </div>
    );
  }

  if (!data) return null;

  return (
    <div className="space-y-5">
      {/* Action bar */}
      <div className="rounded-lg border border-border bg-surface px-4 py-3 flex flex-wrap items-center justify-between gap-3">
        <label className="inline-flex items-center gap-2 text-xs text-ink-secondary cursor-pointer select-none">
          <input
            type="checkbox"
            checked={includeRetired}
            onChange={(e) => onToggleIncludeRetired(e.target.checked)}
            className="rounded border-border accent-cobalt focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cobalt"
          />
          <span>Include retired servers</span>
        </label>

        <div className="flex flex-wrap items-center gap-2">
          <label htmlFor="bom-region" className="text-xs font-medium text-ink-muted">
            Target region
          </label>
          <select
            id="bom-region"
            value={region}
            onChange={(e) => onRegionChange(e.target.value as NeutralRegion)}
            className="min-h-8 py-1 rounded-md border border-border bg-canvas px-2.5 text-xs text-ink focus:border-cobalt focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-cobalt transition-colors"
          >
            {REGION_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>

          {onEditArchitectureJson && (
            <button
              type="button"
              onClick={onEditArchitectureJson}
              className="min-h-8 px-3 py-1 rounded-md border border-border bg-surface hover:bg-canvas text-xs font-medium text-ink inline-flex items-center gap-1.5 transition-colors focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-cobalt"
            >
              <FileCode2 className="h-3.5 w-3.5 text-cobalt" aria-hidden="true" />
              <span>
                {savedArchitecture ? "Edit Architecture JSON" : "Add Architecture JSON"}
              </span>
            </button>
          )}

          <button
            type="button"
            onClick={onOpenInEstimator}
            disabled={isOpeningSpec}
            className="min-h-8 px-3.5 py-1 rounded-md bg-cobalt hover:bg-cobalt-hover text-white text-xs font-semibold inline-flex items-center gap-1.5 shadow-2xs transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cobalt disabled:opacity-50"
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

      {/* Saved Cloud Architecture banner */}
      {savedArchitecture && (
        <div className="rounded-lg border border-emerald-save/25 bg-emerald-tint/60 px-4 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-start gap-2.5 min-w-0">
            <CheckCircle2
              className="h-4 w-4 text-emerald-save shrink-0 mt-0.5"
              aria-hidden="true"
            />
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs font-semibold text-ink">
                  Saved Cloud Architecture: {savedArchitecture.name}
                </span>
                <span className="rounded-md border border-emerald-save/25 bg-surface px-1.5 py-0.5 font-mono text-[11px] text-emerald-save">
                  {savedArchitecture.component_count} components · {savedArchitecture.region} ·{" "}
                  {savedArchitecture.environment}
                </span>
              </div>
              <p className="text-[11px] text-ink-secondary mt-0.5">
                Persisted in SQLite for <span className="font-mono">{data.application_id}</span> —
                preserved even when Excel files are re-uploaded and re-ingested.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            {onEditArchitectureJson && (
              <button
                type="button"
                onClick={onEditArchitectureJson}
                className="min-h-7 px-2.5 py-1 rounded-md border border-border bg-surface hover:bg-canvas text-xs font-medium text-ink transition-colors"
              >
                Edit JSON
              </button>
            )}
            <button
              type="button"
              onClick={onOpenInEstimator}
              disabled={isOpeningSpec}
              className="min-h-7 px-2.5 py-1 rounded-md bg-cobalt hover:bg-cobalt-hover text-white text-xs font-semibold transition-colors disabled:opacity-50"
            >
              Open Saved Architecture
            </button>
          </div>
        </div>
      )}

      {specError && (
        <div
          role="alert"
          className="rounded-lg border border-[#fecdd3] bg-[#fff1f2] px-4 py-2.5 flex items-start gap-2 text-xs text-crimson"
        >
          <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" aria-hidden="true" />
          <span>{specError}</span>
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
          <div className="divide-y divide-amber-warn/15 text-[13px]">
            {data.unresolved_sizing.map((item) => (
              <div
                key={item.resource_id}
                className="py-2 flex items-baseline justify-between gap-4"
              >
                <div>
                  <span className="font-mono text-xs font-medium text-ink">
                    {item.hostname}
                  </span>
                  <span className="text-ink-secondary ml-2">
                    Missing: {item.missing_fields.join(", ")}
                  </span>
                </div>
                <span className="text-xs text-ink-muted">{item.reason}</span>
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
            <table className="w-full text-left border-collapse">
              <thead className="bg-[#F7F8FA] text-xs font-medium text-ink-secondary border-b border-border">
                <tr>
                  <th scope="col" className="px-4 py-2.5 font-medium">
                    Hostname
                  </th>
                  <th scope="col" className="px-4 py-2.5 font-medium">
                    Component
                  </th>
                  <th scope="col" className="px-4 py-2.5 text-right font-medium">
                    vCPU
                  </th>
                  <th scope="col" className="px-4 py-2.5 text-right font-medium">
                    RAM (GB)
                  </th>
                  <th scope="col" className="px-4 py-2.5 text-right font-medium">
                    Disk (GB)
                  </th>
                  <th scope="col" className="px-4 py-2.5 font-medium">
                    Status
                  </th>
                  <th scope="col" className="px-4 py-2.5 font-medium">
                    Sizing Sources
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/70 text-[13px]">
                {data.dedicated_resources.map((item) => (
                  <tr
                    key={item.resource_id}
                    className="transition-colors hover:bg-canvas/70"
                  >
                    <td className="px-4 py-3 font-mono text-xs font-medium text-ink">
                      {item.hostname}
                    </td>
                    <td className="px-4 py-3 text-ink-secondary">
                      {[item.component_type, item.technology].filter(Boolean).join(" · ") || "—"}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <SizingValue value={item.cpu} />
                    </td>
                    <td className="px-4 py-3 text-right">
                      <SizingValue value={item.ram_gb} />
                    </td>
                    <td className="px-4 py-3 text-right">
                      <SizingValue value={item.disk_gb} />
                    </td>
                    <td className="px-4 py-3 text-ink-secondary">{item.status}</td>
                    <td className="px-4 py-3 font-mono text-xs text-ink-muted">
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
            <table className="w-full text-left border-collapse">
              <thead className="bg-[#F7F8FA] text-xs font-medium text-ink-secondary border-b border-border">
                <tr>
                  <th scope="col" className="px-4 py-2.5 font-medium">
                    Hostname
                  </th>
                  <th scope="col" className="px-4 py-2.5 text-right font-medium">
                    Share
                  </th>
                  <th scope="col" className="px-4 py-2.5 font-medium">
                    Allocation Flag
                  </th>
                  <th scope="col" className="px-4 py-2.5 text-right font-medium">
                    Alloc. vCPU
                  </th>
                  <th scope="col" className="px-4 py-2.5 text-right font-medium">
                    Alloc. RAM (GB)
                  </th>
                  <th scope="col" className="px-4 py-2.5 text-right font-medium">
                    Alloc. Disk (GB)
                  </th>
                  <th scope="col" className="px-4 py-2.5 font-medium">
                    Sizing Sources
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/70 text-[13px]">
                {data.shared_resources.map((item) => (
                  <tr
                    key={item.resource_id}
                    className="transition-colors hover:bg-canvas/70"
                  >
                    <td className="px-4 py-3 font-mono text-xs font-medium text-ink">
                      {item.hostname}
                    </td>
                    <td className="px-4 py-3 text-right font-mono text-xs tabular-nums text-ink-secondary">
                      {item.distinct_app_count ? `1/${item.distinct_app_count}` : item.allocation_share ?? "—"}
                    </td>
                    <td className="px-4 py-3">
                      <span className="inline-flex items-center rounded-md border border-amber-warn/25 bg-amber-tint px-2 py-0.5 font-mono text-xs font-medium text-amber-warn">
                        {item.allocation_flag ?? "shared_allocation"}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <SizingValue value={item.allocated_cpu} />
                    </td>
                    <td className="px-4 py-3 text-right">
                      <SizingValue value={item.allocated_ram_gb} />
                    </td>
                    <td className="px-4 py-3 text-right">
                      <SizingValue value={item.allocated_disk_gb} />
                    </td>
                    <td className="px-4 py-3 font-mono text-xs text-ink-muted">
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
