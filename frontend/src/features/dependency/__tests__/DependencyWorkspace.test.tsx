import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "@/shared/api/http";
import * as dependencyApi from "../api";
import { DependencyWorkspace } from "../components/layout/DependencyWorkspace";
import { useDependencyStore } from "../store/dependencyStore";
import type {
  ApplicationBomResponse,
  ApplicationComponentsResponse,
  ApplicationResolutionResponse,
  ApplicationSharedResponse,
  ApplicationSummary,
  DependencyMatrixResponse,
  IngestReport,
  InventorySummary,
  MigrationGroupsResponse,
} from "../types";

vi.mock("../api", () => ({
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

vi.mock("@xyflow/react", () => ({
  ReactFlow: () => <div data-testid="mock-react-flow" />,
  Background: () => null,
  Controls: () => null,
  MiniMap: () => null,
  Handle: () => null,
  Position: { Left: "left", Right: "right", Top: "top", Bottom: "bottom" },
  MarkerType: { ArrowClosed: "arrowclosed" },
  useNodesState: (initial: unknown[] = []) => [initial, vi.fn(), vi.fn()],
  useEdgesState: (initial: unknown[] = []) => [initial, vi.fn(), vi.fn()],
}));

const PILOT_APPS: ApplicationSummary[] = [
  {
    application_id: "APM0000001",
    application_name: "Pilot Order Management",
    environment: "prod",
    criticality: "Tier-1",
    disposition: "Rehost",
  },
];

const PILOT_SUMMARY: InventorySummary = {
  server_counts_by_status: { Operational: 4, Retired: 2 },
  server_counts_by_method: { fqdn: 4, hostname: 2 },
  review_count: 0,
  reviews_by_reason: {},
  source_record_counts_by_source: { cmdb: 6 },
  application_count: 1,
  service_count: 2,
};

const PILOT_RESOLUTION: ApplicationResolutionResponse = {
  application: {
    application_id: "APM0000001",
    application_name: "Pilot Order Management",
    environment: "prod",
    criticality: "Tier-1",
    disposition: "Rehost",
  },
  services: [
    {
      service_id: "SVC-001",
      service_name: "Order Web Service",
      environment: "prod",
      rel_type: "DEPENDS_ON",
      rel_type_raw: "Depends on::Used by",
      evidence_source: "CMDB",
      evidence_reference: "cmdb_rel_ci#10",
      validation_status: "confirmed",
    },
  ],
  servers_current: [
    {
      resource_id: "RES-01",
      hostname: "appsrv01",
      fqdn: "appsrv01.corp.local",
      ip_address: "10.0.1.11",
      os: "RHEL 8",
      status: "Operational",
      cpu: 8,
      ram_gb: 32,
      disk_gb: 200,
      match_method: "fqdn",
      confidence: "high",
      evidence_reference: "cmdb#101",
    },
    {
      resource_id: "RES-02",
      hostname: "appsrv02",
      fqdn: "appsrv02.corp.local",
      ip_address: "10.0.1.12",
      os: "RHEL 8",
      status: "Operational",
      cpu: 8,
      ram_gb: 32,
      disk_gb: 200,
      match_method: "fqdn",
      confidence: "high",
      evidence_reference: "cmdb#102",
    },
    {
      resource_id: "RES-03",
      hostname: "dbsrv01",
      fqdn: "dbsrv01.corp.local",
      ip_address: "10.0.2.11",
      os: "RHEL 8",
      status: "Operational",
      cpu: 16,
      ram_gb: 64,
      disk_gb: 1000,
      match_method: "fqdn",
      confidence: "high",
      evidence_reference: "cmdb#103",
    },
    {
      resource_id: "RES-04",
      hostname: "dbsrv02",
      fqdn: "dbsrv02.corp.local",
      ip_address: "10.0.2.12",
      os: "RHEL 8",
      status: "Operational",
      cpu: 16,
      ram_gb: 64,
      disk_gb: 1000,
      match_method: "fqdn",
      confidence: "high",
      evidence_reference: "cmdb#104",
    },
  ],
  servers_retired: [
    {
      resource_id: "RES-91",
      hostname: "appsrv00-retired",
      fqdn: "appsrv00.corp.local",
      ip_address: "10.0.1.5",
      os: "RHEL 7",
      status: "Retired",
      cpu: 4,
      ram_gb: 16,
      disk_gb: 100,
      match_method: "hostname",
      confidence: "medium",
      evidence_reference: "cmdb#091",
    },
    {
      resource_id: "RES-92",
      hostname: "dbsrv00-retired",
      fqdn: "dbsrv00.corp.local",
      ip_address: "10.0.2.5",
      os: "RHEL 7",
      status: "Decommissioned",
      cpu: 8,
      ram_gb: 32,
      disk_gb: 500,
      match_method: "hostname",
      confidence: "medium",
      evidence_reference: "cmdb#092",
    },
  ],
  unresolved: [],
  edges: [],
};

const PILOT_MATRIX: DependencyMatrixResponse = {
  application_id: "APM0000001",
  application_name: "Pilot Order Management",
  confirmed: [],
  potential: [
    {
      source: "APM0000001",
      target: "APM0000002",
      relationship: "SHARED_INFRASTRUCTURE",
      evidence_status: "potential",
      evidence_source: "BA-AS",
      evidence_reference: "ba_as#44",
      reason: "Co-hosted on shared database server dbsrv02",
    },
  ],
  unknown: [
    {
      source: "APM0000001",
      target: "SolarWinds Monitoring",
      relationship: "MONITORING_FEED",
      evidence_status: "unknown",
      evidence_source: "ARM",
      evidence_reference: "arm#19",
      reason: "Monitoring endpoint could not be resolved to an application CI",
    },
  ],
};

const PILOT_SHARED: ApplicationSharedResponse = {
  application_id: "APM0000001",
  application_name: "Pilot Order Management",
  validation_note:
    "Shared hosting is an infrastructure association only and requires architect validation before assuming an application dependency.",
  shared_resources: [
    {
      resource_id: "RES-04",
      hostname: "dbsrv02",
      fqdn: "dbsrv02.corp.local",
      ip_address: "10.0.2.12",
      status: "Operational",
      identity_status: "matched",
      distinct_app_count: 2,
      environment: "prod",
      support_group: "DBA-Core",
      peers: [
        {
          peer_app_id: "APM0000002",
          peer_app_name: "Billing Engine",
          path: ["APM0000001", "dbsrv02", "APM0000002"],
          relationship: "SHARED_INFRASTRUCTURE",
          evidence_source: "CMDB",
          evidence_reference: "cmdb#104",
          validation_status: "potential",
        },
      ],
    },
  ],
  retired_shared_history: [],
};

const PILOT_COMPONENTS: ApplicationComponentsResponse = {
  application_id: "APM0000001",
  application_name: "Pilot Order Management",
  total_components: 2,
  components_by_tier: {
    Application: [
      {
        component_id: "CMP-1",
        application_id: "APM0000001",
        component_type: "Application",
        technology: "Java / Spring Boot",
        resource_id: "RES-01",
        validation_status: "confirmed",
        rule_id: "RULE-APP-01",
        evidence_source: "CMDB",
        evidence_reference: "cmdb#101",
      },
    ],
    Database: [
      {
        component_id: "CMP-2",
        application_id: "APM0000001",
        component_type: "Database",
        technology: "PostgreSQL",
        resource_id: "RES-04",
        validation_status: "candidate",
        rule_id: "RULE-DB-02",
        evidence_source: "Axonius",
        evidence_reference: "axonius#88",
        is_shared: true,
      },
    ],
  },
};

const PILOT_GROUPS: MigrationGroupsResponse = {
  application_id: "APM0000001",
  application_name: "Pilot Order Management",
  recommendations: [
    {
      group_id: "GRP-1",
      application_id: "APM0000001",
      related_application_id: "APM0000002",
      reason: "Shares dbsrv02 database host; review for wave coordination.",
      evidence: ["cmdb#104", "ba_as#44"],
      recommendation: "Coordinate wave placement with Billing Engine",
      rule_id: "RULE-MG-01",
      review_status: "proposed",
    },
  ],
};

const PILOT_BOM: ApplicationBomResponse = {
  application_id: "APM0000001",
  application_name: "Pilot Order Management",
  environment: "prod",
  criticality: "Tier-1",
  dedicated_resources: [
    {
      resource_id: "RES-01",
      hostname: "appsrv01",
      fqdn: "appsrv01.corp.local",
      status: "Operational",
      os: "RHEL 8",
      component_type: "Application",
      technology: "Java",
      cpu: 8,
      ram_gb: 32,
      disk_gb: null,
      source_evidence: { cpu: { source: "RVTools", value: 8 } },
    },
  ],
  shared_resources: [
    {
      resource_id: "RES-04",
      hostname: "dbsrv02",
      fqdn: "dbsrv02.corp.local",
      status: "Operational",
      os: "RHEL 8",
      component_type: "Database",
      technology: "PostgreSQL",
      cpu: 16,
      ram_gb: 64,
      disk_gb: 1000,
      source_evidence: { cpu: { source: "RVTools", value: 16 } },
      allocation_share: 0.5,
      allocation_flag: "shared_allocation",
      distinct_app_count: 2,
      allocated_cpu: 8,
      allocated_ram_gb: 32,
      allocated_disk_gb: 500,
    },
  ],
  connectivity_requirements: [],
  storage_requirements: [],
  backup_requirements: [],
  accepted_migration_groups: [],
  unresolved_sizing: [
    {
      resource_id: "RES-01",
      hostname: "appsrv01",
      missing_fields: ["disk_gb"],
      reason: "Disk capacity missing in RVTools and CMDB",
    },
  ],
  sizing_precedence: ["RVTools", "Axonius", "CMDB"],
};

function renderWorkspace(
  onOpenInEstimator?: (spec: Record<string, unknown> | null) => void,
) {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <DependencyWorkspace onOpenInEstimator={onOpenInEstimator} />
    </QueryClientProvider>,
  );
}

function setupPilotApiMocks() {
  vi.mocked(dependencyApi.fetchInventorySummary).mockResolvedValue(PILOT_SUMMARY);
  vi.mocked(dependencyApi.fetchApplications).mockResolvedValue(PILOT_APPS);
  vi.mocked(dependencyApi.fetchApplicationResolution).mockResolvedValue(PILOT_RESOLUTION);
  vi.mocked(dependencyApi.fetchDependencyMatrix).mockResolvedValue(PILOT_MATRIX);
  vi.mocked(dependencyApi.fetchApplicationShared).mockResolvedValue(PILOT_SHARED);
  vi.mocked(dependencyApi.fetchApplicationComponents).mockResolvedValue(PILOT_COMPONENTS);
  vi.mocked(dependencyApi.fetchMigrationGroups).mockResolvedValue(PILOT_GROUPS);
  vi.mocked(dependencyApi.fetchApplicationBom).mockResolvedValue(PILOT_BOM);
  vi.mocked(dependencyApi.fetchDependencySources).mockResolvedValue({
    schemas: [
      {
        source: "cmdb",
        label: "CMDB Server Inventory",
        description: "Primary CMDB server CI export",
        required_columns: ["hostname", "environment"],
        allow_multiple: false,
      },
    ],
    files: [
      {
        filename: "cmdb.xlsx",
        detected_source: "cmdb",
        sheet: "Servers",
        size_bytes: 4096,
        matched_columns_count: 2,
        required_columns_count: 2,
        modified_at: "2026-12-07T12:00:00Z",
      },
    ],
  });
}

describe("DependencyWorkspace", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(dependencyApi.fetchDependencySources).mockResolvedValue({
      schemas: [],
      files: [],
    });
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
  });

  it("renders Run Ingest CTA on 409 needs-ingest and triggers runIngest on click", async () => {
    const err409 = new ApiError(409, "Inventory not ingested");
    vi.mocked(dependencyApi.fetchInventorySummary).mockRejectedValue(err409);
    vi.mocked(dependencyApi.fetchApplications).mockRejectedValue(err409);

    const ingestReport: IngestReport = {
      files_found: { cmdb: 1 },
      records_loaded: { cmdb: 6 },
      servers: 6,
      reviews: 0,
      warnings: [],
      errors: [],
    };
    vi.mocked(dependencyApi.runIngest).mockResolvedValueOnce(ingestReport);

    renderWorkspace();

    expect(
      (await screen.findAllByText("No inventory loaded")).length,
    ).toBeGreaterThanOrEqual(1);

    const main = screen.getByRole("main");
    const runIngestBtn = within(main).getByRole("button", { name: "Run Ingest" });
    fireEvent.click(runIngestBtn);

    await waitFor(() => {
      expect(dependencyApi.runIngest).toHaveBeenCalledTimes(1);
    });
  });

  it("renders pilot APM0000001 overview with 4 operational servers, Evidence column, and no Retired sections", async () => {
    setupPilotApiMocks();
    renderWorkspace();

    expect(await screen.findByText("appsrv01")).toBeInTheDocument();
    expect(screen.getByText("appsrv02")).toBeInTheDocument();
    expect(screen.getByText("dbsrv01")).toBeInTheDocument();
    expect(screen.getByText("dbsrv02")).toBeInTheDocument();

    // Operational servers table renders Evidence reference column instead of Match
    expect(screen.getByText("cmdb#101")).toBeInTheDocument();
    expect(screen.queryByText("fqdn (high)")).not.toBeInTheDocument();

    // Retired History KPI and collapsible section are removed from Overview
    expect(screen.queryByText("Retired History")).not.toBeInTheDocument();
    expect(
      screen.queryByText(/Retired \/ Decommissioned History/i),
    ).not.toBeInTheDocument();
    expect(screen.queryByText("appsrv00-retired")).not.toBeInTheDocument();
    expect(screen.queryByText("dbsrv00-retired")).not.toBeInTheDocument();
  });

  it("switches to Dependency Matrix and renders Confirmed and Potential sections without Unknown", async () => {
    setupPilotApiMocks();
    renderWorkspace();

    await screen.findByText("appsrv01");
    fireEvent.click(screen.getByRole("button", { name: "Dependencies" }));
    fireEvent.click(await screen.findByRole("tab", { name: "Evidence Matrix" }));

    expect(await screen.findByText("Confirmed Dependencies")).toBeInTheDocument();
    expect(
      screen.getByText("No confirmed ServiceNow dependencies recorded."),
    ).toBeInTheDocument();
    expect(screen.getByText("Potential Dependencies")).toBeInTheDocument();
    expect(screen.getByText("SHARED_INFRASTRUCTURE")).toBeInTheDocument();

    // Unknown / Missing Evidence section is omitted
    expect(
      screen.queryByText("Unknown / Missing Evidence"),
    ).not.toBeInTheDocument();
    expect(screen.queryByText("SolarWinds Monitoring")).not.toBeInTheDocument();
  });

  it("switches to Shared Infra and renders validation note and SHARED_INFRASTRUCTURE peer path", async () => {
    setupPilotApiMocks();
    renderWorkspace();

    await screen.findByText("appsrv01");
    fireEvent.click(screen.getByRole("button", { name: "Dependencies" }));
    fireEvent.click(await screen.findByRole("tab", { name: "Shared Infrastructure" }));

    expect(
      await screen.findByText("Association Only — Not a Confirmed Dependency"),
    ).toBeInTheDocument();
    expect(
      screen.getByText(PILOT_SHARED.validation_note),
    ).toBeInTheDocument();
    expect(screen.getByText("SHARED_INFRASTRUCTURE")).toBeInTheDocument();
    expect(screen.getByText("Billing Engine")).toBeInTheDocument();
    expect(
      screen.getByLabelText("APM0000001 → dbsrv02 → APM0000002"),
    ).toBeInTheDocument();
  });

  it("switches to Components and renders rule_id and confirmed/candidate badges", async () => {
    setupPilotApiMocks();
    renderWorkspace();

    await screen.findByText("appsrv01");
    fireEvent.click(screen.getByRole("button", { name: "Components" }));

    expect(await screen.findByText("RULE-APP-01")).toBeInTheDocument();
    expect(screen.getByText("RULE-DB-02")).toBeInTheDocument();
    expect(screen.getByText("confirmed")).toBeInTheDocument();
    expect(screen.getAllByText("candidate").length).toBeGreaterThanOrEqual(1);
  });

  it("hides Migration Plan tab button while keeping MigrationGroupsPanel intact", async () => {
    setupPilotApiMocks();
    renderWorkspace();

    await screen.findByText("appsrv01");
    expect(
      screen.queryByRole("button", { name: "Migration Plan" }),
    ).not.toBeInTheDocument();

    // Underlying MigrationGroupsPanel remains functional when groups tab is active
    act(() => {
      useDependencyStore.getState().setActiveTab("groups");
    });

    expect(await screen.findByText("RULE-MG-01")).toBeInTheDocument();
    expect(screen.getAllByText("proposed").length).toBeGreaterThanOrEqual(1);
  });

  it("renders full-width tab container and toggles the right Excel Data Sources sidebar", async () => {
    setupPilotApiMocks();
    renderWorkspace();

    await screen.findByText("appsrv01");

    // Full width layout (no max-w-6xl mx-auto cap)
    expect(document.querySelector(".max-w-6xl")).not.toBeInTheDocument();

    // Right Excel Data Sources sidebar is open by default
    expect(
      screen.getByRole("complementary", { name: "Excel Data Sources" }),
    ).toBeInTheDocument();
    expect(screen.getByText("CMDB Server Inventory")).toBeInTheDocument();

    fireEvent.click(
      screen.getByRole("button", { name: "Collapse data sources sidebar" }),
    );
    expect(
      screen.queryByRole("complementary", { name: "Excel Data Sources" }),
    ).not.toBeInTheDocument();

    const headerToggle = screen.getByRole("button", { name: /Data Sources/i });
    expect(headerToggle).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(headerToggle);

    expect(
      screen.getByRole("complementary", { name: "Excel Data Sources" }),
    ).toBeInTheDocument();
  });

  it("switches to Cost BOM, renders dedicated vs 1/N shared_allocation, shows Unresolved for null sizing, and opens in Cost Estimator", async () => {
    setupPilotApiMocks();
    const spec = { name: "Pilot Order Management", region: "us-east", components: [] };
    vi.mocked(dependencyApi.fetchApplicationBomSpec).mockResolvedValueOnce(spec);
    const onOpenInEstimator = vi.fn();

    renderWorkspace(onOpenInEstimator);

    await screen.findByText("appsrv01");
    fireEvent.click(screen.getByRole("button", { name: "Cost BOM" }));

    expect(await screen.findByText("Dedicated Resources")).toBeInTheDocument();
    expect(
      screen.getByText("Shared Resources (1/N Estimated Allocation)"),
    ).toBeInTheDocument();
    expect(screen.getByText("1/2")).toBeInTheDocument();

    const sharedSection = screen
      .getByText("Shared Resources (1/N Estimated Allocation)")
      .closest("section")!;
    const sharedTable = within(sharedSection).getByRole("table");
    expect(within(sharedTable).getByText("shared_allocation")).toBeInTheDocument();

    const dedicatedTable = screen
      .getByText("Dedicated Resources")
      .closest("section")!;
    expect(within(dedicatedTable).getByText("Unresolved")).toBeInTheDocument();
    expect(within(dedicatedTable).queryByText("0")).not.toBeInTheDocument();

    fireEvent.click(
      screen.getByRole("button", { name: /Open in Cost Estimator/i }),
    );

    await waitFor(() => {
      expect(dependencyApi.fetchApplicationBomSpec).toHaveBeenCalledWith(
        "APM0000001",
        "us-east",
      );
      expect(onOpenInEstimator).toHaveBeenCalledWith(
        spec,
        expect.objectContaining({
          application_id: "APM0000001",
          application_name: "Pilot Order Management",
          region: "us-east",
        }),
      );
    });
  });

  it("removes Applications sidebar and switches applications dynamically by Application ID only", async () => {
    const multiApps: ApplicationSummary[] = [
      ...PILOT_APPS,
      {
        application_id: "APM0000002",
        application_name: "Billing Engine",
        environment: "prod",
        criticality: "Tier-1",
        disposition: "Rehost",
      },
    ];
    setupPilotApiMocks();
    vi.mocked(dependencyApi.fetchApplications).mockResolvedValue(multiApps);
    vi.mocked(dependencyApi.fetchApplicationResolution).mockImplementation(
      async (apmId) => ({
        ...PILOT_RESOLUTION,
        application:
          multiApps.find((a) => a.application_id === apmId) ??
          PILOT_RESOLUTION.application,
      }),
    );

    renderWorkspace();

    await screen.findByText("appsrv01");

    // No Applications sidebar landmark or list rendered upfront
    expect(
      screen.queryByRole("complementary", { name: "Applications" }),
    ).not.toBeInTheDocument();
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
    expect(screen.queryByText("Billing Engine")).not.toBeInTheDocument();

    const searchBox = screen.getByRole("combobox", {
      name: /Search applications by Application ID/i,
    });

    // Searching by application_name must NOT match (ID-only search)
    fireEvent.change(searchBox, { target: { value: "Billing Engine" } });
    expect(
      screen.getByText(/No applications matching ID/i),
    ).toBeInTheDocument();

    // Searching by application_id (case-insensitive) renders matching results and selects on click
    fireEvent.change(searchBox, { target: { value: "apm0000002" } });
    const listbox = screen.getByRole("listbox", {
      name: "Matching applications",
    });
    expect(within(listbox).getByText("APM0000002")).toBeInTheDocument();
    expect(within(listbox).getByText("Billing Engine")).toBeInTheDocument();

    fireEvent.click(within(listbox).getByRole("option"));

    await waitFor(() => {
      expect(dependencyApi.fetchApplicationResolution).toHaveBeenCalledWith(
        "APM0000002",
      );
    });
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(
      "Billing Engine",
    );
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
  });

  it("renders top Application ID search bar in empty state and disables search when ingest is required", async () => {
    vi.mocked(dependencyApi.fetchInventorySummary).mockResolvedValue({
      ...PILOT_SUMMARY,
      application_count: 0,
    });
    vi.mocked(dependencyApi.fetchApplications).mockResolvedValue([]);
    renderWorkspace();

    await screen.findByText("Select an application");
    const emptySearchBox = screen.getByRole("combobox", {
      name: /Search applications by Application ID/i,
    });
    expect(emptySearchBox).toBeEnabled();

    const err409 = new ApiError(409, "Inventory not ingested");
    vi.mocked(dependencyApi.fetchInventorySummary).mockRejectedValue(err409);
    vi.mocked(dependencyApi.fetchApplications).mockRejectedValue(err409);
    renderWorkspace();

    await screen.findByText("No inventory loaded");
    const allSearchBoxes = screen.getAllByRole("combobox", {
      name: /Search applications by Application ID/i,
    });
    expect(allSearchBoxes[allSearchBoxes.length - 1]).toBeDisabled();
  });

  it("toggles collapsible cards in SharedInfraPanel and BomPanel", async () => {
    setupPilotApiMocks();
    vi.mocked(dependencyApi.fetchApplicationShared).mockResolvedValue({
      ...PILOT_SHARED,
      retired_shared_history: [
        {
          resource_id: "RES-99",
          hostname: "old-shared-db",
          peer_app_id: "APM0000003",
          peer_app_name: "Legacy Archive",
          path: ["APM0000001", "old-shared-db", "APM0000003"],
          relationship: "SHARED_INFRASTRUCTURE",
          evidence_source: "CMDB",
          evidence_reference: "cmdb#999",
          validation_status: "retired",
        },
      ],
    });

    renderWorkspace();
    await screen.findByText("appsrv01");

    fireEvent.click(screen.getByRole("button", { name: "Dependencies" }));
    fireEvent.click(await screen.findByRole("tab", { name: "Shared Infrastructure" }));

    expect(await screen.findByText("Billing Engine")).toBeInTheDocument();
    expect(screen.queryByText("Legacy Archive")).not.toBeInTheDocument();

    const retiredHistoryBtn = screen.getByRole("button", {
      name: /Retired Shared History/i,
    });
    expect(retiredHistoryBtn).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(retiredHistoryBtn);
    expect(retiredHistoryBtn).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText("Legacy Archive")).toBeInTheDocument();
    expect(screen.getAllByText("old-shared-db").length).toBeGreaterThanOrEqual(1);

    fireEvent.click(screen.getByRole("button", { name: "Cost BOM" }));
    const dedicatedToggle = await screen.findByRole("button", {
      name: /Dedicated Resources/i,
    });
    expect(dedicatedToggle).toHaveAttribute("aria-expanded", "true");
    fireEvent.click(dedicatedToggle);
    expect(dedicatedToggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByText("appsrv01.corp.local")).not.toBeInTheDocument();
  });
});
