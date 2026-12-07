import type { Component, ComponentType } from "@/features/estimator/types";

export type ComponentCategory = "Compute" | "Data" | "Edge & Network";

export interface ComponentTypeMeta {
  type: ComponentType;
  label: string;
  category: ComponentCategory;
  description: string;
}

export const COMPONENT_CATEGORIES: ComponentCategory[] = [
  "Compute",
  "Data",
  "Edge & Network",
];

export const COMPONENT_TYPE_META: Record<ComponentType, ComponentTypeMeta> = {
  web: {
    type: "web",
    label: "Web App",
    category: "Compute",
    description: "Frontend or full-stack web tier on App Service or VMs.",
  },
  api: {
    type: "api",
    label: "API Service",
    category: "Compute",
    description: "Backend REST/GraphQL service on App Service or VMs.",
  },
  container: {
    type: "container",
    label: "Container Pool",
    category: "Compute",
    description: "Managed Kubernetes node pool with vCPU and RAM per node.",
  },
  serverless: {
    type: "serverless",
    label: "Serverless Function",
    category: "Compute",
    description: "Event-driven compute billed by requests and duration.",
  },
  sql_db: {
    type: "sql_db",
    label: "SQL Database",
    category: "Data",
    description: "Managed PostgreSQL or SQL Server relational database.",
  },
  nosql_db: {
    type: "nosql_db",
    label: "NoSQL Database",
    category: "Data",
    description: "Document or key-value store billed by storage and ops.",
  },
  cache: {
    type: "cache",
    label: "In-Memory Cache",
    category: "Data",
    description: "Managed Redis-compatible cache sized by memory.",
  },
  queue: {
    type: "queue",
    label: "Message Queue",
    category: "Data",
    description: "Asynchronous messaging queue billed per operation.",
  },
  object_storage: {
    type: "object_storage",
    label: "Object Storage",
    category: "Data",
    description: "Blob/object store with hot, cool, or archive tiers.",
  },
  cdn: {
    type: "cdn",
    label: "CDN",
    category: "Edge & Network",
    description: "Edge content delivery billed by transfer and requests.",
  },
  load_balancer: {
    type: "load_balancer",
    label: "Load Balancer",
    category: "Edge & Network",
    description: "Layer 4 or Layer 7 traffic distribution and routing.",
  },
};

export const COMPONENT_TYPES_BY_CATEGORY: Record<ComponentCategory, ComponentTypeMeta[]> = {
  Compute: [
    COMPONENT_TYPE_META.web,
    COMPONENT_TYPE_META.api,
    COMPONENT_TYPE_META.container,
    COMPONENT_TYPE_META.serverless,
  ],
  Data: [
    COMPONENT_TYPE_META.sql_db,
    COMPONENT_TYPE_META.nosql_db,
    COMPONENT_TYPE_META.cache,
    COMPONENT_TYPE_META.queue,
    COMPONENT_TYPE_META.object_storage,
  ],
  "Edge & Network": [
    COMPONENT_TYPE_META.cdn,
    COMPONENT_TYPE_META.load_balancer,
  ],
};

function formatCompactCount(n: number): string {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(n % 1_000_000 === 0 ? 0 : 1)}M`;
  if (n >= 1_000) return `${(n / 1_000).toFixed(n % 1_000 === 0 ? 0 : 1)}k`;
  return String(n);
}

export function formatComponentSummary(component: Component): string {
  switch (component.type) {
    case "web":
    case "api":
    case "container": {
      const count = component.instances ?? 1;
      const ha = component.ha ? " · HA" : "";
      return `${component.vcpu} vCPU · ${component.ram_gb} GB · ×${count}${ha}`;
    }
    case "serverless":
      return `${formatCompactCount(component.requests_per_month)} req/mo · ${component.avg_duration_ms} ms`;
    case "sql_db":
      return `${component.engine ?? "postgresql"} · ${component.vcpu} vCPU · ${component.storage_gb} GB`;
    case "nosql_db":
      return `${component.storage_gb} GB · ${formatCompactCount(component.read_ops_per_month)}R/${formatCompactCount(component.write_ops_per_month)}W`;
    case "cache":
      return `${component.memory_gb} GB${component.ha ? " · HA" : ""}`;
    case "queue":
      return `${formatCompactCount(component.operations_per_month)} ops/mo`;
    case "object_storage":
      return `${component.storage_gb} GB · ${component.tier ?? "hot"} · ${component.redundancy ?? "local"}`;
    case "cdn":
      return `${component.data_transfer_gb} GB/mo`;
    case "load_balancer":
      return `L${component.layer ?? 7} · ${component.data_processed_gb} GB/mo`;
  }
}

export function formatMonthlyCost(cost: number): string {
  return `$${cost.toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}
