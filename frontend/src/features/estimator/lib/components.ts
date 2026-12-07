import type {
  ArchitectureSpec,
  Component,
  ComponentType,
  Provider,
  ProviderResult,
  Region,
} from "@/features/estimator/types";

export const REGIONS: { value: Region; label: string }[] = [
  { value: "ca-central", label: "Canada Central" },
  { value: "ca-east", label: "Canada East" },
  { value: "us-east", label: "US East" },
  { value: "us-west", label: "US West" },
  { value: "eu-west", label: "EU West" },
  { value: "eu-central", label: "EU Central" },
  { value: "ap-south", label: "AP South" },
  { value: "ap-southeast", label: "AP Southeast" },
];

export const PROVIDERS: { value: Provider; label: string }[] = [
  { value: "azure", label: "Azure" },
  { value: "aws", label: "AWS" },
  { value: "gcp", label: "GCP" },
];

export const COMPONENT_CATEGORIES = [
  "Compute",
  "Data",
  "Edge & Network",
] as const;

export type ComponentCategory = (typeof COMPONENT_CATEGORIES)[number];

export interface ComponentMeta {
  label: string;
  shortLabel: string;
  category: ComponentCategory;
  description: string;
  accent: string;
}

export const COMPONENT_META: Record<ComponentType, ComponentMeta> = {
  web: {
    label: "Web App",
    shortLabel: "Web",
    category: "Compute",
    description: "Managed web hosting or VM-backed frontend tier",
    accent: "#2563eb",
  },
  api: {
    label: "API Service",
    shortLabel: "API",
    category: "Compute",
    description: "REST or GraphQL backend service",
    accent: "#4f46e5",
  },
  container: {
    label: "Container Pool",
    shortLabel: "K8s",
    category: "Compute",
    description: "Managed Kubernetes node pool",
    accent: "#0891b2",
  },
  serverless: {
    label: "Serverless",
    shortLabel: "FaaS",
    category: "Compute",
    description: "Event-driven functions billed per invocation",
    accent: "#7c3aed",
  },
  sql_db: {
    label: "SQL Database",
    shortLabel: "SQL",
    category: "Data",
    description: "Managed PostgreSQL or SQL Server instance",
    accent: "#059669",
  },
  nosql_db: {
    label: "NoSQL Database",
    shortLabel: "NoSQL",
    category: "Data",
    description: "Distributed key-value or document store",
    accent: "#10b981",
  },
  cache: {
    label: "Cache",
    shortLabel: "Cache",
    category: "Data",
    description: "In-memory Redis-compatible cache",
    accent: "#d97706",
  },
  queue: {
    label: "Message Queue",
    shortLabel: "Queue",
    category: "Data",
    description: "Asynchronous message broker and pub/sub",
    accent: "#ea580c",
  },
  object_storage: {
    label: "Object Storage",
    shortLabel: "Blob",
    category: "Data",
    description: "Durable blob/object storage with tiering",
    accent: "#ca8a04",
  },
  cdn: {
    label: "CDN",
    shortLabel: "CDN",
    category: "Edge & Network",
    description: "Global edge content delivery network",
    accent: "#db2777",
  },
  load_balancer: {
    label: "Load Balancer",
    shortLabel: "LB",
    category: "Edge & Network",
    description: "Layer 4 or Layer 7 traffic distribution",
    accent: "#e11d48",
  },
};

export function generateUniqueId(
  prefix: string,
  existingIds: string[],
): string {
  const existing = new Set(existingIds);
  let index = 1;
  while (existing.has(`${prefix}_${index}`)) {
    index += 1;
  }
  return `${prefix}_${index}`;
}

export function createDefaultComponent(
  type: ComponentType,
  existingIds: string[],
): Component {
  const id = generateUniqueId(type, existingIds);
  const label = COMPONENT_META[type].label;

  switch (type) {
    case "web":
      return {
        id,
        name: label,
        type: "web",
        hosting: "app_service",
        vcpu: 2,
        ram_gb: 4,
        instances: 1,
        hours_per_month: 730,
        ha: false,
        interruptible: false,
      };
    case "api":
      return {
        id,
        name: label,
        type: "api",
        hosting: "app_service",
        vcpu: 2,
        ram_gb: 4,
        instances: 1,
        hours_per_month: 730,
        ha: false,
        interruptible: false,
      };
    case "container":
      return {
        id,
        name: label,
        type: "container",
        vcpu: 4,
        ram_gb: 8,
        instances: 2,
        hours_per_month: 730,
        ha: false,
        interruptible: false,
      };
    case "serverless":
      return {
        id,
        name: label,
        type: "serverless",
        requests_per_month: 1_000_000,
        avg_duration_ms: 200,
        memory_mb: 512,
      };
    case "sql_db":
      return {
        id,
        name: label,
        type: "sql_db",
        engine: "postgresql",
        vcpu: 2,
        ram_gb: 8,
        storage_gb: 100,
        ha: false,
        hours_per_month: 730,
      };
    case "nosql_db":
      return {
        id,
        name: label,
        type: "nosql_db",
        storage_gb: 50,
        read_ops_per_month: 1_000_000,
        write_ops_per_month: 500_000,
        ha: false,
      };
    case "cache":
      return {
        id,
        name: label,
        type: "cache",
        memory_gb: 1,
        ha: false,
        hours_per_month: 730,
      };
    case "queue":
      return {
        id,
        name: label,
        type: "queue",
        operations_per_month: 1_000_000,
      };
    case "object_storage":
      return {
        id,
        name: label,
        type: "object_storage",
        storage_gb: 100,
        tier: "hot",
        redundancy: "local",
        read_ops_per_month: 100_000,
        write_ops_per_month: 10_000,
      };
    case "cdn":
      return {
        id,
        name: label,
        type: "cdn",
        data_transfer_gb: 100,
        requests_per_month: 1_000_000,
      };
    case "load_balancer":
      return {
        id,
        name: label,
        type: "load_balancer",
        layer: 7,
        data_processed_gb: 100,
      };
  }
}

