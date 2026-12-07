import { describe, expect, it } from "vitest";
import type { Edge } from "@xyflow/react";
import type { ArchitectureSpec, Component } from "@/features/estimator/types";
import { exportMermaid } from "./exportMermaid";
import { layoutGraph, NODE_HEIGHT, NODE_WIDTH } from "./layoutGraph";
import type { NodePricingInfo, ServiceFlowNode } from "./types";

function makeNode(component: Component): ServiceFlowNode {
  return {
    id: component.id,
    type: "service",
    position: { x: 0, y: 0 },
    data: {
      component,
      direction: "LR",
    },
  };
}

const sampleComponents: Component[] = [
  {
    id: "lb-edge",
    name: 'Edge "Gateway"',
    type: "load_balancer",
    layer: 7,
    data_processed_gb: 250,
  },
  {
    id: "api_main",
    name: "Core API",
    type: "api",
    vcpu: 4,
    ram_gb: 8,
    instances: 2,
    ha: true,
  },
  {
    id: "db_primary",
    name: "Primary SQL",
    type: "sql_db",
    engine: "postgresql",
    vcpu: 4,
    ram_gb: 16,
    storage_gb: 200,
  },
  {
    id: "cache_standby",
    name: "Isolated Cache",
    type: "cache",
    memory_gb: 2,
  },
];

describe("layoutGraph", () => {
  it("returns an empty array when given no nodes", () => {
    expect(layoutGraph([], [], "LR")).toEqual([]);
  });

  it("positions connected nodes horizontally in LR and vertically in TB", () => {
    const nodes = sampleComponents.slice(0, 3).map(makeNode);
    const edges: Edge[] = [
      { id: "e1", source: "lb-edge", target: "api_main" },
      { id: "e2", source: "api_main", target: "db_primary" },
    ];

    const lr = layoutGraph(nodes, edges, "LR");
    const [lrLb, lrApi, lrDb] = lr;
    expect(lrLb.position.x).toBeLessThan(lrApi.position.x);
    expect(lrApi.position.x).toBeLessThan(lrDb.position.x);
    expect(lrApi.data.direction).toBe("LR");

    const tb = layoutGraph(nodes, edges, "TB");
    const [tbLb, tbApi, tbDb] = tb;
    expect(tbLb.position.y).toBeLessThan(tbApi.position.y);
    expect(tbApi.position.y).toBeLessThan(tbDb.position.y);
    expect(tbApi.data.direction).toBe("TB");
  });

  it("handles disconnected nodes cleanly with finite non-overlapping coordinates", () => {
    const nodes = sampleComponents.map(makeNode);
    const edges: Edge[] = [{ id: "e1", source: "lb-edge", target: "api_main" }];

    const laidOut = layoutGraph(nodes, edges, "LR");
    expect(laidOut).toHaveLength(4);

    const isolated = laidOut.find((n) => n.id === "cache_standby");
    expect(isolated).toBeDefined();
    expect(Number.isFinite(isolated!.position.x)).toBe(true);
    expect(Number.isFinite(isolated!.position.y)).toBe(true);

    // Ensure no two nodes share identical bounding boxes
    for (let i = 0; i < laidOut.length; i += 1) {
      for (let j = i + 1; j < laidOut.length; j += 1) {
        const a = laidOut[i].position;
        const b = laidOut[j].position;
        const overlapsX = Math.abs(a.x - b.x) < NODE_WIDTH;
        const overlapsY = Math.abs(a.y - b.y) < NODE_HEIGHT;
        expect(overlapsX && overlapsY).toBe(false);
      }
    }
  });
});

describe("exportMermaid", () => {
  const spec: ArchitectureSpec = {
    name: "Sample Architecture",
    region: "us-east",
    components: sampleComponents,
    connections: [
      { from: "lb-edge", to: "api_main" },
      { from: "api_main", to: "db_primary" },
    ],
  };

  it("emits valid Mermaid flowchart syntax with sanitized IDs, escaped labels, pricing, and edges", () => {
    const pricing: Record<string, NodePricingInfo> = {
      "lb-edge": {
        service: "Application Gateway",
        sku: "Standard_v2",
        cost: 185.5,
        unpriced: false,
      },
      cache_standby: {
        service: "Azure Cache for Redis",
        sku: "C1",
        cost: 0,
        unpriced: true,
      },
    };

    const output = exportMermaid(spec, "TB", pricing);
    const lines = output.split("\n");

    expect(lines[0]).toBe("flowchart TB");
    expect(output).toContain(
      '  lb_edge["Edge &quot;Gateway&quot; — Load Balancer — Standard_v2 · CA$185.50/mo"]',
    );
    expect(output).toContain('  api_main["Core API — API Service"]');
    expect(output).toContain(
      '  cache_standby["Isolated Cache — Cache — Unpriced"]',
    );
    expect(output).not.toContain("$0.00");
    expect(output).not.toContain("CA$0.00");
    expect(output).toContain("  lb_edge --> api_main");
    expect(output).toContain("  api_main --> db_primary");
  });

  it("defaults direction to LR", () => {
    const output = exportMermaid({ ...spec, connections: [] });
    expect(output.startsWith("flowchart LR\n")).toBe(true);
  });
});
