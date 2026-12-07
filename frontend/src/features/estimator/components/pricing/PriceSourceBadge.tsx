import type { PriceSource } from "@/features/estimator/types";

export interface PriceSourceBadgeProps {
  source: PriceSource | null;
  fetchedAt?: string | null;
}

const SOURCE_CONFIG: Record<
  PriceSource,
  { label: string; className: string }
> = {
  live: {
    label: "Live",
    className: "bg-emerald-tint text-emerald-save border-emerald-save/25",
  },
  cache: {
    label: "Cache",
    className: "bg-sky-50 text-sky-700 border-sky-200",
  },
  snapshot: {
    label: "Snapshot",
    className: "bg-amber-tint text-amber-warn border-amber-warn/25",
  },
};

export function PriceSourceBadge({ source, fetchedAt }: PriceSourceBadgeProps) {
  const config = source
    ? SOURCE_CONFIG[source]
    : {
        label: "Unavailable",
        className: "bg-surface-subtle text-ink-muted border-border",
      };

  const title = fetchedAt
    ? `${config.label} price fetched at ${fetchedAt}`
    : `${config.label} price source`;

  return (
    <span
      title={title}
      className={`inline-flex items-center rounded border px-1.5 py-0.5 font-mono text-[11px] font-medium leading-none ${config.className}`}
    >
      {config.label}
    </span>
  );
}
