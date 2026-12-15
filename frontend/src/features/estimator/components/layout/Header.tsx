import { Loader2, Plus, Redo2, Sparkles, Undo2 } from "lucide-react";
import type {
  Environment,
  Provider,
  Region,
  SampleSummary,
  SavedApplicationSummary,
} from "@/features/estimator/types";

const REGIONS: { value: Region; label: string }[] = [
  { value: "ca-central", label: "ca-central · Canada Central" },
  { value: "ca-east", label: "ca-east · Canada East" },
  { value: "us-east", label: "us-east · US East" },
  { value: "us-west", label: "us-west · US West" },
  { value: "eu-west", label: "eu-west · EU West" },
  { value: "eu-central", label: "eu-central · EU Central" },
  { value: "ap-south", label: "ap-south · Asia South" },
  { value: "ap-southeast", label: "ap-southeast · Asia SE" },
];

const PROVIDERS: { value: Provider; label: string }[] = [
  { value: "azure", label: "Azure" },
  { value: "aws", label: "AWS" },
  { value: "gcp", label: "GCP" },
];

export interface HeaderProps {
  samples: SampleSummary[];
  activeSample: string | null;
  onSelectSample: (file: string) => void;
  savedApplications?: SavedApplicationSummary[];
  activeSavedAppId?: string | null;
  onSelectSavedApp?: (recordId: string) => void;
  onAddApplication?: () => void;
  region: Region;
  onChangeRegion: (region: Region) => void;
  environment: Environment;
  onChangeEnvironment: (env: Environment) => void;
  providers: Provider[];
  onToggleProvider: (provider: Provider) => void;
  canUndo: boolean;
  canRedo: boolean;
  onUndo: () => void;
  onRedo: () => void;
  agentOpen?: boolean;
  onToggleAgent: () => void;
  isCalculating: boolean;
  onCalculate: () => void;
}

