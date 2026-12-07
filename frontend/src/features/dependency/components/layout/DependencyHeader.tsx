import {
  AlertCircle,
  Download,
  Loader2,
  PanelRightClose,
  PanelRightOpen,
  RefreshCw,
} from "lucide-react";
import type { InventorySummary } from "@/features/dependency/types";

export interface DependencyHeaderProps {
  summary?: InventorySummary | null;
  isIngesting: boolean;
  isExporting: boolean;
  sourcesOpen?: boolean;
  loadedSourcesCount?: number;
  totalSourcesCount?: number;
  onRunIngest: () => void;
  onExportXlsx: () => void;
  onOpenReviews: () => void;
  onToggleSources?: () => void;
}

const OPERATIONAL_STATUS_KEYS = new Set(["operational", "active", "in_service", "running"]);
const RETIRED_STATUS_KEYS = new Set(["retired", "decommissioned", "disposed", "inactive"]);

function sumMatchingStatuses(
  counts: Record<string, number> | undefined,
  keys: Set<string>,
): number {
  if (!counts) return 0;
  let total = 0;
  for (const [status, count] of Object.entries(counts)) {
    if (keys.has(status.toLowerCase())) total += count;
  }
  return total;
}

export function DependencyHeader({
  summary,
  isIngesting,
  isExporting,
  sourcesOpen = true,
  loadedSourcesCount,
  totalSourcesCount,
  onRunIngest,
  onExportXlsx,
  onOpenReviews,
  onToggleSources,
}: DependencyHeaderProps) {
  const operationalCount = summary
    ? sumMatchingStatuses(summary.server_counts_by_status, OPERATIONAL_STATUS_KEYS)
    : null;
  const retiredCount = summary
    ? sumMatchingStatuses(summary.server_counts_by_status, RETIRED_STATUS_KEYS)
    : null;
  const applicationCount = summary ? summary.application_count : null;
  const reviewCount = summary ? summary.review_count : null;
  const hasReviews = (reviewCount ?? 0) > 0;

  return (
    <div className="min-h-12 shrink-0 border-b border-border bg-canvas px-5 py-2 flex flex-wrap items-center justify-between gap-3 text-xs">
      <div className="flex flex-wrap items-center gap-2 text-ink-secondary min-w-0">
        <span className="inline-flex items-center gap-1.5 rounded-md border border-border bg-surface px-2.5 py-1 text-xs text-ink-secondary tabular-nums">
          <strong className="font-mono font-semibold text-ink">
            {applicationCount ?? "—"}
          </strong>
          <span>applications</span>
        </span>
        <span className="inline-flex items-center gap-1.5 rounded-md border border-border bg-surface px-2.5 py-1 text-xs text-ink-secondary tabular-nums">
          <strong className="font-mono font-semibold text-ink">
            {operationalCount ?? "—"}
          </strong>
          <span>operational servers</span>
        </span>
        {retiredCount !== null && retiredCount > 0 && (
          <span className="hidden sm:inline-flex items-center gap-1.5 rounded-md border border-border/80 bg-surface/80 px-2.5 py-1 text-xs text-ink-muted tabular-nums">
            <strong className="font-mono font-medium text-ink-secondary">
              {retiredCount}
            </strong>
            <span>retired</span>
          </span>
        )}
        <button
          type="button"
          onClick={onOpenReviews}
          className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-medium transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cobalt ${
            hasReviews
              ? "border-amber-warn/30 bg-amber-tint text-amber-warn hover:border-amber-warn/50"
              : "border-border bg-surface text-ink-secondary hover:text-ink hover:bg-surface-subtle/50"
          }`}
        >
          {hasReviews && (
            <AlertCircle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          )}
          <span className="tabular-nums">{reviewCount ?? "—"} open reviews</span>
        </button>
      </div>

      <div className="flex items-center gap-2 shrink-0">
        <button
          type="button"
          onClick={onExportXlsx}
          disabled={isExporting || !summary}
          className="min-h-8 px-3 py-1 rounded-md border border-border bg-surface text-ink-secondary hover:text-ink hover:bg-surface-subtle/60 text-xs font-medium inline-flex items-center gap-1.5 transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cobalt disabled:opacity-50"
        >
          {isExporting ? (
            <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
          ) : (
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
          )}
          <span>Export Excel</span>
        </button>

        <button
          type="button"
          onClick={onRunIngest}
          disabled={isIngesting}
          className="min-h-8 px-3.5 py-1 rounded-md bg-cobalt hover:bg-cobalt-hover text-white text-xs font-semibold inline-flex items-center gap-1.5 shadow-2xs transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cobalt disabled:opacity-50"
        >
          {isIngesting ? (
            <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
          ) : (
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          )}
          <span>{isIngesting ? "Ingesting…" : "Run Ingest"}</span>
        </button>

        {onToggleSources && (
          <button
            type="button"
            onClick={onToggleSources}
            aria-expanded={sourcesOpen}
            title={
              sourcesOpen
                ? "Hide Excel Data Sources sidebar"
                : "Show Excel Data Sources sidebar"
            }
            className={`min-h-8 px-2.5 py-1 rounded-md border text-xs font-medium inline-flex items-center gap-1.5 transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cobalt ${
              sourcesOpen
                ? "border-cobalt/35 bg-cobalt/[0.06] text-cobalt font-semibold"
                : "border-border bg-surface text-ink-secondary hover:text-ink hover:bg-surface-subtle/60"
            }`}
          >
            {sourcesOpen ? (
              <PanelRightClose className="h-3.5 w-3.5" aria-hidden="true" />
            ) : (
              <PanelRightOpen className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            <span>Data Sources</span>
            {totalSourcesCount !== undefined && totalSourcesCount > 0 && (
              <span className="rounded-md bg-surface px-1.5 py-0.5 font-mono text-[10px] font-medium tabular-nums text-ink-secondary border border-border/80">
                {loadedSourcesCount ?? 0}/{totalSourcesCount}
              </span>
            )}
          </button>
        )}
      </div>
    </div>
  );
}
