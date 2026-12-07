import "@xyflow/react/dist/style.css";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Background,
  BackgroundVariant,
  Controls,
  MarkerType,
  MiniMap,
  Panel,
  ReactFlow,
  useEdgesState,
  useNodesState,
  type Connection as FlowConnection,
  type Edge,
  type NodeMouseHandler,
} from "@xyflow/react";
import {
  ArrowDown,
  ArrowRight,
  Check,
  Copy,
  Download,
  GitBranch,
  LayoutGrid,
  Play,
  Plus,
} from "lucide-react";

import type { ArchitectureSpec } from "@/features/estimator/types";
import { exportMermaid } from "./exportMermaid";
import { layoutGraph } from "./layoutGraph";
import { ServiceNode } from "./ServiceNode";
import type {
  LayoutDirection,
  NodePricingInfo,
  ServiceFlowNode,
} from "./types";

export interface ArchitectureDiagramProps {
  spec: ArchitectureSpec;
  selectedComponentId: string | null;
  pricingByComponentId?: Record<string, NodePricingInfo>;
  totalMonthlyCost?: number;
  onSelectComponent: (id: string) => void;
  onAddConnection: (from: string, to: string) => void;
  onRemoveConnection: (index: number) => void;
  onAddComponent: () => void;
}

const nodeTypes = {
  service: ServiceNode,
};