export function Header({
  samples,
  activeSample,
  onSelectSample,
  savedApplications = [],
  activeSavedAppId = null,
  onSelectSavedApp,
  onAddApplication,
  region,
  onChangeRegion,
  environment,
  onChangeEnvironment,
  providers,
  onToggleProvider,
  canUndo,
  canRedo,
  onUndo,
  onRedo,
  agentOpen = false,
  onToggleAgent,
  isCalculating,
  onCalculate,
}: HeaderProps) {
  return (
    <header className="min-h-14 shrink-0 border-b border-border bg-surface px-4 py-2 flex flex-wrap items-center justify-between gap-3">
      <div className="flex items-center gap-2 min-w-0">
        <label htmlFor="sample-select" className="sr-only">
          Architecture sample
        </label>
        <select
          id="sample-select"
          value={
            activeSavedAppId
              ? `app:${activeSavedAppId}`
              : activeSample
                ? `sample:${activeSample}`
                : ""
          }
          onChange={(e) => {
            const val = e.target.value;
            if (!val) return;
            if (val.startsWith("app:")) {
              onSelectSavedApp?.(val.slice(4));
            } else if (val.startsWith("sample:")) {
              onSelectSample(val.slice(7));
            }
          }}
          className="min-h-8 py-1 rounded-md border border-border bg-canvas px-2.5 text-xs font-medium text-ink focus:border-cobalt focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-cobalt max-w-[230px] truncate transition-colors"
          title="Load saved application or sample architecture"
        >
          <option value="" disabled>
            Select application…
          </option>
          {savedApplications.length > 0 && (
            <optgroup label="Saved Applications">
              {savedApplications.map((app) => (
                <option key={app.id} value={`app:${app.id}`}>
                  {app.name}
                  {app.application_id ? ` (${app.application_id})` : ""}
                </option>
              ))}
            </optgroup>
          )}
          <optgroup label="Sample Templates">
            {samples.map((s) => (
              <option key={s.file} value={`sample:${s.file}`}>
                {s.name ?? s.file}
              </option>
            ))}
          </optgroup>
        </select>

        {onAddApplication && (
          <button
            type="button"
            onClick={onAddApplication}
            className="min-h-8 px-2.5 py-1 rounded-md border border-border bg-surface hover:bg-canvas text-xs font-medium text-ink inline-flex items-center gap-1.5 shrink-0 transition-colors focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-cobalt"
            title="Add or import a new application architecture in JSON"
          >
            <Plus className="h-3.5 w-3.5 text-cobalt" aria-hidden="true" />
            <span>Add App (JSON)</span>
          </button>
        )}

        <label htmlFor="region-select" className="sr-only">
          Target region
        </label>
        <select
          id="region-select"
          value={region}
          onChange={(e) => onChangeRegion(e.target.value as Region)}
          className="min-h-8 py-1 rounded-md border border-border bg-canvas px-2.5 font-mono text-xs text-ink focus:border-cobalt focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-cobalt transition-colors"
          title="Target region"
        >
          {REGIONS.map((r) => (
            <option key={r.value} value={r.value}>
              {r.label}
            </option>
          ))}
        </select>

        <div
          role="group"
          aria-label="Environment"
          className="inline-flex min-h-8 rounded-md border border-border bg-canvas p-0.5 gap-0.5 shrink-0"
        >
          {(["prod", "dev"] as const).map((env) => {
            const active = environment === env;
            return (
              <button
                key={env}
                type="button"
                onClick={() => onChangeEnvironment(env)}
                aria-pressed={active}
                className={`px-2.5 py-1 text-xs rounded-[5px] transition-colors focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-cobalt ${
                  active
                    ? "bg-surface text-ink font-semibold shadow-2xs border border-border/70"
                    : "font-medium text-ink-muted hover:text-ink"
                }`}
              >
                {env}
              </button>
            );
          })}
        </div>
      </div>

      <div className="flex items-center gap-2.5 shrink-0">
        <div
          role="group"
          aria-label="Cloud providers"
          className="hidden md:inline-flex items-center gap-1"
        >
          {PROVIDERS.map((p) => {
            const active = providers.includes(p.value);
            return (
              <button
                key={p.value}
                type="button"
                onClick={() => onToggleProvider(p.value)}
                aria-pressed={active}
                className={`min-h-7 px-2.5 py-1 rounded-md text-xs border transition-colors focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-cobalt ${
                  active
                    ? "bg-cobalt/[0.06] border-cobalt/40 text-cobalt font-semibold"
                    : "bg-surface border-border font-medium text-ink-muted hover:text-ink hover:bg-canvas"
                }`}
              >
                {p.label}
              </button>
            );
          })}
        </div>

        <div className="h-5 w-px bg-border" aria-hidden="true" />

        <div className="inline-flex items-center gap-1">
          <button
            type="button"
            onClick={onUndo}
            disabled={!canUndo}
            aria-label="Undo"
            title="Undo"
            className="h-8 w-8 inline-flex items-center justify-center rounded-md border border-border bg-surface text-ink-secondary hover:bg-canvas hover:text-ink transition-colors focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-cobalt disabled:opacity-40 disabled:pointer-events-none"
          >
            <Undo2 className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
          <button
            type="button"
            onClick={onRedo}
            disabled={!canRedo}
            aria-label="Redo"
            title="Redo"
            className="h-8 w-8 inline-flex items-center justify-center rounded-md border border-border bg-surface text-ink-secondary hover:bg-canvas hover:text-ink transition-colors focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-cobalt disabled:opacity-40 disabled:pointer-events-none"
          >
            <Redo2 className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </div>

        <button
          type="button"
          onClick={onToggleAgent}
          aria-pressed={agentOpen}
          className={`min-h-8 px-2.5 py-1 rounded-md border text-xs font-medium inline-flex items-center gap-1.5 transition-colors focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-cobalt ${
            agentOpen
              ? "border-cobalt/40 bg-cobalt/[0.06] text-cobalt font-semibold"
              : "border-border bg-surface text-ink-secondary hover:text-ink hover:bg-canvas"
          }`}
        >
          <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Agent</span>
          <span className="rounded-md bg-surface-subtle px-1.5 py-0.5 text-[10px] font-medium text-ink-muted border border-border/80">
            Soon
          </span>
        </button>

        <button
          type="button"
          onClick={onCalculate}
          disabled={isCalculating || providers.length === 0}
          className="min-h-8 px-3.5 py-1 rounded-md bg-cobalt hover:bg-cobalt-hover text-white text-xs font-semibold inline-flex items-center gap-1.5 shadow-2xs transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cobalt disabled:opacity-50 disabled:pointer-events-none"
        >
          {isCalculating && (
            <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
          )}
          <span>{isCalculating ? "Calculating…" : "Calculate Pricing"}</span>
        </button>
      </div>
    </header>
  );
}
