import "@xyflow/react/dist/style.css";

import { memo, useCallback, useEffect, useMemo, useRef, useState } from "react";
import dagre from "@dagrejs/dagre";
import {
  Background,
  BackgroundVariant,
  Controls,
  Handle,
  MarkerType,
  MiniMap,
  Panel,
  Position,
  ReactFlow,
  useEdgesState,
  useNodesState,
  type Edge,
  type EdgeMouseHandler,
  type Node,
  type NodeMouseHandler,
  type NodeProps,
} from "@xyflow/react";
import {
  AlertCircle,
  GitBranch,
  Info,
  LayoutGrid,
  Loader2,
  Minus,
  Plus,
  X,
} from "lucide-react";

import type {
  DependencyGraphResponse,
  GraphEdgeData,
  GraphNodeData,
  GraphStatusFilter,
} from "@/features/dependency/types";

export interface DependencyGraphPanelProps {
  data?: DependencyGraphResponse;
  depth: number;
  statusFilter: GraphStatusFilter;
  isLoading: boolean;
  error?: Error | null;
  onDepthChange: (depth: number) => void;
  onStatusFilterChange: (status: GraphStatusFilter) => void;
}

const MIN_DEPTH = 1;
const MAX_DEPTH = 6;
const NODE_WIDTH = 256;
const NODE_HEIGHT = 112;

type DependencyFlowNodeData = {
  nodeData: GraphNodeData;
} & Record<string, unknown>;

type DependencyFlowNode = Node<DependencyFlowNodeData, "dependency">;

type DependencyFlowEdgeData = {
  edgeData: GraphEdgeData;
} & Record<string, unknown>;

type DependencyFlowEdge = Edge<DependencyFlowEdgeData>;

type SelectedItem =
  | { kind: "node"; node: GraphNodeData }
  | { kind: "edge"; edge: GraphEdgeData }
  | null;

interface NodeTypeStyle {
  accent: string;
  badgeClass: string;
  dotClass: string;
  legendLabel: string;
}

const NODE_TYPE_STYLE_MAP: Record<string, NodeTypeStyle> = {
  "business application": {
    accent: "#0f62fe",
    badgeClass: "border-cobalt/25 bg-cobalt/10 text-cobalt",
    dotClass: "bg-cobalt",
    legendLabel: "Business Application",
  },
  "application service": {
    accent: "#4f46e5",
    badgeClass: "border-indigo-200 bg-indigo-50 text-indigo-700",
    dotClass: "bg-indigo-600",
    legendLabel: "Application Service",
  },
  server: {
    accent: "#334155",
    badgeClass: "border-border bg-surface-subtle text-ink-secondary",
    dotClass: "bg-slate-700",
    legendLabel: "Server",
  },
  "shared infrastructure": {
    accent: "#b45309",
    badgeClass: "border-amber-warn/30 bg-amber-tint text-amber-warn",
    dotClass: "bg-amber-warn",
    legendLabel: "Shared Infrastructure",
  },
  database: {
    accent: "#0e7c66",
    badgeClass: "border-emerald-save/30 bg-emerald-tint text-emerald-save",
    dotClass: "bg-emerald-save",
    legendLabel: "Database",
  },
};

const FALLBACK_NODE_STYLE: NodeTypeStyle = {
  accent: "#475569",
  badgeClass: "border-border bg-surface-subtle text-ink-secondary",
  dotClass: "bg-slate-500",
  legendLabel: "Other",
};

function getNodeTypeStyle(nodeType: string): NodeTypeStyle {
  const normalized = nodeType.trim().toLowerCase().replace(/[_-]+/g, " ");
  return NODE_TYPE_STYLE_MAP[normalized] ?? FALLBACK_NODE_STYLE;
}

