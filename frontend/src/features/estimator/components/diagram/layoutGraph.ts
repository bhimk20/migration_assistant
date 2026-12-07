import dagre from "@dagrejs/dagre";
import type { Edge } from "@xyflow/react";
import type { LayoutDirection, ServiceFlowNode } from "./types";

export const NODE_WIDTH = 264;
export const NODE_HEIGHT = 132;

export function layoutGraph(
  nodes: ServiceFlowNode[],
  edges: Edge[],
  direction: LayoutDirection,
): ServiceFlowNode[] {
  if (nodes.length === 0) {
    return [];
  }

  const g = new dagre.graphlib.Graph();
  g.setDefaultEdgeLabel(() => ({}));
  g.setGraph({
    rankdir: direction,
    nodesep: 44,
    ranksep: 84,
    marginx: 24,
    marginy: 24,
  });

  const nodeIds = new Set(nodes.map((node) => node.id));

  for (const node of nodes) {
    g.setNode(node.id, { width: NODE_WIDTH, height: NODE_HEIGHT });
  }

  for (const edge of edges) {
    if (nodeIds.has(edge.source) && nodeIds.has(edge.target)) {
      g.setEdge(edge.source, edge.target);
    }
  }

  dagre.layout(g);

  return nodes.map((node) => {
    const pos = g.node(node.id);
    const x = pos ? pos.x - NODE_WIDTH / 2 : 0;
    const y = pos ? pos.y - NODE_HEIGHT / 2 : 0;

    return {
      ...node,
      position: { x, y },
      data: {
        ...node.data,
        direction,
      },
    };
  });
}
