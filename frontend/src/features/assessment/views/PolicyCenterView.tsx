import { useEffect, useState } from "react";
import { ArrowDown, ArrowUp, Plus, Trash2 } from "lucide-react";

import { assessmentPut } from "../api";
import { useAssessmentContext, useAssessmentFetch } from "../hooks/useAssessmentContext";
import { CATEGORY, fmtDate, PROVIDER } from "../lib/labels";
import {
  Button,
  Input,
  Label,
  Loading,
  NativeSelect,
  PageHeader,
  Panel,
} from "../components/common";

function Ordered({
  items,
  labels,
  onChange,
  disabled,
  testId,
}: {
  items: string[];
  labels: Record<string, string>;
  onChange: (next: string[]) => void;
  disabled: boolean;
  testId: string;
}) {
  return (
    <ol className="space-y-1.5" data-testid={testId}>
      {items.map((it, i) => (
        <li
          key={it}
          className="flex items-center gap-2 bg-canvas border border-border rounded-md px-3 py-2 text-sm text-ink"
        >
          <span className="font-semibold text-cobalt w-5">{i + 1}</span>
          <span className="flex-1">{labels[it] || it}</span>
          {!disabled && (
            <>
              <button
                type="button"
                disabled={i === 0}
                onClick={() => {
                  const a = [...items];
                  [a[i - 1], a[i]] = [a[i], a[i - 1]];
                  onChange(a);
                }}
                data-testid={`${testId}-up-${it}`}
                className="text-ink-muted hover:text-ink disabled:opacity-30"
              >
                <ArrowUp className="h-4 w-4" />
              </button>
              <button
                type="button"
                disabled={i === items.length - 1}
                onClick={() => {
                  const a = [...items];
                  [a[i + 1], a[i]] = [a[i], a[i + 1]];
                  onChange(a);
                }}
                data-testid={`${testId}-down-${it}`}
                className="text-ink-muted hover:text-ink disabled:opacity-30"
              >
                <ArrowDown className="h-4 w-4" />
              </button>
            </>
          )}
        </li>
      ))}
    </ol>
  );
}

const list = (s: string) =>
  s
    .split(",")
    .map((x) => x.trim())
    .filter(Boolean);