function getPathStrengthBadgeClass(strength: string): string {
  const normalized = strength.trim().toLowerCase();
  if (normalized === "confirmed") {
    return "border-emerald-save/30 bg-emerald-tint text-emerald-save";
  }
  if (normalized === "inferred" || normalized === "potential") {
    return "border-amber-warn/30 bg-amber-tint text-amber-warn";
  }
  return "border-border bg-surface-subtle text-ink-secondary";
}

function isInferredOrSharedEdge(edge: GraphEdgeData): boolean {
  const rel = edge.rel_type.trim().toUpperCase();
  const status = edge.validation_status.trim().toLowerCase();
  return rel === "SHARES_RESOURCE" || status !== "confirmed";
}

function layoutDependencyGraph(
  nodes: DependencyFlowNode[],
  edges: DependencyFlowEdge[],
): DependencyFlowNode[] {
  if (nodes.length === 0) {
    return [];
  }

  const g = new dagre.graphlib.Graph();
  g.setDefaultEdgeLabel(() => ({}));
  g.setGraph({
    rankdir: "LR",
    nodesep: 44,
    ranksep: 88,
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
    };
  });
}

function formatMetadataValue(value: unknown): string {
  if (value === null || value === undefined) {
    return "—";
  }
  if (typeof value === "string") {
    return value.trim() === "" ? "—" : value;
  }
  if (typeof value === "number" || typeof value === "boolean") {
    return String(value);
  }
  try {
    return JSON.stringify(value);
  } catch {
    return String(value);
  }
}

function DependencyNodeComponent({
  data,
  selected,
}: NodeProps<DependencyFlowNode>) {
  const { nodeData } = data;
  const typeStyle = getNodeTypeStyle(nodeData.node_type);
  const strengthClass = getPathStrengthBadgeClass(nodeData.path_strength);

  return (
    <div
      className={[
        "relative w-[256px] overflow-hidden rounded-md border bg-surface text-ink shadow-xs transition-shadow",
        selected
          ? "border-cobalt ring-2 ring-cobalt/30"
          : "border-border hover:border-ink-muted",
      ].join(" ")}
      style={{ borderLeftWidth: "4px", borderLeftColor: typeStyle.accent }}
    >
      <Handle
        type="target"
        position={Position.Left}
        className="!h-2.5 !w-2.5 !border-2 !border-white !bg-ink-muted"
      />

      <div className="space-y-2 px-3 py-2.5">
        <div className="flex items-center justify-between gap-2">
          <span
            className={`inline-flex max-w-[170px] truncate rounded border px-1.5 py-0.5 text-[10px] font-medium ${typeStyle.badgeClass}`}
            title={nodeData.node_type}
          >
            {nodeData.node_type}
          </span>
          <span
            className="shrink-0 rounded border border-border bg-surface-subtle px-1.5 py-0.5 font-mono text-[10px] font-medium text-ink-secondary tabular-nums"
            title={`Hop depth: ${nodeData.depth}`}
          >
            d={nodeData.depth}
          </span>
        </div>

        <div className="min-w-0">
          <div
            className="truncate text-[13px] font-semibold leading-tight text-ink"
            title={nodeData.label}
          >
            {nodeData.label}
          </div>
          <div
            className="mt-0.5 truncate font-mono text-[10px] text-ink-muted"
            title={nodeData.id}
          >
            {nodeData.id}
          </div>
        </div>

        <div className="flex items-center justify-between gap-2 pt-0.5">
          <span
            className={`inline-flex items-center rounded border px-1.5 py-0.5 text-[10px] font-medium capitalize ${strengthClass}`}
            title={`Weakest-link path strength: ${nodeData.path_strength}`}
          >
            {nodeData.path_strength || "unknown"}
          </span>
          {nodeData.status ? (
            <span
              className="truncate text-[10px] text-ink-muted"
              title={`Status: ${nodeData.status}`}
            >
              {nodeData.status}
            </span>
          ) : null}
        </div>
      </div>

      <Handle
        type="source"
        position={Position.Right}
        className="!h-2.5 !w-2.5 !border-2 !border-white !bg-ink-muted"
      />
    </div>
  );
}

