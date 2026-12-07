import { useId, useState, type ReactNode } from "react";
import { ChevronDown, ChevronRight } from "lucide-react";

export interface CollapsibleSectionProps {
  title: ReactNode;
  subtitle?: ReactNode;
  count?: number | string;
  badge?: ReactNode;
  icon?: ReactNode;
  headerActions?: ReactNode;
  variant?: "card" | "compact";
  tone?: "default" | "warning";
  defaultOpen?: boolean;
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
  headingLevel?: 2 | 3 | 4 | "none";
  className?: string;
  headerClassName?: string;
  contentClassName?: string;
  children: ReactNode;
}

function HeadingWrapper({
  level,
  className,
  children,
}: {
  level: 2 | 3 | 4 | "none";
  className?: string;
  children: ReactNode;
}) {
  switch (level) {
    case 2:
      return <h2 className={className}>{children}</h2>;
    case 3:
      return <h3 className={className}>{children}</h3>;
    case 4:
      return <h4 className={className}>{children}</h4>;
    case "none":
      return <div className={className}>{children}</div>;
  }
}

export function CollapsibleSection({
  title,
  subtitle,
  count,
  badge,
  icon,
  headerActions,
  variant = "card",
  tone = "default",
  defaultOpen = true,
  open,
  onOpenChange,
  headingLevel,
  className,
  headerClassName,
  contentClassName,
  children,
}: CollapsibleSectionProps) {
  const baseId = useId();
  const triggerId = `${baseId}-trigger`;
  const panelId = `${baseId}-panel`;

  const [uncontrolledOpen, setUncontrolledOpen] = useState(defaultOpen);
  const isControlled = open !== undefined;
  const isOpen = isControlled ? open : uncontrolledOpen;

  const resolvedHeadingLevel =
    headingLevel ?? (variant === "card" ? 2 : 3);
  const isWarning = tone === "warning";

  const handleToggle = () => {
    const next = !isOpen;
    if (!isControlled) {
      setUncontrolledOpen(next);
    }
    onOpenChange?.(next);
  };

  const renderedBadge =
    badge === undefined || badge === null ? null : typeof badge === "string" ||
      typeof badge === "number" ? (
      <span
        className={`rounded-md border px-2 py-0.5 text-[11px] font-medium ${
          isWarning
            ? "border-amber-warn/25 bg-amber-tint text-amber-warn"
            : "border-border/80 bg-surface-subtle text-ink-secondary"
        }`}
      >
        {badge}
      </span>
    ) : (
      badge
    );

  const ChevronIcon = isOpen ? ChevronDown : ChevronRight;

  if (variant === "compact") {
    return (
      <section className={className}>
        <div
          className={`flex items-center justify-between gap-1.5 ${headerClassName ?? ""}`}
        >
          <HeadingWrapper
            level={resolvedHeadingLevel}
            className="flex-1 min-w-0 text-inherit font-inherit"
          >
            <button
              type="button"
              id={triggerId}
              aria-expanded={isOpen}
              aria-controls={panelId}
              onClick={handleToggle}
              className="w-full min-h-[28px] px-1.5 py-1 rounded-md flex items-center justify-between gap-2 text-left text-ink-secondary hover:text-ink hover:bg-surface-subtle/70 transition-colors focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-cobalt"
            >
              <span className="flex items-center gap-1.5 min-w-0">
                <ChevronIcon
                  className="h-3.5 w-3.5 text-ink-muted shrink-0"
                  aria-hidden="true"
                />
                {icon}
                <span className="text-xs font-semibold text-ink-secondary truncate">
                  {title}
                </span>
                {subtitle && (
                  <span className="text-[11px] font-normal text-ink-muted truncate">
                    {subtitle}
                  </span>
                )}
              </span>

              {(renderedBadge !== null || count !== undefined) && (
                <span className="flex items-center gap-1.5 shrink-0">
                  {renderedBadge}
                  {count !== undefined && (
                    <span className="font-mono text-[11px] tabular-nums text-ink-muted">
                      {count}
                    </span>
                  )}
                </span>
              )}
            </button>
          </HeadingWrapper>

          {headerActions && (
            <div className="shrink-0 flex items-center gap-1">
              {headerActions}
            </div>
          )}
        </div>

        {isOpen && (
          <div id={panelId} className={contentClassName ?? "pt-1.5"}>
            {children}
          </div>
        )}
      </section>
    );
  }

  const cardSurfaceClass = isWarning
    ? "rounded-lg border border-amber-warn/30 bg-amber-tint/50 overflow-hidden"
    : "rounded-lg border border-border bg-surface overflow-hidden";

  const headerDividerClass = isOpen
    ? isWarning
      ? "border-b border-amber-warn/20"
      : "border-b border-border"
    : "";

  return (
    <section className={`${cardSurfaceClass} ${className ?? ""}`}>
      <div
        className={`flex items-center justify-between gap-2 ${
          isWarning ? "bg-amber-tint/60" : "bg-[#F7F8FA]"
        } ${headerDividerClass} ${headerClassName ?? ""}`}
      >
        <HeadingWrapper
          level={resolvedHeadingLevel}
          className="flex-1 min-w-0 text-inherit font-inherit"
        >
          <button
            type="button"
            id={triggerId}
            aria-expanded={isOpen}
            aria-controls={panelId}
            onClick={handleToggle}
            className={`w-full min-h-[42px] px-4 py-3 flex items-center justify-between gap-3 text-left transition-colors focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-cobalt ${
              isWarning ? "hover:bg-amber-tint" : "hover:bg-surface-subtle/60"
            }`}
          >
            <span className="flex items-start gap-2 min-w-0">
              <ChevronIcon
                className={`h-4 w-4 mt-0.5 shrink-0 ${
                  isWarning ? "text-amber-warn" : "text-ink-muted"
                }`}
                aria-hidden="true"
              />
              {icon && <span className="mt-0.5 shrink-0">{icon}</span>}
              <span className="min-w-0">
                <span
                  className={`block text-sm font-semibold truncate ${
                    isWarning ? "text-amber-warn" : "text-ink"
                  }`}
                >
                  {title}
                </span>
                {subtitle && (
                  <span className="block text-xs font-normal text-ink-muted mt-0.5">
                    {subtitle}
                  </span>
                )}
              </span>
            </span>

            {(renderedBadge !== null || count !== undefined) && (
              <span className="flex items-center gap-2 shrink-0">
                {renderedBadge}
                {count !== undefined && (
                  <span className="rounded-md border border-border/80 bg-surface px-2 py-0.5 font-mono text-xs font-medium tabular-nums text-ink-secondary">
                    {count}
                  </span>
                )}
              </span>
            )}
          </button>
        </HeadingWrapper>

        {headerActions && (
          <div className="shrink-0 flex items-center gap-1.5 pr-4">
            {headerActions}
          </div>
        )}
      </div>

      {isOpen && (
        <div id={panelId} className={contentClassName}>
          {children}
        </div>
      )}
    </section>
  );
}