export function PolicyCenterView() {
  const { programId, programs, can, notify } = useAssessmentContext();
  const program = programs.find((pr) => pr.id === programId);
  const { data, loading, reload } = useAssessmentFetch<any>(
    programId ? `/programs/${programId}/policy` : null,
  );
  const [p, setP] = useState<any>(null);

  useEffect(() => {
    if (data) setP(data.policy);
  }, [data]);

  if (loading || !p) return <Loading />;
  const ro = !can("policy.manage");
  const set = (k: string, v: any) => setP({ ...p, [k]: v });

  const save = async () => {
    try {
      await assessmentPut(`/programs/${programId}/policy`, p);
      notify("Policy saved — applies to new assessment runs");
      reload();
    } catch (e) {
      notify(e instanceof Error ? e.message : "Failed to save policy", "error");
    }
  };

  const txt = (k: string, label: string, isList?: boolean) => (
    <div className="space-y-1">
      <Label>{label}</Label>
      <Input
        disabled={ro}
        value={isList ? (p[k] || []).join(", ") : p[k] || ""}
        onChange={(e) => set(k, isList ? list(e.target.value) : e.target.value)}
        testId={`policy-${k}`}
      />
    </div>
  );

  return (
    <div className="space-y-4">
      <PageHeader
        title="Cloud policy center"
        subtitle={`${program?.name || ""} · version ${data.version}${
          data.updated_at ? ` · updated ${fmtDate(data.updated_at)} by ${data.updated_by}` : ""
        }. Hard restrictions always override weighted preferences.`}
        actions={
          !ro ? (
            <Button onClick={() => void save()} testId="save-policy-button">
              Save policy
            </Button>
          ) : null
        }
      />
      {ro && (
        <p className="text-xs text-ink-muted">
          Read-only: only Platform Administrators can change program policies.
        </p>
      )}
      <div className="grid lg:grid-cols-3 gap-4">
        <Panel title="A. Cloud provider priority">
          <Ordered
            testId="provider-priority"
            items={p.provider_priority}
            labels={PROVIDER}
            onChange={(v) => set("provider_priority", v)}
            disabled={ro}
          />
          <div className="mt-3 space-y-2">
            <Label>Cloud mode</Label>
            <NativeSelect
              className="w-full"
              testId="policy-cloud-mode"
              value={p.cloud_mode}
              onChange={(v) => set("cloud_mode", v)}
              options={[
                { value: "multi_cloud_allowed", label: "Multi-cloud allowed" },
                { value: "single_cloud_mandatory", label: "Single-cloud mandatory" },
              ]}
            />
            {p.cloud_mode === "single_cloud_mandatory" && (
              <NativeSelect
                className="w-full"
                testId="policy-mandated-provider"
                value={p.mandated_provider || ""}
                onChange={(v) => set("mandated_provider", v)}
                placeholder="Mandated provider"
                options={Object.entries(PROVIDER).map(([v, l]) => ({ value: v, label: l }))}
              />
            )}
            <label className="text-sm flex items-center gap-2 text-ink">
              <input
                type="checkbox"
                disabled={ro}
                checked={p.affinity_enabled}
                onChange={(e) => set("affinity_enabled", e.target.checked)}
                data-testid="policy-affinity-enabled"
              />
              Evaluate dependency affinity
            </label>
            <p className="text-xs font-medium text-ink-secondary mt-2">Prohibited providers</p>
            <div className="flex gap-3">
              {Object.entries(PROVIDER).map(([k, l]) => (
                <label key={k} className="text-sm flex items-center gap-1 text-ink">
                  <input
                    type="checkbox"
                    disabled={ro}
                    checked={p.prohibited_providers.includes(k)}
                    onChange={(e) =>
                      set(
                        "prohibited_providers",
                        e.target.checked
                          ? [...p.prohibited_providers, k]
                          : p.prohibited_providers.filter((x: string) => x !== k),
                      )
                    }
                    data-testid={`policy-prohibit-${k}`}
                  />
                  {l}
                </label>
              ))}
            </div>
          </div>
        </Panel>
        <Panel title="B. Application group rules">
          <p className="text-xs text-ink-muted mb-2">
            e.g. business_unit = Payments → AWS. Mark “hard” to make it a mandate.
          </p>
          {p.group_rules.map((r: any, i: number) => (
            <div key={i} className="flex gap-1 mb-2 items-center">
              <Input
                disabled={ro}
                className="h-8 text-xs"
                value={r.field}
                onChange={(e) =>
                  set(
                    "group_rules",
                    p.group_rules.map((x: any, j: number) =>
                      j === i ? { ...x, field: e.target.value } : x,
                    ),
                  )
                }
                placeholder="field"
              />
              <Input
                disabled={ro}
                className="h-8 text-xs"
                value={r.value}
                onChange={(e) =>
                  set(
                    "group_rules",
                    p.group_rules.map((x: any, j: number) =>
                      j === i ? { ...x, value: e.target.value } : x,
                    ),
                  )
                }
                placeholder="value"
              />
              <NativeSelect
                value={r.provider}
                onChange={(v) =>
                  set(
                    "group_rules",
                    p.group_rules.map((x: any, j: number) => (j === i ? { ...x, provider: v } : x)),
                  )
                }
                options={Object.entries(PROVIDER).map(([v, l]) => ({ value: v, label: l }))}
              />
              <label className="text-[11px] flex items-center gap-0.5 text-ink">
                <input
                  type="checkbox"
                  disabled={ro}
                  checked={r.hard}
                  onChange={(e) =>
                    set(
                      "group_rules",
                      p.group_rules.map((x: any, j: number) =>
                        j === i ? { ...x, hard: e.target.checked } : x,
                      ),
                    )
                  }
                />
                hard
              </label>
              {!ro && (
                <button
                  type="button"
                  onClick={() =>
                    set(
                      "group_rules",
                      p.group_rules.filter((_: any, j: number) => j !== i),
                    )
                  }
                  className="text-ink-muted hover:text-crimson"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              )}
            </div>
          ))}
          {!ro && (
            <Button
              size="sm"
              variant="outline"
              onClick={() =>
                set("group_rules", [
                  ...p.group_rules,
                  { field: "business_unit", value: "", provider: "aws", hard: false },
                ])
              }
              testId="add-group-rule"
            >
              <Plus className="h-3.5 w-3.5" />
              Add rule
            </Button>
          )}
        </Panel>
        <Panel title="C. Platform preference order">
          <Ordered
            testId="platform-preference"
            items={p.platform_preference}
            labels={CATEGORY}
            onChange={(v) => set("platform_preference", v)}
            disabled={ro}
          />
          <p className="text-xs text-ink-muted mt-2">
            The first category that is technically suitable and not prohibited is selected.
            Kubernetes is never chosen only because it is ranked first.
          </p>
        </Panel>
      </div>
      <Panel title="D. Hard restrictions">
        <div className="grid md:grid-cols-3 gap-3">
          {txt("prohibited_services", "Prohibited services (comma separated, e.g. Amazon EKS)", true)}
          {txt("approved_services", "Approved services (empty = all)", true)}
          {txt("data_residency", "Data residency restriction")}
          {["azure", "aws", "gcp"].map((c) => (
            <div key={c} className="space-y-1">
              <Label>Approved {PROVIDER[c]} regions</Label>
              <Input
                disabled={ro}
                value={p.approved_regions[c]?.join(", ") || ""}
                onChange={(e) =>
                  set("approved_regions", {
                    ...p.approved_regions,
                    [c]: list(e.target.value),
                  })
                }
                testId={`policy-regions-${c}`}
              />
            </div>
          ))}
          <div className="space-y-1">
            <Label>Landing zones available</Label>
            <div className="flex gap-3 h-9 items-center">
              {["azure", "aws", "gcp"].map((c) => (
                <label key={c} className="text-sm flex items-center gap-1 text-ink">
                  <input
                    type="checkbox"
                    disabled={ro}
                    checked={Boolean(p.landing_zones[c])}
                    onChange={(e) =>
                      set("landing_zones", { ...p.landing_zones, [c]: e.target.checked })
                    }
                    data-testid={`policy-lz-${c}`}
                  />
                  {PROVIDER[c]}
                </label>
              ))}
            </div>
          </div>
          <label className="text-sm flex items-center gap-2 pt-5 text-ink">
            <input
              type="checkbox"
              disabled={ro}
              checked={p.mandatory_landing_zone}
              onChange={(e) => set("mandatory_landing_zone", e.target.checked)}
              data-testid="policy-mandatory-lz"
            />
            Landing zone is mandatory
          </label>
          {txt("required_encryption", "Required encryption")}
          {txt("network_restrictions", "Network restrictions")}
          {txt("mandatory_security_services", "Mandatory security services", true)}
          {txt("required_backup_policy", "Required backup policy")}
          {txt("mandatory_identity_controls", "Mandatory identity controls")}
          {txt("cost_information", "Cost information (if available)")}
          {["azure", "aws", "gcp"].map((c) => (
            <div key={c} className="space-y-1">
              <Label>Existing {PROVIDER[c]} investment</Label>
              <Input
                disabled={ro}
                value={p.existing_investments[c] || ""}
                onChange={(e) =>
                  set("existing_investments", {
                    ...p.existing_investments,
                    [c]: e.target.value,
                  })
                }
              />
            </div>
          ))}
        </div>
      </Panel>
      <Panel title="E. Scoring weights" testId="weights-panel">
        <div className="grid md:grid-cols-4 gap-6">
          {Object.keys(p.weights).map((k) => (
            <div key={k} className="space-y-2">
              <div className="flex justify-between text-sm text-ink">
                <span className="capitalize">
                  {k === "business"
                    ? "Business preference"
                    : k === "affinity"
                      ? "Cloud affinity"
                      : `${k} suitability`}
                </span>
                <span className="tabular-nums font-semibold" data-testid={`weight-${k}-value`}>
                  {p.weights[k]}
                </span>
              </div>
              <input
                type="range"
                disabled={ro}
                min={0}
                max={100}
                step={5}
                value={p.weights[k]}
                onChange={(e) =>
                  set("weights", { ...p.weights, [k]: Number(e.target.value) })
                }
                data-testid={`weight-${k}`}
                className="w-full accent-cobalt"
              />
            </div>
          ))}
        </div>
        <p className="text-xs text-ink-muted mt-3">
          Hard policy eligibility is evaluated first and is not weighted. Overall score = Σ(weight ×
          factor) / Σ weights.
        </p>
      </Panel>
    </div>
  );
}
