import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "@/shared/api/http";
import {
  deleteDependencySource,
  downloadFindingsXlsx,
  fetchApplicationBom,
  fetchApplicationBomSpec,
  fetchApplicationComponents,
  fetchApplicationResolution,
  fetchApplicationShared,
  fetchApplications,
  fetchDependencyGraph,
  fetchDependencyMatrix,
  fetchDependencySources,
  fetchMigrationGroups,
  runIngest,
  uploadDependencySource,
} from "../api";

function mockJsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("dependency api client", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("runIngest sends POST /api/dependency/ingest", async () => {
    const report = {
      files_found: { cmdb: 1 },
      records_loaded: { cmdb: 10 },
      servers: 6,
      reviews: 1,
      warnings: [],
      errors: [],
    };
    const fetchSpy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(mockJsonResponse(report));

    const result = await runIngest();

    expect(result).toEqual(report);
    expect(fetchSpy).toHaveBeenCalledWith(
      "/api/dependency/ingest",
      expect.objectContaining({ method: "POST" }),
    );
  });

  it("fetchApplications requests /api/dependency/applications", async () => {
    const apps = [
      {
        application_id: "APM0000001",
        application_name: "Pilot App",
        environment: "prod",
        criticality: "tier-1",
        disposition: "rehost",
      },
    ];
    const fetchSpy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(mockJsonResponse(apps));

    const result = await fetchApplications();

    expect(result).toEqual(apps);
    expect(fetchSpy).toHaveBeenCalledWith(
      "/api/dependency/applications",
      expect.any(Object),
    );
  });

  it("fetchApplicationResolution encodes apmId and returns resolution", async () => {
    const payload = { application: { application_id: "APM/1" } };
    const fetchSpy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(mockJsonResponse(payload));

    const result = await fetchApplicationResolution("APM/1");

    expect(result).toEqual(payload);
    expect(fetchSpy).toHaveBeenCalledWith(
      "/api/dependency/applications/APM%2F1",
      expect.any(Object),
    );
  });

  it("fetchApplicationShared requests /shared endpoint", async () => {
    const payload = { application_id: "APM0000001", shared_resources: [] };
    const fetchSpy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(mockJsonResponse(payload));

    const result = await fetchApplicationShared("APM0000001");

    expect(result).toEqual(payload);
    expect(fetchSpy).toHaveBeenCalledWith(
      "/api/dependency/applications/APM0000001/shared",
      expect.any(Object),
    );
  });

  it("fetchDependencyMatrix requests /dependency-matrix endpoint", async () => {
    const payload = {
      application_id: "APM0000001",
      confirmed: [],
      potential: [],
      unknown: [],
    };
    const fetchSpy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(mockJsonResponse(payload));

    const result = await fetchDependencyMatrix("APM0000001");

    expect(result).toEqual(payload);
    expect(fetchSpy).toHaveBeenCalledWith(
      "/api/dependency/applications/APM0000001/dependency-matrix",
      expect.any(Object),
    );
  });

  it("fetchApplicationComponents requests /components endpoint", async () => {
    const payload = {
      application_id: "APM0000001",
      components_by_tier: {},
      total_components: 0,
    };
    const fetchSpy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(mockJsonResponse(payload));

    const result = await fetchApplicationComponents("APM0000001");

    expect(result).toEqual(payload);
    expect(fetchSpy).toHaveBeenCalledWith(
      "/api/dependency/applications/APM0000001/components",
      expect.any(Object),
    );
  });

  it("fetchDependencyGraph passes depth and status query params", async () => {
    const payload = {
      application_id: "APM0000001",
      depth: 4,
      status_filter: "confirmed",
      nodes: [],
      edges: [],
    };
    const fetchSpy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(mockJsonResponse(payload));

    const result = await fetchDependencyGraph("APM0000001", 4, "confirmed");

    expect(result).toEqual(payload);
    expect(fetchSpy).toHaveBeenCalledWith(
      "/api/dependency/graph/APM0000001?depth=4&status=confirmed",
      expect.any(Object),
    );
  });

  it("fetchMigrationGroups requests /migration-groups endpoint", async () => {
    const payload = { application_id: "APM0000001", recommendations: [] };
    const fetchSpy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(mockJsonResponse(payload));

    const result = await fetchMigrationGroups("APM0000001");

    expect(result).toEqual(payload);
    expect(fetchSpy).toHaveBeenCalledWith(
      "/api/dependency/applications/APM0000001/migration-groups",
      expect.any(Object),
    );
  });

  it("downloadFindingsXlsx returns a Blob on success and throws ApiError on failure", async () => {
    const blobData = new Blob(["xlsx-bytes"], {
      type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    });
    const fetchSpy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(new Response(blobData, { status: 200 }));

    const result = await downloadFindingsXlsx();
    expect(result).toBeInstanceOf(Blob);
    expect(fetchSpy).toHaveBeenCalledWith("/api/dependency/exports/findings.xlsx");

    fetchSpy.mockResolvedValueOnce(
      mockJsonResponse({ detail: "Export unavailable" }, 409),
    );

    await expect(downloadFindingsXlsx()).rejects.toMatchObject({
      name: "ApiError",
      status: 409,
      message: "Export unavailable",
    });
  });

  it("fetchApplicationBom passes include_retired query param", async () => {
    const payload = { application_id: "APM0000001", dedicated_resources: [] };
    const fetchSpy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(mockJsonResponse(payload))
      .mockResolvedValueOnce(mockJsonResponse(payload));

    await fetchApplicationBom("APM0000001");
    expect(fetchSpy).toHaveBeenNthCalledWith(
      1,
      "/api/dependency/applications/APM0000001/bom?include_retired=false",
      expect.any(Object),
    );

    await fetchApplicationBom("APM0000001", true);
    expect(fetchSpy).toHaveBeenNthCalledWith(
      2,
      "/api/dependency/applications/APM0000001/bom?include_retired=true",
      expect.any(Object),
    );
  });

  it("fetchApplicationBomSpec passes region query param", async () => {
    const spec = { name: "Pilot App", region: "eu-west", components: [] };
    const fetchSpy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(mockJsonResponse(spec));

    const result = await fetchApplicationBomSpec("APM0000001", "eu-west");

    expect(result).toEqual(spec);
    expect(fetchSpy).toHaveBeenCalledWith(
      "/api/dependency/applications/APM0000001/bom/spec?region=eu-west",
      expect.any(Object),
    );
  });

  it("throws ApiError on 409 and 404 responses", async () => {
    const fetchSpy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(
        mockJsonResponse({ detail: "Ingest required before querying" }, 409),
      )
      .mockResolvedValueOnce(
        mockJsonResponse({ detail: "Application APM9999999 not found" }, 404),
      );

    await expect(fetchApplications()).rejects.toSatisfy(
      (err: unknown) =>
        err instanceof ApiError &&
        err.status === 409 &&
        err.message === "Ingest required before querying",
    );

    await expect(fetchApplicationResolution("APM9999999")).rejects.toSatisfy(
      (err: unknown) =>
        err instanceof ApiError &&
        err.status === 404 &&
        err.message === "Application APM9999999 not found",
    );

    expect(fetchSpy).toHaveBeenCalledTimes(2);
  });

  it("fetchDependencySources requests GET /api/dependency/sources", async () => {
    const payload = { schemas: [], files: [] };
    const fetchSpy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(mockJsonResponse(payload));

    const result = await fetchDependencySources();

    expect(result).toEqual(payload);
    expect(fetchSpy).toHaveBeenCalledWith(
      "/api/dependency/sources",
      expect.any(Object),
    );
  });

  it("uploadDependencySource sends POST with octet-stream body and encoded filename", async () => {
    const payload = {
      accepted: true,
      filename: "cmdb export.xlsx",
      detected_source: "cmdb",
      sheet: "Sheet1",
      closest_source: null,
      matched_columns: ["hostname"],
      missing_columns: [],
      message: "Accepted",
    };
    const fetchSpy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(mockJsonResponse(payload));

    const file = new File(["bytes"], "cmdb export.xlsx", {
      type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    });
    const result = await uploadDependencySource(file);

    expect(result).toEqual(payload);
    expect(fetchSpy).toHaveBeenCalledWith(
      "/api/dependency/sources/upload?filename=cmdb%20export.xlsx",
      expect.objectContaining({
        method: "POST",
        headers: { "Content-Type": "application/octet-stream" },
        body: file,
      }),
    );
  });

  it("deleteDependencySource sends DELETE with encoded filename", async () => {
    const payload = { deleted: "cmdb export.xlsx" };
    const fetchSpy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(mockJsonResponse(payload));

    const result = await deleteDependencySource("cmdb export.xlsx");

    expect(result).toEqual(payload);
    expect(fetchSpy).toHaveBeenCalledWith(
      "/api/dependency/sources/cmdb%20export.xlsx",
      expect.objectContaining({ method: "DELETE" }),
    );
  });
});
