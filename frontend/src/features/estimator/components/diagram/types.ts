import type { Node } from "@xyflow/react";
import type { Component } from "@/features/estimator/types";

export type LayoutDirection = "LR" | "TB";

export interface NodePricingInfo {
  service: string;
  sku: string;
  cost: number;
  unpriced: boolean;
}

export interface ServiceNodeData extends Record<string, unknown> {
  component: Component;
  pricing?: NodePricingInfo;
  costSharePercent?: number;
  direction: LayoutDirection;
  selectedId?: string | null;
}

export type ServiceFlowNode = Node<ServiceNodeData, "service">;
