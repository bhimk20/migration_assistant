import { useCallback, useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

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
  fetchInventorySummary,
  fetchMigrationGroups,
  fetchProfile,
  fetchReviews,
  runIngest,
  uploadDependencySource,
} from "../../api";
import { useDependencyStore } from "../../store/dependencyStore";
import type { DependencyTab, NeutralRegion } from "../../types";
import { BomPanel, type LinkedArchitectureSummary } from "../bom/BomPanel";
import { ComponentsPanel } from "../components/ComponentsPanel";
import { DependencyGraphPanel } from "../graph/DependencyGraphPanel";
import { MigrationGroupsPanel } from "../groups/MigrationGroupsPanel";
import { ReviewsDrawer } from "../inventory/ReviewsDrawer";
import { DependencyMatrixPanel } from "../matrix/DependencyMatrixPanel";
import { ApplicationOverview } from "../overview/ApplicationOverview";
import { SharedInfraPanel } from "../shared/SharedInfraPanel";
import { ApplicationIdSearch } from "./ApplicationIdSearch";
import { DependencyHeader } from "./DependencyHeader";
import {
  DEFAULT_UPLOAD_SIDEBAR_WIDTH,
  ExcelUploadSidebar,
} from "./ExcelUploadSidebar";

type PrimaryTabId = "overview" | "dependencies" | "components" | "groups" | "bom";

const PRIMARY_TABS: { id: PrimaryTabId; label: string; target: DependencyTab }[] = [
  { id: "overview", label: "Overview", target: "overview" },
  { id: "dependencies", label: "Dependencies", target: "graph" },
  { id: "components", label: "Components", target: "components" },
  { id: "bom", label: "Cost BOM", target: "bom" },
];

const DEPENDENCY_SUBTABS: { id: DependencyTab; label: string }[] = [
  { id: "graph", label: "Graph" },
  { id: "matrix", label: "Evidence Matrix" },
  { id: "shared", label: "Shared Infrastructure" },
];

export interface BomEstimatorHandoff {
  application_id: string;
  application_name: string;
  environment?: string | null;
  criticality?: string | null;
  disposition?: string | null;
  region: NeutralRegion;
}

export interface DependencyWorkspaceProps {
  onOpenInEstimator?: (
    spec: Record<string, unknown> | null,
    handoff?: BomEstimatorHandoff,
  ) => void;
  savedArchitecturesByAppId?: Record<string, LinkedArchitectureSummary>;
  onEditArchitectureJson?: (handoff: BomEstimatorHandoff) => void;
}

function isNeedsIngestError(err: unknown): boolean {
  return err instanceof ApiError && err.status === 409;
}

function getPrimaryTab(activeTab: DependencyTab): PrimaryTabId {
  if (activeTab === "graph" || activeTab === "matrix" || activeTab === "shared") {
    return "dependencies";
  }
  return activeTab;
}

