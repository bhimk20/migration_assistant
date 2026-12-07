import { AlertCircle, Download, Loader2 } from "lucide-react";
import type { MigrationGroupsResponse } from "@/features/dependency/types";

export interface MigrationGroupsPanelProps {
  data?: MigrationGroupsResponse;
  isLoading: boolean;
  error?: Error | null;
  isExporting: boolean;
  onExportXlsx: () => void;
}

export function MigrationGroupsPanel({
  data,
  isLoading,
  error,
  isExporting,
  onExportXlsx,
}: MigrationGroupsPanelProps) {
  if (isLoading) {
    return (
      <div className="flex items-center justify-center gap-2 py-16 text-xs text-ink-muted">
        <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
        <span>Loading migration recommendations…</span>
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded border border-crimson/30 bg-crimson/5 p-4 flex items-start gap-2.5 text-xs">
        <AlertCircle className="h-4 w-4 text-crimson shrink-0 mt-0.5" aria-hidden="true" />
        <div>
          <p className="font-semibold text-crimson">Failed to load migration plan</p>
          <p className="text-ink-secondary mt-0.5">{error.message}</p>
        </div>
      </div>
    );
  }

  if (!data) return null;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 text-xs">
        <p className="text-ink-secondary">
          All recommendations start as <strong className="text-ink">proposed</strong> and
          require architect review. Shared infrastructure alone never forces group membership.
        </p>
        <button
          type="button"
          onClick={onExportXlsx}
          disabled={isExporting}
          className="h-7 px-3 rounded border border-border bg-surface text-ink-secondary hover:text-ink font-medium inline-flex items-center gap-1.5 disabled:opacity-50 shrink-0"
        >
          {isExporting ? (
            <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
          ) : (
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
          )}
          <span>Export Findings (.xlsx)</span>
        </button>
      </div>

      <section className="rounded border border-border bg-surface overflow-hidden">
        {data.recommendations.length === 0 ? (
          <p className="px-4 py-8 text-center text-xs text-ink-muted">
            No migration recommendations generated for this application.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-canvas text-[11px] font-medium text-ink-muted border-b border-border">
                <tr>
                  <th className="px-4 py-2">Recommendation</th>
                  <th className="px-4 py-2">Related App</th>
                  <th className="px-4 py-2">Rule ID</th>
                  <th className="px-4 py-2">Review Status</th>
                  <th className="px-4 py-2">Evidence</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/60">
                {data.recommendations.map((rec) => (
                  <tr key={rec.group_id} className="hover:bg-canvas/60 align-top">
                    <td className="px-4 py-3 max-w-md">
                      <div className="font-medium text-ink">{rec.recommendation}</div>
                      <div className="text-ink-secondary mt-0.5 leading-relaxed">
                        {rec.reason}
                      </div>
                    </td>
                    <td className="px-4 py-3 font-mono text-[11px] text-ink-secondary whitespace-nowrap">
                      {rec.related_application_id ?? "—"}
                    </td>
                    <td className="px-4 py-3 font-mono text-[11px] text-ink-muted whitespace-nowrap">
                      {rec.rule_id}
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap">
                      <span className="inline-flex items-center gap-1.5 text-amber-warn font-medium">
                        <span className="h-1.5 w-1.5 rounded-full bg-amber-warn" />
                        {rec.review_status}
                      </span>
                    </td>
                    <td className="px-4 py-3 font-mono text-[11px] text-ink-muted max-w-xs break-words">
                      {rec.evidence.join(", ")}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
