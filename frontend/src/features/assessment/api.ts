import { request, requestBlob, requestFormData } from "@/shared/api/http";

import { useAssessmentStore } from "./store/assessmentStore";
import type {
  AssessmentApplication,
  AssessmentMeta,
  AssessmentRun,
  AssessmentUser,
  AuthProvidersResponse,
  DashboardData,
  DependencyItem,
  DocumentItem,
  ExtractionItem,
  InventoryRecord,
  MigrationProgram,
  QuestionnaireTemplate,
} from "./types";

const BASE = "/assessment";

function authHeaders(): Record<string, string> {
  const { token, demoRole } = useAssessmentStore.getState();
  const headers: Record<string, string> = {};
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  } else if (demoRole) {
    headers["X-Assessment-Role"] = demoRole;
  }
  return headers;
}

function buildQuery(params?: Record<string, string | number | boolean | undefined | null>): string {
  if (!params) return "";
  const sp = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== "") {
      sp.set(k, String(v));
    }
  }
  const qs = sp.toString();
  return qs ? `?${qs}` : "";
}

export function assessmentGet<T>(
  path: string,
  params?: Record<string, string | number | boolean | undefined | null>,
): Promise<T> {
  return request<T>(`${BASE}${path}${buildQuery(params)}`, {
    method: "GET",
    headers: authHeaders(),
  });
}

export function assessmentPost<T>(path: string, body?: unknown): Promise<T> {
  return request<T>(`${BASE}${path}`, {
    method: "POST",
    headers: authHeaders(),
    body: body === undefined ? undefined : JSON.stringify(body),
  });
}

export function assessmentPut<T>(path: string, body?: unknown): Promise<T> {
  return request<T>(`${BASE}${path}`, {
    method: "PUT",
    headers: authHeaders(),
    body: body === undefined ? undefined : JSON.stringify(body),
  });
}

export function assessmentPatch<T>(path: string, body?: unknown): Promise<T> {
  return request<T>(`${BASE}${path}`, {
    method: "PATCH",
    headers: authHeaders(),
    body: body === undefined ? undefined : JSON.stringify(body),
  });
}

export function assessmentDelete<T>(path: string): Promise<T> {
  return request<T>(`${BASE}${path}`, {
    method: "DELETE",
    headers: authHeaders(),
  });
}

export function assessmentUpload<T>(path: string, formData: FormData): Promise<T> {
  return requestFormData<T>(`${BASE}${path}`, formData, {
    headers: authHeaders(),
  });
}

export async function assessmentDownload(path: string, filename: string): Promise<void> {
  const blob = await requestBlob(`${BASE}${path}`, {
    headers: authHeaders(),
  });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

// Typed convenience wrappers
export const fetchAuthProviders = () => assessmentGet<AuthProvidersResponse>("/auth/providers");
export const loginAssessment = (email: string, password: string) =>
  assessmentPost<{ token: string; user: AssessmentUser }>("/auth/login", { email, password });
export const fetchMe = () => assessmentGet<AssessmentUser>("/me");
export const fetchMeta = () => assessmentGet<AssessmentMeta>("/meta");
export const fetchPrograms = () => assessmentGet<MigrationProgram[]>("/programs");
export const fetchDashboard = (programId?: string) =>
  assessmentGet<DashboardData>("/dashboard", { program_id: programId });
export const fetchApplications = (params?: Record<string, string | undefined>) =>
  assessmentGet<AssessmentApplication[]>("/applications", params);
export const fetchApplication = (appId: string) =>
  assessmentGet<AssessmentApplication>(`/applications/${appId}`);
export const fetchTemplates = () => assessmentGet<QuestionnaireTemplate[]>("/questionnaire-templates");
export const fetchDocuments = (params?: Record<string, string | undefined>) =>
  assessmentGet<DocumentItem[]>("/documents", params);
export const fetchExtractions = (params?: Record<string, string | undefined>) =>
  assessmentGet<ExtractionItem[]>("/extractions", params);
export const fetchRecords = (kind: string, params?: Record<string, string | undefined>) =>
  assessmentGet<InventoryRecord[]>(`/records/${kind}`, params);
export const fetchAppRecords = (appId: string, kind: string) =>
  assessmentGet<InventoryRecord[]>(`/applications/${appId}/records/${kind}`);
export const fetchAppDependencies = (appId: string) =>
  assessmentGet<DependencyItem[]>(`/applications/${appId}/dependencies`);
export const fetchAssessments = (params?: Record<string, string | boolean | undefined>) =>
  assessmentGet<AssessmentRun[]>("/assessments", params);
export const fetchAssessmentRun = (runId: string) =>
  assessmentGet<AssessmentRun>(`/assessments/${runId}`);