export function DependencyWorkspace({
  onOpenInEstimator,
  savedArchitecturesByAppId,
  onEditArchitectureJson,
}: DependencyWorkspaceProps) {
  const queryClient = useQueryClient();
  const [ingestBanner, setIngestBanner] = useState<string | null>(null);
  const [specError, setSpecError] = useState<string | null>(null);
  const [sourcesOpen, setSourcesOpen] = useState(true);
  const [sourcesWidth, setSourcesWidth] = useState(DEFAULT_UPLOAD_SIDEBAR_WIDTH);

  const selectedAppId = useDependencyStore((s) => s.selectedAppId);
  const activeTab = useDependencyStore((s) => s.activeTab);
  const graphDepth = useDependencyStore((s) => s.graphDepth);
  const graphStatus = useDependencyStore((s) => s.graphStatus);
  const includeRetiredBom = useDependencyStore((s) => s.includeRetiredBom);
  const selectedRegion = useDependencyStore((s) => s.selectedRegion);
  const searchQuery = useDependencyStore((s) => s.searchQuery);
  const reviewsOpen = useDependencyStore((s) => s.reviewsOpen);

  const setSelectedAppId = useDependencyStore((s) => s.setSelectedAppId);
  const setActiveTab = useDependencyStore((s) => s.setActiveTab);
  const setGraphDepth = useDependencyStore((s) => s.setGraphDepth);
  const setGraphStatus = useDependencyStore((s) => s.setGraphStatus);
  const setIncludeRetiredBom = useDependencyStore((s) => s.setIncludeRetiredBom);
  const setSelectedRegion = useDependencyStore((s) => s.setSelectedRegion);
  const setSearchQuery = useDependencyStore((s) => s.setSearchQuery);
  const setReviewsOpen = useDependencyStore((s) => s.setReviewsOpen);

  const summaryQuery = useQuery({
    queryKey: ["dependency", "summary"],
    queryFn: fetchInventorySummary,
    retry: false,
  });

  const appsQuery = useQuery({
    queryKey: ["dependency", "applications"],
    queryFn: fetchApplications,
    retry: false,
  });

  const sourcesQuery = useQuery({
    queryKey: ["dependency", "sources"],
    queryFn: fetchDependencySources,
    retry: false,
  });

  const reviewsQuery = useQuery({
    queryKey: ["dependency", "reviews"],
    queryFn: fetchReviews,
    enabled: reviewsOpen,
    retry: false,
  });

  const profileQuery = useQuery({
    queryKey: ["dependency", "profile"],
    queryFn: fetchProfile,
    enabled: reviewsOpen,
    retry: false,
  });

  const needsIngest =
    isNeedsIngestError(summaryQuery.error) || isNeedsIngestError(appsQuery.error);

  useEffect(() => {
    const apps = appsQuery.data;
    if (!apps || apps.length === 0) return;
    if (!selectedAppId || !apps.some((a) => a.application_id === selectedAppId)) {
      setSelectedAppId(apps[0].application_id);
    }
  }, [appsQuery.data, selectedAppId, setSelectedAppId]);

  const overviewQuery = useQuery({
    queryKey: ["dependency", "overview", selectedAppId],
    queryFn: () => fetchApplicationResolution(selectedAppId!),
    enabled: Boolean(selectedAppId) && activeTab === "overview",
  });

  const sharedQuery = useQuery({
    queryKey: ["dependency", "shared", selectedAppId],
    queryFn: () => fetchApplicationShared(selectedAppId!),
    enabled: Boolean(selectedAppId) && activeTab === "shared",
  });

  const matrixQuery = useQuery({
    queryKey: ["dependency", "matrix", selectedAppId],
    queryFn: () => fetchDependencyMatrix(selectedAppId!),
    enabled: Boolean(selectedAppId) && activeTab === "matrix",
  });

  const componentsQuery = useQuery({
    queryKey: ["dependency", "components", selectedAppId],
    queryFn: () => fetchApplicationComponents(selectedAppId!),
    enabled: Boolean(selectedAppId) && activeTab === "components",
  });

  const graphQuery = useQuery({
    queryKey: ["dependency", "graph", selectedAppId, graphDepth, graphStatus],
    queryFn: () => fetchDependencyGraph(selectedAppId!, graphDepth, graphStatus),
    enabled: Boolean(selectedAppId) && activeTab === "graph",
  });

  const groupsQuery = useQuery({
    queryKey: ["dependency", "groups", selectedAppId],
    queryFn: () => fetchMigrationGroups(selectedAppId!),
    enabled: Boolean(selectedAppId) && activeTab === "groups",
  });

  const bomQuery = useQuery({
    queryKey: ["dependency", "bom", selectedAppId, includeRetiredBom],
    queryFn: () => fetchApplicationBom(selectedAppId!, includeRetiredBom),
    enabled: Boolean(selectedAppId) && activeTab === "bom",
  });

  const ingestMutation = useMutation({
    mutationFn: runIngest,
    onSuccess: (report) => {
      setIngestBanner(
        `Ingest completed: ${report.servers} servers, ${report.reviews} open review(s)${
          report.errors.length > 0 ? `, ${report.errors.length} error(s)` : ""
        }.`,
      );
      void queryClient.invalidateQueries({ queryKey: ["dependency"] });
    },
    onError: (err) => {
      setIngestBanner(err instanceof Error ? err.message : "Ingest failed");
    },
  });

  const exportMutation = useMutation({
    mutationFn: downloadFindingsXlsx,
    onSuccess: (blob) => {
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "findings.xlsx";
      a.click();
      URL.revokeObjectURL(url);
    },
  });

  const buildHandoff = useCallback((): BomEstimatorHandoff | null => {
    if (!selectedAppId) return null;
    const app = appsQuery.data?.find((a) => a.application_id === selectedAppId);
    return {
      application_id: selectedAppId,
      application_name: app?.application_name ?? selectedAppId,
      environment: app?.environment ?? null,
      criticality: app?.criticality ?? null,
      disposition: app?.disposition ?? null,
      region: selectedRegion,
    };
  }, [selectedAppId, appsQuery.data, selectedRegion]);

  const openSpecMutation = useMutation({
    mutationFn: async () => {
      try {
        return await fetchApplicationBomSpec(selectedAppId!, selectedRegion);
      } catch (err) {
        // When an app has no priceable on-premise resources yet (422), still allow opening
        // the Cost Estimator with the app details so the user can add/import JSON architecture.
        if (err instanceof ApiError && err.status === 422) {
          return null;
        }
        throw err;
      }
    },
    onMutate: () => setSpecError(null),
    onSuccess: (spec) => {
      const handoff = buildHandoff();
      onOpenInEstimator?.(spec, handoff ?? undefined);
    },
    onError: (err) => {
      setSpecError(
        err instanceof Error ? err.message : "Failed to adapt BOM to ArchitectureSpec",
      );
    },
  });

  const uploadSourceMutation = useMutation({
    mutationFn: (file: File) => uploadDependencySource(file),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["dependency", "sources"] });
    },
  });

  const deleteSourceMutation = useMutation({
    mutationFn: (filename: string) => deleteDependencySource(filename),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["dependency", "sources"] });
    },
  });

  const handleRunIngest = useCallback(() => {
    setIngestBanner(null);
    ingestMutation.mutate();
  }, [ingestMutation]);

  const handleExportXlsx = useCallback(() => {
    exportMutation.mutate();
  }, [exportMutation]);

  const handleOpenInEstimator = useCallback(() => {
    if (!selectedAppId) return;
    const handoff = buildHandoff();
    if (savedArchitecturesByAppId && savedArchitecturesByAppId[selectedAppId]) {
      setSpecError(null);
      onOpenInEstimator?.(null, handoff ?? undefined);
      return;
    }
    openSpecMutation.mutate();
  }, [
    selectedAppId,
    buildHandoff,
    savedArchitecturesByAppId,
    onOpenInEstimator,
    openSpecMutation,
  ]);

  const handleEditArchitectureJson = useCallback(() => {
    const handoff = buildHandoff();
    if (!handoff) return;
    onEditArchitectureJson?.(handoff);
  }, [buildHandoff, onEditArchitectureJson]);

  const selectedApp = appsQuery.data?.find((a) => a.application_id === selectedAppId);
  const primaryTab = getPrimaryTab(activeTab);

  const loadedSourceKeys = new Set(
    (sourcesQuery.data?.files ?? []).map((f) => f.detected_source),
  );
  const totalSourcesCount = sourcesQuery.data?.schemas.length ?? 0;
  const loadedSourcesCount = (sourcesQuery.data?.schemas ?? []).filter((s) =>
    loadedSourceKeys.has(s.source),
  ).length;

  return (
    <div className="flex-1 flex flex-col min-h-0 overflow-hidden bg-canvas">
      <DependencyHeader
        summary={summaryQuery.data ?? null}
        isIngesting={ingestMutation.isPending}
        isExporting={exportMutation.isPending}
        sourcesOpen={sourcesOpen}
        loadedSourcesCount={loadedSourcesCount}
        totalSourcesCount={totalSourcesCount}
        onRunIngest={handleRunIngest}
        onExportXlsx={handleExportXlsx}
        onOpenReviews={() => setReviewsOpen(true)}
        onToggleSources={() => setSourcesOpen((v) => !v)}
      />

      {ingestBanner && (
        <div className="bg-surface border-b border-border px-5 py-2 text-xs text-ink-secondary flex items-center justify-between gap-4">
          <span>{ingestBanner}</span>
          <button
            type="button"
            onClick={() => setIngestBanner(null)}
            className="rounded-md px-2 py-0.5 text-ink-muted hover:text-ink hover:bg-surface-subtle font-medium transition-colors focus-visible:outline-2 focus-visible:outline-cobalt"
          >
            Dismiss
          </button>
        </div>
      )}

      <div className="flex-1 flex min-h-0 overflow-hidden">
        <main className="flex-1 flex flex-col min-w-0 min-h-0 overflow-hidden">
          {selectedAppId ? (
            <>
              <div className="bg-surface border-b border-border px-6 pt-4 shrink-0">
                <div className="flex flex-wrap items-start justify-between gap-4 mb-3.5">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2.5">
                      <h1 className="text-xl font-semibold tracking-[-0.02em] text-ink truncate">
                        {selectedApp?.application_name ?? selectedAppId}
                      </h1>
                      <span className="rounded-md bg-surface-subtle border border-border/80 px-2 py-0.5 font-mono text-xs font-medium text-ink-secondary shrink-0">
                        {selectedAppId}
                      </span>
                    </div>
                    <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
                      {[
                        selectedApp?.environment,
                        selectedApp?.criticality
                          ? `${selectedApp.criticality} criticality`
                          : null,
                        selectedApp?.disposition,
                      ]
                        .filter((val): val is string => Boolean(val))
                        .map((meta) => (
                          <span
                            key={meta}
                            className="inline-flex items-center rounded-md border border-border/80 bg-canvas px-2 py-0.5 text-xs text-ink-secondary"
                          >
                            {meta}
                          </span>
                        ))}
                      {!selectedApp?.environment &&
                        !selectedApp?.criticality &&
                        !selectedApp?.disposition && (
                          <span className="inline-flex items-center rounded-md border border-border/80 bg-canvas px-2 py-0.5 text-xs text-ink-muted">
                            Application inventory record
                          </span>
                        )}
                    </div>
                  </div>

                  <div className="w-full sm:w-80 lg:w-96 shrink-0">
                    <ApplicationIdSearch
                      applications={appsQuery.data ?? []}
                      selectedAppId={selectedAppId}
                      searchQuery={searchQuery}
                      isLoading={appsQuery.isLoading}
                      needsIngest={needsIngest}
                      onSelectApp={(apmId) => {
                        setSpecError(null);
                        setSelectedAppId(apmId);
                      }}
                      onSearchChange={setSearchQuery}
                    />
                  </div>
                </div>

                <nav
                  aria-label="Dependency analysis views"
                  className="flex items-center gap-6 -mb-px"
                >
                  {PRIMARY_TABS.map((tab) => {
                    const active = primaryTab === tab.id;
                    return (
                      <button
                        key={tab.id}
                        type="button"
                        onClick={() => {
                          if (tab.id === "dependencies" && primaryTab === "dependencies") {
                            return;
                          }
                          setActiveTab(tab.target);
                        }}
                        className={`pb-2.5 pt-0.5 text-[13px] border-b-2 transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cobalt ${
                          active
                            ? "border-cobalt text-cobalt font-semibold"
                            : "border-transparent text-ink-secondary font-medium hover:text-ink"
                        }`}
                      >
                        {tab.label}
                      </button>
                    );
                  })}
                </nav>
              </div>

              <div className="flex-1 overflow-y-auto px-6 py-5 min-h-0">
                <div className="w-full space-y-5">
                  {primaryTab === "dependencies" && (
                    <div
                      className="inline-flex rounded-md border border-border bg-surface p-1 gap-1"
                      role="tablist"
                      aria-label="Dependency subviews"
                    >
                      {DEPENDENCY_SUBTABS.map((sub) => {
                        const active = activeTab === sub.id;
                        return (
                          <button
                            key={sub.id}
                            type="button"
                            role="tab"
                            aria-selected={active}
                            onClick={() => setActiveTab(sub.id)}
                            className={`min-h-7 px-3 py-1 rounded-md text-xs transition-colors focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-cobalt ${
                              active
                                ? "bg-cobalt text-white font-semibold shadow-2xs"
                                : "font-medium text-ink-secondary hover:text-ink hover:bg-canvas"
                            }`}
                          >
                            {sub.label}
                          </button>
                        );
                      })}
                    </div>
                  )}

                  {activeTab === "overview" && (
                    <ApplicationOverview
                      data={overviewQuery.data}
                      isLoading={overviewQuery.isLoading}
                      error={overviewQuery.error}
                    />
                  )}
                  {activeTab === "graph" && (
                    <DependencyGraphPanel
                      data={graphQuery.data}
                      depth={graphDepth}
                      statusFilter={graphStatus}
                      isLoading={graphQuery.isLoading}
                      error={graphQuery.error}
                      onDepthChange={setGraphDepth}
                      onStatusFilterChange={setGraphStatus}
                    />
                  )}
                  {activeTab === "matrix" && (
                    <DependencyMatrixPanel
                      data={matrixQuery.data}
                      isLoading={matrixQuery.isLoading}
                      error={matrixQuery.error}
                    />
                  )}
                  {activeTab === "shared" && (
                    <SharedInfraPanel
                      data={sharedQuery.data}
                      isLoading={sharedQuery.isLoading}
                      error={sharedQuery.error}
                    />
                  )}
                  {activeTab === "components" && (
                    <ComponentsPanel
                      data={componentsQuery.data}
                      isLoading={componentsQuery.isLoading}
                      error={componentsQuery.error}
                    />
                  )}
                  {activeTab === "groups" && (
                    <MigrationGroupsPanel
                      data={groupsQuery.data}
                      isLoading={groupsQuery.isLoading}
                      error={groupsQuery.error}
                      isExporting={exportMutation.isPending}
                      onExportXlsx={handleExportXlsx}
                    />
                  )}
                  {activeTab === "bom" && (
                    <BomPanel
                      data={bomQuery.data}
                      includeRetired={includeRetiredBom}
                      region={selectedRegion}
                      isLoading={bomQuery.isLoading}
                      isOpeningSpec={openSpecMutation.isPending}
                      error={bomQuery.error}
                      specError={specError}
                      savedArchitecture={
                        selectedAppId
                          ? savedArchitecturesByAppId?.[selectedAppId] ?? null
                          : null
                      }
                      onToggleIncludeRetired={setIncludeRetiredBom}
                      onRegionChange={setSelectedRegion}
                      onOpenInEstimator={handleOpenInEstimator}
                      onEditArchitectureJson={
                        onEditArchitectureJson ? handleEditArchitectureJson : undefined
                      }
                    />
                  )}
                </div>
              </div>
            </>
          ) : (
            <div className="flex-1 flex flex-col min-h-0">
              <div className="bg-surface border-b border-border px-6 py-3 flex flex-wrap items-center justify-between gap-4 shrink-0">
                <span className="text-xs font-medium text-ink-secondary">
                  Application lookup
                </span>
                <div className="w-full sm:w-80 lg:w-96 shrink-0">
                  <ApplicationIdSearch
                    applications={appsQuery.data ?? []}
                    selectedAppId={selectedAppId}
                    searchQuery={searchQuery}
                    isLoading={appsQuery.isLoading}
                    needsIngest={needsIngest}
                    onSelectApp={(apmId) => {
                      setSpecError(null);
                      setSelectedAppId(apmId);
                    }}
                    onSearchChange={setSearchQuery}
                  />
                </div>
              </div>
              <div className="flex-1 flex items-center justify-center p-8">
                <div className="max-w-sm text-center space-y-3">
                  <h2 className="text-sm font-semibold text-ink">
                    {needsIngest ? "No inventory loaded" : "Select an application"}
                  </h2>
                  <p className="text-xs text-ink-secondary leading-relaxed">
                    {needsIngest
                      ? "Run ingest to load CMDB, BA-AS, Axonius, ARM, VISUAL-GROUP, and RVTools exports."
                      : "Search by Application ID above to review its infrastructure, dependencies, and Cost BOM."}
                  </p>
                  {needsIngest && (
                    <button
                      type="button"
                      onClick={handleRunIngest}
                      disabled={ingestMutation.isPending}
                      className="min-h-8 px-4 py-1.5 rounded-md bg-cobalt hover:bg-cobalt-hover text-white text-xs font-semibold shadow-2xs transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cobalt disabled:opacity-50"
                    >
                      {ingestMutation.isPending ? "Ingesting…" : "Run Ingest"}
                    </button>
                  )}
                </div>
              </div>
            </div>
          )}
        </main>

        {sourcesOpen && (
          <ExcelUploadSidebar
            sourcesStatus={sourcesQuery.data}
            isLoading={sourcesQuery.isLoading}
            isIngesting={ingestMutation.isPending}
            error={sourcesQuery.error}
            width={sourcesWidth}
            onWidthChange={setSourcesWidth}
            onUploadFile={(file) => uploadSourceMutation.mutateAsync(file)}
            onDeleteFile={(filename) => deleteSourceMutation.mutateAsync(filename)}
            onRunIngest={handleRunIngest}
            onCollapse={() => setSourcesOpen(false)}
          />
        )}
      </div>

      <ReviewsDrawer
        open={reviewsOpen}
        reviews={reviewsQuery.data ?? []}
        profile={profileQuery.data ?? null}
        isLoading={reviewsQuery.isLoading}
        onClose={() => setReviewsOpen(false)}
      />
    </div>
  );
}
