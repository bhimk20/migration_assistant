import type {
  ArchitectureSpec,
  RecommendationRequest,
  RecommendationResponse,
  SampleSummary,
} from "@/features/estimator/types";
import { request } from "@/shared/api/http";

export function fetchSamples(): Promise<SampleSummary[]> {
  return request<SampleSummary[]>("/samples");
}

export function fetchSample(name: string): Promise<ArchitectureSpec> {
  return request<ArchitectureSpec>(`/samples/${encodeURIComponent(name)}`);
}

export function fetchRecommendations(
  req: RecommendationRequest,
): Promise<RecommendationResponse> {
  return request<RecommendationResponse>("/recommendations", {
    method: "POST",
    body: JSON.stringify(req),
  });
}