export function formatNumber(value: number): string {
  return new Intl.NumberFormat("en-US", {
    maximumFractionDigits: 2,
  }).format(value);
}

function formatCompactCount(value: number): string {
  if (value >= 1_000_000_000) {
    return `${formatNumber(value / 1_000_000_000)}B`;
  }
  if (value >= 1_000_000) {
    return `${formatNumber(value / 1_000_000)}M`;
  }
  if (value >= 1_000) {
    return `${formatNumber(value / 1_000)}K`;
  }
  return formatNumber(value);
}

export function summarizeComponent(c: Component): string {
  switch (c.type) {
    case "web":
    case "api":
    case "container": {
      const count = c.instances ?? 1;
      const base = `${c.vcpu} vCPU · ${c.ram_gb} GB × ${count}`;
      return c.ha ? `${base} · HA` : base;
    }
    case "serverless":
      return `${formatCompactCount(c.requests_per_month)} req/mo · ${c.avg_duration_ms} ms · ${c.memory_mb ?? 512} MB`;
    case "sql_db": {
      const engine = c.engine === "sqlserver" ? "SQL Server" : "PostgreSQL";
      const base = `${engine} · ${c.vcpu} vCPU · ${c.storage_gb} GB`;
      return c.ha ? `${base} · HA` : base;
    }
    case "nosql_db": {
      const base = `${c.storage_gb} GB · ${formatCompactCount(c.read_ops_per_month)}R/${formatCompactCount(c.write_ops_per_month)}W`;
      return c.ha ? `${base} · HA` : base;
    }
    case "cache":
      return c.ha ? `${c.memory_gb} GB · HA` : `${c.memory_gb} GB`;
    case "queue":
      return `${formatCompactCount(c.operations_per_month)} ops/mo`;
    case "object_storage":
      return `${c.storage_gb} GB · ${c.tier ?? "hot"} · ${c.redundancy ?? "local"}`;
    case "cdn":
      return `${c.data_transfer_gb} GB transfer`;
    case "load_balancer":
      return `L${c.layer ?? 7} · ${c.data_processed_gb} GB`;
  }
}

export function formatCurrency(
  amount: number | null | undefined,
  currency = "CAD",
): string {
  if (amount === null || amount === undefined || Number.isNaN(amount)) {
    return "Unpriced";
  }
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency,
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(amount);
}

function triggerDownload(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

function slugify(name: string): string {
  return (
    name
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-|-$/g, "") || "architecture"
  );
}

export function exportSpecAsJson(spec: ArchitectureSpec): void {
  const json = JSON.stringify(spec, null, 2);
  const blob = new Blob([json], { type: "application/json;charset=utf-8" });
  triggerDownload(blob, `${slugify(spec.name)}.json`);
}

function escapeCsvCell(value: string | number | boolean | null | undefined): string {
  const str = value === null || value === undefined ? "" : String(value);
  if (/[",\n\r]/.test(str)) {
    return `"${str.replace(/"/g, '""')}"`;
  }
  return str;
}

export function exportPricingAsCsv(
  result: ProviderResult,
  architectureName: string,
): void {
  const headers = [
    "Provider",
    "Component ID",
    "Type",
    "Service",
    "SKU",
    "Item",
    "Quantity",
    "Unit",
    "Unit Price",
    "Monthly Cost",
    "Currency",
  ];
  const rows: string[] = [headers.map(escapeCsvCell).join(",")];

  for (const comp of result.components) {
    if (comp.items.length === 0) {
      rows.push(
        [
          result.provider,
          comp.component_id,
          comp.component_type,
          comp.service,
          comp.sku,
          "",
          "",
          "",
          "",
          comp.unpriced ? "Unpriced" : comp.monthly_cost.toFixed(2),
          result.currency,
        ]
          .map(escapeCsvCell)
          .join(","),
      );
      continue;
    }

    for (const item of comp.items) {
      rows.push(
        [
          result.provider,
          comp.component_id,
          comp.component_type,
          comp.service,
          item.sku || comp.sku,
          item.name,
          item.quantity,
          item.unit,
          item.unit_price ?? "",
          item.monthly_cost !== null ? item.monthly_cost.toFixed(2) : "Unpriced",
          result.currency,
        ]
          .map(escapeCsvCell)
          .join(","),
      );
    }
  }

  const blob = new Blob([rows.join("\n")], { type: "text/csv;charset=utf-8" });
  triggerDownload(
    blob,
    `${slugify(architectureName)}-${result.provider}-pricing.csv`,
  );
}
