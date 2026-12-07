import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { useStore } from "zustand";
import {
  BarChart3,
  Calculator,
  FileCode2,
  GitBranch,
  Layers,
  Network,
  PanelLeftClose,
  PanelLeftOpen,
  PanelRightClose,
  SlidersHorizontal,
} from "lucide-react";

import { DependencyWorkspace } from "@/features/dependency/components/layout/DependencyWorkspace";
import {
  fetchRecommendations,
  fetchSample,
  fetchSamples,
} from "@/features/estimator/api";
import { ArchitectureDiagram } from "@/features/estimator/components/diagram/ArchitectureDiagram";
import type { NodePricingInfo } from "@/features/estimator/components/diagram/types";
import { ComponentSidebar } from "@/features/estimator/components/layout/ComponentSidebar";
import { Header } from "@/features/estimator/components/layout/Header";
import { PricingDashboard } from "@/features/estimator/components/pricing/PricingDashboard";
import { AddComponentModal } from "@/features/estimator/components/spec/AddComponentModal";
import { AgentPlaceholder } from "@/features/estimator/components/spec/AgentPlaceholder";
import { ComponentForm } from "@/features/estimator/components/spec/ComponentForm";
import { ConnectionsEditor } from "@/features/estimator/components/spec/ConnectionsEditor";
import { JsonSpecEditor } from "@/features/estimator/components/spec/JsonSpecEditor";
import { exportPricingAsCsv, exportSpecAsJson } from "@/features/estimator/lib/components";
import { useSpecStore, type WorkspaceTab } from "@/features/estimator/store/specStore";
import type { ArchitectureSpec, Provider } from "@/features/estimator/types";

const TABS: {
  id: WorkspaceTab;
  label: string;
  badge?: string;
  icon: typeof BarChart3;
}[] = [
  { id: "pricing", label: "Pricing & savings", icon: BarChart3 },
  { id: "spec", label: "Spec & JSON", icon: FileCode2 },
  { id: "diagram", label: "Architecture diagram", icon: GitBranch },
];

