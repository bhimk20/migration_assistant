import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { Header } from "./Header";

describe("Header", () => {
  it("renders estimator controls without duplicate Migration Assistant branding", () => {
    render(
      <Header
        samples={[{ file: "saas_ha", name: "SaaS HA", description: null }]}
        activeSample="saas_ha"
        onSelectSample={vi.fn()}
        region="us-east"
        onChangeRegion={vi.fn()}
        environment="prod"
        onChangeEnvironment={vi.fn()}
        providers={["azure"]}
        onToggleProvider={vi.fn()}
        canUndo={false}
        canRedo={false}
        onUndo={vi.fn()}
        onRedo={vi.fn()}
        agentOpen={false}
        onToggleAgent={vi.fn()}
        isCalculating={false}
        onCalculate={vi.fn()}
      />,
    );

    expect(screen.queryByText("Migration Assistant")).not.toBeInTheDocument();
    expect(screen.getByLabelText("Architecture sample")).toBeInTheDocument();
    expect(screen.getByLabelText("Target region")).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Calculate Pricing" }),
    ).toBeInTheDocument();
  });
});
