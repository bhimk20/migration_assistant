import type { ReactNode } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  HelpCircle,
  ShieldAlert,
} from "lucide-react";
import type { DependencyMatrixResponse, DependencyMatrixRow } from "../../types";

export interface DependencyMatrixPanelProps {
  data?: DependencyMatrixResponse;
  isLoading: boolean;
  error?: Error | null;
}

interface MatrixSectionConfig {
  key: "confirmed" | "potential" | "unknown";
  title: string;
  description: string;
  badgeClassName: string;
  borderAccentClassName: string;
  icon: ReactNode;
  emptyMessage: string;
  rows: DependencyMatrixRow[];
}

function MatrixSectionTable({ section }: { section: MatrixSectionConfig }) {
  return (
    <section
      className={`overflow-hidden rounded-xl border border-border bg-surface shadow-xs ${section.borderAccentClassName}`}
    >
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-border bg-surface px-4 py-3.5">
        <div className="flex items-start gap-2.5">
          <div className="mt-0.5 shrink-0">{section.icon}</div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="text-sm font-semibold text-ink">
                {section.title}
              </h3>
              <span
                className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium tabular-nums ${section.badgeClassName}`}
              >
                {section.rows.length}
              </span>
            </div>
            <p className="mt-0.5 text-xs text-ink-secondary">
              {section.description}
            </p>
          </div>
        </div>
      </div>

      {section.rows.length === 0 ? (
        <div className="px-4 py-6 text-center text-xs text-ink-muted">
          {section.emptyMessage}
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-border bg-surface-subtle/70 text-[11px] font-semibold tracking-wide text-ink-secondary uppercase">
                <th scope="col" className="px-4 py-2.5">
                  Source
                </th>
                <th scope="col" className="px-4 py-2.5">
                  Target
                </th>
                <th scope="col" className="px-4 py-2.5">
                  Relationship
                </th>
                <th scope="col" className="px-4 py-2.5">
                  Evidence Status
                </th>
                <th scope="col" className="px-4 py-2.5">
                  Evidence Reference
                </th>
                <th scope="col" className="px-4 py-2.5">
                  Reason
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border/80">
              {section.rows.map((row, idx) => (
                <tr
                  key={`${section.key}-${row.source}-${row.target}-${row.evidence_reference}-${idx}`}
                  className="align-top transition-colors hover:bg-surface-subtle/40"
                >
                  <td className="px-4 py-2.5 font-medium text-ink">
                    {row.source}
                  </td>
                  <td className="px-4 py-2.5 font-medium text-ink">
                    {row.target}
                  </td>
                  <td className="px-4 py-2.5">
                    <span className="inline-flex items-center rounded bg-surface-subtle px-2 py-0.5 font-mono text-[11px] text-ink">
                      {row.relationship}
                    </span>
                  </td>
                  <td className="px-4 py-2.5">
                    <span
                      className={`inline-flex items-center rounded-full px-2 py-0.5 text-[11px] font-medium ${section.badgeClassName}`}
                    >
                      {row.evidence_status}
                    </span>
                  </td>
                  <td className="px-4 py-2.5">
                    <div className="font-medium text-ink">
                      {row.evidence_source || "—"}
                    </div>
                    <div className="mt-0.5 font-mono text-[11px] text-ink-secondary">
                      {row.evidence_reference || "—"}
                    </div>
                  </td>
                  <td className="max-w-md px-4 py-2.5 leading-relaxed text-ink-secondary">
                    {row.reason}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

export function DependencyMatrixPanel({
  data,
  isLoading,
  error,
}: DependencyMatrixPanelProps) {
  if (isLoading) {
    return (
      <div className="space-y-4" aria-busy="true" aria-label="Loading dependency matrix">
        <div className="h-36 animate-pulse rounded-xl border border-border bg-surface-subtle" />
        <div className="h-36 animate-pulse rounded-xl border border-border bg-surface-subtle" />
        <div className="h-36 animate-pulse rounded-xl border border-border bg-surface-subtle" />
      </div>
    );
  }

  if (error) {
    return (
      <div
        role="alert"
        className="flex items-start gap-3 rounded-xl border border-crimson/30 bg-crimson/5 p-4 text-sm text-crimson"
      >
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
        <div>
          <p className="font-semibold">Failed to load dependency matrix</p>
          <p className="mt-1 text-xs opacity-90">{error.message}</p>
        </div>
      </div>
    );
  }

  if (!data) {
    return (
      <div className="rounded-xl border border-border bg-surface p-8 text-center text-sm text-ink-muted">
        Select an application to inspect its dependency classification matrix.
      </div>
    );
  }

  // Strictly separated sections: confirmed, potential, and unknown are never summed or merged.
  const sections: MatrixSectionConfig[] = [
    {
      key: "confirmed",
      title: "Confirmed Dependencies",
      description:
        "Explicit ServiceNow application and service relationships backed by direct CMDB evidence.",
      badgeClassName: "bg-emerald-tint text-emerald-save",
      borderAccentClassName: "border-l-4 border-l-emerald-save",
      icon: (
        <CheckCircle2
          className="h-4 w-4 text-emerald-save"
          aria-hidden="true"
        />
      ),
      emptyMessage: "No confirmed ServiceNow dependencies recorded.",
      rows: data.confirmed,
    },
    {
      key: "potential",
      title: "Potential Dependencies",
      description:
        "Shared infrastructure or VISUAL-GROUP associations. These are NOT confirmed dependencies and require validation.",
      badgeClassName: "bg-amber-tint text-amber-warn",
      borderAccentClassName: "border-l-4 border-l-amber-warn",
      icon: (
        <ShieldAlert className="h-4 w-4 text-amber-warn" aria-hidden="true" />
      ),
      emptyMessage:
        "No potential dependencies from shared infrastructure or visual groups.",
      rows: data.potential,
    },
    {
      key: "unknown",
      title: "Unknown / Missing Evidence",
      description:
        "Unresolved or incomplete records. Absence of evidence indicates Unknown, never No dependency.",
      badgeClassName: "bg-surface-subtle text-ink-secondary",
      borderAccentClassName: "border-l-4 border-l-ink-muted",
      icon: (
        <HelpCircle
          className="h-4 w-4 text-ink-secondary"
          aria-hidden="true"
        />
      ),
      emptyMessage: "No unknown or missing-evidence entries.",
      rows: data.unknown,
    },
  ];

  return (
    <div className="space-y-5">
      {sections.map((section) => (
        <MatrixSectionTable key={section.key} section={section} />
      ))}
    </div>
  );
}
