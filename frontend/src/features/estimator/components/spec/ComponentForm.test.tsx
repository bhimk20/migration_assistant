import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { Component } from "@/features/estimator/types";
import { ComponentForm } from "./ComponentForm";

describe("ComponentForm", () => {
  it("groups fields into Basics, Sizing & Capacity, and collapsed-by-default Resilience & Advanced for standard components", () => {
    const webComp: Component = {
      id: "web_1",
      name: "Web Frontend",
      type: "web",
      hosting: "app_service",
      vcpu: 2,
      ram_gb: 4,
      instances: 2,
    };

    render(
      <ComponentForm
        component={webComp}
        existingIds={["web_1"]}
        onChange={vi.fn()}
        onDuplicate={vi.fn()}
        onDelete={vi.fn()}
      />,
    );

    const basicsToggle = screen.getByRole("button", { name: /Basics/i });
    const sizingToggle = screen.getByRole("button", {
      name: /Sizing & Capacity/i,
    });
    const resilienceToggle = screen.getByRole("button", {
      name: /Resilience & Advanced/i,
    });

    expect(basicsToggle).toHaveAttribute("aria-expanded", "true");
    expect(sizingToggle).toHaveAttribute("aria-expanded", "true");
    expect(resilienceToggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.getByText("Standard")).toBeInTheDocument();

    expect(screen.getByLabelText("Component ID")).toHaveValue("web_1");
    expect(screen.getByLabelText("Hosting model")).toBeInTheDocument();
    expect(screen.getByLabelText("vCPU per instance")).toHaveValue(2);
    expect(screen.queryByLabelText("High availability")).not.toBeInTheDocument();

    fireEvent.click(resilienceToggle);
    expect(resilienceToggle).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByLabelText(/High availability/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Interruptible \/ Spot/i)).toBeInTheDocument();
  });

  it("opens Resilience & Advanced automatically when non-default settings are enabled and summarizes them", () => {
    const haWeb: Component = {
      id: "web_ha",
      name: "HA Web",
      type: "web",
      vcpu: 4,
      ram_gb: 8,
      instances: 2,
      ha: true,
      interruptible: true,
    };

    render(
      <ComponentForm
        component={haWeb}
        existingIds={["web_ha"]}
        onChange={vi.fn()}
        onDuplicate={vi.fn()}
        onDelete={vi.fn()}
      />,
    );

    const resilienceToggle = screen.getByRole("button", {
      name: /Resilience & Advanced/i,
    });
    expect(resilienceToggle).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText("HA · Spot")).toBeInTheDocument();
    expect(screen.getByLabelText(/High availability/i)).toBeChecked();
  });

  it("omits Resilience & Advanced for component types without advanced fields and shows LRS/ZRS badge for object_storage", () => {
    const queueComp: Component = {
      id: "queue_1",
      name: "Jobs Queue",
      type: "queue",
      operations_per_month: 100000,
    };

    const { rerender } = render(
      <ComponentForm
        component={queueComp}
        existingIds={["queue_1"]}
        onChange={vi.fn()}
        onDuplicate={vi.fn()}
        onDelete={vi.fn()}
      />,
    );

    expect(
      screen.queryByRole("button", { name: /Resilience & Advanced/i }),
    ).not.toBeInTheDocument();
    expect(screen.getByLabelText("Operations / month")).toHaveValue(100000);

    const storageComp: Component = {
      id: "blob_1",
      name: "Asset Bucket",
      type: "object_storage",
      storage_gb: 250,
      tier: "cool",
      redundancy: "zone",
    };

    rerender(
      <ComponentForm
        component={storageComp}
        existingIds={["blob_1"]}
        onChange={vi.fn()}
        onDuplicate={vi.fn()}
        onDelete={vi.fn()}
      />,
    );

    expect(screen.getByLabelText("Access tier")).toHaveValue("cool");
    const resilienceToggle = screen.getByRole("button", {
      name: /Resilience & Advanced/i,
    });
    expect(resilienceToggle).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText("ZRS")).toBeInTheDocument();
    expect(screen.getByLabelText("Redundancy")).toHaveValue("zone");
  });

  it("preserves focus on Component ID while typing and shows duplicate ID validation", () => {
    const comp: Component = {
      id: "web_1",
      name: "Web",
      type: "web",
      vcpu: 2,
      ram_gb: 4,
    };
    const onChange = vi.fn();
    const onDuplicate = vi.fn();
    const onDelete = vi.fn();

    render(
      <ComponentForm
        component={comp}
        existingIds={["web_1", "web_1"]}
        onChange={onChange}
        onDuplicate={onDuplicate}
        onDelete={onDelete}
      />,
    );

    expect(screen.getByText("Component ID must be unique.")).toBeInTheDocument();

    const idInput = screen.getByLabelText("Component ID");
    idInput.focus();
    fireEvent.change(idInput, { target: { value: "web_10" } });

    expect(onChange).toHaveBeenCalledWith({ ...comp, id: "web_10" });
    expect(document.activeElement).toBe(idInput);

    fireEvent.click(screen.getByRole("button", { name: "Duplicate component" }));
    fireEvent.click(screen.getByRole("button", { name: "Delete component" }));
    expect(onDuplicate).toHaveBeenCalledTimes(1);
    expect(onDelete).toHaveBeenCalledTimes(1);
  });
});
