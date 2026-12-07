import { useEffect, useRef, useState } from "react";
import { Copy, Trash2 } from "lucide-react";
import { CollapsibleSection } from "@/shared/ui/CollapsibleSection";
import type { Component } from "@/features/estimator/types";
import { COMPONENT_TYPE_META } from "./componentMeta";

export interface ComponentFormProps {
  component: Component;
  onChange: (updated: Component) => void;
  onDuplicate: () => void;
  onDelete: () => void;
  existingIds?: string[];
}

interface NumberFieldProps {
  id: string;
  label: string;
  value: number | null | undefined;
  onChange: (value: number) => void;
  min?: number;
  max?: number;
  step?: number | "any";
  placeholder?: string;
  hint?: string;
}

function NumberField({
  id,
  label,
  value,
  onChange,
  min,
  max,
  step = "any",
  placeholder,
  hint,
}: NumberFieldProps) {
  return (
    <div className="space-y-1">
      <label htmlFor={id} className="block text-xs font-medium text-ink-secondary">
        {label}
      </label>
      <input
        id={id}
        type="number"
        value={value ?? ""}
        min={min}
        max={max}
        step={step}
        placeholder={placeholder}
        onChange={(e) => {
          const parsed = Number(e.target.value);
          if (!Number.isNaN(parsed)) {
            onChange(parsed);
          }
        }}
        className="w-full h-8 rounded border border-border bg-surface px-2.5 font-mono text-xs tabular-nums text-ink focus:border-cobalt focus:outline-none"
      />
      {hint && <p className="text-[11px] text-ink-muted">{hint}</p>}
    </div>
  );
}

interface CheckboxFieldProps {
  id: string;
  label: string;
  checked: boolean;
  onChange: (checked: boolean) => void;
  description?: string;
}

function CheckboxField({
  id,
  label,
  checked,
  onChange,
  description,
}: CheckboxFieldProps) {
  return (
    <label
      htmlFor={id}
      className="flex items-start gap-2.5 rounded border border-border bg-canvas/60 px-3 py-2 cursor-pointer hover:border-border/80"
    >
      <input
        id={id}
        type="checkbox"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
        className="mt-0.5 h-3.5 w-3.5 rounded border-border accent-cobalt"
      />
      <div className="min-w-0">
        <div className="text-xs font-medium text-ink">{label}</div>
        {description && (
          <div className="text-[11px] text-ink-muted">{description}</div>
        )}
      </div>
    </label>
  );
}

interface ResilienceSummary {
  hasFields: boolean;
  hasNonDefault: boolean;
  badge: string;
}

function getResilienceSummary(component: Component): ResilienceSummary {
  switch (component.type) {
    case "web":
    case "api":
    case "container": {
      const tags: string[] = [];
      if (component.ha) tags.push("HA");
      if (component.interruptible) tags.push("Spot");
      if (
        component.hours_per_month !== undefined &&
        component.hours_per_month !== 730
      ) {
        tags.push(`${component.hours_per_month}h/mo`);
      }
      if (component.avg_cpu_percent != null) {
        tags.push(`${component.avg_cpu_percent}% CPU`);
      }
      return {
        hasFields: true,
        hasNonDefault: tags.length > 0,
        badge: tags.length > 0 ? tags.join(" · ") : "Standard",
      };
    }

    case "sql_db":
    case "cache": {
      const tags: string[] = [];
      if (component.ha) tags.push("HA");
      if (
        component.hours_per_month !== undefined &&
        component.hours_per_month !== 730
      ) {
        tags.push(`${component.hours_per_month}h/mo`);
      }
      return {
        hasFields: true,
        hasNonDefault: tags.length > 0,
        badge: tags.length > 0 ? tags.join(" · ") : "Standard",
      };
    }

    case "nosql_db":
      return {
        hasFields: true,
        hasNonDefault: Boolean(component.ha),
        badge: component.ha ? "HA" : "Standard",
      };

    case "object_storage": {
      const redundancy = component.redundancy ?? "local";
      const label =
        redundancy === "zone" ? "ZRS" : redundancy === "geo" ? "GRS" : "LRS";
      return {
        hasFields: true,
        hasNonDefault: redundancy !== "local",
        badge: label,
      };
    }

    case "serverless":
    case "queue":
    case "cdn":
    case "load_balancer":
      return {
        hasFields: false,
        hasNonDefault: false,
        badge: "",
      };
  }
}

