import { memo } from "react";
import { Handle, Position, type NodeProps } from "@xyflow/react";
import { AzureServiceIcon } from "@/features/estimator/components/icons/AzureServiceIcon";
import {
  COMPONENT_META,
  formatCurrency,
  summarizeComponent,
  type ComponentCategory,
} from "@/features/estimator/lib/components";
import type { ServiceFlowNode } from "./types";

const CATEGORY_STRIPE_COLOR: Record<ComponentCategory, string> = {
  "Edge & Network": "#C8102E",
  Compute: "#334155",
  Data: "#047857",
};

function ServiceNodeComponent({ id, data, selected }: NodeProps<ServiceFlowNode>) {
  const { component, pricing, costSharePercent, direction, selectedId } = data;
  const meta = COMPONENT_META[component.type];
  const stripeColor = CATEGORY_STRIPE_COLOR[meta.category];

  const isSelected = Boolean(selected || selectedId === id);
  const isLR = direction === "LR";
  const targetPosition = isLR ? Position.Left : Position.Top;
  const sourcePosition = isLR ? Position.Right : Position.Bottom;

  const displayName = component.name?.trim() || meta.label;
  const hasHa = "ha" in component && Boolean(component.ha);
  const clampedShare =
    typeof costSharePercent === "number" && Number.isFinite(costSharePercent)
      ? Math.max(0, Math.min(100, costSharePercent))
      : null;

  return (
    <div
      className={[
        "relative w-[264px] rounded-lg border bg-white text-[#141920] shadow-xs transition-shadow overflow-hidden",
        isSelected
          ? "border-[#C8102E] ring-2 ring-[#C8102E]/25"
          : "border-[#DDE2E9] hover:border-[#94A3B8]",
      ].join(" ")}
      style={
        isLR
          ? { borderLeftWidth: "3px", borderLeftColor: stripeColor }
          : { borderTopWidth: "3px", borderTopColor: stripeColor }
      }
    >
      <Handle
        type="target"
        position={targetPosition}
        className="!h-2.5 !w-2.5 !border-2 !border-white !bg-[#6B7584]"
      />

      <div className="px-3 py-2.5 space-y-1.5">
        <div className="flex items-start justify-between gap-2">
          <div className="flex items-center gap-2.5 min-w-0">
            <span
              className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-[#DDE2E9] bg-[#F5F6F8]"
              aria-hidden="true"
            >
              <AzureServiceIcon
                component={component}
                serviceName={pricing?.service}
                size={22}
              />
            </span>
            <div className="min-w-0">
              <div className="truncate text-[13px] font-semibold leading-tight text-[#141920]">
                {displayName}
              </div>
              <div className="truncate font-mono text-[11px] leading-tight text-[#6B7584]">
                {component.id}
              </div>
            </div>
          </div>

          {hasHa && (
            <span className="shrink-0 rounded-md border border-[#DDE2E9] bg-[#EEF1F5] px-1.5 py-0.5 text-[10px] font-medium text-[#424B57]">
              HA
            </span>
          )}
        </div>

        <p className="truncate text-[11px] text-[#424B57]">
          {summarizeComponent(component)}
        </p>

        {pricing && (
          <div className="flex items-center justify-between gap-2 pt-0.5">
            <div className="min-w-0 truncate text-[11px] text-[#424B57]">
              <span className="font-medium text-[#141920]">{pricing.service}</span>
              {pricing.sku ? (
                <span className="ml-1 font-mono text-[10px] text-[#6B7584]">
                  {pricing.sku}
                </span>
              ) : null}
            </div>

            {pricing.unpriced ? (
              <span className="shrink-0 rounded-md border border-[#B45309]/25 bg-[#FFFBEB] px-1.5 py-0.5 text-[11px] font-medium text-[#B45309]">
                Unpriced
              </span>
            ) : (
              <span className="shrink-0 rounded-md border border-[#DDE2E9] bg-[#EEF1F5] px-1.5 py-0.5 font-mono text-[11px] font-semibold text-[#141920] tabular-nums">
                {formatCurrency(pricing.cost)}
              </span>
            )}
          </div>
        )}
      </div>

      {clampedShare !== null && pricing && !pricing.unpriced && (
        <div className="h-[3px] w-full bg-[#EEF1F5]" aria-hidden="true">
          <div
            className="h-full transition-all"
            style={{
              width: `${clampedShare}%`,
              backgroundColor: stripeColor,
            }}
          />
        </div>
      )}

      <Handle
        type="source"
        position={sourcePosition}
        className="!h-2.5 !w-2.5 !border-2 !border-white !bg-[#C8102E]"
      />
    </div>
  );
}

export const ServiceNode = memo(ServiceNodeComponent);
