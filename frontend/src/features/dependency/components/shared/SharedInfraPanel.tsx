import {
  AlertTriangle,
  Archive,
  GitBranch,
  Layers,
  Network,
  Server,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import { CollapsibleSection } from "@/shared/ui/CollapsibleSection";
import type {
  ApplicationSharedResponse,
  RetiredSharedHistoryItem,
  SharedPeerAssociation,
  SharedResourceItem,
} from "../../types";

export interface SharedInfraPanelProps {
  data?: ApplicationSharedResponse;
  isLoading: boolean;
  error?: Error | null;
}

function IdentityStatusBadge({ status }: { status: string }) {
  const normalized = status.trim().toLowerCase();
  const isMatched = normalized === "matched";

  return (
    <span
      className={
        isMatched
          ? "inline-flex items-center gap-1 rounded-md border border-emerald-save/25 bg-emerald-tint px-2 py-0.5 text-xs font-medium text-emerald-save"
          : "inline-flex items-center gap-1 rounded-md border border-amber-warn/25 bg-amber-tint px-2 py-0.5 text-xs font-medium text-amber-warn"
      }
    >
      {isMatched ? (
        <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
      ) : (
        <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
      )}
      {status}
    </span>
  );
}

function ValidationStatusBadge({ status }: { status: string }) {
  const normalized = status.trim().toLowerCase();
  const isConfirmed = normalized === "confirmed" || normalized === "matched";

  return (
    <span
      className={
        isConfirmed
          ? "inline-flex items-center rounded-md border border-emerald-save/25 bg-emerald-tint px-2 py-0.5 text-xs font-medium text-emerald-save"
          : "inline-flex items-center rounded-md border border-amber-warn/25 bg-amber-tint px-2 py-0.5 text-xs font-medium text-amber-warn"
      }
    >
      {status}
    </span>
  );
}

function PathBreadcrumbs({ path }: { path: string[] }) {
  if (!path || path.length === 0) {
    return <span className="text-xs text-ink-muted">—</span>;
  }

  return (
    <div
      className="flex flex-wrap items-center gap-1"
      aria-label={path.join(" → ")}
    >
      {path.map((segment, idx) => (
        <span key={`${segment}-${idx}`} className="inline-flex items-center gap-1">
          <span className="inline-flex items-center rounded-md border border-border bg-surface-subtle px-2 py-0.5 font-mono text-xs text-ink">
            {segment}
          </span>
          {idx < path.length - 1 && (
            <span className="text-xs text-ink-muted" aria-hidden="true">
              →
            </span>
          )}
        </span>
      ))}
    </div>
  );
}

function PeerRow({ peer }: { peer: SharedPeerAssociation }) {
  return (
    <div className="rounded-lg border border-border bg-canvas p-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-[13px] font-semibold text-ink">
              {peer.peer_app_name}
            </span>
            <span className="rounded-md border border-border/80 bg-surface px-1.5 py-0.5 font-mono text-xs text-ink-secondary">
              {peer.peer_app_id}
            </span>
            <span className="inline-flex items-center gap-1 rounded-md border border-amber-warn/25 bg-amber-tint px-2 py-0.5 text-xs font-medium text-amber-warn">
              <GitBranch className="h-3 w-3" aria-hidden="true" />
              {peer.relationship || "SHARED_INFRASTRUCTURE"}
            </span>
          </div>
        </div>
        <ValidationStatusBadge status={peer.validation_status} />
      </div>

      <div className="mt-2.5">
        <div className="mb-1 text-xs font-medium text-ink-muted">
          Association Path
        </div>
        <PathBreadcrumbs path={peer.path} />
      </div>

      <div className="mt-2.5 flex flex-wrap items-center gap-x-4 gap-y-1 border-t border-border/70 pt-2 text-xs text-ink-secondary">
        <span>
          <span className="text-ink-muted">Source:</span>{" "}
          <span className="font-medium text-ink">{peer.evidence_source}</span>
        </span>
        <span>
          <span className="text-ink-muted">Reference:</span>{" "}
          <span className="font-mono text-ink">{peer.evidence_reference}</span>
        </span>
      </div>
    </div>
  );
}

function SharedResourceCard({ resource }: { resource: SharedResourceItem }) {
  return (
    <article className="rounded-lg border border-border bg-surface p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <Server className="h-4 w-4 shrink-0 text-cobalt" aria-hidden="true" />
            <h3 className="text-base font-semibold text-ink">
              {resource.hostname}
            </h3>
            <span className="rounded-md border border-border/80 bg-surface-subtle px-2 py-0.5 font-mono text-xs text-ink-secondary">
              {resource.resource_id}
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-ink-secondary">
            <span>
              <span className="text-ink-muted">FQDN:</span>{" "}
              <span className="font-mono text-ink">
                {resource.fqdn || "—"}
              </span>
            </span>
            <span>
              <span className="text-ink-muted">IP:</span>{" "}
              <span className="font-mono tabular-nums text-ink">
                {resource.ip_address || "—"}
              </span>
            </span>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center gap-1 rounded-md border border-border bg-surface-subtle px-2.5 py-0.5 text-xs font-medium tabular-nums text-ink">
            <Layers className="h-3.5 w-3.5 text-ink-muted" aria-hidden="true" />
            {resource.distinct_app_count}{" "}
            {resource.distinct_app_count === 1 ? "app" : "apps"}
          </span>
          <IdentityStatusBadge status={resource.identity_status} />
        </div>
      </div>

      {(resource.environment || resource.support_group) && (
        <div className="mt-3 flex flex-wrap items-center gap-2">
          {resource.environment && (
            <span className="inline-flex items-center rounded-md border border-border bg-canvas px-2 py-0.5 text-xs text-ink-secondary">
              <span className="mr-1 text-ink-muted">Env:</span>
              <span className="font-medium text-ink">
                {resource.environment}
              </span>
            </span>
          )}
          {resource.support_group && (
            <span className="inline-flex items-center rounded-md border border-border bg-canvas px-2 py-0.5 text-xs text-ink-secondary">
              <span className="mr-1 text-ink-muted">Support:</span>
              <span className="font-medium text-ink">
                {resource.support_group}
              </span>
            </span>
          )}
        </div>
      )}

      <div className="mt-4 space-y-2">
        <div className="text-xs font-semibold text-ink-secondary">
          Peer Applications ({resource.peers.length})
        </div>
        <div className="space-y-2">
          {resource.peers.map((peer, idx) => (
            <PeerRow
              key={`${peer.peer_app_id}-${peer.evidence_reference}-${idx}`}
              peer={peer}
            />
          ))}
        </div>
      </div>
    </article>
  );
}

function RetiredHistoryRow({ item }: { item: RetiredSharedHistoryItem }) {
  const resourceLabel =
    item.hostname || item.resource_id || item.shared_resource_id || "Unknown";
  const resourceId = item.resource_id || item.shared_resource_id;

  return (
    <div className="rounded-lg border border-border bg-canvas p-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-[13px] font-semibold text-ink">{resourceLabel}</span>
          {resourceId && item.hostname && (
            <span className="rounded-md border border-border/80 bg-surface px-1.5 py-0.5 font-mono text-xs text-ink-secondary">
              {resourceId}
            </span>
          )}
          <span className="text-xs text-ink-muted">→</span>
          <span className="text-[13px] font-medium text-ink">
            {item.peer_app_name || item.peer_app_id}
          </span>
          <span className="rounded-md border border-border/80 bg-surface px-1.5 py-0.5 font-mono text-xs text-ink-secondary">
            {item.peer_app_id}
          </span>
          <span className="inline-flex items-center rounded-md border border-border/80 bg-surface-subtle px-2 py-0.5 text-xs font-medium text-ink-secondary">
            {item.relationship}
          </span>
        </div>
        <ValidationStatusBadge status={item.validation_status} />
      </div>

      <div className="mt-2">
        <PathBreadcrumbs path={item.path} />
      </div>

      <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-ink-secondary">
        <span>
          <span className="text-ink-muted">Source:</span>{" "}
          <span className="font-medium text-ink">{item.evidence_source}</span>
        </span>
        <span>
          <span className="text-ink-muted">Reference:</span>{" "}
          <span className="font-mono text-ink">{item.evidence_reference}</span>
        </span>
      </div>
    </div>
  );
}

export function SharedInfraPanel({
  data,
  isLoading,
  error,
}: SharedInfraPanelProps) {
  if (isLoading) {
    return (
      <div className="space-y-4" aria-busy="true" aria-label="Loading shared infrastructure">
        <div className="h-16 animate-pulse rounded-lg border border-border bg-surface-subtle" />
        <div className="h-44 animate-pulse rounded-lg border border-border bg-surface-subtle" />
        <div className="h-44 animate-pulse rounded-lg border border-border bg-surface-subtle" />
      </div>
    );
  }

  if (error) {
    return (
      <div
        role="alert"
        className="flex items-start gap-3 rounded-lg border border-[#fecdd3] bg-[#fff1f2] p-4 text-sm text-crimson"
      >
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
        <div>
          <p className="font-semibold">Failed to load shared infrastructure</p>
          <p className="mt-1 text-xs text-ink-secondary">{error.message}</p>
        </div>
      </div>
    );
  }

  if (!data) {
    return (
      <div className="rounded-lg border border-border bg-surface p-8 text-center text-sm text-ink-muted">
        Select an application to inspect shared infrastructure associations.
      </div>
    );
  }

  const hasSharedResources = data.shared_resources.length > 0;
  const hasRetiredHistory = data.retired_shared_history.length > 0;

  return (
    <div className="space-y-5">
      <div
        role="note"
        className="flex items-start gap-3 rounded-lg border border-amber-warn/30 bg-amber-tint px-4 py-3 text-sm text-amber-warn"
      >
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
        <div className="space-y-0.5">
          <p className="font-semibold">
            Association Only — Not a Confirmed Dependency
          </p>
          <p className="text-xs leading-relaxed text-ink">
            {data.validation_note ||
              "Shared infrastructure indicates co-hosted servers across applications. It is an association and NOT a confirmed application dependency."}
          </p>
        </div>
      </div>

      <CollapsibleSection
        variant="card"
        title="Current Shared Infrastructure"
        count={data.shared_resources.length}
        defaultOpen
        contentClassName="p-4 space-y-4"
      >
        {!hasSharedResources ? (
          <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-border bg-canvas/40 px-6 py-10 text-center">
            <Network
              className="mb-3 h-8 w-8 text-ink-muted"
              aria-hidden="true"
            />
            <p className="text-sm font-medium text-ink">
              No current operational servers are shared with peer applications
            </p>
            <p className="mt-1 text-xs text-ink-muted">
              All current operational servers for {data.application_name} appear
              dedicated to this application.
            </p>
          </div>
        ) : (
          <div className="space-y-4">
            {data.shared_resources.map((resource) => (
              <SharedResourceCard
                key={resource.resource_id}
                resource={resource}
              />
            ))}
          </div>
        )}
      </CollapsibleSection>

      {hasRetiredHistory && (
        <CollapsibleSection
          variant="card"
          title="Retired Shared History"
          count={data.retired_shared_history.length}
          icon={
            <Archive
              className="h-3.5 w-3.5 text-ink-secondary"
              aria-hidden="true"
            />
          }
          defaultOpen={false}
          contentClassName="p-4 space-y-2"
        >
          {data.retired_shared_history.map((item, idx) => (
            <RetiredHistoryRow
              key={`${item.resource_id || item.shared_resource_id || "retired"}-${item.peer_app_id}-${idx}`}
              item={item}
            />
          ))}
        </CollapsibleSection>
      )}
    </div>
  );
}
