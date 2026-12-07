/**
 * TypeScript types mirroring backend `app/dependency/models.py` (Phases 1-8).
 * Kept strictly decoupled from `features/estimator/types.ts`.
 */

export type DependencyTab =
  | "overview"
  | "graph"
  | "matrix"
  | "shared"
  | "components"
  | "groups"
  | "bom";

export type GraphStatusFilter = "all" | "confirmed" | "inferred";

export type NeutralRegion =
  | "ca-central"
  | "ca-east"
  | "us-east"
  | "us-west"
  | "eu-west"
  | "eu-central"
  | "ap-south"
  | "ap-southeast";

// ----- Phase 1: Ingest & Inventory -----

export interface IngestReport {
  files_found: Record<string, number>;
  records_loaded: Record<string, number>;
  servers: number;
  reviews: number;
  warnings: string[];
  errors: string[];
}

export interface InventorySummary {
  server_counts_by_status: Record<string, number>;
  server_counts_by_method: Record<string, number>;
  review_count: number;
  reviews_by_reason: Record<string, number>;
  source_record_counts_by_source: Record<string, number>;
  application_count: number;
  service_count: number;
}

export interface ReviewCandidate {
  source: string;
  source_file: string;
  source_row: number;
  raw_name: string;
  short_name: string;
  fqdn: string | null;
  ip: string | null;
  serial: string;
  status: string;
}

export interface ReviewItem {
  id: number;
  reason: string;
  short_name: string;
  detail: {
    candidates?: ReviewCandidate[];
    [key: string]: unknown;
  };
}

export interface ApplicationSummary {
  application_id: string;
  application_name: string;
  environment: string | null;
  criticality: string | null;
  disposition: string | null;
}

export interface FileProfileEntry {
  file: string;
  row_count: number;
  columns: string[];
  duplicate_rows?: number;
  null_pct?: Record<string, number>;
}

export type DataProfile = Record<string, FileProfileEntry[]>;

// ----- Phase 2: Relationship Resolver -----

export interface ResolvedService {
  service_id: string;
  service_name: string;
  environment: string | null;
  rel_type: string;
  rel_type_raw: string | null;
  evidence_source: string;
  evidence_reference: string;
  validation_status: string;
}

export interface ResolvedServer {
  resource_id: string;
  hostname: string;
  fqdn: string | null;
  ip_address: string | null;
  os: string | null;
  status: string;
  cpu: number | null;
  ram_gb: number | null;
  disk_gb: number | null;
  match_method: string;
  confidence: string;
  service_id?: string;
  rel_type?: string;
  rel_type_raw?: string | null;
  evidence_source?: string;
  evidence_reference?: string;
  validation_status?: string;
}

export interface UnresolvedReference {
  id?: number;
  application_id: string | null;
  service_id: string | null;
  ref_type: string;
  raw_reference: string;
  evidence_source: string;
  evidence_reference: string;
  reason: string;
}

export interface RelationshipEdge {
  source_id: string;
  target_id: string;
  rel_type: string | null;
  rel_type_raw: string | null;
  evidence_source: string | null;
  evidence_reference: string | null;
  validation_status: string | null;
}

export interface ApplicationResolutionResponse {
  application: {
    application_id: string;
    application_name: string;
    environment: string | null;
    criticality: string | null;
    disposition: string | null;
  };
  services: ResolvedService[];
  servers_current: ResolvedServer[];
  servers_retired: ResolvedServer[];
  unresolved: UnresolvedReference[];
  edges: RelationshipEdge[];
}

// ----- Phase 3: Shared Infrastructure -----

export interface SharedPeerAssociation {
  peer_app_id: string;
  peer_app_name: string;
  path: string[];
  relationship: string;
  evidence_source: string;
  evidence_reference: string;
  validation_status: string;
}

export interface SharedResourceItem {
  resource_id: string;
  hostname: string;
  fqdn: string | null;
  ip_address: string | null;
  status: string;
  identity_status: string;
  distinct_app_count: number;
  environment: string | null;
  support_group: string | null;
  peers: SharedPeerAssociation[];
}

export interface RetiredSharedHistoryItem {
  resource_id?: string;
  shared_resource_id?: string;
  hostname?: string;
  peer_app_id: string;
  peer_app_name?: string;
  path: string[];
  relationship: string;
  evidence_source: string;
  evidence_reference: string;
  validation_status: string;
}