export default function App() {
  const [workspaceMode, setWorkspaceMode] = useState<"dependency" | "estimator">("dependency");
  const [navCollapsed, setNavCollapsed] = useState(false);
  const [componentsSidebarCollapsed, setComponentsSidebarCollapsed] = useState(false);
  const [addModalOpen, setAddModalOpen] = useState(false);
  const [specSubTab, setSpecSubTab] = useState<"meta" | "json">("meta");
  const initialLoadedRef = useRef(false);

  const spec = useSpecStore((s) => s.spec);
  const activeSample = useSpecStore((s) => s.activeSample);
  const selectedComponentId = useSpecStore((s) => s.selectedComponentId);
  const providers = useSpecStore((s) => s.providers);
  const activeTab = useSpecStore((s) => s.activeTab);
  const inspectorOpen = useSpecStore((s) => s.inspectorOpen);
  const agentOpen = useSpecStore((s) => s.agentOpen);
  const selectedSavings = useSpecStore((s) => s.selectedSavings);

  const loadSpec = useSpecStore((s) => s.loadSpec);
  const updateSpecMeta = useSpecStore((s) => s.updateSpecMeta);
  const addComponent = useSpecStore((s) => s.addComponent);
  const updateComponent = useSpecStore((s) => s.updateComponent);
  const duplicateComponent = useSpecStore((s) => s.duplicateComponent);
  const removeComponent = useSpecStore((s) => s.removeComponent);
  const addConnection = useSpecStore((s) => s.addConnection);
  const removeConnection = useSpecStore((s) => s.removeConnection);
  const selectComponent = useSpecStore((s) => s.selectComponent);
  const toggleProvider = useSpecStore((s) => s.toggleProvider);
  const setActiveTab = useSpecStore((s) => s.setActiveTab);
  const setInspectorOpen = useSpecStore((s) => s.setInspectorOpen);
  const setAgentOpen = useSpecStore((s) => s.setAgentOpen);
  const toggleSaving = useSpecStore((s) => s.toggleSaving);
  const clearSavings = useSpecStore((s) => s.clearSavings);

  const canUndo = useStore(useSpecStore.temporal, (s) => s.pastStates.length > 0);
  const canRedo = useStore(useSpecStore.temporal, (s) => s.futureStates.length > 0);
  const undo = useCallback(() => useSpecStore.temporal.getState().undo(), []);
  const redo = useCallback(() => useSpecStore.temporal.getState().redo(), []);

  const samplesQuery = useQuery({
    queryKey: ["samples"],
    queryFn: fetchSamples,
  });

  const recommendationMutation = useMutation({
    mutationFn: (payload: { spec: ArchitectureSpec; providers: Provider[] }) =>
      fetchRecommendations(payload),
  });

  const runCalculation = useCallback(
    (targetSpec: ArchitectureSpec, targetProviders: Provider[]) => {
      if (targetSpec.components.length === 0 || targetProviders.length === 0) {
        return;
      }
      recommendationMutation.mutate({
        spec: targetSpec,
        providers: targetProviders,
      });
    },
    [recommendationMutation],
  );

  const handleSelectSample = useCallback(
    async (sampleFile: string) => {
      try {
        const loaded = await fetchSample(sampleFile);
        loadSpec(loaded, sampleFile);
        runCalculation(loaded, useSpecStore.getState().providers);
      } catch (err) {
        console.error("Failed to load sample", err);
      }
    },
    [loadSpec, runCalculation],
  );

  // Auto-load default sample (saas_ha if available, else first sample) on first mount.
  useEffect(() => {
    if (initialLoadedRef.current) return;
    const samples = samplesQuery.data;
    if (!samples || samples.length === 0) return;
    initialLoadedRef.current = true;
    const preferred =
      samples.find((s) => s.file === "saas_ha")?.file ?? samples[0].file;
    void handleSelectSample(preferred);
  }, [samplesQuery.data, handleSelectSample]);

  // Build component pricing map & total from the first supported provider result for sidebar & diagram nodes.
  const firstSupportedResult = useMemo(
    () => recommendationMutation.data?.results.find((r) => r.supported),
    [recommendationMutation.data],
  );

  const costByComponentId = useMemo(() => {
    if (!firstSupportedResult) return undefined;
    const map: Record<string, { cost: number; unpriced: boolean }> = {};
    for (const c of firstSupportedResult.components) {
      map[c.component_id] = { cost: c.monthly_cost, unpriced: c.unpriced };
    }
    return map;
  }, [firstSupportedResult]);

  const pricingByComponentId = useMemo(() => {
    if (!firstSupportedResult) return undefined;
    const map: Record<string, NodePricingInfo> = {};
    for (const c of firstSupportedResult.components) {
      map[c.component_id] = {
        service: c.service,
        sku: c.sku,
        cost: c.monthly_cost,
        unpriced: c.unpriced,
      };
    }
    return map;
  }, [firstSupportedResult]);

  const selectedComponent = useMemo(
    () => spec.components.find((c) => c.id === selectedComponentId) ?? null,
    [spec.components, selectedComponentId],
  );

  const handleSelectComponent = useCallback(
    (id: string) => {
      selectComponent(id);
      setInspectorOpen(true);
    },
    [selectComponent, setInspectorOpen],
  );

  const handleCalculate = useCallback(() => {
    runCalculation(spec, providers);
  }, [runCalculation, spec, providers]);

  const handleOpenBomInEstimator = useCallback(
    (adaptedSpec: Record<string, unknown>) => {
      const nextSpec = adaptedSpec as unknown as ArchitectureSpec;
      loadSpec(nextSpec, null);
      setWorkspaceMode("estimator");
      setActiveTab("pricing");
      runCalculation(nextSpec, useSpecStore.getState().providers);
    },
    [loadSpec, setActiveTab, runCalculation],
  );

  return (
    <div className="h-screen flex bg-canvas text-ink overflow-hidden">
      {/* Persistent enterprise primary navigation sidebar */}
      <aside
        aria-label="Primary navigation"
        className={`shrink-0 bg-surface border-r border-border flex flex-col transition-all duration-150 ${
          navCollapsed ? "w-14" : "w-56"
        }`}
      >
        <div
          className={`h-12 border-b border-border flex items-center shrink-0 ${
            navCollapsed ? "px-2 justify-center" : "px-3 justify-between gap-2"
          }`}
        >
          {navCollapsed ? (
            <button
              type="button"
              onClick={() => setNavCollapsed(false)}
              aria-label="Expand navigation sidebar"
              title="Expand navigation sidebar"
              className="h-8 w-8 rounded-md text-ink-muted hover:text-ink hover:bg-canvas inline-flex items-center justify-center shrink-0 transition-colors focus-visible:outline-2 focus-visible:outline-cobalt"
            >
              <PanelLeftOpen className="h-4 w-4" aria-hidden="true" />
            </button>
          ) : (
            <>
              <div className="flex items-center gap-2.5 min-w-0">
                <div className="h-7 w-7 rounded-md bg-cobalt text-white flex items-center justify-center shrink-0 shadow-2xs">
                  <Layers className="h-4 w-4" aria-hidden="true" />
                </div>
                <span className="text-sm font-semibold tracking-tight text-ink truncate">
                  Migration Assistant
                </span>
              </div>
              <button
                type="button"
                onClick={() => setNavCollapsed(true)}
                aria-label="Collapse navigation sidebar"
                title="Collapse navigation sidebar"
                className="h-7 w-7 rounded-md text-ink-muted hover:text-ink hover:bg-canvas inline-flex items-center justify-center shrink-0 transition-colors focus-visible:outline-2 focus-visible:outline-cobalt"
              >
                <PanelLeftClose className="h-4 w-4" aria-hidden="true" />
              </button>
            </>
          )}
        </div>

        <nav className="flex-1 p-2 space-y-4 overflow-y-auto">
          <div>
            {!navCollapsed && (
              <div className="px-2.5 pb-1.5 text-xs font-medium text-ink-muted">
                Workspace
              </div>
            )}
            <div className="space-y-1" role="tablist" aria-orientation="vertical">
              <button
                type="button"
                role="tab"
                aria-selected={workspaceMode === "dependency"}
                aria-label="1. Dependency Analysis"
                title="1. Dependency Analysis"
                onClick={() => {
                  setWorkspaceMode("dependency");
                  setNavCollapsed(true);
                }}
                className={`relative w-full h-9 rounded-md text-[13px] flex items-center transition-colors focus-visible:outline-2 focus-visible:outline-cobalt ${
                  navCollapsed ? "justify-center px-0" : "px-2.5 gap-2.5"
                } ${
                  workspaceMode === "dependency"
                    ? "bg-cobalt/[0.06] text-cobalt font-semibold"
                    : "text-ink-secondary font-medium hover:bg-canvas hover:text-ink"
                }`}
              >
                {workspaceMode === "dependency" && (
                  <span
                    aria-hidden="true"
                    className="absolute left-0 top-1.5 bottom-1.5 w-[3px] rounded-r bg-cobalt"
                  />
                )}
                <Network className="h-4 w-4 shrink-0" aria-hidden="true" />
                {!navCollapsed && (
                  <span className="truncate">1. Dependency Analysis</span>
                )}
              </button>

              <button
                type="button"
                role="tab"
                aria-selected={workspaceMode === "estimator"}
                aria-label="2. Migration & Cost"
                title="2. Migration & Cost"
                onClick={() => {
                  setWorkspaceMode("estimator");
                  setNavCollapsed(true);
                }}
                className={`relative w-full h-9 rounded-md text-[13px] flex items-center transition-colors focus-visible:outline-2 focus-visible:outline-cobalt ${
                  navCollapsed ? "justify-center px-0" : "px-2.5 gap-2.5"
                } ${
                  workspaceMode === "estimator"
                    ? "bg-cobalt/[0.06] text-cobalt font-semibold"
                    : "text-ink-secondary font-medium hover:bg-canvas hover:text-ink"
                }`}
              >
                {workspaceMode === "estimator" && (
                  <span
                    aria-hidden="true"
                    className="absolute left-0 top-1.5 bottom-1.5 w-[3px] rounded-r bg-cobalt"
                  />
                )}
                <Calculator className="h-4 w-4 shrink-0" aria-hidden="true" />
                {!navCollapsed && (
                  <span className="truncate">2. Migration &amp; Cost</span>
                )}
              </button>
            </div>
          </div>
        </nav>
      </aside>

      <div className="flex-1 flex flex-col min-w-0 min-h-0 overflow-hidden">
        {workspaceMode === "dependency" ? (
          <DependencyWorkspace onOpenInEstimator={handleOpenBomInEstimator} />
        ) : (
          <>
            <Header
        samples={samplesQuery.data ?? []}
        activeSample={activeSample}
        onSelectSample={(file) => void handleSelectSample(file)}
        region={spec.region}
        onChangeRegion={(region) => updateSpecMeta({ region })}
        environment={spec.environment ?? "prod"}
        onChangeEnvironment={(environment) => updateSpecMeta({ environment })}
        providers={providers}
        onToggleProvider={toggleProvider}
        canUndo={canUndo}
        canRedo={canRedo}
        onUndo={undo}
        onRedo={redo}
        agentOpen={agentOpen}
        onToggleAgent={() => setAgentOpen(!agentOpen)}
        isCalculating={recommendationMutation.isPending}
        onCalculate={handleCalculate}
      />

      <div className="flex-1 flex min-h-0 overflow-hidden">
        {!componentsSidebarCollapsed && (
          <ComponentSidebar
            components={spec.components}
            selectedId={selectedComponentId}
            onSelectComponent={handleSelectComponent}
            onAddComponent={() => setAddModalOpen(true)}
            onCollapse={() => setComponentsSidebarCollapsed(true)}
            costByComponentId={costByComponentId}
          />
        )}

        {/* Center workspace */}
        <main className="flex-1 flex flex-col min-w-0 min-h-0 overflow-hidden">
          {/* Sub-header with architecture title & view tabs */}
          <div className="bg-surface border-b border-border px-6 pt-3.5 flex items-end justify-between gap-4 shrink-0">
            <div className="min-w-0">
              <div className="flex items-center gap-3 mb-2.5">
                {componentsSidebarCollapsed && (
                  <button
                    type="button"
                    onClick={() => setComponentsSidebarCollapsed(false)}
                    aria-label="Expand components sidebar"
                    title="Expand components sidebar"
                    className="h-7 px-2.5 rounded-md border border-border bg-canvas hover:bg-surface-subtle text-xs font-medium text-ink inline-flex items-center gap-1.5 shrink-0 transition-colors focus-visible:outline-2 focus-visible:outline-cobalt"
                  >
                    <PanelLeftOpen className="h-3.5 w-3.5 text-cobalt" aria-hidden="true" />
                    <span>Components</span>
                    <span className="rounded bg-surface-subtle px-1.5 py-0.5 font-mono text-[11px] tabular-nums text-ink-muted">
                      {spec.components.length}
                    </span>
                  </button>
                )}
                <h1 className="text-xl font-semibold tracking-[-0.02em] text-ink truncate">
                  {spec.name}
                </h1>
                {spec.description && (
                  <p className="text-xs text-ink-muted truncate hidden xl:block">
                    {spec.description}
                  </p>
                )}
              </div>
              <nav aria-label="Workspace views" className="flex items-center gap-6 -mb-px">
                {TABS.map((tab) => {
                  const Icon = tab.icon;
                  const active = activeTab === tab.id;
                  return (
                    <button
                      key={tab.id}
                      type="button"
                      onClick={() => setActiveTab(tab.id)}
                      className={`pb-2.5 pt-0.5 text-[13px] inline-flex items-center gap-1.5 border-b-2 transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cobalt ${
                        active
                          ? "border-cobalt text-cobalt font-semibold"
                          : "border-transparent text-ink-secondary font-medium hover:text-ink"
                      }`}
                    >
                      <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>{tab.label}</span>
                      {tab.badge && (
                        <span className="rounded bg-surface-subtle px-1.5 py-0.5 text-[10px] font-medium text-ink-muted">
                          {tab.badge}
                        </span>
                      )}
                    </button>
                  );
                })}
              </nav>
            </div>

            {selectedComponent && !inspectorOpen && (
              <button
                type="button"
                onClick={() => setInspectorOpen(true)}
                className="mb-2.5 h-7 px-2.5 rounded-md border border-border bg-canvas hover:bg-surface-subtle text-xs font-medium text-ink inline-flex items-center gap-1.5 whitespace-nowrap shrink-0 transition-colors focus-visible:outline-2 focus-visible:outline-cobalt"
              >
                <SlidersHorizontal className="h-3.5 w-3.5 text-cobalt shrink-0" aria-hidden="true" />
                <span className="max-w-[220px] truncate">
                  Inspect {selectedComponent.name || selectedComponent.id}
                </span>
              </button>
            )}
          </div>

          {/* Scrollable tab body */}
          <div className="flex-1 overflow-y-auto p-6">
            {activeTab === "pricing" && (
              <PricingDashboard
                response={recommendationMutation.data}
                isLoading={recommendationMutation.isPending}
                error={recommendationMutation.error}
                selectedSavings={selectedSavings}
                onToggleSaving={toggleSaving}
                onClearSavings={clearSavings}
                onSelectComponent={handleSelectComponent}
                onExportCsv={(result) => exportPricingAsCsv(result, spec.name)}
                onRetry={handleCalculate}
              />
            )}

            {activeTab === "spec" && (
              <div className="max-w-4xl space-y-6">
                <div className="flex items-center gap-2 border-b border-border pb-3">
                  <button
                    type="button"
                    onClick={() => setSpecSubTab("meta")}
                    className={`min-h-8 px-3 py-1 rounded-md text-xs font-medium transition-colors focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-cobalt ${
                      specSubTab === "meta"
                        ? "bg-cobalt text-white font-semibold"
                        : "bg-surface border border-border text-ink-secondary hover:text-ink hover:bg-canvas"
                    }`}
                  >
                    Architecture & connections
                  </button>
                  <button
                    type="button"
                    onClick={() => setSpecSubTab("json")}
                    className={`min-h-8 px-3 py-1 rounded-md text-xs font-medium transition-colors focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-cobalt ${
                      specSubTab === "json"
                        ? "bg-cobalt text-white font-semibold"
                        : "bg-surface border border-border text-ink-secondary hover:text-ink hover:bg-canvas"
                    }`}
                  >
                    Raw JSON
                  </button>
                </div>

                {specSubTab === "meta" ? (
                  <div className="space-y-6">
                    <section className="rounded-lg border border-border bg-surface p-5 space-y-4">
                      <h2 className="text-sm font-semibold text-ink">
                        Architecture details
                      </h2>
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                        <label className="block space-y-1">
                          <span className="text-xs font-medium text-ink-secondary">
                            Name
                          </span>
                          <input
                            type="text"
                            value={spec.name}
                            onChange={(e) => updateSpecMeta({ name: e.target.value })}
                            className="w-full h-9 rounded border border-border bg-surface px-2.5 text-sm text-ink focus:border-cobalt focus:outline-none"
                          />
                        </label>
                        <label className="block space-y-1">
                          <span className="text-xs font-medium text-ink-secondary">
                            Monthly internet egress (GB)
                          </span>
                          <input
                            type="number"
                            min={0}
                            step={100}
                            value={spec.monthly_egress_gb ?? 0}
                            onChange={(e) =>
                              updateSpecMeta({
                                monthly_egress_gb: Math.max(
                                  0,
                                  Number(e.target.value) || 0,
                                ),
                              })
                            }
                            className="w-full h-9 rounded border border-border bg-surface px-2.5 font-mono text-sm tabular-nums text-ink focus:border-cobalt focus:outline-none"
                          />
                        </label>
                      </div>
                      <label className="block space-y-1">
                        <span className="text-xs font-medium text-ink-secondary">
                          Description
                        </span>
                        <textarea
                          rows={2}
                          value={spec.description ?? ""}
                          onChange={(e) =>
                            updateSpecMeta({
                              description: e.target.value || null,
                            })
                          }
                          placeholder="Brief summary of workload and availability goals"
                          className="w-full rounded border border-border bg-surface p-2.5 text-sm text-ink focus:border-cobalt focus:outline-none"
                        />
                      </label>
                    </section>

                    <section className="rounded-lg border border-border bg-surface p-5">
                      <ConnectionsEditor
                        components={spec.components}
                        connections={spec.connections ?? []}
                        onAdd={addConnection}
                        onRemove={removeConnection}
                      />
                    </section>
                  </div>
                ) : (
                  <JsonSpecEditor
                    spec={spec}
                    onApply={(updated) => {
                      loadSpec(updated, null);
                      runCalculation(updated, providers);
                    }}
                    onExport={() => exportSpecAsJson(spec)}
                  />
                )}
              </div>
            )}

            {activeTab === "diagram" && (
              <ArchitectureDiagram
                spec={spec}
                selectedComponentId={selectedComponentId}
                pricingByComponentId={pricingByComponentId}
                totalMonthlyCost={firstSupportedResult?.total_monthly_cost}
                onSelectComponent={handleSelectComponent}
                onAddConnection={addConnection}
                onRemoveConnection={removeConnection}
                onAddComponent={() => setAddModalOpen(true)}
              />
            )}
          </div>
        </main>

        {/* Right Component Inspector Drawer */}
        {inspectorOpen && selectedComponent && (
          <aside
            aria-label="Component inspector"
            className="w-[360px] shrink-0 border-l border-border bg-surface flex flex-col min-h-0"
          >
            <div className="px-4 py-2.5 border-b border-border flex items-center justify-between">
              <span className="text-xs font-semibold text-ink">
                Component inspector
              </span>
              <button
                type="button"
                onClick={() => setInspectorOpen(false)}
                aria-label="Close inspector"
                className="p-1 rounded text-ink-muted hover:text-ink hover:bg-surface-subtle transition-colors"
              >
                <PanelRightClose className="h-4 w-4" />
              </button>
            </div>
            <div className="flex-1 overflow-y-auto p-4">
              <ComponentForm
                component={selectedComponent}
                existingIds={spec.components.map((c) => c.id)}
                onChange={(updated) =>
                  updateComponent(selectedComponent.id, updated)
                }
                onDuplicate={() => duplicateComponent(selectedComponent.id)}
                onDelete={() => removeComponent(selectedComponent.id)}
              />
            </div>
          </aside>
        )}
      </div>

      <AddComponentModal
        open={addModalOpen}
        onClose={() => setAddModalOpen(false)}
        onSelectType={(type) => {
          addComponent(type);
          setAddModalOpen(false);
        }}
      />

      <AgentPlaceholder open={agentOpen} onClose={() => setAgentOpen(false)} />
          </>
        )}
      </div>
    </div>
  );
}
