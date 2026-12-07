import { useState } from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { CollapsibleSection } from "./CollapsibleSection";

describe("CollapsibleSection", () => {
  it("toggles content in uncontrolled mode with proper aria-expanded and aria-controls", () => {
    render(
      <CollapsibleSection title="Linked Services" count={3} defaultOpen={false}>
        <p>Service body</p>
      </CollapsibleSection>,
    );

    const trigger = screen.getByRole("button", { name: /Linked Services/i });
    expect(trigger).toHaveAttribute("aria-expanded", "false");
    const controlsId = trigger.getAttribute("aria-controls");
    expect(controlsId).toBeTruthy();
    expect(screen.queryByText("Service body")).not.toBeInTheDocument();

    fireEvent.click(trigger);

    expect(trigger).toHaveAttribute("aria-expanded", "true");
    const panel = document.getElementById(controlsId!);
    expect(panel).toBeInTheDocument();
    expect(panel).toHaveTextContent("Service body");
  });

  it("supports controlled open/onOpenChange and does not toggle when clicking headerActions", () => {
    const onAction = vi.fn();

    function ControlledWrapper() {
      const [open, setOpen] = useState(true);
      return (
        <CollapsibleSection
          title="Resources"
          variant="card"
          open={open}
          onOpenChange={setOpen}
          headerActions={
            <button type="button" onClick={onAction}>
              Export
            </button>
          }
        >
          <p>Resource rows</p>
        </CollapsibleSection>
      );
    }

    render(<ControlledWrapper />);

    const trigger = screen.getByRole("button", { name: /Resources/i });
    const exportBtn = screen.getByRole("button", { name: "Export" });

    expect(trigger).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText("Resource rows")).toBeInTheDocument();

    fireEvent.click(exportBtn);
    expect(onAction).toHaveBeenCalledTimes(1);
    expect(trigger).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText("Resource rows")).toBeInTheDocument();

    fireEvent.click(trigger);
    expect(trigger).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByText("Resource rows")).not.toBeInTheDocument();
  });

  it("supports compact variant with badge and warning tone in card variant", () => {
    render(
      <div>
        <CollapsibleSection
          title="Unresolved"
          variant="card"
          tone="warning"
          count={2}
        >
          <p>Missing refs</p>
        </CollapsibleSection>
        <CollapsibleSection
          title="Resilience & Advanced"
          variant="compact"
          badge="HA · Spot"
          defaultOpen={false}
        >
          <p>Advanced fields</p>
        </CollapsibleSection>
      </div>,
    );

    const cardSection = screen.getByText("Unresolved").closest("section")!;
    expect(cardSection.className).toContain("border-amber-warn/30");

    const compactTrigger = screen.getByRole("button", {
      name: /Resilience & Advanced/i,
    });
    expect(compactTrigger).toHaveAttribute("aria-expanded", "false");
    expect(screen.getByText("HA · Spot")).toBeInTheDocument();

    fireEvent.click(compactTrigger);
    expect(compactTrigger).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText("Advanced fields")).toBeInTheDocument();
  });

  it("assigns unique aria-controls IDs across sibling instances", () => {
    render(
      <div>
        <CollapsibleSection title="Section A">
          <p>Content A</p>
        </CollapsibleSection>
        <CollapsibleSection title="Section B">
          <p>Content B</p>
        </CollapsibleSection>
      </div>,
    );

    const btnA = screen.getByRole("button", { name: /Section A/i });
    const btnB = screen.getByRole("button", { name: /Section B/i });
    expect(btnA.getAttribute("aria-controls")).not.toBe(
      btnB.getAttribute("aria-controls"),
    );
  });
});