const DependencyNode = memo(DependencyNodeComponent);

const nodeTypes = {
  dependency: DependencyNode,
};

const STATUS_FILTER_OPTIONS: { value: GraphStatusFilter; label: string }[] = [
  { value: "all", label: "All" },
  { value: "confirmed", label: "Confirmed" },
  { value: "inferred", label: "Inferred" },
];

export function DependencyGraphPanel({
  data,
  depth,
  statusFilter,
  isLoading,
  error,
  onDepthChange,
  onStatusFilterChange,
}: DependencyGraphPanelProps) {
  const [nodes, setNodes, onNodesChange] = useNodesState<DependencyFlowNode>(
    [],
  );
  const [edges, setEdges, onEdgesChange] = useEdgesState<DependencyFlowEdge>(
    [],
  );
  const [selectedItem, setSelectedItem] = useState<SelectedItem>(null);
  const [selectedKey, setSelectedKey] = useState<string | null>(null);

  const prevGraphSignatureRef = useRef<string | null>(null);

  const clampedDepth = Math.min(MAX_DEPTH, Math.max(MIN_DEPTH, depth));

  const rawNodes = useMemo<DependencyFlowNode[]>(() => {
    const graphNodes = data?.nodes ?? [];
    return graphNodes.map((node) => ({
      id: node.id,
      type: "dependency",
      position: { x: 0, y: 0 },
      selected: selectedKey === `node:${node.id}`,
      data: { nodeData: node },
    }));
  }, [data?.nodes, selectedKey]);

  const builtEdges = useMemo<DependencyFlowEdge[]>(() => {
    const graphEdges = data?.edges ?? [];
    return graphEdges.map((edge, idx) => {
      const edgeId = `e-${idx}-${edge.source}-${edge.target}-${edge.rel_type}`;
      const dashed = isInferredOrSharedEdge(edge);
      const strokeColor = dashed ? "#b45309" : "#0f62fe";
      const isSelected = selectedKey === `edge:${edgeId}`;

      return {
        id: edgeId,
        source: edge.source,
        target: edge.target,
        type: "smoothstep",
        label: edge.rel_type,
        selected: isSelected,
        markerEnd: {
          type: MarkerType.ArrowClosed,
          color: strokeColor,
        },
        style: {
          stroke: strokeColor,
          strokeWidth: isSelected ? 2.75 : 1.75,
          strokeDasharray: dashed ? "6 4" : undefined,
        },
        labelStyle: {
          fill: dashed ? "#92400e" : "#0f172a",
          fontSize: 10,
          fontWeight: 600,
          fontFamily: "var(--font-mono)",
        },
        labelBgStyle: {
          fill: "#ffffff",
          fillOpacity: 0.92,
        },
        labelBgPadding: [4, 2] as [number, number],
        labelBgBorderRadius: 3,
        data: { edgeData: edge },
      };
    });
  }, [data?.edges, selectedKey]);

  const graphSignature = useMemo(() => {
    const nodeSig = (data?.nodes ?? []).map((n) => n.id).join("|");
    const edgeSig = (data?.edges ?? [])
      .map((e) => `${e.source}->${e.target}:${e.rel_type}`)
      .join("|");
    return `${data?.application_id ?? ""}::${data?.depth ?? ""}::${data?.status_filter ?? ""}::${nodeSig}::${edgeSig}`;
  }, [data]);

  useEffect(() => {
    setEdges(builtEdges);
  }, [builtEdges, setEdges]);

  useEffect(() => {
    if (prevGraphSignatureRef.current !== graphSignature) {
      prevGraphSignatureRef.current = graphSignature;
      setNodes(layoutDependencyGraph(rawNodes, builtEdges));
      setSelectedItem(null);
      setSelectedKey(null);
      return;
    }

    setNodes((prevNodes) => {
      const positionById = new Map(prevNodes.map((n) => [n.id, n.position]));
      return rawNodes.map((node) => ({
        ...node,
        position: positionById.get(node.id) ?? node.position,
      }));
    });
  }, [rawNodes, builtEdges, graphSignature, setNodes]);

  const handleAutoLayout = useCallback(() => {
    setNodes(layoutDependencyGraph(rawNodes, builtEdges));
  }, [rawNodes, builtEdges, setNodes]);

  const handleNodeClick: NodeMouseHandler<DependencyFlowNode> = useCallback(
    (_event, node) => {
      setSelectedKey(`node:${node.id}`);
      setSelectedItem({ kind: "node", node: node.data.nodeData });
    },
    [],
  );

  const handleEdgeClick: EdgeMouseHandler<DependencyFlowEdge> = useCallback(
    (_event, edge) => {
      if (!edge.data?.edgeData) {
        return;
      }
      setSelectedKey(`edge:${edge.id}`);
      setSelectedItem({ kind: "edge", edge: edge.data.edgeData });
    },
    [],
  );

  const handlePaneClick = useCallback(() => {
    setSelectedKey(null);
    setSelectedItem(null);
  }, []);

  const hasNodes = (data?.nodes?.length ?? 0) > 0;

  return (
    <div className="flex flex-col overflow-hidden rounded-lg border border-border bg-surface">
      {/* Controls Toolbar */}
      <div className="flex flex-col gap-3 border-b border-border bg-surface px-4 py-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          {/* Depth Stepper / Selector */}
          <div className="flex flex-wrap items-center gap-3">
            <div className="flex items-center gap-2">
              <span className="text-xs font-semibold uppercase tracking-wide text-ink-secondary">
                Depth
              </span>
              <div
                className="inline-flex items-center rounded-md border border-border bg-surface-subtle p-0.5"
                role="group"
                aria-label="Graph traversal depth"
              >
                <button
                  type="button"
                  onClick={() =>
                    onDepthChange(Math.max(MIN_DEPTH, clampedDepth - 1))
                  }
                  disabled={clampedDepth <= MIN_DEPTH}
                  aria-label="Decrease depth"
                  className="inline-flex h-7 w-7 items-center justify-center rounded text-ink-secondary transition-colors hover:bg-surface hover:text-ink disabled:cursor-not-allowed disabled:opacity-40"
                >
                  <Minus className="h-3.5 w-3.5" />
                </button>
                {[1, 2, 3, 4, 5, 6].map((level) => {
                  const active = clampedDepth === level;
                  return (
                    <button
                      key={level}
                      type="button"
                      aria-pressed={active}
                      onClick={() => onDepthChange(level)}
                      className={`h-7 min-w-[28px] rounded px-2 font-mono text-xs font-medium tabular-nums transition-colors ${
                        active
                          ? "bg-surface text-cobalt shadow-xs"
                          : "text-ink-secondary hover:text-ink"
                      }`}
                    >
                      {level}
                    </button>
                  );
                })}
                <button
                  type="button"
                  onClick={() =>
                    onDepthChange(Math.min(MAX_DEPTH, clampedDepth + 1))
                  }
                  disabled={clampedDepth >= MAX_DEPTH}
                  aria-label="Increase depth"
                  className="inline-flex h-7 w-7 items-center justify-center rounded text-ink-secondary transition-colors hover:bg-surface hover:text-ink disabled:cursor-not-allowed disabled:opacity-40"
                >
                  <Plus className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
            <span className="text-xs text-ink-muted">
              1: Direct · 2: Services &amp; servers · 3+: Shared peers
            </span>
          </div>

          {/* Status Filter Segmented Buttons */}
          <div className="flex items-center gap-2">
            <span className="text-xs font-semibold uppercase tracking-wide text-ink-secondary">
              Status
            </span>
            <div
              className="inline-flex rounded-md border border-border bg-surface-subtle p-0.5"
              role="group"
              aria-label="Edge validation status filter"
            >
              {STATUS_FILTER_OPTIONS.map((option) => {
                const active = statusFilter === option.value;
                return (
                  <button
                    key={option.value}
                    type="button"
                    aria-pressed={active}
                    onClick={() => onStatusFilterChange(option.value)}
                    className={`rounded px-2.5 py-1 text-xs font-medium transition-colors ${
                      active
                        ? "bg-surface text-ink shadow-xs"
                        : "text-ink-secondary hover:text-ink"
                    }`}
                  >
                    {option.label}
                  </button>
                );
              })}
            </div>
          </div>
        </div>

        {/* Legend & Depth vs Strength Note */}
        <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-t border-border/70 pt-2.5 text-[11px] text-ink-secondary">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
            {Object.values(NODE_TYPE_STYLE_MAP).map((item) => (
              <span
                key={item.legendLabel}
                className="inline-flex items-center gap-1.5"
              >
                <span
                  className={`h-2.5 w-2.5 rounded-xs ${item.dotClass}`}
                  aria-hidden="true"
                />
                <span>{item.legendLabel}</span>
              </span>
            ))}

            <span className="mx-1 hidden h-3 w-px bg-border sm:inline-block" />

            <span className="inline-flex items-center gap-1.5">
              <svg
                width="20"
                height="8"
                viewBox="0 0 20 8"
                aria-hidden="true"
                className="shrink-0"
              >
                <line
                  x1="0"
                  y1="4"
                  x2="20"
                  y2="4"
                  stroke="#0f62fe"
                  strokeWidth="2"
                />
              </svg>
              <span>Confirmed</span>
            </span>

            <span className="inline-flex items-center gap-1.5">
              <svg
                width="20"
                height="8"
                viewBox="0 0 20 8"
                aria-hidden="true"
                className="shrink-0"
              >
                <line
                  x1="0"
                  y1="4"
                  x2="20"
                  y2="4"
                  stroke="#b45309"
                  strokeWidth="2"
                  strokeDasharray="4 3"
                />
              </svg>
              <span>Inferred / Shared association</span>
            </span>
          </div>

          <div className="inline-flex items-center gap-1.5 text-ink-muted">
            <Info className="h-3.5 w-3.5 shrink-0 text-cobalt" />
            <span className="italic">
              Depth ≠ Strength (badges show hop depth and weakest-link path
              strength separately)
            </span>
          </div>
        </div>
      </div>

      {/* Graph Canvas + Evidence Inspector */}
      <div className="relative flex h-[calc(100vh-280px)] min-h-[520px] flex-col lg:flex-row">
        <div className="relative flex-1 bg-white">
          {isLoading ? (
            <div className="flex h-full flex-col items-center justify-center p-8 text-center">
              <Loader2 className="h-7 w-7 animate-spin text-cobalt" />
              <p className="mt-3 text-sm font-medium text-ink">
                Loading dependency graph…
              </p>
              <p className="mt-1 text-xs text-ink-muted">
                Resolving relationships at depth {clampedDepth} ({statusFilter})
              </p>
            </div>
          ) : error ? (
            <div className="flex h-full flex-col items-center justify-center p-8 text-center">
              <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-lg border border-crimson/30 bg-red-50 text-crimson">
                <AlertCircle className="h-5 w-5" />
              </div>
              <h3 className="text-sm font-semibold text-ink">
                Failed to load dependency graph
              </h3>
              <p className="mt-1 max-w-md text-xs text-ink-secondary">
                {error.message || "An unexpected error occurred."}
              </p>
            </div>
          ) : !hasNodes ? (
            <div className="flex h-full flex-col items-center justify-center p-8 text-center">
              <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-lg border border-border bg-surface text-ink-secondary">
                <GitBranch className="h-5 w-5" />
              </div>
              <h3 className="text-sm font-semibold text-ink">
                No dependency nodes found
              </h3>
              <p className="mt-1 max-w-md text-xs text-ink-secondary">
                No nodes or edges matched depth {clampedDepth} with status
                filter &ldquo;{statusFilter}&rdquo;. Try increasing depth or
                switching to All.
              </p>
            </div>
          ) : (
            <ReactFlow
              forceColorMode="light"
              className="bg-white"
              style={{ backgroundColor: "#ffffff" }}
              nodes={nodes}
              edges={edges}
              nodeTypes={nodeTypes}
              onNodesChange={onNodesChange}
              onEdgesChange={onEdgesChange}
              onNodeClick={handleNodeClick}
              onEdgeClick={handleEdgeClick}
              onPaneClick={handlePaneClick}
              fitView
              fitViewOptions={{ padding: 0.2 }}
              minZoom={0.2}
              maxZoom={2}
              proOptions={{ hideAttribution: true }}
            >
              <Background
                variant={BackgroundVariant.Dots}
                gap={16}
                size={1}
                color="#cbd5e1"
                bgColor="#ffffff"
                style={{ backgroundColor: "#ffffff" }}
              />
              <Controls
                showInteractive={false}
                className="!border !border-border !bg-surface !shadow-xs"
              />
              <MiniMap
                pannable
                zoomable
                bgColor="#ffffff"
                maskColor="rgba(241, 245, 249, 0.72)"
                className="!border !border-border !bg-surface"
                nodeColor={(node) => {
                  const nd = (node.data as DependencyFlowNodeData | undefined)
                    ?.nodeData;
                  return nd
                    ? getNodeTypeStyle(nd.node_type).accent
                    : "#64748b";
                }}
              />
              <Panel position="top-right" className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={handleAutoLayout}
                  className="inline-flex items-center gap-1.5 rounded-md border border-border bg-surface px-2.5 py-1.5 text-xs font-medium text-ink-secondary shadow-xs transition-colors hover:bg-surface-subtle hover:text-ink"
                >
                  <LayoutGrid className="h-3.5 w-3.5" />
                  Auto-layout
                </button>
              </Panel>
              <Panel position="bottom-left">
                <div className="rounded border border-border bg-surface/95 px-2.5 py-1 text-[11px] text-ink-muted shadow-xs">
                  Click any node or edge to inspect evidence
                </div>
              </Panel>
            </ReactFlow>
          )}
        </div>

        {/* Interactive Evidence Inspector */}
        {selectedItem ? (
          <aside
            aria-label="Evidence Inspector"
            className="max-h-72 w-full shrink-0 overflow-y-auto border-t border-border bg-surface p-4 lg:max-h-none lg:w-80 lg:border-t-0 lg:border-l"
          >
            <div className="flex items-start justify-between gap-2 border-b border-border pb-2.5">
              <div>
                <div className="text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
                  Evidence Inspector
                </div>
                <div className="mt-0.5 text-sm font-semibold text-ink">
                  {selectedItem.kind === "node"
                    ? "Node Details"
                    : "Edge Details"}
                </div>
              </div>
              <button
                type="button"
                onClick={handlePaneClick}
                aria-label="Close inspector"
                className="rounded p-1 text-ink-muted transition-colors hover:bg-surface-subtle hover:text-ink"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {selectedItem.kind === "node" ? (
              <NodeInspectorContent node={selectedItem.node} />
            ) : (
              <EdgeInspectorContent edge={selectedItem.edge} />
            )}
          </aside>
        ) : null}
      </div>
    </div>
  );
}