export function ArchitectureDiagram({
  spec,
  selectedComponentId,
  pricingByComponentId,
  totalMonthlyCost,
  onSelectComponent,
  onAddConnection,
  onRemoveConnection,
  onAddComponent,
}: ArchitectureDiagramProps) {
  const [direction, setDirection] = useState<LayoutDirection>("LR");
  const [animateFlow, setAnimateFlow] = useState<boolean>(true);
  const [copied, setCopied] = useState<boolean>(false);

  const [nodes, setNodes, onNodesChange] = useNodesState<ServiceFlowNode>([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>([]);

  const prevLayoutKeyRef = useRef<string | null>(null);
  const copyTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    return () => {
      if (copyTimeoutRef.current) {
        clearTimeout(copyTimeoutRef.current);
      }
    };
  }, []);

  const builtEdges = useMemo<Edge[]>(() => {
    const connections = spec.connections ?? [];
    return connections.map((conn, idx) => ({
      id: `e-${conn.from}-${conn.to}-${idx}`,
      source: conn.from,
      target: conn.to,
      type: "smoothstep",
      animated: animateFlow,
      markerEnd: { type: MarkerType.ArrowClosed, color: "#64748b" },
      style: { stroke: "#64748b", strokeWidth: 1.75 },
    }));
  }, [spec.connections, animateFlow]);

  const rawNodes = useMemo<ServiceFlowNode[]>(() => {
    return spec.components.map((component) => {
      const pricing = pricingByComponentId?.[component.id];
      const costSharePercent =
        pricing &&
        !pricing.unpriced &&
        typeof totalMonthlyCost === "number" &&
        totalMonthlyCost > 0
          ? Math.min(100, Math.max(0, (pricing.cost / totalMonthlyCost) * 100))
          : undefined;

      return {
        id: component.id,
        type: "service",
        position: { x: 0, y: 0 },
        selected: component.id === selectedComponentId,
        data: {
          component,
          pricing,
          costSharePercent,
          direction,
          selectedId: selectedComponentId,
        },
      };
    });
  }, [
    spec.components,
    pricingByComponentId,
    totalMonthlyCost,
    direction,
    selectedComponentId,
  ]);

  const componentIdsKey = useMemo(
    () => spec.components.map((c) => c.id).join("|"),
    [spec.components],
  );

  useEffect(() => {
    setEdges(builtEdges);
  }, [builtEdges, setEdges]);

  useEffect(() => {
    const layoutKey = `${direction}::${componentIdsKey}`;
    if (prevLayoutKeyRef.current !== layoutKey) {
      prevLayoutKeyRef.current = layoutKey;
      setNodes(layoutGraph(rawNodes, builtEdges, direction));
      return;
    }

    // Preserve user-dragged node positions while updating pricing/spec/selection data
    setNodes((prevNodes) => {
      const positionById = new Map(
        prevNodes.map((node) => [node.id, node.position]),
      );
      return rawNodes.map((node) => ({
        ...node,
        position: positionById.get(node.id) ?? node.position,
      }));
    });
  }, [rawNodes, builtEdges, direction, componentIdsKey, setNodes]);

  const handleAutoLayout = useCallback(() => {
    setNodes(layoutGraph(rawNodes, builtEdges, direction));
  }, [rawNodes, builtEdges, direction, setNodes]);

  const handleNodeClick: NodeMouseHandler<ServiceFlowNode> = useCallback(
    (_event, node) => {
      onSelectComponent(node.id);
    },
    [onSelectComponent],
  );

  const handleConnect = useCallback(
    (connection: FlowConnection) => {
      const { source, target } = connection;
      if (!source || !target || source === target) {
        return;
      }
      const exists = (spec.connections ?? []).some(
        (c) => c.from === source && c.to === target,
      );
      if (exists) {
        return;
      }
      onAddConnection(source, target);
    },
    [spec.connections, onAddConnection],
  );

  const handleEdgesDelete = useCallback(
    (deletedEdges: Edge[]) => {
      const connections = spec.connections ?? [];
      const indices = deletedEdges
        .map((edge) =>
          connections.findIndex(
            (c) => c.from === edge.source && c.to === edge.target,
          ),
        )
        .filter((idx) => idx !== -1)
        .sort((a, b) => b - a);

      const uniqueIndices = Array.from(new Set(indices));
      for (const idx of uniqueIndices) {
        onRemoveConnection(idx);
      }
    },
    [spec.connections, onRemoveConnection],
  );

  const handleCopyMermaid = useCallback(async () => {
    const mermaid = exportMermaid(spec, direction, pricingByComponentId);
    try {
      await navigator.clipboard?.writeText(mermaid);
      setCopied(true);
      if (copyTimeoutRef.current) {
        clearTimeout(copyTimeoutRef.current);
      }
      copyTimeoutRef.current = setTimeout(() => {
        setCopied(false);
      }, 2000);
    } catch {
      // Clipboard API may be unavailable in restricted contexts
    }
  }, [spec, direction, pricingByComponentId]);

  const handleDownloadMermaid = useCallback(() => {
    const mermaid = exportMermaid(spec, direction, pricingByComponentId);
    const blob = new Blob([mermaid], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    const safeName = (spec.name || "architecture")
      .trim()
      .toLowerCase()
      .replace(/[^a-z0-9_-]+/g, "-");
    link.href = url;
    link.download = `${safeName || "architecture"}.mmd`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  }, [spec, direction, pricingByComponentId]);

  if (spec.components.length === 0) {
    return (
      <div className="flex h-[calc(100vh-190px)] min-h-[520px] flex-col items-center justify-center rounded-lg border border-border bg-surface p-8 text-center">
        <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-lg border border-border bg-surface-subtle text-ink-secondary">
          <GitBranch className="h-5 w-5" />
        </div>
        <h3 className="text-base font-semibold text-ink">
          No components in architecture
        </h3>
        <p className="mt-1 max-w-sm text-sm text-ink-secondary">
          Add cloud components to visualize your topology, inspect per-node
          pricing, and connect traffic flows.
        </p>
        <button
          type="button"
          onClick={onAddComponent}
          className="mt-5 inline-flex items-center gap-1.5 rounded-md bg-cobalt px-3.5 py-2 text-sm font-medium text-white shadow-xs transition-colors hover:bg-cobalt-hover"
        >
          <Plus className="h-4 w-4" />
          Add first component
        </button>
      </div>
    );
  }

  return (
    <div className="flex h-[calc(100vh-190px)] min-h-[520px] flex-col overflow-hidden rounded-lg border border-border bg-surface">
      {/* Top Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border bg-surface px-3 py-2">
        <div className="flex flex-wrap items-center gap-2">
          <div
            className="inline-flex rounded-md border border-border bg-surface-subtle p-0.5"
            role="group"
            aria-label="Layout direction"
          >
            <button
              type="button"
              aria-pressed={direction === "LR"}
              onClick={() => setDirection("LR")}
              className={`inline-flex items-center gap-1 rounded px-2.5 py-1 text-xs font-medium transition-colors ${
                direction === "LR"
                  ? "bg-surface text-ink shadow-xs"
                  : "text-ink-secondary hover:text-ink"
              }`}
            >
              <ArrowRight className="h-3.5 w-3.5" />
              Left → Right
            </button>
            <button
              type="button"
              aria-pressed={direction === "TB"}
              onClick={() => setDirection("TB")}
              className={`inline-flex items-center gap-1 rounded px-2.5 py-1 text-xs font-medium transition-colors ${
                direction === "TB"
                  ? "bg-surface text-ink shadow-xs"
                  : "text-ink-secondary hover:text-ink"
              }`}
            >
              <ArrowDown className="h-3.5 w-3.5" />
              Top → Bottom
            </button>
          </div>

          <button
            type="button"
            onClick={handleAutoLayout}
            className="inline-flex items-center gap-1.5 rounded-md border border-border bg-surface px-2.5 py-1 text-xs font-medium text-ink-secondary transition-colors hover:bg-surface-subtle hover:text-ink"
          >
            <LayoutGrid className="h-3.5 w-3.5" />
            Auto-layout
          </button>

          <button
            type="button"
            aria-pressed={animateFlow}
            onClick={() => setAnimateFlow((prev) => !prev)}
            className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-medium transition-colors ${
              animateFlow
                ? "border-cobalt/30 bg-cobalt/10 text-cobalt"
                : "border-border bg-surface text-ink-secondary hover:bg-surface-subtle hover:text-ink"
            }`}
          >
            <Play className="h-3.5 w-3.5" />
            Animate flow
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={handleCopyMermaid}
            className="inline-flex items-center gap-1.5 rounded-md border border-border bg-surface px-2.5 py-1 text-xs font-medium text-ink-secondary transition-colors hover:bg-surface-subtle hover:text-ink"
          >
            {copied ? (
              <>
                <Check className="h-3.5 w-3.5 text-emerald-save" />
                Copied!
              </>
            ) : (
              <>
                <Copy className="h-3.5 w-3.5" />
                Copy Mermaid
              </>
            )}
          </button>

          <button
            type="button"
            onClick={handleDownloadMermaid}
            className="inline-flex items-center gap-1.5 rounded-md border border-border bg-surface px-2.5 py-1 text-xs font-medium text-ink-secondary transition-colors hover:bg-surface-subtle hover:text-ink"
          >
            <Download className="h-3.5 w-3.5" />
            Download .mmd
          </button>

          <button
            type="button"
            onClick={onAddComponent}
            className="inline-flex items-center gap-1.5 rounded-md bg-cobalt px-2.5 py-1 text-xs font-medium text-white transition-colors hover:bg-cobalt-hover"
          >
            <Plus className="h-3.5 w-3.5" />
            Add component
          </button>
        </div>
      </div>

      {/* Interactive Canvas */}
      <div className="relative flex-1 bg-white">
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
          onConnect={handleConnect}
          onEdgesDelete={handleEdgesDelete}
          fitView
          fitViewOptions={{ padding: 0.2 }}
          deleteKeyCode={["Backspace", "Delete"]}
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
            position="top-right"
            className="!border !border-border !bg-surface !shadow-xs"
          />
          <MiniMap
            position="bottom-right"
            pannable
            zoomable
            bgColor="#ffffff"
            maskColor="rgba(241, 245, 249, 0.72)"
            nodeColor="#cbd5e1"
            className="!border !border-border !bg-surface"
          />
          <Panel position="bottom-left">
            <div className="rounded-md border border-border bg-surface/95 px-2.5 py-1 text-[11px] text-ink-muted shadow-xs backdrop-blur-xs">
              Drag handles to connect · Select edge + Backspace to remove
            </div>
          </Panel>
        </ReactFlow>
      </div>
    </div>
  );
}