export interface ApplicationSharedResponse {
  application_id: string;
  application_name: string;
  validation_note: string;
  shared_resources: SharedResourceItem[];
  retired_shared_history: RetiredSharedHistoryItem[];
}

// ----- Phase 4: Dependency Classification -----

export interface DependencyMatrixRow {
  source: string;
  target: string;
  relationship: string;
  evidence_status: string;
  evidence_reference: string;
  evidence_source: string;
  reason: string;
}

export interface DependencyMatrixResponse {
  application_id: string;
  application_name: string;
  confirmed: DependencyMatrixRow[];
  potential: DependencyMatrixRow[];
  unknown: DependencyMatrixRow[];
}

// ----- Phase 5: Decomposition -----

export interface DecomposedComponent {
  component_id: string;
  application_id: string;
  component_type: string;
  technology: string | null;
  resource_id: string | null;
  validation_status: string;
  rule_id: string;
  evidence_source: string;
  evidence_reference: string;
  is_shared?: boolean;
}

export interface ApplicationComponentsResponse {
  application_id: string;
  application_name: string;
  components_by_tier: Record<string, DecomposedComponent[]>;
  total_components: number;
}

// ----- Phase 6: Dependency Graph -----

export interface GraphNodeData {
  id: string;
  node_type: string;
  label: string;
  depth: number;
  path_strength: string;
  status: string | null;
  metadata: Record<string, unknown>;
}

export interface GraphEdgeData {
  source: string;
  target: string;
  rel_type: string;
  evidence_source: string;
  evidence_reference: string;
  validation_status: string;
}

export interface DependencyGraphResponse {
  application_id: string;
  depth: number;
  status_filter: string;
  nodes: GraphNodeData[];
  edges: GraphEdgeData[];
}

// ----- Phase 7: Migration Groups -----

export interface MigrationRecommendation {
  group_id: string;
  application_id: string;
  related_application_id: string | null;
  reason: string;
  evidence: string[];
  recommendation: string;
  rule_id: string;
  review_status: string;
}

export interface MigrationGroupsResponse {
  application_id: string;
  application_name: string;
  recommendations: MigrationRecommendation[];
}

// ----- Phase 8: Cost BOM -----

export interface BomResourceItem {
  resource_id: string;
  hostname: string;
  fqdn: string | null;
  status: string;
  os: string | null;
  component_type: string | null;
  technology: string | null;
  cpu: number | null;
  ram_gb: number | null;
  disk_gb: number | null;
  source_evidence: Record<string, unknown>;
  // Shared-only fields:
  allocation_share?: number;
  allocation_flag?: string;
  distinct_app_count?: number;
  allocation_note?: string;
  allocated_cpu?: number | null;
  allocated_ram_gb?: number | null;
  allocated_disk_gb?: number | null;
}

export interface UnresolvedSizingItem {
  resource_id: string;
  hostname: string;
  missing_fields: string[];
  reason: string;
}

export interface ApplicationBomResponse {
  application_id: string;
  application_name: string;
  environment: string | null;
  criticality: string | null;
  dedicated_resources: BomResourceItem[];
  shared_resources: BomResourceItem[];
  connectivity_requirements: Record<string, unknown>[];
  storage_requirements: Record<string, unknown>[];
  backup_requirements: Record<string, unknown>[];
  accepted_migration_groups: MigrationRecommendation[];
  unresolved_sizing: UnresolvedSizingItem[];
  sizing_precedence: string[];
}

// ----- Data Sources Upload & Schema Validation -----

export interface SourceSchemaInfo {
  source: string;
  label: string;
  description: string;
  required_columns: string[];
  allow_multiple: boolean;
}

export interface UploadedSourceFile {
  filename: string;
  detected_source: string;
  sheet: string | null;
  size_bytes: number;
  matched_columns_count: number;
  required_columns_count: number;
  modified_at: string;
}

export interface SourcesStatusResponse {
  schemas: SourceSchemaInfo[];
  files: UploadedSourceFile[];
}

export interface UploadSourceResult {
  accepted: boolean;
  filename: string;
  detected_source: string | null;
  sheet: string | null;
  closest_source: string | null;
  matched_columns: string[];
  missing_columns: string[];
  message: string;
}

export interface DeleteSourceResponse {
  deleted: string;
}