function NodeInspectorContent({ node }: { node: GraphNodeData }) {
  const typeStyle = getNodeTypeStyle(node.node_type);
  const strengthClass = getPathStrengthBadgeClass(node.path_strength);
  const metadataEntries = Object.entries(node.metadata ?? {});

  return (
    <div className="mt-3 space-y-3 text-xs">
      <div>
        <div className="text-[11px] text-ink-muted">Label</div>
        <div className="mt-0.5 font-semibold text-ink break-words">
          {node.label}
        </div>
      </div>

      <div>
        <div className="text-[11px] text-ink-muted">ID</div>
        <div className="mt-0.5 font-mono text-[11px] text-ink-secondary break-all">
          {node.id}
        </div>
      </div>

      <div className="grid grid-cols-2 gap-2">
        <div>
          <div className="text-[11px] text-ink-muted">Node Type</div>
          <span
            className={`mt-1 inline-flex rounded border px-1.5 py-0.5 text-[11px] font-medium ${typeStyle.badgeClass}`}
          >
            {node.node_type}
          </span>
        </div>
        <div>
          <div className="text-[11px] text-ink-muted">Depth</div>
          <div className="mt-1 font-mono text-xs font-semibold text-ink tabular-nums">
            d={node.depth}
          </div>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-2">
        <div>
          <div className="text-[11px] text-ink-muted">Path Strength</div>
          <span
            className={`mt-1 inline-flex rounded border px-1.5 py-0.5 text-[11px] font-medium capitalize ${strengthClass}`}
          >
            {node.path_strength || "unknown"}
          </span>
        </div>
        <div>
          <div className="text-[11px] text-ink-muted">Status</div>
          <div className="mt-1 text-xs font-medium text-ink">
            {node.status || "—"}
          </div>
        </div>
      </div>

      <div className="border-t border-border pt-2.5">
        <div className="text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
          Metadata
        </div>
        {metadataEntries.length === 0 ? (
          <p className="mt-1.5 text-xs text-ink-muted">No metadata recorded.</p>
        ) : (
          <dl className="mt-2 space-y-1.5">
            {metadataEntries.map(([key, value]) => (
              <div
                key={key}
                className="flex flex-col rounded border border-border/70 bg-surface-subtle/60 px-2 py-1.5"
              >
                <dt className="font-mono text-[10px] text-ink-muted">{key}</dt>
                <dd className="mt-0.5 break-words font-mono text-[11px] text-ink">
                  {formatMetadataValue(value)}
                </dd>
              </div>
            ))}
          </dl>
        )}
      </div>
    </div>
  );
}

