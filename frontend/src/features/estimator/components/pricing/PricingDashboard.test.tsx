import { fireEvent, render, screen, within } from "@testing-library/react";
import { beforeAll, describe, expect, it, vi } from "vitest";
import type { RecommendationResponse, SavingsKind } from "@/features/estimator/types";
import { PricingDashboard } from "./PricingDashboard";

beforeAll(() => {
  if (typeof globalThis.ResizeObserver === "undefined") {
    globalThis.ResizeObserver = class ResizeObserver {
      observe() {}
      unobserve() {}
      disconnect() {}
    };
  }
});

function buildSampleResponse(): RecommendationResponse {
  return {
    architecture: "reference-web-app",
    results: [
      {
        provider: "azure",
        supported: true,
        message: null,
        currency: "CAD",
        region: "eastus",
        total_monthly_cost: 246.0,
        unpriced_count: 1,
        components: [
          {
            component_id: "web-app",
            component_type: "web",
            service: "Azure App Service",
            sku: "P1v3",
            monthly_cost: 246.0,
            unpriced: false,
            assumptions: ["730 hours/month continuous operation"],
            warnings: [],
            items: [
              {
                name: "P1v3 Compute",
                sku: "P1v3",
                meter: "P1v3 App",
                unit: "1 Hour",
                quantity: 730,
                unit_price: 0.337,
                hourly_compute: true,
                commitment_unit_prices: { reserved_1y: 0.22 },
                price_source: "live",
                fetched_at: "2026-12-05T17:00:00Z",
                monthly_cost: 246.0,
              },
            ],
          },
          {
            component_id: "custom-cdn",
            component_type: "cdn",
            service: "Azure Front Door",
            sku: "Standard",
            monthly_cost: 0,
            unpriced: true,
            assumptions: [],
            warnings: ["Meter rate unavailable for selected region"],
            items: [
              {
                name: "Outbound Data Transfer",
                sku: "Standard",
                meter: "Data Transfer Out",
                unit: "1 GB",
                quantity: 500,
                unit_price: null,
                hourly_compute: false,
                commitment_unit_prices: {},
                price_source: null,
                fetched_at: null,
                monthly_cost: null,
              },
            ],
          },
        ],
        savings: [
          {
            component_id: "web-app",
            kind: "reserved_1y",
            description: "1-year reserved instance commitment for P1v3",
            monthly_savings: 85.4,
            monthly_cost_after: 160.6,
          },
          {
            component_id: "web-app",
            kind: "reserved_3y",
            description: "3-year reserved instance commitment for P1v3",
            monthly_savings: 123.0,
            monthly_cost_after: 123.0,
          },
        ],
        assumptions: ["Prices reflect East US CAD retail list rates."],
        warnings: ["1 component could not be fully priced."],
      },
      {
        provider: "aws",
        supported: false,
        message: "AWS pricing integration is scheduled for a future release.",
        currency: "CAD",
        region: "us-east-1",
        total_monthly_cost: 0,
        unpriced_count: 0,
        components: [],
        savings: [],
        assumptions: [],
        warnings: [],
      },
    ],
  };
}

describe("PricingDashboard", () => {
  it("renders 'Unpriced' and never '$0.00' for unpriced components and meters", () => {
    const response = buildSampleResponse();

    render(
      <PricingDashboard
        response={response}
        isLoading={false}
        error={null}
        selectedSavings={{}}
        onToggleSaving={vi.fn()}
        onClearSavings={vi.fn()}
        onSelectComponent={vi.fn()}
        onExportCsv={vi.fn()}
        onRetry={vi.fn()}
      />,
    );

    const table = screen.getByTestId("component-pricing-table");
    const customCdnRow = within(table)
      .getByText("custom-cdn")
      .closest("tr") as HTMLElement;

    expect(within(customCdnRow).getByText("Unpriced")).toBeInTheDocument();
    expect(within(customCdnRow).queryByText("CA$0.00")).not.toBeInTheDocument();
    expect(within(customCdnRow).queryByText("$0.00")).not.toBeInTheDocument();

    // Expand the unpriced component row and verify meter-level unpriced badges
    fireEvent.click(
      within(customCdnRow).getByRole("button", {
        name: /toggle details for custom-cdn/i,
      }),
    );

    const meterRow = within(table)
      .getByText("Outbound Data Transfer")
      .closest("tr") as HTMLElement;
    expect(within(meterRow).getAllByText("Unpriced").length).toBeGreaterThanOrEqual(2);
    expect(within(meterRow).queryByText("CA$0.00")).not.toBeInTheDocument();
    expect(within(meterRow).queryByText("$0.00")).not.toBeInTheDocument();
  });

  it("displays unsupported provider message cleanly when selected", () => {
    const response = buildSampleResponse();

    render(
      <PricingDashboard
        response={response}
        isLoading={false}
        error={null}
        selectedSavings={{}}
        onToggleSaving={vi.fn()}
        onClearSavings={vi.fn()}
        onSelectComponent={vi.fn()}
        onExportCsv={vi.fn()}
        onRetry={vi.fn()}
      />,
    );

    fireEvent.click(screen.getByRole("tab", { name: /aws/i }));

    const unsupported = screen.getByTestId("unsupported-provider-state");
    expect(
      within(unsupported).getByText(/aws pricing is not yet supported/i),
    ).toBeInTheDocument();
    expect(
      within(unsupported).getByText(
        "AWS pricing integration is scheduled for a future release.",
      ),
    ).toBeInTheDocument();
    expect(screen.queryByTestId("kpi-bar")).not.toBeInTheDocument();
  });

  it("invokes onToggleSaving when clicking a savings option and displays projected cost", () => {
    const response = buildSampleResponse();
    const onToggleSaving = vi.fn();
    const selectedSavings: Record<string, SavingsKind> = {
      "web-app": "reserved_1y",
    };

    render(
      <PricingDashboard
        response={response}
        isLoading={false}
        error={null}
        selectedSavings={selectedSavings}
        onToggleSaving={onToggleSaving}
        onClearSavings={vi.fn()}
        onSelectComponent={vi.fn()}
        onExportCsv={vi.fn()}
        onRetry={vi.fn()}
      />,
    );

    // Projected cost = 246.00 - 85.40 = 160.60 (formatted in CAD)
    expect(screen.getByTestId("kpi-selected-savings")).toHaveTextContent(
      "-CA$85.40",
    );
    expect(screen.getByTestId("kpi-projected-cost")).toHaveTextContent(
      "CA$160.60",
    );

    const explorer = screen.getByTestId("savings-explorer");
    fireEvent.click(
      within(explorer).getByRole("button", { name: /3-Year Reserved/i }),
    );

    expect(onToggleSaving).toHaveBeenCalledTimes(1);
    expect(onToggleSaving).toHaveBeenCalledWith("web-app", "reserved_3y");
  });
});
