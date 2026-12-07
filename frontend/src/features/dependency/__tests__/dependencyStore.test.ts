import { beforeEach, describe, expect, it } from "vitest";
import {
  MAX_GRAPH_DEPTH,
  MIN_GRAPH_DEPTH,
  useDependencyStore,
} from "../store/dependencyStore";

describe("useDependencyStore", () => {
  beforeEach(() => {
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

  it("has expected default state", () => {
    const state = useDependencyStore.getState();
    expect(state.selectedAppId).toBeNull();
    expect(state.activeTab).toBe("overview");
    expect(state.graphDepth).toBe(2);
    expect(state.graphStatus).toBe("all");
    expect(state.includeRetiredBom).toBe(false);
    expect(state.selectedRegion).toBe("us-east");
    expect(state.searchQuery).toBe("");
    expect(state.reviewsOpen).toBe(false);
  });

  it("sets selectedAppId", () => {
    useDependencyStore.getState().setSelectedAppId("APM0000001");
    expect(useDependencyStore.getState().selectedAppId).toBe("APM0000001");

    useDependencyStore.getState().setSelectedAppId(null);
    expect(useDependencyStore.getState().selectedAppId).toBeNull();
  });

  it("sets activeTab", () => {
    useDependencyStore.getState().setActiveTab("matrix");
    expect(useDependencyStore.getState().activeTab).toBe("matrix");

    useDependencyStore.getState().setActiveTab("bom");
    expect(useDependencyStore.getState().activeTab).toBe("bom");
  });

  it("clamps and rounds graphDepth between MIN_GRAPH_DEPTH and MAX_GRAPH_DEPTH", () => {
    const { setGraphDepth } = useDependencyStore.getState();

    setGraphDepth(0);
    expect(useDependencyStore.getState().graphDepth).toBe(MIN_GRAPH_DEPTH);

    setGraphDepth(-10);
    expect(useDependencyStore.getState().graphDepth).toBe(MIN_GRAPH_DEPTH);

    setGraphDepth(7);
    expect(useDependencyStore.getState().graphDepth).toBe(MAX_GRAPH_DEPTH);

    setGraphDepth(42);
    expect(useDependencyStore.getState().graphDepth).toBe(MAX_GRAPH_DEPTH);

    setGraphDepth(2.6);
    expect(useDependencyStore.getState().graphDepth).toBe(3);

    setGraphDepth(2.4);
    expect(useDependencyStore.getState().graphDepth).toBe(2);

    setGraphDepth(5);
    expect(useDependencyStore.getState().graphDepth).toBe(5);
  });

  it("sets graphStatus", () => {
    useDependencyStore.getState().setGraphStatus("confirmed");
    expect(useDependencyStore.getState().graphStatus).toBe("confirmed");

    useDependencyStore.getState().setGraphStatus("inferred");
    expect(useDependencyStore.getState().graphStatus).toBe("inferred");
  });

  it("sets includeRetiredBom", () => {
    useDependencyStore.getState().setIncludeRetiredBom(true);
    expect(useDependencyStore.getState().includeRetiredBom).toBe(true);

    useDependencyStore.getState().setIncludeRetiredBom(false);
    expect(useDependencyStore.getState().includeRetiredBom).toBe(false);
  });

  it("sets selectedRegion", () => {
    useDependencyStore.getState().setSelectedRegion("eu-west");
    expect(useDependencyStore.getState().selectedRegion).toBe("eu-west");
  });

  it("sets searchQuery", () => {
    useDependencyStore.getState().setSearchQuery("pilot");
    expect(useDependencyStore.getState().searchQuery).toBe("pilot");
  });

  it("sets reviewsOpen", () => {
    useDependencyStore.getState().setReviewsOpen(true);
    expect(useDependencyStore.getState().reviewsOpen).toBe(true);

    useDependencyStore.getState().setReviewsOpen(false);
    expect(useDependencyStore.getState().reviewsOpen).toBe(false);
  });
});
