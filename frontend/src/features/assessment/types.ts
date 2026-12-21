export type AssessmentSection =
  | "dashboard"
  | "programs"
  | "portfolio"
  | "app-detail"
  | "discovery"
  | "questionnaires"
  | "infrastructure"
  | "assessment"
  | "dispositions"
  | "assessment-detail"
  | "policy"
  | "integrations"
  | "reports"
  | "admin";

export interface AssessmentUser {
  id: string;
  email: string;
  name: string;
  role: string;
  role_label: string;
  program_ids: string[];
  active: boolean;
  created_at?: string;
  permissions: string[];
}

export interface AuthProvidersResponse {
  providers: Array<{ id: string; label: string }>;
  auth_required: boolean;
  sso_ready?: string;
}

export interface MigrationProgram {
  id: string;
  name: string;
  program_code: string;
  business_unit: string;
  organization: string;
  description: string;
  source_environment: string;
  target_cloud_preferences: string[];
  cloud_policy_profile: string;
  landing_zone_availability: string;
  approved_regions: string;
  preferred_platform_services: string;
  security_standards: string;
  compliance_requirements: string;
  architecture_standards: string;
  technical_contacts: string;
  status: string;
  synthetic?: boolean;
  created_at?: string;
  created_by?: string;
  app_count?: number;
}

export interface AssessmentApplication {
  id: string;
  program_id: string;
  name: string;
  app_code: string;
  business_unit: string;
  owner: string;
  description: string;
  criticality: string;
  current_hosting: string;
  tags: string[];
  status: string;
  technology?: string | null;
  disposition?: string | null;
  target_cloud?: string | null;
  target_platform?: string | null;
  human_disposition?: string | null;
  latest_run_id?: string | null;
  completeness_pct: number;
  missing_count?: number;
  conflict_count?: number;
  confidence?: string;
  data_changed_since_assessment?: boolean;
  assignees: string[];
  lifecycle_stage?: string;
  synthetic?: boolean;
  created_at?: string;
  dependency_count?: number;
}

export interface AssessmentMeta {
  roles: Array<{ id: string; label: string }>;
  statuses: string[];
  dispositions: string[];
  providers: string[];
  platform_categories: Record<string, string>;
  criticality: string[];
  frameworks?: Record<string, unknown>;
}

export interface QuestionDef {
  key: string;
  label: string;
  type: string;
  required?: boolean;
  options?: string[];
  aliases?: string[];
  template_key?: string;
}

export interface QuestionnaireTemplate {
  key: string;
  name: string;
  mode: "answers" | "records";
  order: number;
  current_version: number;
  questions: QuestionDef[];
}

export interface AnswerRecord {
  id: string;
  app_id: string;
  program_id: string;
  template_key: string;
  question_key: string;
  value: unknown;
  comments?: string;
  source_reference?: string;
  evidence_document_id?: string | null;
  source_type: string;
  validation_status: string;
  evidence?: Array<Record<string, unknown>>;
  history?: Array<Record<string, unknown>>;
  updated_by?: string;
  updated_at?: string;
}

export interface DocumentItem {
  id: string;
  program_id: string;
  app_id?: string | null;
  category: string;
  filename: string;
  file_type: string;
  size: number;
  uploaded_at: string;
  uploaded_by: string;
  source: string;
  source_url?: string | null;
  version: number;
  processing_status: string;
  extraction_status: string;
  extraction_message?: string;
  extraction_stats?: Record<string, number>;
  injection_warnings?: string[];
  content_preview?: string;
}

export interface ExtractionItem {
  id: string;
  document_id: string;
  document_name: string;
  app_id?: string | null;
  program_id: string;
  template_key: string;
  question_key: string;
  label: string;
  extracted_value: unknown;
  existing_value?: unknown;
  existing_source_type?: string;
  existing_validation_status?: string;
  location: string;
  method: string;
  excerpt?: string;
  status: string;
  extracted_at: string;
}

export interface InventoryRecord {
  id: string;
  app_id?: string | null;
  program_id: string;
  source_type?: string;
  validation_status?: string;
  updated_by?: string;
  updated_at?: string;
  [key: string]: unknown;
}

export interface DependencyItem {
  id: string;
  program_id: string;
  source_app_id: string;
  target_app_id?: string | null;
  target_name: string;
  target_type?: string;
  direction?: string;
  protocol?: string;
  port?: string;
  current_cloud?: string;
  target_cloud?: string;
  criticality?: string;
  latency_sensitive?: string;
  classification?: string;
  data_exchanged?: string;
  business_purpose?: string;
  hosting_environment?: string;
  evidence?: string;
  validation_status?: string;
}

export interface AssessmentRun {
  id: string;
  app_id: string;
  program_id: string;
  version: number;
  status: string;
  created_at: string;
  created_by: string;
  rule_pack_version?: number;
  completeness_pct: number;
  confidence: { level: string; score: number; factors: string[] };
  agents: Record<string, any>;
  policy_snapshot?: Record<string, any>;
  human_decision?: {
    disposition: string;
    target_cloud?: string | null;
    target_platform?: string | null;
    rationale: string;
    by: string;
    at: string;
  } | null;
  override_history?: Array<Record<string, any>>;
  reviewed_by?: string;
  reviewed_at?: string;
  review_notes?: string;
  log?: Array<Record<string, any>>;
  app_name?: string;
  app_code?: string;
}

export interface DashboardData {
  kpis: {
    programs: number;
    applications: number;
    assessed: number;
    needs_info: number;
    review_required: number;
    reviewed: number;
    avg_completeness: number;
    documents: number;
    open_conflicts: number;
    open_requests: number;
  };
  dispositions: Record<string, number>;
  clouds: Record<string, number>;
  statuses: Record<string, number>;
  recent_runs: Array<Record<string, any>>;
  attention_apps: AssessmentApplication[];
}
