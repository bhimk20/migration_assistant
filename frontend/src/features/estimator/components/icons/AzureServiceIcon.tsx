import type { Component, ComponentType } from "@/features/estimator/types";

export type AzureIconKind =
  | "app_service"
  | "vm"
  | "aks"
  | "functions"
  | "sql_database"
  | "postgresql"
  | "cosmos_db"
  | "redis"
  | "service_bus"
  | "blob_storage"
  | "front_door"
  | "load_balancer"
  | "app_gateway"
  | "bandwidth";

export interface ResolveAzureIconInput {
  component?: Component;
  componentType?: ComponentType | string;
  serviceName?: string;
}

export function resolveAzureIconKind({
  component,
  componentType,
  serviceName,
}: ResolveAzureIconInput): AzureIconKind {
  const svc = serviceName?.toLowerCase() ?? "";

  if (svc.includes("virtual machine")) return "vm";
  if (svc.includes("app service")) return "app_service";
  if (svc.includes("kubernetes") || svc.includes("aks")) return "aks";
  if (svc.includes("function")) return "functions";
  if (svc.includes("postgres")) return "postgresql";
  if (svc.includes("sql")) return "sql_database";
  if (svc.includes("cosmos")) return "cosmos_db";
  if (svc.includes("redis")) return "redis";
  if (svc.includes("service bus")) return "service_bus";
  if (svc.includes("blob") || svc.includes("storage")) return "blob_storage";
  if (svc.includes("front door")) return "front_door";
  if (svc.includes("application gateway")) return "app_gateway";
  if (svc.includes("load balancer")) return "load_balancer";
  if (svc.includes("bandwidth") || svc.includes("egress")) return "bandwidth";

  if (component) {
    switch (component.type) {
      case "web":
      case "api":
        return component.hosting === "vm" ? "vm" : "app_service";
      case "container":
        return "aks";
      case "serverless":
        return "functions";
      case "sql_db":
        return component.engine === "sqlserver" ? "sql_database" : "postgresql";
      case "nosql_db":
        return "cosmos_db";
      case "cache":
        return "redis";
      case "queue":
        return "service_bus";
      case "object_storage":
        return "blob_storage";
      case "cdn":
        return "front_door";
      case "load_balancer":
        return component.layer === 4 ? "load_balancer" : "app_gateway";
    }
  }

  switch (componentType) {
    case "web":
    case "api":
      return "app_service";
    case "container":
      return "aks";
    case "serverless":
      return "functions";
    case "sql_db":
      return "sql_database";
    case "nosql_db":
      return "cosmos_db";
    case "cache":
      return "redis";
    case "queue":
      return "service_bus";
    case "object_storage":
      return "blob_storage";
    case "cdn":
      return "front_door";
    case "load_balancer":
      return "app_gateway";
    case "egress":
      return "bandwidth";
    default:
      return "app_service";
  }
}

export const AZURE_ICON_TITLES: Record<AzureIconKind, string> = {
  app_service: "Azure App Service",
  vm: "Azure Virtual Machines",
  aks: "Azure Kubernetes Service (AKS)",
  functions: "Azure Functions",
  sql_database: "Azure SQL Database",
  postgresql: "Azure Database for PostgreSQL",
  cosmos_db: "Azure Cosmos DB",
  redis: "Azure Cache for Redis",
  service_bus: "Azure Service Bus",
  blob_storage: "Azure Blob Storage",
  front_door: "Azure Front Door",
  load_balancer: "Azure Load Balancer",
  app_gateway: "Azure Application Gateway",
  bandwidth: "Azure Bandwidth",
};

export interface AzureServiceIconProps extends ResolveAzureIconInput {
  kind?: AzureIconKind;
  size?: number;
  className?: string;
}

export function AzureServiceIcon({
  kind,
  component,
  componentType,
  serviceName,
  size = 24,
  className = "shrink-0",
}: AzureServiceIconProps) {
  const resolved =
    kind ?? resolveAzureIconKind({ component, componentType, serviceName });
  const title = AZURE_ICON_TITLES[resolved];

  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      role="img"
      aria-label={title}
    >
      <title>{title}</title>
      {renderIconGraphic(resolved)}
    </svg>
  );
}

