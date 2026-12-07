import { COMPONENT_META, formatCurrency } from "@/features/estimator/lib/components";
import type { ArchitectureSpec } from "@/features/estimator/types";
import type { LayoutDirection, NodePricingInfo } from "./types";

function sanitizeMermaidId(id: string): string {
  return id.replace(/[^a-zA-Z0-9_]/g, "_");
}

function escapeMermaidLabel(text: string): string {
  return text.replace(/"/g, "&quot;").replace(/\r?\n/g, " ");
}

export function exportMermaid(
  spec: ArchitectureSpec,
  direction: LayoutDirection = "LR",
  pricingByComponentId?: Record<string, NodePricingInfo>,
): string {
  const lines: string[] = [`flowchart ${direction}`];
  const idMap = new Map<string, string>();

  for (const component of spec.components) {
    const safeId = sanitizeMermaidId(component.id);
    idMap.set(component.id, safeId);

    const meta = COMPONENT_META[component.type];
    const displayName = component.name?.trim() || meta.label;
    const parts: string[] = [displayName, meta.label];

    const pricing = pricingByComponentId?.[component.id];
    if (pricing) {
      if (pricing.unpriced) {
        parts.push("Unpriced");
      } else {
        const skuPart = pricing.sku ? `${pricing.sku} · ` : "";
        parts.push(`${skuPart}${formatCurrency(pricing.cost)}/mo`);
      }
    }

    const label = escapeMermaidLabel(parts.join(" — "));
    lines.push(`  ${safeId}["${label}"]`);
  }

  for (const conn of spec.connections ?? []) {
    const source = idMap.get(conn.from) ?? sanitizeMermaidId(conn.from);
    const target = idMap.get(conn.to) ?? sanitizeMermaidId(conn.to);
    lines.push(`  ${source} --> ${target}`);
  }

  return lines.join("\n");
}
