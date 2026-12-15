import { create } from "zustand";
import { temporal } from "zundo";

import { createDefaultComponent, generateUniqueId } from "@/features/estimator/lib/components";
import type {
  ArchitectureSpec,
  Component,
  ComponentType,
  LinkedApplicationContext,
  Provider,
  SavingsKind,
} from "@/features/estimator/types";

export type WorkspaceTab = "pricing" | "spec" | "diagram";

export interface LoadSpecOptions {
  savedAppId?: string | null;
  linkedApp?: LinkedApplicationContext | null;
}

export interface SpecStoreState {
  spec: ArchitectureSpec;
  activeSample: string | null;
  activeSavedAppId: string | null;
  linkedApp: LinkedApplicationContext | null;
  selectedComponentId: string | null;
  providers: Provider[];
  activeTab: WorkspaceTab;
  inspectorOpen: boolean;
  agentOpen: boolean;
  selectedSavings: Record<string, SavingsKind>;

  loadSpec: (
    spec: ArchitectureSpec,
    sampleName?: string | null,
    options?: LoadSpecOptions,
  ) => void;
  setActiveSavedApp: (
    savedAppId: string | null,
    linkedApp?: LinkedApplicationContext | null,
  ) => void;
  updateSpecMeta: (
    patch: Partial<Omit<ArchitectureSpec, "components" | "connections">>,
  ) => void;
  addComponent: (type: ComponentType) => void;
  updateComponent: (id: string, updated: Component) => void;
  duplicateComponent: (id: string) => void;
  removeComponent: (id: string) => void;
  addConnection: (from: string, to: string) => void;
  removeConnection: (index: number) => void;
  selectComponent: (id: string | null) => void;
  toggleProvider: (provider: Provider) => void;
  setActiveTab: (tab: WorkspaceTab) => void;
  setInspectorOpen: (open: boolean) => void;
  setAgentOpen: (open: boolean) => void;
  toggleSaving: (componentId: string, kind: SavingsKind) => void;
  clearSavings: () => void;
}

const INITIAL_SPEC: ArchitectureSpec = {
  name: "Untitled Architecture",
  description: null,
  region: "us-east",
  environment: "prod",
  monthly_egress_gb: 0,
  components: [],
  connections: [],
};

export const useSpecStore = create<SpecStoreState>()(
  temporal(
    (set) => ({
      spec: INITIAL_SPEC,
      activeSample: null,
      activeSavedAppId: null,
      linkedApp: null,
      selectedComponentId: null,
      providers: ["azure"],
      activeTab: "pricing",
      inspectorOpen: false,
      agentOpen: false,
      selectedSavings: {},

      loadSpec: (spec, sampleName = null, options) =>
        set({
          spec: {
            ...spec,
            connections: spec.connections ?? [],
          },
          activeSample: sampleName,
          activeSavedAppId: options?.savedAppId ?? null,
          linkedApp: options?.linkedApp ?? null,
          selectedComponentId: spec.components[0]?.id ?? null,
          selectedSavings: {},
        }),

      setActiveSavedApp: (savedAppId, linkedApp) =>
        set((state) => ({
          activeSample: savedAppId ? null : state.activeSample,
          activeSavedAppId: savedAppId,
          linkedApp: linkedApp !== undefined ? linkedApp : state.linkedApp,
        })),

      updateSpecMeta: (patch) =>
        set((state) => ({
          spec: {
            ...state.spec,
            ...patch,
          },
        })),

      addComponent: (type) =>
        set((state) => {
          const existingIds = state.spec.components.map((c) => c.id);
          const next = createDefaultComponent(type, existingIds);
          return {
            spec: {
              ...state.spec,
              components: [...state.spec.components, next],
            },
            selectedComponentId: next.id,
            inspectorOpen: true,
          };
        }),

      updateComponent: (id, updated) =>
        set((state) => {
          const idChanged = updated.id !== id;
          const components = state.spec.components.map((c) =>
            c.id === id ? updated : c,
          );
          const connections = idChanged
            ? (state.spec.connections ?? []).map((conn) => ({
                from: conn.from === id ? updated.id : conn.from,
                to: conn.to === id ? updated.id : conn.to,
              }))
            : state.spec.connections;

          let selectedSavings = state.selectedSavings;
          if (idChanged && id in state.selectedSavings) {
            const { [id]: saving, ...rest } = state.selectedSavings;
            selectedSavings = { ...rest, [updated.id]: saving };
          }

          return {
            spec: {
              ...state.spec,
              components,
              connections,
            },
            selectedComponentId:
              state.selectedComponentId === id
                ? updated.id
                : state.selectedComponentId,
            selectedSavings,
          };
        }),

      duplicateComponent: (id) =>
        set((state) => {
          const source = state.spec.components.find((c) => c.id === id);
          if (!source) return state;
          const existingIds = state.spec.components.map((c) => c.id);
          const newId = generateUniqueId(source.type, existingIds);
          const copy: Component = {
            ...source,
            id: newId,
            name: source.name ? `${source.name} (Copy)` : newId,
          };
          return {
            spec: {
              ...state.spec,
              components: [...state.spec.components, copy],
            },
            selectedComponentId: newId,
            inspectorOpen: true,
          };
        }),

      removeComponent: (id) =>
        set((state) => {
          const components = state.spec.components.filter((c) => c.id !== id);
          const connections = (state.spec.connections ?? []).filter(
            (conn) => conn.from !== id && conn.to !== id,
          );
          const { [id]: _removed, ...restSavings } = state.selectedSavings;

          return {
            spec: {
              ...state.spec,
              components,
              connections,
            },
            selectedComponentId:
              state.selectedComponentId === id ? null : state.selectedComponentId,
            selectedSavings: restSavings,
          };
        }),

      addConnection: (from, to) =>
        set((state) => {
          if (from === to) return state;
          const existing = state.spec.connections ?? [];
          const duplicate = existing.some(
            (conn) => conn.from === from && conn.to === to,
          );
          if (duplicate) return state;
          return {
            spec: {
              ...state.spec,
              connections: [...existing, { from, to }],
            },
          };
        }),

      removeConnection: (index) =>
        set((state) => {
          const existing = state.spec.connections ?? [];
          return {
            spec: {
              ...state.spec,
              connections: existing.filter((_, idx) => idx !== index),
            },
          };
        }),

      selectComponent: (id) =>
        set((state) => ({
          selectedComponentId: id,
          inspectorOpen: id !== null ? true : state.inspectorOpen,
        })),

      toggleProvider: (provider) =>
        set((state) => {
          const exists = state.providers.includes(provider);
          if (exists) {
            if (state.providers.length <= 1) {
              return state;
            }
            return {
              providers: state.providers.filter((p) => p !== provider),
            };
          }
          return {
            providers: [...state.providers, provider],
          };
        }),

      setActiveTab: (tab) => set({ activeTab: tab }),
      setInspectorOpen: (open) => set({ inspectorOpen: open }),
      setAgentOpen: (open) => set({ agentOpen: open }),

      toggleSaving: (componentId, kind) =>
        set((state) => {
          if (state.selectedSavings[componentId] === kind) {
            const { [componentId]: _removed, ...rest } = state.selectedSavings;
            return { selectedSavings: rest };
          }
          return {
            selectedSavings: {
              ...state.selectedSavings,
              [componentId]: kind,
            },
          };
        }),

      clearSavings: () => set({ selectedSavings: {} }),
    }),
    {
      partialize: (state) => ({ spec: state.spec }),
    },
  ),
);
