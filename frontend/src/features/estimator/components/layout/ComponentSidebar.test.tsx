import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { Component } from "@/features/estimator/types";
import { ComponentSidebar } from "./ComponentSidebar";

const SAMPLE_COMPONENTS: Component[] = [
  {
    id: "web_1",
    name: "Customer Portal",
    type: "web",
    vcpu: 2,
    ram_gb: 4,
    instances: 2,
  },
  {
    id: "sql_1",
    name: "Orders DB",
    type: "sql_db",
    vcpu: 4,
    ram_gb: 16,
    storage_gb: 100,
  },
  {
    id: "cdn_1",
    name: "Global Edge",
    type: "cdn",
    data_transfer_gb: 500,
  },
];

describe("ComponentSidebar", () => {
  it("renders a single Add component button, collapsible category groups, and collapse trigger", () => {
    const onCollapse = vi.fn();
    const onSelect = vi.fn();

    render(
      <ComponentSidebar
        components={SAMPLE_COMPONENTS}
        selectedId="web_1"
        onSelectComponent={onSelect}
        onAddComponent={vi.fn()}
        onCollapse={onCollapse}
      />,
    );

    expect(
      screen.getAllByRole("button", { name: /Add component/i }),
    ).toHaveLength(1);

    const computeToggle = screen.getByRole("button", { name: /Compute/i });
    expect(computeToggle).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText("Customer Portal")).toBeInTheDocument();

    fireEvent.click(computeToggle);
    expect(computeToggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByText("Customer Portal")).not.toBeInTheDocument();
    expect(screen.getByText("Orders DB")).toBeInTheDocument();

    fireEvent.click(
      screen.getByRole("button", { name: "Collapse components sidebar" }),
    );
    expect(onCollapse).toHaveBeenCalledTimes(1);
  });

  it("filters components by name, id, or type label and supports clearing filter", () => {
    render(
      <ComponentSidebar
        components={SAMPLE_COMPONENTS}
        selectedId={null}
        onSelectComponent={vi.fn()}
        onAddComponent={vi.fn()}
      />,
    );

    const searchInput = screen.getByLabelText(
      "Filter components by name, ID, or type",
    );

    // Filter by type label
    fireEvent.change(searchInput, { target: { value: "SQL Database" } });
    expect(screen.getByText("1/3")).toBeInTheDocument();
    expect(screen.getByText("Orders DB")).toBeInTheDocument();
    expect(screen.queryByText("Customer Portal")).not.toBeInTheDocument();
    expect(screen.queryByText("Global Edge")).not.toBeInTheDocument();

    // Filter to zero matches and clear from empty state
    fireEvent.change(searchInput, { target: { value: "nonexistent" } });
    expect(screen.getByText("No matching components")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Clear filter" }));
    expect(screen.getByText("Customer Portal")).toBeInTheDocument();
    expect(screen.getByText("Orders DB")).toBeInTheDocument();
    expect(screen.getByText("Global Edge")).toBeInTheDocument();

    // Filter by ID and clear via X button
    fireEvent.change(searchInput, { target: { value: "cdn_1" } });
    expect(screen.getByText("Global Edge")).toBeInTheDocument();
    expect(screen.queryByText("Orders DB")).not.toBeInTheDocument();

    fireEvent.click(
      screen.getByRole("button", { name: "Clear component filter" }),
    );
    expect(screen.getByText("Orders DB")).toBeInTheDocument();
  });
});
