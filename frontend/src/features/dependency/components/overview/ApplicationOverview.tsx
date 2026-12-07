import { AlertCircle, Loader2 } from "lucide-react";
import { CollapsibleSection } from "@/shared/ui/CollapsibleSection";
import type { ApplicationResolutionResponse } from "@/features/dependency/types";

export interface ApplicationOverviewProps {
  data?: ApplicationResolutionResponse;
  isLoading: boolean;
  error?: Error | null;
}

export function ApplicationOverview({
  data,
  isLoading,
  error,
}: ApplicationOverviewProps) {

  if (isLoading) {
    return (
      <div className="flex items-center justify-center gap-2 py-16 text-xs text-ink-muted">
        <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
        <span>Loading application inventory…</span>
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded border border-crimson/30 bg-crimson/5 p-4 flex items-start gap-2.5 text-xs">
        <AlertCircle className="h-4 w-4 text-crimson shrink-0 mt-0.5" aria-hidden="true" />
        <div>
          <p className="font-semibold text-crimson">Failed to load overview</p>
          <p className="text-ink-secondary mt-0.5">{error.message}</p>
        </div>
      </div>
    );
  }

  if (!data) return null;

  const { services, servers_current, servers_retired, unresolved } = data;

  return (
    <div className="space-y-6">
      {/* Compact KPI strip */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <div className="rounded border border-border bg-surface px-4 py-3">
          <div className="text-[11px] font-medium text-ink-muted">Business Services</div>
          <div className="text-xl font-semibold text-ink tabular-nums mt-0.5">
            {services.length}
          </div>
        </div>
        <div className="rounded border border-border bg-surface px-4 py-3">
          <div className="text-[11px] font-medium text-ink-muted">Operational Servers</div>
          <div className="text-xl font-semibold text-emerald-save tabular-nums mt-0.5">
            {servers_current.length}
          </div>
        </div>
        <div className="rounded border border-border bg-surface px-4 py-3">
          <div className="text-[11px] font-medium text-ink-muted">Retired History</div>
          <div className="text-xl font-semibold text-ink-secondary tabular-nums mt-0.5">
            {servers_retired.length}
          </div>
        </div>
        <div className="rounded border border-border bg-surface px-4 py-3">
          <div className="text-[11px] font-medium text-ink-muted">Unresolved Refs</div>
          <div
            className={`text-xl font-semibold tabular-nums mt-0.5 ${
              unresolved.length > 0 ? "text-amber-warn" : "text-ink-secondary"
            }`}
          >
            {unresolved.length}
          </div>
        </div>
      </div>

      {/* Unresolved References alert */}
      {unresolved.length > 0 && (
        <CollapsibleSection
          variant="card"
          tone="warning"
          title={`Unresolved References (${unresolved.length})`}
          defaultOpen
          contentClassName="px-4 py-2"
        >
          <div className="divide-y divide-amber-warn/15 text-xs">
            {unresolved.map((item, idx) => (
              <div
                key={`${item.raw_reference}-${idx}`}
                className="py-1.5 flex items-baseline justify-between gap-4"
              >
                <div>
                  <span className="font-mono font-medium text-ink">{item.raw_reference}</span>
                  <span className="text-ink-secondary ml-2">{item.reason}</span>
                </div>
                <span className="font-mono text-[11px] text-ink-muted shrink-0">
                  {item.evidence_reference}
                </span>
              </div>
            ))}
          </div>
        </CollapsibleSection>
      )}

      {/* Business Services */}
      <CollapsibleSection
        variant="card"
        title="Linked Business Services"
        count={services.length}
        defaultOpen
      >
        {services.length === 0 ? (
          <p className="px-4 py-6 text-xs text-ink-muted">No business services linked.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-canvas text-[11px] font-medium text-ink-muted border-b border-border">
                <tr>
                  <th className="px-4 py-2">Service ID</th>
                  <th className="px-4 py-2">Service Name</th>
                  <th className="px-4 py-2">Relationship</th>
                  <th className="px-4 py-2">Status</th>
                  <th className="px-4 py-2">Evidence</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/60">
                {services.map((svc) => (
                  <tr key={svc.service_id} className="hover:bg-canvas/60">
                    <td className="px-4 py-2.5 font-mono text-ink">{svc.service_id}</td>
                    <td className="px-4 py-2.5 font-medium text-ink">{svc.service_name}</td>
                    <td className="px-4 py-2.5 text-ink-secondary">
                      {svc.rel_type_raw || svc.rel_type}
                    </td>
                    <td className="px-4 py-2.5">
                      <span className="inline-flex items-center gap-1.5 text-ink-secondary">
                        <span className="h-1.5 w-1.5 rounded-full bg-emerald-save" />
                        {svc.validation_status}
                      </span>
                    </td>
                    <td className="px-4 py-2.5 font-mono text-[11px] text-ink-muted">
                      {svc.evidence_reference}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </CollapsibleSection>

      {/* Current Operational Servers */}
      <CollapsibleSection
        variant="card"
        title="Current Operational Servers"
        count={servers_current.length}
        defaultOpen
      >
        {servers_current.length === 0 ? (
          <p className="px-4 py-6 text-xs text-ink-muted">
            No operational servers currently linked.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-canvas text-[11px] font-medium text-ink-muted border-b border-border">
                <tr>
                  <th className="px-4 py-2">Hostname</th>
                  <th className="px-4 py-2">IP Address</th>
                  <th className="px-4 py-2">Operating System</th>
                  <th className="px-4 py-2 text-right">vCPU</th>
                  <th className="px-4 py-2 text-right">RAM (GB)</th>
                  <th className="px-4 py-2 text-right">Disk (GB)</th>
                  <th className="px-4 py-2">Match</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/60">
                {servers_current.map((srv) => (
                  <tr key={srv.resource_id} className="hover:bg-canvas/60">
                    <td className="px-4 py-2.5">
                      <div className="font-mono font-medium text-ink">{srv.hostname}</div>
                      {srv.fqdn && (
                        <div className="font-mono text-[11px] text-ink-muted">{srv.fqdn}</div>
                      )}
                    </td>
                    <td className="px-4 py-2.5 font-mono text-ink-secondary">
                      {srv.ip_address ?? "—"}
                    </td>
                    <td className="px-4 py-2.5 text-ink-secondary max-w-[240px] truncate">
                      {srv.os || "—"}
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums text-ink">
                      {srv.cpu ?? "—"}
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums text-ink">
                      {srv.ram_gb ?? "—"}
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono tabular-nums text-ink">
                      {srv.disk_gb ?? "—"}
                    </td>
                    <td className="px-4 py-2.5 text-[11px] text-ink-muted">
                      {srv.match_method} ({srv.confidence})
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </CollapsibleSection>

      {/* Retired / Decommissioned History (collapsed by default) */}
      <CollapsibleSection
        variant="card"
        title={`Retired / Decommissioned History (${servers_retired.length})`}
        subtitle="Excluded from current inventory and BOM"
        defaultOpen={false}
      >
        <div className="overflow-x-auto">
          {servers_retired.length === 0 ? (
            <p className="px-4 py-4 text-xs text-ink-muted">No retired servers recorded.</p>
          ) : (
            <table className="w-full text-left text-xs">
              <thead className="bg-canvas text-[11px] font-medium text-ink-muted border-b border-border">
                <tr>
                  <th className="px-4 py-2">Hostname</th>
                  <th className="px-4 py-2">Status</th>
                  <th className="px-4 py-2">IP Address</th>
                  <th className="px-4 py-2">Operating System</th>
                  <th className="px-4 py-2">Evidence</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/60 text-ink-secondary">
                {servers_retired.map((srv) => (
                  <tr key={srv.resource_id}>
                    <td className="px-4 py-2.5 font-mono">{srv.hostname}</td>
                    <td className="px-4 py-2.5">{srv.status}</td>
                    <td className="px-4 py-2.5 font-mono">{srv.ip_address ?? "—"}</td>
                    <td className="px-4 py-2.5">{srv.os || "—"}</td>
                    <td className="px-4 py-2.5 font-mono text-[11px] text-ink-muted">
                      {srv.evidence_reference ?? "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </CollapsibleSection>
    </div>
  );
}
