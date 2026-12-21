export const PROVIDER: Record<string, string> = {
  azure: "Azure",
  aws: "AWS",
  gcp: "GCP",
};

export const CATEGORY: Record<string, string> = {
  kubernetes: "Managed Kubernetes",
  app_paas: "Application PaaS",
  container_paas: "Serverless containers",
  iaas: "IaaS virtual machines",
};

const TONE: Record<string, string> = {
  success: "bg-emerald-tint text-emerald-save border-emerald-save/25",
  info: "bg-[#F0F9FF] text-[#075985] border-[#BAE6FD]",
  warning: "bg-amber-tint text-amber-warn border-amber-warn/25",
  error: "bg-[#FEF2F2] text-crimson border-[#FECACA]",
  neutral: "bg-surface-subtle text-ink-secondary border-border",
  primary: "bg-cobalt/[0.08] text-cobalt border-cobalt/25",
};

const STATUS_TONE: Record<string, string> = {
  Draft: "neutral",
  "Data Collection": "info",
  Processing: "info",
  "Needs Information": "warning",
  "Ready for Assessment": "primary",
  "Assessment In Progress": "info",
  "Assessment Completed": "success",
  "Architect Review Required": "warning",
  Reviewed: "success",
  Superseded: "neutral",
  met: "success",
  not_met: "error",
  unknown: "neutral",
  Suitable: "success",
  "Not suitable": "error",
  "Not justified": "warning",
  "Partially assessed": "warning",
  "Not assessed": "neutral",
  Limited: "warning",
  "Meets stated requirement": "success",
  "Gap identified": "error",
  "Requires specialist validation": "warning",
  Confirmed: "success",
  Inferred: "info",
  "To Be Confirmed": "warning",
  validated: "success",
  unvalidated: "neutral",
  conflict: "error",
  populated: "info",
  duplicate: "neutral",
  accepted: "success",
  rejected: "neutral",
  record_created: "info",
  record_duplicate: "neutral",
  unassigned: "warning",
  superseded_by_decision: "neutral",
  Connected: "success",
  "Connection failed": "error",
  "Not configured": "neutral",
  "Incomplete configuration": "warning",
  "Configured — not tested": "info",
  high: "error",
  medium: "warning",
  low: "info",
  info: "neutral",
  Open: "warning",
  Responded: "success",
  Processed: "success",
  Failed: "error",
  Stored: "neutral",
  Uploaded: "info",
  Extracted: "success",
  "Not supported": "warning",
  "No mappable fields found": "neutral",
  High: "success",
  Medium: "warning",
  Low: "error",
};

const DISP_TONE: Record<string, string> = {
  Rehost: "info",
  Replatform: "primary",
  Refactor: "primary",
  Rearchitect: "primary",
  Retain: "neutral",
  Retire: "error",
  NEEDS_INFORMATION: "warning",
};

export function toneClass(t: string): string {
  return TONE[t] ?? TONE.neutral;
}

export function statusTone(s?: string | null): string {
  return (s && STATUS_TONE[s]) || "neutral";
}

export function dispTone(d?: string | null): string {
  return (d && DISP_TONE[d]) || "neutral";
}

export const SOURCE_LABEL: Record<string, string> = {
  user_provided: "User-provided",
  inventory_discovered: "Inventory-discovered",
  extracted: "Extracted",
  ai_inferred: "AI-inferred",
  architect_validated: "Architect-validated",
};

export function fmtDate(s?: string | null): string {
  if (!s) return "—";
  return new Date(s).toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function show(v: unknown): string {
  if (v === null || v === undefined || v === "") return "—";
  if (Array.isArray(v)) return v.join(", ");
  if (typeof v === "object") return JSON.stringify(v);
  return String(v);
}
