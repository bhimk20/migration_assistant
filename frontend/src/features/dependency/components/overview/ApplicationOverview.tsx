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
      <div
        role="alert"
        className="rounded-lg border border-[#fecdd3] bg-[#fff1f2] p-4 flex items-start gap-2.5 text-xs"
      >
        <AlertCircle className="h-4 w-4 text-crimson shrink-0 mt-0.5" aria-hidden="true" />
        <div>
          <p className="font-semibold text-crimson">Failed to load overview</p>
          <p className="text-ink-secondary mt-0.5">{error.message}</p>
        </div>
      </div>
    );
  }

  if (!data) return null;

  const { services, servers_current, unresolved } = data;

  return (
    <div className="space-y-6">
      {/* Unified hairline-divided KPI metric bar */}
      <div className="rounded-lg border border-border bg-surface grid grid-cols-1 sm:grid-cols-3 divide-y sm:divide-y-0 sm:divide-x divide-border overflow-hidden">
        <div className="px-5 py-4">
          <div className="text-xs font-medium text-ink-muted">Business Services</div>
          <div className="mt-1 font-mono text-[26px] font-semibold tracking-tight text-ink tabular-nums leading-tight">
            {services.length}
          </div>
        </div>
        <div className="px-5 py-4">
          <div className="text-xs font-medium text-ink-muted">Operational Servers</div>
          <div className="mt-1 font-mono text-[26px] font-semibold tracking-tight text-emerald-save tabular-nums leading-tight">
            {servers_current.length}
          </div>
        </div>
        <div className="px-5 py-4">
          <div className="text-xs font-medium text-ink-muted">Unresolved Refs</div>
          <div
            className={`mt-1 font-mono text-[26px] font-semibold tracking-tight tabular-nums leading-tight ${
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
          <div className="divide-y divide-amber-warn/15 text-[13px]">
            {unresolved.map((item, idx) => (
              <div
                key={`${item.raw_reference}-${idx}`}
                className="py-2 flex items-baseline justify-between gap-4"
              >
                <div>
                  <span className="font-mono text-xs font-medium text-ink">
                    {item.raw_reference}
                  </span>
                  <span className="text-ink-secondary ml-2">{item.reason}</span>
                </div>
                <span className="font-mono text-xs text-ink-muted shrink-0">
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
            <table className="w-full text-left border-collapse">
              <thead className="bg-[#F7F8FA] text-xs font-medium text-ink-secondary border-b border-border">
                <tr>
                  <th scope="col" className="px-4 py-2.5 font-medium">
                    Service ID
                  </th>
                  <th scope="col" className="px-4 py-2.5 font-medium">
                    Service Name
                  </th>
                  <th scope="col" className="px-4 py-2.5 font-medium">
                    Relationship
                  </th>
                  <th scope="col" className="px-4 py-2.5 font-medium">
                    Status
                  </th>
                  <th scope="col" className="px-4 py-2.5 font-medium">
                    Evidence
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/70 text-[13px]">
                {services.map((svc) => {
                  const statusNorm = (svc.validation_status ?? "").trim().toLowerCase();
                  const isConfirmed =
                    statusNorm === "confirmed" ||
                    statusNorm === "matched" ||
                    statusNorm === "validated";
                  return (
                    <tr
                      key={svc.service_id}
                      className="transition-colors hover:bg-canvas/70"
                    >
                      <td className="px-4 py-3 font-mono text-xs text-ink">
                        {svc.service_id}
                      </td>
                      <td className="px-4 py-3 font-medium text-ink">
                        {svc.service_name}
                      </td>
                      <td className="px-4 py-3 text-ink-secondary">
                        {svc.rel_type_raw || svc.rel_type}
                      </td>
                      <td className="px-4 py-3">
                        <span
                          className={`inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 text-xs font-medium ${
                            isConfirmed
                              ? "border-emerald-save/25 bg-emerald-tint text-emerald-save"
                              : "border-border/80 bg-surface-subtle text-ink-secondary"
                          }`}
                        >
                          <span
                            className={`h-1.5 w-1.5 rounded-full ${
                              isConfirmed ? "bg-emerald-save" : "bg-amber-warn"
                            }`}
                            aria-hidden="true"
                          />
                          {svc.validation_status}
                        </span>
                      </td>
                      <td className="px-4 py-3 font-mono text-xs text-ink-muted">
                        {svc.evidence_reference}
                      </td>
                    </tr>
                  );
                })}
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
            <table className="w-full text-left border-collapse">
              <thead className="bg-[#F7F8FA] text-xs font-medium text-ink-secondary border-b border-border">
                <tr>
                  <th scope="col" className="px-4 py-2.5 font-medium">
                    Hostname
                  </th>
                  <th scope="col" className="px-4 py-2.5 font-medium">
                    IP Address
                  </th>
                  <th scope="col" className="px-4 py-2.5 font-medium">
                    Operating System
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
                    Evidence
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/70 text-[13px]">
                {servers_current.map((srv) => (
                  <tr
                    key={srv.resource_id}
                    className="transition-colors hover:bg-canvas/70"
                  >
                    <td className="px-4 py-3">
                      <div className="font-mono text-xs font-medium text-ink">
                        {srv.hostname}
                      </div>
                      {srv.fqdn && (
                        <div className="font-mono text-[11px] text-ink-muted">
                          {srv.fqdn}
                        </div>
                      )}
                    </td>
                    <td className="px-4 py-3 font-mono text-xs text-ink-secondary">
                      {srv.ip_address ?? "—"}
                    </td>
                    <td className="px-4 py-3 text-ink-secondary max-w-[240px] truncate">
                      {srv.os || "—"}
                    </td>
                    <td className="px-4 py-3 text-right font-mono text-xs tabular-nums text-ink">
                      {srv.cpu ?? "—"}
                    </td>
                    <td className="px-4 py-3 text-right font-mono text-xs tabular-nums text-ink">
                      {srv.ram_gb ?? "—"}
                    </td>
                    <td className="px-4 py-3 text-right font-mono text-xs tabular-nums text-ink">
                      {srv.disk_gb ?? "—"}
                    </td>
                    <td className="px-4 py-3 font-mono text-xs text-ink-muted">
                      {srv.evidence_reference ?? "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </CollapsibleSection>
    </div>
  );
}
