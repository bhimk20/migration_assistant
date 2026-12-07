import { create } from "zustand";
import type { DependencyTab, GraphStatusFilter, NeutralRegion } from "../types";

export const MIN_GRAPH_DEPTH = 1;
export const MAX_GRAPH_DEPTH = 6;

export interface DependencyState {
  selectedAppId: string | null;
  activeTab: DependencyTab;
  graphDepth: number;
  graphStatus: GraphStatusFilter;
  includeRetiredBom: boolean;
  selectedRegion: NeutralRegion;
  searchQuery: string;
  reviewsOpen: boolean;

  setSelectedAppId: (apmId: string | null) => void;
  setActiveTab: (tab: DependencyTab) => void;
  setGraphDepth: (depth: number) => void;
  setGraphStatus: (status: GraphStatusFilter) => void;
  setIncludeRetiredBom: (include: boolean) => void;
  setSelectedRegion: (region: NeutralRegion) => void;
  setSearchQuery: (query: string) => void;
  setReviewsOpen: (open: boolean) => void;
}

export const useDependencyStore = create<DependencyState>((set) => ({
  selectedAppId: null,
  activeTab: "overview",
  graphDepth: 2,
  graphStatus: "all",
  includeRetiredBom: false,
  selectedRegion: "us-east",
  searchQuery: "",
  reviewsOpen: false,

  setSelectedAppId: (apmId) => set({ selectedAppId: apmId }),
  setActiveTab: (tab) => set({ activeTab: tab }),
  setGraphDepth: (depth) =>
    set({
      graphDepth: Math.max(MIN_GRAPH_DEPTH, Math.min(MAX_GRAPH_DEPTH, Math.round(depth))),
    }),
  setGraphStatus: (status) => set({ graphStatus: status }),
  setIncludeRetiredBom: (include) => set({ includeRetiredBom: include }),
  setSelectedRegion: (region) => set({ selectedRegion: region }),
  setSearchQuery: (query) => set({ searchQuery: query }),
  setReviewsOpen: (open) => set({ reviewsOpen: open }),
}));
