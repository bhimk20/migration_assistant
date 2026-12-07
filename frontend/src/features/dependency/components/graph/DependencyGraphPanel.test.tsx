import { render, screen } from "@testing-library/react";
import { beforeAll, describe, expect, it, vi } from "vitest";
import type { DependencyGraphResponse } from "@/features/dependency/types";
import { DependencyGraphPanel } from "./DependencyGraphPanel";

beforeAll(() => {
  if (typeof globalThis.ResizeObserver === "undefined") {
    globalThis.ResizeObserver = class ResizeObserver {
      observe() {}
      unobserve() {}
      disconnect() {}
    };
  }
});

const SAMPLE_GRAPH: DependencyGraphResponse = {
  application_id: "APM0000001",
  depth: 2,
  status_filter: "all",
  nodes: [
    {
      id: "APM0000001",
      node_type: "Business Application",
      label: "Pilot Order Management",
      depth: 0,
      path_strength: "confirmed",
      status: "Operational",
      metadata: {},
    },
    {
      id: "RES-01",
      node_type: "Server",
      label: "appsrv01",
      depth: 1,
      path_strength: "confirmed",
      status: "Operational",
      metadata: {},
    },
  ],
  edges: [
    {
      source: "APM0000001",
      target: "RES-01",
      rel_type: "RUNS_ON",
      evidence_source: "CMDB",
      evidence_reference: "cmdb#101",
      validation_status: "confirmed",
    },
  ],
};

describe("DependencyGraphPanel", () => {
  it("forces light color mode and white canvas background on ReactFlow", () => {
    render(
      <DependencyGraphPanel
        data={SAMPLE_GRAPH}
        depth={2}
        statusFilter="all"
        isLoading={false}
        error={null}
        onDepthChange={vi.fn()}
        onStatusFilterChange={vi.fn()}
      />,
    );

    expect(screen.getByText("Pilot Order Management")).toBeInTheDocument();
    expect(screen.getByText("appsrv01")).toBeInTheDocument();

    const flowEl = document.querySelector(".react-flow") as HTMLElement | null;
    expect(flowEl).toBeInTheDocument();
    expect(flowEl).toHaveClass("light");
    expect(flowEl?.style.backgroundColor).toBe("rgb(255, 255, 255)");

    const bgEl = document.querySelector(
      ".react-flow__background",
    ) as HTMLElement | null;
    expect(bgEl).toBeInTheDocument();
    expect(bgEl?.style.backgroundColor).toBe("rgb(255, 255, 255)");
    expect(bgEl?.style.getPropertyValue("--xy-background-color-props")).toBe(
      "#ffffff",
    );
  });
});