function renderIconGraphic(kind: AzureIconKind) {
  switch (kind) {
    case "app_service":
      return (
        <>
          <circle cx="12" cy="12" r="9.5" fill="#0078D4" />
          <ellipse
            cx="12"
            cy="12"
            rx="4.4"
            ry="9.2"
            stroke="#50E6FF"
            strokeWidth="1.3"
          />
          <path
            d="M3.2 9.5H20.8M3.2 14.5H20.8"
            stroke="#9CEBFF"
            strokeWidth="1.2"
            strokeLinecap="round"
          />
          <circle cx="16.2" cy="8.2" r="2.2" fill="#FFFFFF" />
          <circle cx="8.2" cy="15.8" r="1.6" fill="#50E6FF" />
        </>
      );

    case "vm":
      return (
        <>
          <rect x="2.5" y="3.5" width="19" height="13.5" rx="1.8" fill="#0078D4" />
          <rect x="4" y="5" width="16" height="10.5" rx="0.8" fill="#005BA1" />
          {/* Isometric cube inside screen */}
          <polygon points="12,6.4 16.2,8.7 12,11 7.8,8.7" fill="#50E6FF" />
          <polygon points="7.8,8.7 12,11 12,14.6 7.8,12.3" fill="#32BEDD" />
          <polygon points="16.2,8.7 12,11 12,14.6 16.2,12.3" fill="#198AB3" />
          <path d="M9.5 17H14.5L15.5 20.5H8.5L9.5 17Z" fill="#198AB3" />
          <rect x="6.5" y="20" width="11" height="1.5" rx="0.75" fill="#0078D4" />
        </>
      );

    case "aks":
      return (
        <>
          {/* Top cube */}
          <polygon points="12,2.5 15.6,4.5 12,6.5 8.4,4.5" fill="#50E6FF" />
          <polygon points="8.4,4.5 12,6.5 12,10.1 8.4,8.1" fill="#0078D4" />
          <polygon points="15.6,4.5 12,6.5 12,10.1 15.6,8.1" fill="#198AB3" />
          {/* Bottom-left cube */}
          <polygon points="7.6,10.8 11.2,12.8 7.6,14.8 4,12.8" fill="#50E6FF" />
          <polygon points="4,12.8 7.6,14.8 7.6,18.4 4,16.4" fill="#0078D4" />
          <polygon points="11.2,12.8 7.6,14.8 7.6,18.4 11.2,16.4" fill="#198AB3" />
          {/* Bottom-right cube */}
          <polygon points="16.4,10.8 20,12.8 16.4,14.8 12.8,12.8" fill="#50E6FF" />
          <polygon points="12.8,12.8 16.4,14.8 16.4,18.4 12.8,16.4" fill="#0078D4" />
          <polygon points="20,12.8 16.4,14.8 16.4,18.4 20,16.4" fill="#198AB3" />
          {/* Center link accent */}
          <circle cx="12" cy="12" r="1.4" fill="#9CEBFF" />
        </>
      );

    case "functions":
      return (
        <>
          <path
            d="M7.5 6.5L3 12L7.5 17.5"
            stroke="#0078D4"
            strokeWidth="2.2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <path
            d="M16.5 6.5L21 12L16.5 17.5"
            stroke="#0078D4"
            strokeWidth="2.2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <polygon
            points="13.8,3.2 8.6,12.5 12.1,12.5 10.2,20.8 16.2,10.8 12.6,10.8"
            fill="#FFB900"
            stroke="#E38B00"
            strokeWidth="0.6"
            strokeLinejoin="round"
          />
        </>
      );

    case "sql_database":
      return (
        <>
          <path
            d="M4.5 6.5V17.5C4.5 19.4 7.9 21 12 21C16.1 21 19.5 19.4 19.5 17.5V6.5H4.5Z"
            fill="#0078D4"
          />
          <ellipse cx="12" cy="6.5" rx="7.5" ry="3.2" fill="#50E6FF" />
          <ellipse cx="12" cy="6.5" rx="5.2" ry="1.8" fill="#198AB3" />
          <text
            x="12"
            y="16.4"
            textAnchor="middle"
            fill="#FFFFFF"
            fontSize="5.8"
            fontWeight="700"
            fontFamily="IBM Plex Sans, sans-serif"
          >
            SQL
          </text>
        </>
      );

    case "postgresql":
      return (
        <>
          <path
            d="M4.5 6.5V17.5C4.5 19.4 7.9 21 12 21C16.1 21 19.5 19.4 19.5 17.5V6.5H4.5Z"
            fill="#005BA1"
          />
          <ellipse cx="12" cy="6.5" rx="7.5" ry="3.2" fill="#50E6FF" />
          <ellipse cx="12" cy="6.5" rx="5.2" ry="1.8" fill="#0078D4" />
          <text
            x="12"
            y="16.4"
            textAnchor="middle"
            fill="#FFFFFF"
            fontSize="5.8"
            fontWeight="700"
            fontFamily="IBM Plex Sans, sans-serif"
          >
            PG
          </text>
        </>
      );

    case "cosmos_db":
      return (
        <>
          <circle cx="12" cy="12" r="6.2" fill="#0078D4" />
          <circle cx="12" cy="12" r="4.3" fill="#32BEDD" />
          <ellipse
            cx="12"
            cy="12"
            rx="10.2"
            ry="3.6"
            transform="rotate(-24 12 12)"
            stroke="#50E6FF"
            strokeWidth="1.6"
          />
          <circle cx="19.6" cy="8.8" r="1.4" fill="#0078D4" />
          <circle cx="5.2" cy="6.2" r="1" fill="#50E6FF" />
          <circle cx="18.2" cy="18.2" r="1.1" fill="#32BEDD" />
        </>
      );

    case "redis":
      return (
        <>
          <polygon points="12,13.6 20.5,17.2 12,20.8 3.5,17.2" fill="#A41E22" />
          <polygon points="12,9.8 20.5,13.4 12,17 3.5,13.4" fill="#D82C20" />
          <polygon points="12,6 20.5,9.6 12,13.2 3.5,9.6" fill="#0078D4" />
          <polygon points="12,3.2 17.5,5.6 12,8 6.5,5.6" fill="#50E6FF" />
        </>
      );

    case "service_bus":
      return (
        <>
          <path
            d="M3 7.5V4.5H21V7.5"
            stroke="#0078D4"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <path
            d="M3 16.5V19.5H21V16.5"
            stroke="#0078D4"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <rect x="6" y="7.8" width="12" height="2.4" rx="0.8" fill="#50E6FF" />
          <rect x="6" y="10.9" width="12" height="2.4" rx="0.8" fill="#32BEDD" />
          <rect x="6" y="14" width="12" height="2.4" rx="0.8" fill="#0078D4" />
        </>
      );

    case "blob_storage":
      return (
        <>
          <rect x="3" y="4" width="18" height="16" rx="2" fill="#0078D4" />
          <rect x="3" y="4" width="18" height="4" rx="2" fill="#005BA1" />
          <rect x="5.2" y="9.6" width="13.6" height="2.4" rx="0.6" fill="#FFFFFF" />
          <rect x="5.2" y="12.9" width="13.6" height="2.4" rx="0.6" fill="#9CEBFF" />
          <rect x="5.2" y="16.2" width="13.6" height="2.4" rx="0.6" fill="#50E6FF" />
        </>
      );

    case "front_door":
      return (
        <>
          <path
            d="M6.8 18.2H17.6C19.8 18.2 21.5 16.5 21.5 14.4C21.5 12.5 20.1 10.9 18.2 10.6C17.6 7.4 14.8 5 11.4 5C7.6 5 4.5 8.1 4.5 11.9C3.2 12.4 2.5 13.7 2.5 15.1C2.5 16.8 4.3 18.2 6.8 18.2Z"
            fill="#0078D4"
          />
          <path
            d="M9.5 18.2V11.2C9.5 9.8 10.6 8.7 12 8.7C13.4 8.7 14.5 9.8 14.5 11.2V18.2H9.5Z"
            fill="#50E6FF"
          />
          <circle cx="13.2" cy="14" r="0.8" fill="#005BA1" />
        </>
      );

    case "load_balancer":
      return (
        <>
          <circle cx="12" cy="12" r="9.5" fill="#0078D4" />
          <circle cx="7.2" cy="12" r="1.8" fill="#FFFFFF" />
          <path
            d="M9 12H16.5M14.2 9.2L17 12L14.2 14.8"
            stroke="#FFFFFF"
            strokeWidth="1.6"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <path
            d="M11 12L15.2 7.4M11 12L15.2 16.6"
            stroke="#50E6FF"
            strokeWidth="1.5"
            strokeLinecap="round"
          />
          <circle cx="15.8" cy="7" r="1.3" fill="#50E6FF" />
          <circle cx="15.8" cy="17" r="1.3" fill="#50E6FF" />
        </>
      );

    case "app_gateway":
      return (
        <>
          <polygon points="12,2.5 20.5,7.2 20.5,16.8 12,21.5 3.5,16.8 3.5,7.2" fill="#0078D4" />
          <polygon points="12,2.5 20.5,7.2 12,11.8 3.5,7.2" fill="#32BEDD" />
          <path
            d="M7.5 14H16.5M14.2 11.6L16.8 14L14.2 16.4"
            stroke="#FFFFFF"
            strokeWidth="1.7"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <circle cx="12" cy="7.2" r="1.6" fill="#FFFFFF" />
        </>
      );

    case "bandwidth":
      return (
        <>
          <rect x="2.5" y="4" width="19" height="16" rx="3" fill="#E6F4FF" />
          <path
            d="M6.5 9.5H17.5M14.8 6.8L17.8 9.5L14.8 12.2"
            stroke="#0078D4"
            strokeWidth="1.9"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <path
            d="M17.5 14.8H6.5M9.2 12.1L6.2 14.8L9.2 17.5"
            stroke="#198AB3"
            strokeWidth="1.9"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </>
      );
  }
}
