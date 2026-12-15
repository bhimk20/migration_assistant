import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type {
  ArchitectureSpec,
  LinkedApplicationContext,
} from "@/features/estimator/types";
import {
  ApplicationJsonModal,
  buildStarterSpec,
} from "./ApplicationJsonModal";

const INVENTORY_APPS: LinkedApplicationContext[] = [
  {
    application_id: "APM-1001",
    application_name: "Payments Gateway",
    environment: "Production",
  },
  {
    application_id: "APM-2002",
    application_name: "Sandbox Portal",
    environment: "Dev / Test",
  },
];

const INITIAL_SPEC: ArchitectureSpec = buildStarterSpec({
  name: "Initial App",
  region: "us-east",
  environment: "prod",
});

describe("ApplicationJsonModal", () => {
  it("renders nothing when closed", () => {
    const { container } = render(
      <ApplicationJsonModal
        open={false}
        mode="create"
        initialSpec={INITIAL_SPEC}
        initialApplicationId={null}
        inventoryApps={INVENTORY_APPS}
        isSaving={false}
        onClose={vi.fn()}
        onSave={vi.fn()}
      />,
    );

    expect(container.firstChild).toBeNull();
  });

  it("renders create mode with correct title, save button, and no delete button", () => {
    render(
      <ApplicationJsonModal
        open
        mode="create"
        initialSpec={INITIAL_SPEC}
        initialApplicationId={null}
        inventoryApps={INVENTORY_APPS}
        isSaving={false}
        onClose={vi.fn()}
        onSave={vi.fn()}
      />,
    );

    expect(
      screen.getByRole("heading", { name: "Add Application Architecture (JSON)" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Save Application" }),
    ).toBeEnabled();
    expect(
      screen.queryByRole("button", { name: "Delete" }),
    ).not.toBeInTheDocument();
  });

  it("renders edit mode with save changes button and delete confirmation flow", () => {
    const onDelete = vi.fn();

    render(
      <ApplicationJsonModal
        open
        mode="edit"
        initialSpec={INITIAL_SPEC}
        initialApplicationId="APM-1001"
        recordId="initial-app"
        inventoryApps={INVENTORY_APPS}
        isSaving={false}
        onClose={vi.fn()}
        onSave={vi.fn()}
        onDelete={onDelete}
      />,
    );

    expect(
      screen.getByRole("heading", { name: "Edit Application Architecture (JSON)" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Save Changes" }),
    ).toBeEnabled();

    const deleteButton = screen.getByRole("button", { name: "Delete" });
    fireEvent.click(deleteButton);

    expect(screen.getByText("Delete this architecture?")).toBeInTheDocument();

    // Cancel hides confirmation without calling onDelete
    const cancelButtons = screen.getAllByRole("button", { name: "Cancel" });
    fireEvent.click(cancelButtons[0]);
    expect(
      screen.queryByText("Delete this architecture?"),
    ).not.toBeInTheDocument();
    expect(onDelete).not.toHaveBeenCalled();

    // Confirm delete calls onDelete with recordId
    fireEvent.click(screen.getByRole("button", { name: "Delete" }));
    fireEvent.click(screen.getByRole("button", { name: "Confirm delete" }));
    expect(onDelete).toHaveBeenCalledTimes(1);
    expect(onDelete).toHaveBeenCalledWith("initial-app");
  });

  it("validates JSON syntax and required fields, disabling Format and Save on errors", () => {
    render(
      <ApplicationJsonModal
        open
        mode="create"
        initialSpec={INITIAL_SPEC}
        initialApplicationId={null}
        inventoryApps={INVENTORY_APPS}
        isSaving={false}
        onClose={vi.fn()}
        onSave={vi.fn()}
      />,
    );

    const textarea = screen.getByLabelText("Architecture JSON");
    const formatBtn = screen.getByRole("button", { name: "Format" });
    const saveBtn = screen.getByRole("button", { name: "Save Application" });

    // Invalid JSON syntax
    fireEvent.change(textarea, { target: { value: "{ invalid json" } });
    expect(screen.getByRole("alert")).toBeInTheDocument();
    expect(formatBtn).toBeDisabled();
    expect(saveBtn).toBeDisabled();

    // Missing name
    fireEvent.change(textarea, {
      target: {
        value: JSON.stringify({
          name: "   ",
          region: "us-east",
          components: [{ id: "a", type: "queue", operations_per_month: 10 }],
        }),
      },
    });
    expect(screen.getByRole("alert")).toHaveTextContent(
      'Field "name" must be a non-empty string.',
    );
    expect(saveBtn).toBeDisabled();

    // Empty components
    fireEvent.change(textarea, {
      target: {
        value: JSON.stringify({
          name: "Valid Name",
          region: "us-east",
          components: [],
        }),
      },
    });
    expect(screen.getByRole("alert")).toHaveTextContent(
      'Field "components" must be a non-empty array.',
    );
    expect(saveBtn).toBeDisabled();

    // Valid JSON clears alert and re-enables buttons
    fireEvent.change(textarea, {
      target: { value: JSON.stringify(INITIAL_SPEC) },
    });
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(formatBtn).toBeEnabled();
    expect(saveBtn).toBeEnabled();
  });

  it("displays serverError when there is no local parseError", () => {
    render(
      <ApplicationJsonModal
        open
        mode="create"
        initialSpec={INITIAL_SPEC}
        initialApplicationId={null}
        inventoryApps={INVENTORY_APPS}
        isSaving={false}
        serverError="Application ID 'APM-1001' is already linked."
        onClose={vi.fn()}
        onSave={vi.fn()}
      />,
    );

    expect(screen.getByRole("alert")).toHaveTextContent(
      "Application ID 'APM-1001' is already linked.",
    );
  });

  it("formats minified valid JSON when Format is clicked", () => {
    render(
      <ApplicationJsonModal
        open
        mode="create"
        initialSpec={INITIAL_SPEC}
        initialApplicationId={null}
        inventoryApps={INVENTORY_APPS}
        isSaving={false}
        onClose={vi.fn()}
        onSave={vi.fn()}
      />,
    );

    const textarea = screen.getByLabelText("Architecture JSON") as HTMLTextAreaElement;
    const minified = JSON.stringify(INITIAL_SPEC);
    fireEvent.change(textarea, { target: { value: minified } });
    expect(textarea.value).toBe(minified);

    fireEvent.click(screen.getByRole("button", { name: "Format" }));
    expect(textarea.value).toBe(JSON.stringify(INITIAL_SPEC, null, 2));
  });

  it("loads a starter template tailored to the linked Step 1 application", () => {
    render(
      <ApplicationJsonModal
        open
        mode="create"
        initialSpec={INITIAL_SPEC}
        initialApplicationId={null}
        inventoryApps={INVENTORY_APPS}
        isSaving={false}
        onClose={vi.fn()}
        onSave={vi.fn()}
      />,
    );

    const select = screen.getByLabelText(
      /Link to Step 1 On-Premise Application/i,
    );
    fireEvent.change(select, { target: { value: "APM-2002" } });

    fireEvent.click(screen.getByRole("button", { name: "Starter template" }));

    const textarea = screen.getByLabelText("Architecture JSON") as HTMLTextAreaElement;
    const parsed = JSON.parse(textarea.value) as ArchitectureSpec;
    expect(parsed.name).toBe("Sandbox Portal");
    expect(parsed.environment).toBe("dev");
    expect(parsed.components.length).toBeGreaterThan(0);
    expect(parsed.connections).toEqual([{ from: "app_api", to: "app_db" }]);
  });

  it("links to a Step 1 application and submits parsed payload on save", () => {
    const onSave = vi.fn();

    render(
      <ApplicationJsonModal
        open
        mode="create"
        initialSpec={INITIAL_SPEC}
        initialApplicationId={null}
        inventoryApps={INVENTORY_APPS}
        isSaving={false}
        onClose={vi.fn()}
        onSave={onSave}
      />,
    );

    const select = screen.getByLabelText(
      /Link to Step 1 On-Premise Application/i,
    );
    fireEvent.change(select, { target: { value: "APM-1001" } });

    fireEvent.click(screen.getByRole("button", { name: "Save Application" }));

    expect(onSave).toHaveBeenCalledTimes(1);
    expect(onSave).toHaveBeenCalledWith({
      spec: INITIAL_SPEC,
      application_id: "APM-1001",
      recordId: null,
    });
  });

  it("supports manual APM ID entry and trims whitespace on save", () => {
    const onSave = vi.fn();

    render(
      <ApplicationJsonModal
        open
        mode="edit"
        initialSpec={INITIAL_SPEC}
        initialApplicationId={null}
        recordId="rec-42"
        inventoryApps={INVENTORY_APPS}
        isSaving={false}
        onClose={vi.fn()}
        onSave={onSave}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Enter APM ID manually" }));
    const manualInput = screen.getByPlaceholderText(/e\.g\. APM-1001/i);
    fireEvent.change(manualInput, { target: { value: "  APM-9009  " } });

    fireEvent.click(screen.getByRole("button", { name: "Save Changes" }));

    expect(onSave).toHaveBeenCalledWith({
      spec: INITIAL_SPEC,
      application_id: "APM-9009",
      recordId: "rec-42",
    });
  });
});
