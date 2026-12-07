import { useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Database,
  Loader2,
  X,
} from "lucide-react";
import type { DataProfile, ReviewItem } from "@/features/dependency/types";

export interface ReviewsDrawerProps {
  open: boolean;
  reviews: ReviewItem[];
  profile?: DataProfile | null;
  isLoading: boolean;
  onClose: () => void;
}

export function ReviewsDrawer({
  open,
  reviews,
  profile,
  isLoading,
  onClose,
}: ReviewsDrawerProps) {
  const [profileExpanded, setProfileExpanded] = useState(false);

  useEffect(() => {
    if (!open) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  const profileEntries = profile ? Object.entries(profile) : [];
  const totalProfileFiles = profileEntries.reduce(
    (sum, [, files]) => sum + files.length,
    0,
  );

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end"
      role="dialog"
      aria-modal="true"
      aria-label="Identity Reviews and Data Profile"
    >
      <div
        className="fixed inset-0 bg-ink/30 backdrop-blur-[1px]"
        onClick={onClose}
        aria-hidden="true"
      />

      <div className="relative z-10 w-full max-w-4xl bg-surface border-l border-border shadow-xl flex flex-col h-full">
        <div className="h-14 shrink-0 border-b border-border px-5 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <AlertTriangle
              className="h-4 w-4 text-amber-warn shrink-0"
              aria-hidden="true"
            />
            <h2 className="text-sm font-semibold text-ink">Identity Reviews</h2>
            <span className="inline-flex items-center rounded border border-border bg-surface-subtle px-2 py-0.5 font-mono text-xs font-medium text-ink-secondary tabular-nums">
              {reviews.length}
            </span>
          </div>

          <button
            type="button"
            onClick={onClose}
            aria-label="Close reviews drawer"
            className="h-8 w-8 inline-flex items-center justify-center rounded-md border border-border bg-surface text-ink-secondary hover:bg-canvas hover:text-ink focus-visible:outline-2 focus-visible:outline-cobalt"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-5 space-y-5 bg-canvas">
          {isLoading ? (
            <div className="flex items-center justify-center gap-2 py-12 text-xs text-ink-muted">
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              <span>Loading identity reviews…</span>
            </div>
          ) : reviews.length === 0 ? (
            <div className="rounded-md border border-border bg-surface p-6 text-center">
              <CheckCircle2
                className="h-6 w-6 text-emerald-save mx-auto mb-2"
                aria-hidden="true"
              />
              <p className="text-sm font-medium text-ink">
                No open identity reviews
              </p>
              <p className="text-xs text-ink-muted mt-1">
                All ingested server records resolved cleanly without ambiguity.
              </p>
            </div>
          ) : (
            <div className="space-y-4">
              {reviews.map((review) => {
                const candidates = review.detail?.candidates ?? [];
                return (
                  <div
                    key={review.id}
                    className="rounded-md border border-border bg-surface overflow-hidden"
                  >
                    <div className="px-4 py-2.5 border-b border-border bg-surface-subtle/60 flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2 min-w-0">
                        <span className="inline-flex items-center rounded border border-amber-warn/30 bg-amber-tint px-2 py-0.5 text-[11px] font-medium text-amber-warn">
                          {review.reason}
                        </span>
                        <span className="font-mono text-xs font-semibold text-ink truncate">
                          {review.short_name}
                        </span>
                      </div>
                      <span className="font-mono text-[11px] text-ink-muted tabular-nums">
                        Review #{review.id}
                      </span>
                    </div>

                    {candidates.length === 0 ? (
                      <div className="px-4 py-3 text-xs text-ink-muted">
                        No candidate records attached to this review item.
                      </div>
                    ) : (
                      <div className="overflow-x-auto">
                        <table className="w-full text-left border-collapse text-[13px]">
                          <thead>
                            <tr className="border-b border-border bg-[#F7F8FA] text-xs font-medium text-ink-secondary">
                              <th scope="col" className="py-2 px-3 font-medium">Source</th>
                              <th scope="col" className="py-2 px-3 font-medium">File : Row</th>
                              <th scope="col" className="py-2 px-3 font-medium">Hostname</th>
                              <th scope="col" className="py-2 px-3 font-medium">FQDN</th>
                              <th scope="col" className="py-2 px-3 font-medium">IP</th>
                              <th scope="col" className="py-2 px-3 font-medium">Serial</th>
                              <th scope="col" className="py-2 px-3 font-medium">Status</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-border">
                            {candidates.map((c, idx) => (
                              <tr
                                key={`${c.source_file}-${c.source_row}-${idx}`}
                                className="hover:bg-canvas/70"
                              >
                                <td className="py-2 px-3 font-medium text-ink whitespace-nowrap">
                                  {c.source}
                                </td>
                                <td className="py-2 px-3 font-mono text-[11px] text-ink-secondary whitespace-nowrap tabular-nums">
                                  {c.source_file}:{c.source_row}
                                </td>
                                <td className="py-2 px-3 font-mono text-ink whitespace-nowrap">
                                  {c.raw_name || c.short_name}
                                </td>
                                <td className="py-2 px-3 font-mono text-[11px] text-ink-secondary whitespace-nowrap">
                                  {c.fqdn ?? "—"}
                                </td>
                                <td className="py-2 px-3 font-mono text-[11px] text-ink-secondary whitespace-nowrap tabular-nums">
                                  {c.ip ?? "—"}
                                </td>
                                <td className="py-2 px-3 font-mono text-[11px] text-ink-muted whitespace-nowrap">
                                  {c.serial || "—"}
                                </td>
                                <td className="py-2 px-3 whitespace-nowrap">
                                  <span className="inline-flex items-center rounded border border-border bg-surface-subtle px-1.5 py-0.5 text-[11px] text-ink-secondary">
                                    {c.status}
                                  </span>
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}

          {profileEntries.length > 0 && (
            <div className="rounded-md border border-border bg-surface overflow-hidden">
              <button
                type="button"
                onClick={() => setProfileExpanded((prev) => !prev)}
                aria-expanded={profileExpanded}
                className="w-full px-4 py-3 flex items-center justify-between gap-2 text-left hover:bg-canvas/60 transition-colors"
              >
                <div className="flex items-center gap-2">
                  {profileExpanded ? (
                    <ChevronDown
                      className="h-4 w-4 text-ink-muted"
                      aria-hidden="true"
                    />
                  ) : (
                    <ChevronRight
                      className="h-4 w-4 text-ink-muted"
                      aria-hidden="true"
                    />
                  )}
                  <Database
                    className="h-4 w-4 text-cobalt"
                    aria-hidden="true"
                  />
                  <span className="text-xs font-semibold text-ink">
                    Data Profile
                  </span>
                </div>
                <span className="text-[11px] font-mono text-ink-muted tabular-nums">
                  {profileEntries.length} sources · {totalProfileFiles} files
                </span>
              </button>

              {profileExpanded && (
                <div className="border-t border-border divide-y divide-border">
                  {profileEntries.map(([sourceName, files]) => (
                    <div key={sourceName} className="p-4 space-y-2">
                      <h3 className="text-xs font-semibold text-ink">
                        {sourceName}
                      </h3>
                      <div className="overflow-x-auto rounded-md border border-border">
                        <table className="w-full text-left border-collapse text-[13px]">
                          <thead>
                            <tr className="border-b border-border bg-[#F7F8FA] text-xs font-medium text-ink-secondary">
                              <th scope="col" className="py-2 px-3 font-medium">File</th>
                              <th scope="col" className="py-2 px-3 text-right font-medium">Rows</th>
                              <th scope="col" className="py-2 px-3 text-right font-medium">
                                Duplicates
                              </th>
                              <th scope="col" className="py-2 px-3 text-right font-medium">
                                Columns
                              </th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-border">
                            {files.map((entry) => (
                              <tr key={entry.file} className="hover:bg-canvas/50">
                                <td className="py-1.5 px-3 font-mono text-[11px] text-ink">
                                  {entry.file}
                                </td>
                                <td className="py-1.5 px-3 text-right font-mono text-ink-secondary tabular-nums">
                                  {entry.row_count}
                                </td>
                                <td className="py-1.5 px-3 text-right font-mono text-ink-secondary tabular-nums">
                                  {entry.duplicate_rows ?? 0}
                                </td>
                                <td className="py-1.5 px-3 text-right font-mono text-ink-muted tabular-nums">
                                  {entry.columns.length}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
