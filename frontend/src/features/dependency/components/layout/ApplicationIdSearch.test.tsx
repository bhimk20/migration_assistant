import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { ApplicationSummary } from "@/features/dependency/types";
import { ApplicationIdSearch } from "./ApplicationIdSearch";

function makeApps(count: number): ApplicationSummary[] {
  return Array.from({ length: count }, (_, idx) => ({
    application_id: `APM${String(idx + 1).padStart(7, "0")}`,
    application_name: `Business App ${idx + 1}`,
    environment: idx % 2 === 0 ? "prod" : "uat",
    criticality: "Tier-1",
    disposition: "Rehost",
  }));
}

describe("ApplicationIdSearch", () => {
  it("supports keyboard navigation (ArrowDown, ArrowUp, Enter, Escape) and clear button", () => {
    const apps = makeApps(3);
    const onSelectApp = vi.fn();
    const onSearchChange = vi.fn();

    const { rerender } = render(
      <ApplicationIdSearch
        applications={apps}
        selectedAppId="APM0000001"
        searchQuery=""
        isLoading={false}
        needsIngest={false}
        onSelectApp={onSelectApp}
        onSearchChange={onSearchChange}
      />,
    );

    const input = screen.getByRole("combobox");
    expect(input).toHaveAttribute("aria-expanded", "false");

    fireEvent.change(input, { target: { value: "APM" } });
    expect(onSearchChange).toHaveBeenCalledWith("APM");

    rerender(
      <ApplicationIdSearch
        applications={apps}
        selectedAppId="APM0000001"
        searchQuery="APM"
        isLoading={false}
        needsIngest={false}
        onSelectApp={onSelectApp}
        onSearchChange={onSearchChange}
      />,
    );

    expect(input).toHaveAttribute("aria-expanded", "true");
    const options = screen.getAllByRole("option");
    expect(options).toHaveLength(3);
    expect(options[0]).toHaveAttribute("aria-selected", "true");

    fireEvent.keyDown(input, { key: "ArrowDown" });
    expect(options[1]).toHaveAttribute("aria-selected", "true");

    fireEvent.keyDown(input, { key: "ArrowUp" });
    expect(options[0]).toHaveAttribute("aria-selected", "true");

    fireEvent.keyDown(input, { key: "ArrowDown" });
    fireEvent.keyDown(input, { key: "Enter" });
    expect(onSelectApp).toHaveBeenCalledWith("APM0000002");
    expect(onSearchChange).toHaveBeenCalledWith("");

    // Re-open with query and close on Escape
    fireEvent.focus(input);
    expect(screen.getByRole("listbox")).toBeInTheDocument();
    fireEvent.keyDown(input, { key: "Escape" });
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();

    // Clear X button clears query
    fireEvent.click(
      screen.getByRole("button", { name: "Clear Application ID search" }),
    );
    expect(onSearchChange).toHaveBeenLastCalledWith("");
  });

  it("caps rendered DOM results to 50 and shows narrowing hint when more matches exist", () => {
    const apps = makeApps(75);
    const { rerender } = render(
      <ApplicationIdSearch
        applications={apps}
        selectedAppId={null}
        searchQuery=""
        isLoading={false}
        needsIngest={false}
        onSelectApp={vi.fn()}
        onSearchChange={vi.fn()}
      />,
    );

    const input = screen.getByRole("combobox");
    fireEvent.change(input, { target: { value: "APM" } });
    rerender(
      <ApplicationIdSearch
        applications={apps}
        selectedAppId={null}
        searchQuery="APM"
        isLoading={false}
        needsIngest={false}
        onSelectApp={vi.fn()}
        onSearchChange={vi.fn()}
      />,
    );

    expect(screen.getAllByRole("option")).toHaveLength(50);
    expect(
      screen.getByText(
        "Showing 50 of 75 matches — type more of the ID to narrow",
      ),
    ).toBeInTheDocument();
  });

  it("closes dropdown on outside click and ignores application_name", () => {
    const apps = [
      {
        application_id: "APM0000100",
        application_name: "Payroll Platform",
        environment: "prod",
        criticality: null,
        disposition: null,
      },
    ];
    const { rerender } = render(
      <div>
        <button type="button">Outside target</button>
        <ApplicationIdSearch
          applications={apps}
          selectedAppId={null}
          searchQuery=""
          isLoading={false}
          needsIngest={false}
          onSelectApp={vi.fn()}
          onSearchChange={vi.fn()}
        />
      </div>,
    );

    const input = screen.getByRole("combobox");
    fireEvent.change(input, { target: { value: "Payroll" } });
    rerender(
      <div>
        <button type="button">Outside target</button>
        <ApplicationIdSearch
          applications={apps}
          selectedAppId={null}
          searchQuery="Payroll"
          isLoading={false}
          needsIngest={false}
          onSelectApp={vi.fn()}
          onSearchChange={vi.fn()}
        />
      </div>,
    );

    expect(
      screen.getByText(/No applications matching ID/i),
    ).toBeInTheDocument();

    fireEvent.mouseDown(screen.getByRole("button", { name: "Outside target" }));
    expect(
      screen.queryByText(/No applications matching ID/i),
    ).not.toBeInTheDocument();
  });
});
