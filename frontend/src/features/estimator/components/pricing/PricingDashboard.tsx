import { useEffect, useState } from "react";
import {
  AlertCircle,
  CloudOff,
  Download,
  RefreshCw,
} from "lucide-react";
import type {
  Provider,
  ProviderResult,
  RecommendationResponse,
  SavingsKind,
} from "@/features/estimator/types";
import { AssumptionsWarnings } from "./AssumptionsWarnings";
import { ComponentPricingTable } from "./ComponentPricingTable";
import { CostCharts } from "./CostCharts";
import { KpiBar } from "./KpiBar";
import { SavingsExplorer } from "./SavingsExplorer";

export interface PricingDashboardProps {
  response: RecommendationResponse | undefined;
  isLoading: boolean;
  error: Error | null;
  selectedSavings: Record<string, SavingsKind>;
  onToggleSaving: (componentId: string, kind: SavingsKind) => void;
  onClearSavings: () => void;
  onSelectComponent: (componentId: string) => void;
  onExportCsv: (result: ProviderResult) => void;
  onRetry: () => void;
}

const PROVIDER_LABELS: Record<Provider, string> = {
  azure: "Azure",
  aws: "AWS",
  gcp: "GCP",
};

export function PricingDashboard({
  response,
  isLoading,
  error,
  selectedSavings,
  onToggleSaving,
  onClearSavings,
  onSelectComponent,
  onExportCsv,
  onRetry,
}: PricingDashboardProps) {
  const [activeProvider, setActiveProvider] = useState<Provider | null>(null);

  useEffect(() => {
    if (!response?.results.length) {
      setActiveProvider(null);
      return;
    }
    const stillExists = response.results.some(
      (r) => r.provider === activeProvider,
    );
    if (!stillExists) {
      setActiveProvider(response.results[0].provider);
    }
  }, [response, activeProvider]);

  if (isLoading && !response) {
    return (
      <div
        className="space-y-4 rounded-lg border border-border bg-surface p-6"
        data-testid="pricing-loading"
      >
        <div className="flex items-center gap-3 text-sm text-ink-secondary">
          <RefreshCw className="h-4 w-4 animate-spin text-cobalt" />
          <span>Calculating cloud pricing and savings recommendations…</span>
        </div>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {[0, 1, 2, 3].map((i) => (
            <div
              key={i}
              className="h-24 animate-pulse rounded-lg border border-border bg-surface-subtle/60"
            />
          ))}
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div
        className="flex flex-col items-start justify-between gap-4 rounded-lg border border-[#fecdd3] bg-[#fff1f2] p-6 sm:flex-row sm:items-center"
        role="alert"
      >
        <div className="flex items-start gap-3">
          <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-crimson" />
          <div>
            <h3 className="text-sm font-semibold text-crimson">
              Failed to load pricing estimate
            </h3>
            <p className="mt-1 text-xs text-ink-secondary">{error.message}</p>
          </div>
        </div>
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex items-center gap-1.5 rounded-md bg-cobalt px-3 py-1.5 text-xs font-semibold text-white hover:bg-cobalt-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cobalt"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          <span>Retry</span>
        </button>
      </div>
    );
  }

  if (!response || response.results.length === 0) {
    return (
      <div className="rounded-lg border border-border bg-surface p-8 text-center">
        <p className="text-sm font-medium text-ink">
          No pricing estimates available yet
        </p>
        <p className="mt-1 text-xs text-ink-muted">
          Add architecture components or run a pricing calculation to inspect
          cost breakdowns and savings options.
        </p>
      </div>
    );
  }

  const activeResult =
    response.results.find((r) => r.provider === activeProvider) ??
    response.results[0];

  return (
    <div className="space-y-4" data-testid="pricing-dashboard">
      {/* Provider tabs + actions bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-surface px-4 py-2.5">
        <div
          className="flex flex-wrap items-center gap-1.5"
          role="tablist"
          aria-label="Cloud providers"
        >
          {response.results.map((res) => {
            const isActive = res.provider === activeResult.provider;
            const label = PROVIDER_LABELS[res.provider] ?? res.provider;
            return (
              <button
                key={res.provider}
                type="button"
                role="tab"
                aria-selected={isActive}
                onClick={() => setActiveProvider(res.provider)}
                className={`inline-flex items-center gap-2 rounded-md px-3 py-1.5 text-xs font-semibold transition-colors ${
                  isActive
                    ? "bg-cobalt text-white"
                    : "bg-surface-subtle text-ink-secondary hover:bg-border/50 hover:text-ink"
                }`}
              >
                <span>{label}</span>
                {!res.supported && (
                  <span
                    className={`rounded px-1.5 py-0.5 text-[10px] font-medium ${
                      isActive
                        ? "bg-white/20 text-white"
                        : "bg-surface text-ink-muted"
                    }`}
                  >
                    Unsupported
                  </span>
                )}
              </button>
            );
          })}
        </div>

        <div className="flex items-center gap-3">
          {activeResult.region && (
            <span className="rounded border border-border bg-surface-subtle px-2 py-1 font-mono text-[11px] text-ink-secondary">
              Region: {activeResult.region}
            </span>
          )}
          <button
            type="button"
            onClick={() => onExportCsv(activeResult)}
            disabled={!activeResult.supported}
            className="inline-flex items-center gap-1.5 rounded-md border border-border bg-surface px-3 py-1.5 text-xs font-medium text-ink transition-colors hover:bg-surface-subtle disabled:cursor-not-allowed disabled:opacity-45"
          >
            <Download className="h-3.5 w-3.5" />
            <span>Export CSV</span>
          </button>
        </div>
      </div>

      {/* Unsupported provider state */}
      {!activeResult.supported ? (
        <div
          className="flex flex-col items-center justify-center rounded-lg border border-border bg-surface px-6 py-12 text-center"
          data-testid="unsupported-provider-state"
        >
          <div className="flex h-10 w-10 items-center justify-center rounded-full bg-surface-subtle text-ink-muted">
            <CloudOff className="h-5 w-5" />
          </div>
          <h3 className="mt-3 text-sm font-semibold text-ink">
            {PROVIDER_LABELS[activeResult.provider] ?? activeResult.provider}{" "}
            pricing is not yet supported
          </h3>
          <p className="mt-1 max-w-md text-xs text-ink-secondary">
            {activeResult.message ??
              "Live catalog pricing and savings modeling for this provider are coming soon."}
          </p>
        </div>
      ) : (
        <>
          <KpiBar result={activeResult} selectedSavings={selectedSavings} />
          <CostCharts result={activeResult} />
          <ComponentPricingTable
            components={activeResult.components}
            currency={activeResult.currency}
            onSelectComponent={onSelectComponent}
          />
          <SavingsExplorer
            savings={activeResult.savings}
            selectedSavings={selectedSavings}
            currency={activeResult.currency}
            onToggleSaving={onToggleSaving}
            onClearSavings={onClearSavings}
          />
          <AssumptionsWarnings
            assumptions={activeResult.assumptions}
            warnings={activeResult.warnings}
            currency={activeResult.currency}
          />
        </>
      )}
    </div>
  );
}