function EdgeInspectorContent({ edge }: { edge: GraphEdgeData }) {
  const dashed = isInferredOrSharedEdge(edge);
  const strengthClass = getPathStrengthBadgeClass(edge.validation_status);

  return (
    <div className="mt-3 space-y-3 text-xs">
      <div>
        <div className="text-[11px] text-ink-muted">Relationship</div>
        <div className="mt-1 rounded border border-border bg-surface-subtle px-2.5 py-2 font-mono text-[11px] text-ink break-all">
          <span>{edge.source}</span>
          <span className="mx-1.5 text-cobalt">→</span>
          <span>{edge.target}</span>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-2">
        <div>
          <div className="text-[11px] text-ink-muted">Rel Type</div>
          <div className="mt-1 font-mono text-[11px] font-semibold text-ink break-words">
            {edge.rel_type}
          </div>
        </div>
        <div>
          <div className="text-[11px] text-ink-muted">Validation Status</div>
          <span
            className={`mt-1 inline-flex rounded border px-1.5 py-0.5 text-[11px] font-medium capitalize ${strengthClass}`}
          >
            {edge.validation_status || (dashed ? "inferred" : "confirmed")}
          </span>
        </div>
      </div>

      <div>
        <div className="text-[11px] text-ink-muted">Evidence Source</div>
        <div className="mt-0.5 rounded border border-border/70 bg-surface-subtle/60 px-2 py-1.5 font-mono text-[11px] text-ink break-words">
          {edge.evidence_source || "—"}
        </div>
      </div>

      <div>
        <div className="text-[11px] text-ink-muted">Evidence Reference</div>
        <div className="mt-0.5 rounded border border-border/70 bg-surface-subtle/60 px-2 py-1.5 font-mono text-[11px] text-ink break-words">
          {edge.evidence_reference || "—"}
        </div>
      </div>
    </div>
  );
}
