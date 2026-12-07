import { fireEvent, render, screen } from "@testing-library/react";
import { beforeAll, describe, expect, it, vi } from "vitest";
import type { ArchitectureSpec } from "@/features/estimator/types";
import { ArchitectureDiagram } from "./ArchitectureDiagram";
import type { NodePricingInfo } from "./types";

beforeAll(() => {
  if (typeof globalThis.ResizeObserver === "undefined") {
    globalThis.ResizeObserver = class ResizeObserver {
      observe() {}
      unobserve() {}
      disconnect() {}
    };
  }
});

function buildSampleSpec(): ArchitectureSpec {
  return {
    name: "sample-web-app",
    region: "us-east",
    environment: "prod",
    components: [
      {
        id: "web_1",
        name: "Public Web",
        type: "web",
        vcpu: 2,
        ram_gb: 4,
        instances: 2,
      },
      {
        id: "cdn_1",
        name: "Edge CDN",
        type: "cdn",
        data_transfer_gb: 500,
      },
    ],
    connections: [{ from: "cdn_1", to: "web_1" }],
  };
}

describe("ArchitectureDiagram", () => {
  it("renders empty state when spec.components is empty", () => {
    const onAddComponent = vi.fn();
    const emptySpec: ArchitectureSpec = {
      name: "empty-arch",
      region: "us-east",
      components: [],
      connections: [],
    };

    render(
      <ArchitectureDiagram
        spec={emptySpec}
        selectedComponentId={null}
        onSelectComponent={vi.fn()}
        onAddConnection={vi.fn()}
        onRemoveConnection={vi.fn()}
        onAddComponent={onAddComponent}
      />,
    );

    expect(
      screen.getByText("No components in architecture"),
    ).toBeInTheDocument();

    const addFirstBtn = screen.getByRole("button", {
      name: /Add first component/i,
    });
    fireEvent.click(addFirstBtn);
    expect(onAddComponent).toHaveBeenCalledTimes(1);
  });

  it("renders component nodes with live cost and Unpriced badge (never $0.00 for unpriced) and toggles layout direction cleanly", () => {
    const spec = buildSampleSpec();
    const pricingByComponentId: Record<string, NodePricingInfo> = {
      web_1: {
        service: "Azure App Service",
        sku: "P1v3",
        cost: 246.0,
        unpriced: false,
      },
      cdn_1: {
        service: "Azure Front Door",
        sku: "Standard",
        cost: 0,
        unpriced: true,
      },
    };

    render(
      <ArchitectureDiagram
        spec={spec}
        selectedComponentId="web_1"
        pricingByComponentId={pricingByComponentId}
        totalMonthlyCost={246.0}
        onSelectComponent={vi.fn()}
        onAddConnection={vi.fn()}
        onRemoveConnection={vi.fn()}
        onAddComponent={vi.fn()}
      />,
    );

    expect(screen.getByText("Public Web")).toBeInTheDocument();
    expect(screen.getByText("Edge CDN")).toBeInTheDocument();
    expect(screen.getByText(/\$246\.00/)).toBeInTheDocument();
    expect(screen.getByText("Unpriced")).toBeInTheDocument();
    expect(screen.queryByText(/\$0\.00/)).not.toBeInTheDocument();

    const lrButton = screen.getByRole("button", { name: /Left → Right/i });
    const tbButton = screen.getByRole("button", { name: /Top → Bottom/i });

    expect(lrButton).toHaveAttribute("aria-pressed", "true");
    expect(tbButton).toHaveAttribute("aria-pressed", "false");

    fireEvent.click(tbButton);

    expect(lrButton).toHaveAttribute("aria-pressed", "false");
    expect(tbButton).toHaveAttribute("aria-pressed", "true");

    const flowEl = document.querySelector(".react-flow") as HTMLElement | null;
    expect(flowEl).toBeInTheDocument();
    expect(flowEl).toHaveClass("light");
    expect(flowEl?.style.backgroundColor).toBe("rgb(255, 255, 255)");
  });
});
