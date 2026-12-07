import { API_BASE, ApiError, request } from "@/shared/api/http";
import type {
  ApplicationBomResponse,
  ApplicationComponentsResponse,
  ApplicationResolutionResponse,
  ApplicationSharedResponse,
  ApplicationSummary,
  DataProfile,
  DeleteSourceResponse,
  DependencyGraphResponse,
  DependencyMatrixResponse,
  GraphStatusFilter,
  IngestReport,
  InventorySummary,
  MigrationGroupsResponse,
  NeutralRegion,
  ReviewItem,
  SourcesStatusResponse,
  UploadSourceResult,
} from "./types";

export function runIngest(): Promise<IngestReport> {
  return request<IngestReport>("/dependency/ingest", { method: "POST" });
}

export function fetchProfile(): Promise<DataProfile> {
  return request<DataProfile>("/dependency/profile");
}

export function fetchInventorySummary(): Promise<InventorySummary> {
  return request<InventorySummary>("/dependency/inventory/summary");
}

export function fetchReviews(): Promise<ReviewItem[]> {
  return request<ReviewItem[]>("/dependency/inventory/reviews");
}

export function fetchApplications(): Promise<ApplicationSummary[]> {
  return request<ApplicationSummary[]>("/dependency/applications");
}

export function fetchApplicationResolution(
  apmId: string,
): Promise<ApplicationResolutionResponse> {
  return request<ApplicationResolutionResponse>(
    `/dependency/applications/${encodeURIComponent(apmId)}`,
  );
}

export function fetchApplicationShared(
  apmId: string,
): Promise<ApplicationSharedResponse> {
  return request<ApplicationSharedResponse>(
    `/dependency/applications/${encodeURIComponent(apmId)}/shared`,
  );
}

export function fetchDependencyMatrix(
  apmId: string,
): Promise<DependencyMatrixResponse> {
  return request<DependencyMatrixResponse>(
    `/dependency/applications/${encodeURIComponent(apmId)}/dependency-matrix`,
  );
}

export function fetchApplicationComponents(
  apmId: string,
): Promise<ApplicationComponentsResponse> {
  return request<ApplicationComponentsResponse>(
    `/dependency/applications/${encodeURIComponent(apmId)}/components`,
  );
}

export function fetchDependencyGraph(
  apmId: string,
  depth = 2,
  status: GraphStatusFilter = "all",
): Promise<DependencyGraphResponse> {
  const params = new URLSearchParams({
    depth: String(depth),
    status,
  });
  return request<DependencyGraphResponse>(
    `/dependency/graph/${encodeURIComponent(apmId)}?${params.toString()}`,
  );
}

export function fetchMigrationGroups(
  apmId: string,
): Promise<MigrationGroupsResponse> {
  return request<MigrationGroupsResponse>(
    `/dependency/applications/${encodeURIComponent(apmId)}/migration-groups`,
  );
}

export async function downloadFindingsXlsx(): Promise<Blob> {
  const res = await fetch(`${API_BASE}/dependency/exports/findings.xlsx`);
  if (!res.ok) {
    throw await ApiError.fromResponse(res);
  }
  return res.blob();
}

export function fetchApplicationBom(
  apmId: string,
  includeRetired = false,
): Promise<ApplicationBomResponse> {
  const params = new URLSearchParams({
    include_retired: String(includeRetired),
  });
  return request<ApplicationBomResponse>(
    `/dependency/applications/${encodeURIComponent(apmId)}/bom?${params.toString()}`,
  );
}

export function fetchApplicationBomSpec(
  apmId: string,
  region: NeutralRegion = "us-east",
): Promise<Record<string, unknown>> {
  const params = new URLSearchParams({ region });
  return request<Record<string, unknown>>(
    `/dependency/applications/${encodeURIComponent(apmId)}/bom/spec?${params.toString()}`,
  );
}

export function fetchDependencySources(): Promise<SourcesStatusResponse> {
  return request<SourcesStatusResponse>("/dependency/sources");
}

export async function uploadDependencySource(
  file: File,
): Promise<UploadSourceResult> {
  const res = await fetch(
    `${API_BASE}/dependency/sources/upload?filename=${encodeURIComponent(file.name)}`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/octet-stream",
      },
      body: file,
    },
  );
  if (!res.ok) {
    throw await ApiError.fromResponse(res);
  }
  return (await res.json()) as UploadSourceResult;
}

export function deleteDependencySource(
  filename: string,
): Promise<DeleteSourceResponse> {
  return request<DeleteSourceResponse>(
    `/dependency/sources/${encodeURIComponent(filename)}`,
    { method: "DELETE" },
  );
}
