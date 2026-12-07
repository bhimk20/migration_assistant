import { useState } from "react";
import { AlertTriangle, ChevronDown, ChevronRight, Info } from "lucide-react";

export interface AssumptionsWarningsProps {
  assumptions: string[];
  warnings: string[];
  currency?: string;
}

export function AssumptionsWarnings({
  assumptions,
  warnings,
  currency = "CAD",
}: AssumptionsWarningsProps) {
  const [isOpen, setIsOpen] = useState(warnings.length > 0);

  return (
    <section className="rounded-lg border border-border bg-surface">
      <button
        type="button"
        onClick={() => setIsOpen((prev) => !prev)}
        className="flex w-full items-center justify-between gap-3 px-4 py-3 text-left hover:bg-surface-subtle/50"
        aria-expanded={isOpen}
      >
        <div className="flex items-center gap-2.5">
          {isOpen ? (
            <ChevronDown className="h-4 w-4 text-ink-muted" />
          ) : (
            <ChevronRight className="h-4 w-4 text-ink-muted" />
          )}
          <span className="text-sm font-semibold text-ink">
            Assumptions &amp; warnings
          </span>
          {warnings.length > 0 && (
            <span className="inline-flex items-center gap-1 rounded border border-amber-warn/25 bg-amber-tint px-1.5 py-0.5 font-mono text-[11px] font-medium text-amber-warn tabular-nums">
              {warnings.length} warning{warnings.length === 1 ? "" : "s"}
            </span>
          )}
          <span className="inline-flex items-center rounded border border-border bg-surface-subtle px-1.5 py-0.5 font-mono text-[11px] font-medium text-ink-secondary tabular-nums">
            {assumptions.length} assumption
            {assumptions.length === 1 ? "" : "s"}
          </span>
        </div>
        <span className="text-xs text-ink-muted">
          {isOpen ? "Collapse" : "Expand"}
        </span>
      </button>

      {isOpen && (
        <div className="space-y-4 border-t border-border px-4 py-4">
          {warnings.length > 0 && (
            <div className="rounded-md border border-amber-warn/25 bg-amber-tint/50 p-3">
              <div className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-amber-warn">
                <AlertTriangle className="h-3.5 w-3.5" />
                <span>Pricing warnings</span>
              </div>
              <ul className="list-disc space-y-1 pl-5 text-xs text-ink">
                {warnings.map((warning, idx) => (
                  <li key={idx}>{warning}</li>
                ))}
              </ul>
            </div>
          )}

          {assumptions.length > 0 && (
            <div>
              <div className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-ink-secondary">
                <Info className="h-3.5 w-3.5 text-ink-muted" />
                <span>Modeling assumptions</span>
              </div>
              <ul className="list-disc space-y-1 pl-5 text-xs text-ink-secondary">
                {assumptions.map((assumption, idx) => (
                  <li key={idx}>{assumption}</li>
                ))}
              </ul>
            </div>
          )}

          <p className="border-t border-border pt-3 text-xs text-ink-muted">
            Disclaimer: Figures shown are {currency || "CAD"} list-price estimates based on
            current catalog rates and modeled usage. Verify final quotes against
            the official cloud provider pricing calculator before procurement.
          </p>
        </div>
      )}
    </section>
  );
}
