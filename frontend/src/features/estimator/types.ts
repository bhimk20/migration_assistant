/**
 * TypeScript contract mirroring FastAPI Pydantic models in:
 * - app/models/spec.py
 * - app/models/result.py
 */

export type Region =
  | "ca-central"
  | "ca-east"
  | "us-east"
  | "us-west"
  | "eu-west"
  | "eu-central"
  | "ap-south"
  | "ap-southeast";

export type Environment = "dev" | "prod";

export type Provider = "azure" | "aws" | "gcp";

export type PriceSource = "live" | "cache" | "snapshot";

export type CommitmentKind =
  | "reserved_1y"
  | "reserved_3y"
  | "savings_plan_1y"
  | "savings_plan_3y"
  | "spot";

export type SavingsKind = CommitmentKind | "rightsize" | "dev_schedule";

export interface BaseComponent {
  id: string;
  name?: string | null;
}

export interface BaseComputeComponent extends BaseComponent {
  vcpu: number;
  ram_gb: number;
  instances?: number;
  hours_per_month?: number;
  ha?: boolean;
  interruptible?: boolean;
  avg_cpu_percent?: number | null;
}

export interface WebComponent extends BaseComputeComponent {
  type: "web";
  hosting?: "app_service" | "vm";
}

export interface ApiComponent extends BaseComputeComponent {
  type: "api";
  hosting?: "app_service" | "vm";
}

export interface ContainerComponent extends BaseComputeComponent {
  type: "container";
}

export interface ServerlessComponent extends BaseComponent {
  type: "serverless";
  requests_per_month: number;
  avg_duration_ms: number;
  memory_mb?: number;
}

export interface SqlDbComponent extends BaseComponent {
  type: "sql_db";
  engine?: "postgresql" | "sqlserver";
  vcpu: number;
  ram_gb: number;
  storage_gb: number;
  ha?: boolean;
  hours_per_month?: number;
}

export interface NoSqlDbComponent extends BaseComponent {
  type: "nosql_db";
  storage_gb: number;
  read_ops_per_month: number;
  write_ops_per_month: number;
  ha?: boolean;
}

export interface CacheComponent extends BaseComponent {
  type: "cache";
  memory_gb: number;
  ha?: boolean;
  hours_per_month?: number;
}

export interface QueueComponent extends BaseComponent {
  type: "queue";
  operations_per_month: number;
}

export interface ObjectStorageComponent extends BaseComponent {
  type: "object_storage";
  storage_gb: number;
  tier?: "hot" | "cool" | "archive";
  redundancy?: "local" | "zone" | "geo";
  read_ops_per_month?: number;
  write_ops_per_month?: number;
}

export interface CdnComponent extends BaseComponent {
  type: "cdn";
  data_transfer_gb: number;
  requests_per_month?: number;
}

export interface LoadBalancerComponent extends BaseComponent {
  type: "load_balancer";
  layer?: 4 | 7;
  data_processed_gb: number;
}

export type Component =
  | WebComponent
  | ApiComponent
  | ContainerComponent
  | ServerlessComponent
  | SqlDbComponent
  | NoSqlDbComponent
  | CacheComponent
  | QueueComponent
  | ObjectStorageComponent
  | CdnComponent
  | LoadBalancerComponent;

export type ComponentType = Component["type"];

export interface Connection {
  from: string;
  to: string;
}

export interface ArchitectureSpec {
  name: string;
  description?: string | null;
  region: Region;
  environment?: Environment;
  monthly_egress_gb?: number;
  components: Component[];
  connections?: Connection[];
}

export interface SampleSummary {
  file: string;
  name: string | null;
  description: string | null;
}

export interface LinkedApplicationContext {
  application_id: string;
  application_name: string;
  environment?: string | null;
  criticality?: string | null;
  disposition?: string | null;
}

export interface SavedApplicationSummary {
  id: string;
  application_id: string | null;
  name: string;
  description: string | null;
  region: Region;
  environment: Environment;
  component_count: number;
  created_at: string;
  updated_at: string;
}

export interface SavedApplication extends SavedApplicationSummary {
  spec: ArchitectureSpec;
}

export interface SaveApplicationPayload {
  spec: ArchitectureSpec;
  application_id?: string | null;
}

export interface PriceComponent {
  name: string;
  sku: string;
  meter: string;
  unit: string;
  quantity: number;
  unit_price: number | null;
  hourly_compute: boolean;
  commitment_unit_prices: Partial<Record<CommitmentKind, number>>;
  price_source: PriceSource | null;
  fetched_at: string | null;
  monthly_cost: number | null;
}

export interface ComponentPricing {
  component_id: string;
  component_type: string;
  service: string;
  sku: string;
  items: PriceComponent[];
  assumptions: string[];
  warnings: string[];
  monthly_cost: number;
  unpriced: boolean;
}

export interface SavingsOption {
  component_id: string;
  kind: SavingsKind;
  description: string;
  monthly_savings: number;
  monthly_cost_after: number;
}

export interface ProviderResult {
  provider: Provider;
  supported: boolean;
  message: string | null;
  currency: string;
  region: string | null;
  components: ComponentPricing[];
  total_monthly_cost: number;
  unpriced_count: number;
  savings: SavingsOption[];
  assumptions: string[];
  warnings: string[];
}

export interface RecommendationRequest {
  spec: ArchitectureSpec;
  providers: Provider[];
}

export interface RecommendationResponse {
  architecture: string;
  results: ProviderResult[];
}
