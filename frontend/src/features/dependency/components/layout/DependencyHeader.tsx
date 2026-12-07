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
    <div className="h-11 shrink-0 border-b border-border bg-canvas px-5 flex items-center justify-between gap-4 text-xs">
      <div className="flex items-center gap-4 text-ink-secondary min-w-0">
        <span className="tabular-nums">
          <strong className="font-semibold text-ink">{applicationCount ?? "—"}</strong>{" "}
          applications
        </span>
        <span className="text-border">·</span>
        <span className="tabular-nums">
          <strong className="font-semibold text-ink">{operationalCount ?? "—"}</strong>{" "}
          operational servers
        </span>
        {retiredCount !== null && retiredCount > 0 && (
          <>
            <span className="text-border hidden sm:inline">·</span>
            <span className="tabular-nums hidden sm:inline text-ink-muted">
              {retiredCount} retired
            </span>
          </>
        )}
        <span className="text-border">·</span>
        <button
          type="button"
          onClick={onOpenReviews}
          className={`inline-flex items-center gap-1.5 font-medium transition-colors ${
            hasReviews ? "text-amber-warn hover:underline" : "text-ink-secondary hover:text-ink"
          }`}
        >
          {hasReviews && <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" />}
          <span className="tabular-nums">{reviewCount ?? "—"} open reviews</span>
        </button>
      </div>

      <div className="flex items-center gap-2 shrink-0">
        <button
          type="button"
          onClick={onExportXlsx}
          disabled={isExporting || !summary}
          className="h-7 px-2.5 rounded border border-border bg-surface text-ink-secondary hover:text-ink text-xs font-medium inline-flex items-center gap-1.5 disabled:opacity-50"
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
          className="h-7 px-3 rounded bg-cobalt hover:bg-cobalt-hover text-white text-xs font-medium inline-flex items-center gap-1.5 disabled:opacity-50"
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
            className={`h-7 px-2.5 rounded border text-xs font-medium inline-flex items-center gap-1.5 transition-colors ${
              sourcesOpen
                ? "border-cobalt/40 bg-cobalt/10 text-cobalt"
                : "border-border bg-surface text-ink-secondary hover:text-ink"
            }`}
          >
            {sourcesOpen ? (
              <PanelRightClose className="h-3.5 w-3.5" aria-hidden="true" />
            ) : (
              <PanelRightOpen className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            <span>Data Sources</span>
            {totalSourcesCount !== undefined && totalSourcesCount > 0 && (
              <span className="rounded bg-surface px-1.5 py-0.5 font-mono text-[10px] tabular-nums text-ink-secondary border border-border/60">
                {loadedSourcesCount ?? 0}/{totalSourcesCount}
              </span>
            )}
          </button>
        )}
      </div>
    </div>
  );
}
