import type {
  ArchitectureSpec,
  RecommendationRequest,
  RecommendationResponse,
  SampleSummary,
  SaveApplicationPayload,
  SavedApplication,
  SavedApplicationSummary,
} from "@/features/estimator/types";
import { ApiError, request } from "@/shared/api/http";

export function fetchSamples(): Promise<SampleSummary[]> {
  return request<SampleSummary[]>("/samples");
}

export function fetchSample(name: string): Promise<ArchitectureSpec> {
  return request<ArchitectureSpec>(`/samples/${encodeURIComponent(name)}`);
}

export function fetchSavedApplications(
  applicationId?: string,
): Promise<SavedApplicationSummary[]> {
  const qs = applicationId
    ? `?application_id=${encodeURIComponent(applicationId)}`
    : "";
  return request<SavedApplicationSummary[]>(`/applications${qs}`);
}

export function fetchSavedApplication(recordId: string): Promise<SavedApplication> {
  return request<SavedApplication>(`/applications/${encodeURIComponent(recordId)}`);
}

export async function fetchSavedApplicationByAppId(
  applicationId: string,
): Promise<SavedApplication | null> {
  try {
    return await request<SavedApplication>(
      `/applications/by-app/${encodeURIComponent(applicationId)}`,
    );
  } catch (err) {
    if (err instanceof ApiError && err.status === 404) {
      return null;
    }
    throw err;
  }
}

export function createSavedApplication(
  payload: SaveApplicationPayload,
): Promise<SavedApplication> {
  return request<SavedApplication>("/applications", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateSavedApplication(
  recordId: string,
  payload: SaveApplicationPayload,
): Promise<SavedApplication> {
  return request<SavedApplication>(`/applications/${encodeURIComponent(recordId)}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export function upsertSavedApplicationByAppId(
  applicationId: string,
  spec: ArchitectureSpec,
): Promise<SavedApplication> {
  return request<SavedApplication>(
    `/applications/by-app/${encodeURIComponent(applicationId)}`,
    {
      method: "PUT",
      body: JSON.stringify({ spec }),
    },
  );
}

export function deleteSavedApplication(
  recordId: string,
): Promise<{ deleted: string }> {
  return request<{ deleted: string }>(
    `/applications/${encodeURIComponent(recordId)}`,
    { method: "DELETE" },
  );
}

export function fetchRecommendations(
  req: RecommendationRequest,
): Promise<RecommendationResponse> {
  return request<RecommendationResponse>("/recommendations", {
    method: "POST",
    body: JSON.stringify(req),
  });
}
