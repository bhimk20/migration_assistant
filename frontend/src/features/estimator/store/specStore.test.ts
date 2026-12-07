import { beforeEach, describe, expect, it } from "vitest";
import { useSpecStore } from "@/features/estimator/store/specStore";
import type { ArchitectureSpec } from "@/features/estimator/types";

const BASE_SPEC: ArchitectureSpec = {
  name: "Test Architecture",
  region: "us-east",
  environment: "prod",
  monthly_egress_gb: 0,
  components: [],
  connections: [],
};

describe("useSpecStore", () => {
  beforeEach(() => {
    useSpecStore.getState().loadSpec(BASE_SPEC);
    useSpecStore.temporal.getState().clear();
  });

  it("addComponent appends a component with a unique id and selects it", () => {
    const store = useSpecStore.getState();
    store.addComponent("web");
    store.addComponent("web");

    const state = useSpecStore.getState();
    expect(state.spec.components).toHaveLength(2);
    expect(state.spec.components[0].id).toBe("web_1");
    expect(state.spec.components[1].id).toBe("web_2");
    expect(state.selectedComponentId).toBe("web_2");
    expect(state.inspectorOpen).toBe(true);
  });

  it("removeComponent removes the component and cleans up referencing connections", () => {
    const store = useSpecStore.getState();
    store.addComponent("web");
    store.addComponent("api");
    store.addComponent("sql_db");
    store.addConnection("web_1", "api_1");
    store.addConnection("api_1", "sql_db_1");

    expect(useSpecStore.getState().spec.connections).toHaveLength(2);

    store.removeComponent("api_1");

    const state = useSpecStore.getState();
    expect(state.spec.components.map((c) => c.id)).toEqual(["web_1", "sql_db_1"]);
    expect(state.spec.connections).toEqual([]);
  });

  it("toggleSaving toggles a component saving option on and off", () => {
    const store = useSpecStore.getState();
    store.toggleSaving("web_1", "reserved_1y");
    expect(useSpecStore.getState().selectedSavings).toEqual({
      web_1: "reserved_1y",
    });

    store.toggleSaving("web_1", "reserved_3y");
    expect(useSpecStore.getState().selectedSavings).toEqual({
      web_1: "reserved_3y",
    });

    store.toggleSaving("web_1", "reserved_3y");
    expect(useSpecStore.getState().selectedSavings).toEqual({});
  });

  it("supports undo and redo via temporal middleware", () => {
    const store = useSpecStore.getState();
    store.addComponent("web");
    store.addComponent("sql_db");

    expect(useSpecStore.getState().spec.components).toHaveLength(2);

    useSpecStore.temporal.getState().undo();
    expect(useSpecStore.getState().spec.components).toHaveLength(1);
    expect(useSpecStore.getState().spec.components[0].id).toBe("web_1");

    useSpecStore.temporal.getState().redo();
    expect(useSpecStore.getState().spec.components).toHaveLength(2);
    expect(useSpecStore.getState().spec.components[1].id).toBe("sql_db_1");
  });
});