export function ComponentForm({
  component,
  onChange,
  onDuplicate,
  onDelete,
  existingIds,
}: ComponentFormProps) {
  const meta = COMPONENT_TYPE_META[component.type];
  const hasDuplicateId =
    existingIds !== undefined &&
    existingIds.filter((id) => id === component.id).length > 1;

  const resilience = getResilienceSummary(component);
  const [advancedOpen, setAdvancedOpen] = useState(resilience.hasNonDefault);
  const isRenamingIdRef = useRef(false);
  const prevComponentIdRef = useRef(component.id);
  const prevComponentTypeRef = useRef(component.type);

  useEffect(() => {
    const idChanged = prevComponentIdRef.current !== component.id;
    const typeChanged = prevComponentTypeRef.current !== component.type;
    prevComponentIdRef.current = component.id;
    prevComponentTypeRef.current = component.type;

    if (isRenamingIdRef.current) {
      isRenamingIdRef.current = false;
      return;
    }

    if (idChanged || typeChanged) {
      setAdvancedOpen(resilience.hasNonDefault);
    }
  }, [component.id, component.type, resilience.hasNonDefault]);

  const renderPrimarySelector = () => {
    switch (component.type) {
      case "web":
      case "api":
        return (
          <div className="space-y-1">
            <label
              htmlFor="field-hosting"
              className="block text-xs font-medium text-ink-secondary"
            >
              Hosting model
            </label>
            <select
              id="field-hosting"
              value={component.hosting ?? "app_service"}
              onChange={(e) =>
                onChange({
                  ...component,
                  hosting: e.target.value as "app_service" | "vm",
                })
              }
              className="w-full h-8 rounded border border-border bg-surface px-2.5 text-xs text-ink focus:border-cobalt focus:outline-none"
            >
              <option value="app_service">Managed App Service / PaaS</option>
              <option value="vm">Virtual Machine (IaaS)</option>
            </select>
          </div>
        );

      case "sql_db":
        return (
          <div className="space-y-1">
            <label
              htmlFor="field-engine"
              className="block text-xs font-medium text-ink-secondary"
            >
              Database engine
            </label>
            <select
              id="field-engine"
              value={component.engine ?? "postgresql"}
              onChange={(e) =>
                onChange({
                  ...component,
                  engine: e.target.value as "postgresql" | "sqlserver",
                })
              }
              className="w-full h-8 rounded border border-border bg-surface px-2.5 text-xs text-ink focus:border-cobalt focus:outline-none"
            >
              <option value="postgresql">PostgreSQL</option>
              <option value="sqlserver">SQL Server</option>
            </select>
          </div>
        );

      case "object_storage":
        return (
          <div className="space-y-1">
            <label
              htmlFor="field-tier"
              className="block text-xs font-medium text-ink-secondary"
            >
              Access tier
            </label>
            <select
              id="field-tier"
              value={component.tier ?? "hot"}
              onChange={(e) =>
                onChange({
                  ...component,
                  tier: e.target.value as "hot" | "cool" | "archive",
                })
              }
              className="w-full h-8 rounded border border-border bg-surface px-2.5 text-xs text-ink focus:border-cobalt focus:outline-none"
            >
              <option value="hot">Hot</option>
              <option value="cool">Cool</option>
              <option value="archive">Archive</option>
            </select>
          </div>
        );

      case "load_balancer":
        return (
          <div className="space-y-1">
            <label
              htmlFor="field-layer"
              className="block text-xs font-medium text-ink-secondary"
            >
              OSI Layer
            </label>
            <select
              id="field-layer"
              value={component.layer ?? 7}
              onChange={(e) =>
                onChange({
                  ...component,
                  layer: Number(e.target.value) as 4 | 7,
                })
              }
              className="w-full h-8 rounded border border-border bg-surface px-2.5 font-mono text-xs text-ink focus:border-cobalt focus:outline-none"
            >
              <option value={7}>Layer 7 (Application / HTTP)</option>
              <option value={4}>Layer 4 (Network / TCP)</option>
            </select>
          </div>
        );

      default:
        return null;
    }
  };

  const renderSizingFields = () => {
    switch (component.type) {
      case "web":
      case "api":
      case "container":
        return (
          <div className="grid grid-cols-2 gap-3">
            <NumberField
              id="field-vcpu"
              label="vCPU per instance"
              value={component.vcpu}
              min={0.25}
              step={0.25}
              onChange={(vcpu) => onChange({ ...component, vcpu })}
            />
            <NumberField
              id="field-ram"
              label="RAM (GB) per instance"
              value={component.ram_gb}
              min={0.5}
              step={0.5}
              onChange={(ram_gb) => onChange({ ...component, ram_gb })}
            />
            <NumberField
              id="field-instances"
              label="Instances"
              value={component.instances ?? 1}
              min={1}
              step={1}
              onChange={(instances) =>
                onChange({ ...component, instances: Math.max(1, Math.round(instances)) })
              }
            />
          </div>
        );

      case "serverless":
        return (
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <NumberField
              id="field-requests"
              label="Requests / month"
              value={component.requests_per_month}
              min={0}
              step={1000}
              onChange={(requests_per_month) =>
                onChange({
                  ...component,
                  requests_per_month: Math.max(0, Math.round(requests_per_month)),
                })
              }
            />
            <NumberField
              id="field-duration"
              label="Avg duration (ms)"
              value={component.avg_duration_ms}
              min={1}
              step={10}
              onChange={(avg_duration_ms) =>
                onChange({
                  ...component,
                  avg_duration_ms: Math.max(1, Math.round(avg_duration_ms)),
                })
              }
            />
            <NumberField
              id="field-memory-mb"
              label="Memory (MB)"
              value={component.memory_mb ?? 512}
              min={128}
              step={64}
              onChange={(memory_mb) =>
                onChange({
                  ...component,
                  memory_mb: Math.max(128, Math.round(memory_mb)),
                })
              }
            />
          </div>
        );

      case "sql_db":
        return (
          <div className="grid grid-cols-2 gap-3">
            <NumberField
              id="field-vcpu"
              label="vCPU"
              value={component.vcpu}
              min={1}
              step={1}
              onChange={(vcpu) => onChange({ ...component, vcpu })}
            />
            <NumberField
              id="field-ram"
              label="RAM (GB)"
              value={component.ram_gb}
              min={1}
              step={1}
              onChange={(ram_gb) => onChange({ ...component, ram_gb })}
            />
            <NumberField
              id="field-storage"
              label="Storage (GB)"
              value={component.storage_gb}
              min={1}
              step={10}
              onChange={(storage_gb) => onChange({ ...component, storage_gb })}
            />
          </div>
        );

      case "nosql_db":
        return (
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <NumberField
              id="field-storage"
              label="Storage (GB)"
              value={component.storage_gb}
              min={1}
              step={10}
              onChange={(storage_gb) => onChange({ ...component, storage_gb })}
            />
            <NumberField
              id="field-read-ops"
              label="Read ops / month"
              value={component.read_ops_per_month}
              min={0}
              step={10000}
              onChange={(read_ops_per_month) =>
                onChange({
                  ...component,
                  read_ops_per_month: Math.max(0, Math.round(read_ops_per_month)),
                })
              }
            />
            <NumberField
              id="field-write-ops"
              label="Write ops / month"
              value={component.write_ops_per_month}
              min={0}
              step={10000}
              onChange={(write_ops_per_month) =>
                onChange({
                  ...component,
                  write_ops_per_month: Math.max(0, Math.round(write_ops_per_month)),
                })
              }
            />
          </div>
        );

      case "cache":
        return (
          <NumberField
            id="field-memory-gb"
            label="Memory (GB)"
            value={component.memory_gb}
            min={0.5}
            step={0.5}
            onChange={(memory_gb) => onChange({ ...component, memory_gb })}
          />
        );

      case "queue":
        return (
          <NumberField
            id="field-ops"
            label="Operations / month"
            value={component.operations_per_month}
            min={0}
            step={100000}
            onChange={(operations_per_month) =>
              onChange({
                ...component,
                operations_per_month: Math.max(0, Math.round(operations_per_month)),
              })
            }
          />
        );

      case "object_storage":
        return (
          <>
            <NumberField
              id="field-storage"
              label="Storage (GB)"
              value={component.storage_gb}
              min={1}
              step={50}
              onChange={(storage_gb) => onChange({ ...component, storage_gb })}
            />
            <div className="grid grid-cols-2 gap-3">
              <NumberField
                id="field-read-ops"
                label="Read ops / month"
                value={component.read_ops_per_month ?? 0}
                min={0}
                step={10000}
                onChange={(read_ops_per_month) =>
                  onChange({
                    ...component,
                    read_ops_per_month: Math.max(0, Math.round(read_ops_per_month)),
                  })
                }
              />
              <NumberField
                id="field-write-ops"
                label="Write ops / month"
                value={component.write_ops_per_month ?? 0}
                min={0}
                step={10000}
                onChange={(write_ops_per_month) =>
                  onChange({
                    ...component,
                    write_ops_per_month: Math.max(0, Math.round(write_ops_per_month)),
                  })
                }
              />
            </div>
          </>
        );

      case "cdn":
        return (
          <div className="grid grid-cols-2 gap-3">
            <NumberField
              id="field-transfer"
              label="Data transfer (GB / month)"
              value={component.data_transfer_gb}
              min={0}
              step={50}
              onChange={(data_transfer_gb) =>
                onChange({ ...component, data_transfer_gb })
              }
            />
            <NumberField
              id="field-requests"
              label="Requests / month"
              value={component.requests_per_month ?? 0}
              min={0}
              step={100000}
              onChange={(requests_per_month) =>
                onChange({
                  ...component,
                  requests_per_month: Math.max(0, Math.round(requests_per_month)),
                })
              }
            />
          </div>
        );

      case "load_balancer":
        return (
          <NumberField
            id="field-data-processed"
            label="Data processed (GB / month)"
            value={component.data_processed_gb}
            min={0}
            step={50}
            onChange={(data_processed_gb) =>
              onChange({ ...component, data_processed_gb })
            }
          />
        );
    }
  };

  const renderResilienceFields = () => {
    switch (component.type) {
      case "web":
      case "api":
      case "container":
        return (
          <>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 items-end">
              <NumberField
                id="field-hours"
                label="Hours / month"
                value={component.hours_per_month ?? 730}
                min={1}
                max={730}
                step={1}
                onChange={(hours_per_month) =>
                  onChange({
                    ...component,
                    hours_per_month: Math.min(730, Math.max(1, hours_per_month)),
                  })
                }
              />
              <div className="space-y-1">
                <label
                  htmlFor="field-avg-cpu"
                  className="block text-xs font-medium text-ink-secondary"
                >
                  Average CPU utilization (%) — optional
                </label>
                <input
                  id="field-avg-cpu"
                  type="number"
                  min={0}
                  max={100}
                  step={1}
                  placeholder="e.g. 35 (used for rightsizing)"
                  value={component.avg_cpu_percent ?? ""}
                  onChange={(e) => {
                    if (e.target.value === "") {
                      onChange({ ...component, avg_cpu_percent: null });
                      return;
                    }
                    const parsed = Number(e.target.value);
                    if (!Number.isNaN(parsed)) {
                      onChange({
                        ...component,
                        avg_cpu_percent: Math.min(100, Math.max(0, parsed)),
                      });
                    }
                  }}
                  className="w-full h-8 rounded border border-border bg-surface px-2.5 font-mono text-xs tabular-nums text-ink focus:border-cobalt focus:outline-none"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              <CheckboxField
                id="field-ha"
                label="High availability"
                description="Multi-zone / redundant deployment"
                checked={Boolean(component.ha)}
                onChange={(ha) => onChange({ ...component, ha })}
              />
              <CheckboxField
                id="field-interruptible"
                label="Interruptible / Spot"
                description="Eligible for spot/preemptible pricing"
                checked={Boolean(component.interruptible)}
                onChange={(interruptible) => onChange({ ...component, interruptible })}
              />
            </div>
          </>
        );

      case "sql_db":
        return (
          <>
            <NumberField
              id="field-hours"
              label="Hours / month"
              value={component.hours_per_month ?? 730}
              min={1}
              max={730}
              step={1}
              onChange={(hours_per_month) =>
                onChange({
                  ...component,
                  hours_per_month: Math.min(730, Math.max(1, hours_per_month)),
                })
              }
            />
            <CheckboxField
              id="field-ha"
              label="High availability"
              description="Standby replica / multi-AZ failover"
              checked={Boolean(component.ha)}
              onChange={(ha) => onChange({ ...component, ha })}
            />
          </>
        );

      case "nosql_db":
        return (
          <CheckboxField
            id="field-ha"
            label="High availability"
            description="Multi-region or multi-zone replication"
            checked={Boolean(component.ha)}
            onChange={(ha) => onChange({ ...component, ha })}
          />
        );

      case "cache":
        return (
          <>
            <NumberField
              id="field-hours"
              label="Hours / month"
              value={component.hours_per_month ?? 730}
              min={1}
              max={730}
              step={1}
              onChange={(hours_per_month) =>
                onChange({
                  ...component,
                  hours_per_month: Math.min(730, Math.max(1, hours_per_month)),
                })
              }
            />
            <CheckboxField
              id="field-ha"
              label="High availability"
              description="Primary + replica node pair"
              checked={Boolean(component.ha)}
              onChange={(ha) => onChange({ ...component, ha })}
            />
          </>
        );

      case "object_storage":
        return (
          <div className="space-y-1">
            <label
              htmlFor="field-redundancy"
              className="block text-xs font-medium text-ink-secondary"
            >
              Redundancy
            </label>
            <select
              id="field-redundancy"
              value={component.redundancy ?? "local"}
              onChange={(e) =>
                onChange({
                  ...component,
                  redundancy: e.target.value as "local" | "zone" | "geo",
                })
              }
              className="w-full h-8 rounded border border-border bg-surface px-2.5 text-xs text-ink focus:border-cobalt focus:outline-none"
            >
              <option value="local">Local (LRS)</option>
              <option value="zone">Zone (ZRS)</option>
              <option value="geo">Geo (GRS)</option>
            </select>
          </div>
        );

      default:
        return null;
    }
  };

  const primarySelector = renderPrimarySelector();

  return (
    <div className="rounded border border-border bg-surface">
      <div className="px-4 py-3 border-b border-border flex items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="flex items-center gap-2 min-w-0">
            <h2 className="text-sm font-semibold text-ink truncate">
              {component.name || component.id}
            </h2>
            <span className="shrink-0 whitespace-nowrap rounded bg-surface-subtle px-2 py-0.5 font-mono text-[11px] text-ink-secondary border border-border/60">
              {meta.label}
            </span>
          </div>
          <p className="text-xs text-ink-muted mt-0.5">{meta.description}</p>
        </div>

        <div className="flex items-center gap-1 shrink-0">
          <button
            type="button"
            onClick={onDuplicate}
            aria-label="Duplicate component"
            title="Duplicate component"
            className="h-7 w-7 rounded border border-border bg-surface hover:bg-canvas text-ink-secondary hover:text-ink inline-flex items-center justify-center transition-colors"
          >
            <Copy className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
          <button
            type="button"
            onClick={onDelete}
            aria-label="Delete component"
            title="Delete component"
            className="h-7 w-7 rounded border border-border bg-surface hover:border-crimson/40 hover:bg-crimson/5 text-crimson inline-flex items-center justify-center transition-colors"
          >
            <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </div>
      </div>

      <div className="p-4 space-y-3">
        <CollapsibleSection
          title="Basics"
          variant="compact"
          defaultOpen
          headingLevel={3}
          contentClassName="pt-2 space-y-3"
        >
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div className="space-y-1">
              <label
                htmlFor="field-id"
                className="block text-xs font-medium text-ink-secondary"
              >
                Component ID
              </label>
              <input
                id="field-id"
                type="text"
                value={component.id}
                onChange={(e) => {
                  isRenamingIdRef.current = true;
                  onChange({ ...component, id: e.target.value });
                }}
                className={`w-full h-8 rounded border bg-surface px-2.5 font-mono text-xs text-ink focus:outline-none ${
                  hasDuplicateId || component.id.trim().length === 0
                    ? "border-crimson focus:border-crimson"
                    : "border-border focus:border-cobalt"
                }`}
              />
              {hasDuplicateId && (
                <p className="text-[11px] text-crimson">
                  Component ID must be unique.
                </p>
              )}
              {component.id.trim().length === 0 && (
                <p className="text-[11px] text-crimson">
                  Component ID is required.
                </p>
              )}
            </div>

            <div className="space-y-1">
              <label
                htmlFor="field-name"
                className="block text-xs font-medium text-ink-secondary"
              >
                Display name
              </label>
              <input
                id="field-name"
                type="text"
                value={component.name ?? ""}
                placeholder="Optional human-readable label"
                onChange={(e) =>
                  onChange({
                    ...component,
                    name: e.target.value === "" ? null : e.target.value,
                  })
                }
                className="w-full h-8 rounded border border-border bg-surface px-2.5 text-xs text-ink focus:border-cobalt focus:outline-none"
              />
            </div>
          </div>

          {primarySelector}
        </CollapsibleSection>

        <div className="h-px bg-border" aria-hidden="true" />

        <CollapsibleSection
          title="Sizing & Capacity"
          variant="compact"
          defaultOpen
          headingLevel={3}
          contentClassName="pt-2 space-y-3"
        >
          {renderSizingFields()}
        </CollapsibleSection>

        {resilience.hasFields && (
          <>
            <div className="h-px bg-border" aria-hidden="true" />

            <CollapsibleSection
              title="Resilience & Advanced"
              badge={resilience.badge}
              variant="compact"
              open={advancedOpen}
              onOpenChange={setAdvancedOpen}
              headingLevel={3}
              contentClassName="pt-2 space-y-3"
            >
              {renderResilienceFields()}
            </CollapsibleSection>
          </>
        )}
      </div>
    </div>
  );
}
