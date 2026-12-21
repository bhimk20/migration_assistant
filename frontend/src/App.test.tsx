import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import * as dependencyApi from "@/features/dependency/api";
import { useDependencyStore } from "@/features/dependency/store/dependencyStore";
import * as estimatorApi from "@/features/estimator/api";
import { useSpecStore } from "@/features/estimator/store/specStore";
import { ApiError } from "@/shared/api/http";

vi.mock("@/features/dependency/api", () => ({
  runIngest: vi.fn(),
  fetchProfile: vi.fn(),
  fetchInventorySummary: vi.fn(),
  fetchReviews: vi.fn(),
  fetchApplications: vi.fn(),
  fetchApplicationResolution: vi.fn(),
  fetchApplicationShared: vi.fn(),
  fetchDependencyMatrix: vi.fn(),
  fetchApplicationComponents: vi.fn(),
  fetchDependencyGraph: vi.fn(),
  fetchMigrationGroups: vi.fn(),
  downloadFindingsXlsx: vi.fn(),
  fetchApplicationBom: vi.fn(),
  fetchApplicationBomSpec: vi.fn(),
  fetchDependencySources: vi.fn(),
  uploadDependencySource: vi.fn(),
  deleteDependencySource: vi.fn(),
}));

vi.mock("@/features/estimator/api", () => ({
  fetchSamples: vi.fn(),
  fetchSample: vi.fn(),
  fetchRecommendations: vi.fn(),
  fetchSavedApplications: vi.fn(),
  fetchSavedApplication: vi.fn(),
  fetchSavedApplicationByAppId: vi.fn(),
  createSavedApplication: vi.fn(),
  updateSavedApplication: vi.fn(),
  upsertSavedApplicationByAppId: vi.fn(),
  deleteSavedApplication: vi.fn(),
}));

beforeAll(() => {
  if (typeof globalThis.ResizeObserver === "undefined") {
    globalThis.ResizeObserver = class ResizeObserver {
      observe() {}
      unobserve() {}
      disconnect() {}
    };
  }
});

function renderApp() {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <App />
    </QueryClientProvider>,
  );
}

describe("App shell navigation and collapsible sidebars", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    useDependencyStore.setState({
      selectedAppId: null,
      activeTab: "overview",
      graphDepth: 2,
      graphStatus: "all",
      includeRetiredBom: false,
      selectedRegion: "us-east",
      searchQuery: "",
      reviewsOpen: false,
    });
    useSpecStore.getState().loadSpec({
      name: "Test Spec",
      region: "us-east",
      environment: "prod",
      monthly_egress_gb: 0,
      components: [
        {
          id: "web_1",
          name: "Web Tier",
          type: "web",
          vcpu: 2,
          ram_gb: 4,
          instances: 2,
        },
      ],
      connections: [],
    });

    const err409 = new ApiError(409, "Inventory not ingested");
    vi.mocked(dependencyApi.fetchInventorySummary).mockRejectedValue(err409);
    vi.mocked(dependencyApi.fetchApplications).mockRejectedValue(err409);
    vi.mocked(dependencyApi.fetchDependencySources).mockResolvedValue({
      schemas: [],
      files: [],
    });
    vi.mocked(estimatorApi.fetchSamples).mockResolvedValue([]);
    vi.mocked(estimatorApi.fetchSavedApplications).mockResolvedValue([]);
  });

  it("moves primary nav toggle to top header, removes bottom collapse footer, and toggles cleanly", () => {
    renderApp();

    expect(screen.getAllByText("Migration Assistant")).toHaveLength(1);
    expect(
      screen.getByRole("tab", { name: "1. Dependency Analysis" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("tab", { name: "2. Discovery & Assessment" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("tab", { name: "3. Migration & Cost" }),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /^Collapse$/i }),
    ).not.toBeInTheDocument();

    const collapseNavBtn = screen.getByRole("button", {
      name: "Collapse navigation sidebar",
    });
    fireEvent.click(collapseNavBtn);

    expect(screen.queryByText("Migration Assistant")).not.toBeInTheDocument();
    const expandNavBtn = screen.getByRole("button", {
      name: "Expand navigation sidebar",
    });
    expect(expandNavBtn).toBeInTheDocument();

    fireEvent.click(expandNavBtn);
    expect(screen.getByText("Migration Assistant")).toBeInTheDocument();
  });

  it("switches to estimator workspace without duplicate branding and collapses/restores ComponentSidebar", () => {
    renderApp();

    fireEvent.click(screen.getByRole("tab", { name: "3. Migration & Cost" }));

    // Switching workspaces auto-collapses the primary nav, and Header has no duplicate branding
    expect(screen.queryByText("Migration Assistant")).not.toBeInTheDocument();
    fireEvent.click(
      screen.getByRole("button", { name: "Expand navigation sidebar" }),
    );
    // Only the primary nav shows "Migration Assistant", not Header
    expect(screen.getAllByText("Migration Assistant")).toHaveLength(1);
    expect(
      screen.getByRole("complementary", { name: "Architecture components" }),
    ).toBeInTheDocument();

    fireEvent.click(
      screen.getByRole("button", { name: "Collapse components sidebar" }),
    );

    expect(
      screen.queryByRole("complementary", { name: "Architecture components" }),
    ).not.toBeInTheDocument();

    const restoreBtn = screen.getByRole("button", {
      name: "Expand components sidebar",
    });
    expect(restoreBtn).toHaveTextContent("Components");
    expect(restoreBtn).toHaveTextContent("1");

    fireEvent.click(restoreBtn);
    expect(
      screen.getByRole("complementary", { name: "Architecture components" }),
    ).toBeInTheDocument();
  });
});
