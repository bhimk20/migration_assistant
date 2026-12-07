import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type {
  SourcesStatusResponse,
  UploadSourceResult,
} from "@/features/dependency/types";
import { ExcelUploadSidebar } from "./ExcelUploadSidebar";

const SAMPLE_STATUS: SourcesStatusResponse = {
  schemas: [
    {
      source: "cmdb",
      label: "CMDB Server Inventory",
      description: "Primary server CI export from ServiceNow CMDB",
      required_columns: ["hostname", "fqdn", "ip_address"],
      allow_multiple: false,
    },
    {
      source: "rvtools",
      label: "RVTools vInfo",
      description: "VMware sizing export with CPU, memory, and disk",
      required_columns: ["VM", "CPUs", "Memory"],
      allow_multiple: true,
    },
  ],
  files: [
    {
      filename: "cmdb_prod.xlsx",
      detected_source: "cmdb",
      sheet: "Servers",
      size_bytes: 2048,
      matched_columns_count: 3,
      required_columns_count: 3,
      modified_at: "2026-12-07T12:00:00Z",
    },
  ],
};

describe("ExcelUploadSidebar", () => {
  it("renders loaded/missing schema checklist, expandable required columns, remove action, and collapse trigger", async () => {
    const onDeleteFile = vi.fn().mockResolvedValue({ deleted: "cmdb_prod.xlsx" });
    const onRunIngest = vi.fn();
    const onCollapse = vi.fn();

    render(
      <ExcelUploadSidebar
        sourcesStatus={SAMPLE_STATUS}
        isLoading={false}
        isIngesting={false}
        onUploadFile={vi.fn()}
        onDeleteFile={onDeleteFile}
        onRunIngest={onRunIngest}
        onCollapse={onCollapse}
      />,
    );

    expect(screen.getByText("Excel Data Sources")).toBeInTheDocument();
    expect(screen.getByText("1/2")).toBeInTheDocument();
    expect(screen.getByText("CMDB Server Inventory")).toBeInTheDocument();
    expect(screen.getByText("RVTools vInfo")).toBeInTheDocument();
    expect(screen.getByText("Multi-file")).toBeInTheDocument();
    expect(screen.getByText("cmdb_prod.xlsx")).toBeInTheDocument();
    expect(screen.getByText("Loaded")).toBeInTheDocument();
    expect(screen.getByText("Missing")).toBeInTheDocument();

    // Expand required columns preview
    const reqBtns = screen.getAllByRole("button", { name: /Required columns/i });
    expect(screen.queryByText("fqdn")).not.toBeInTheDocument();
    fireEvent.click(reqBtns[0]);
    expect(screen.getByText("fqdn")).toBeInTheDocument();
    expect(screen.getByText("ip_address")).toBeInTheDocument();

    // Remove loaded file
    fireEvent.click(
      screen.getByRole("button", { name: "Remove cmdb_prod.xlsx" }),
    );
    await waitFor(() => {
      expect(onDeleteFile).toHaveBeenCalledWith("cmdb_prod.xlsx");
    });

    // Ingest & Analyze button
    fireEvent.click(screen.getByRole("button", { name: /Ingest & Analyze/i }));
    expect(onRunIngest).toHaveBeenCalledTimes(1);

    // Collapse button
    fireEvent.click(
      screen.getByRole("button", { name: "Collapse data sources sidebar" }),
    );
    expect(onCollapse).toHaveBeenCalledTimes(1);
  });

  it("displays accepted and rejected validation feedback from file uploads and drag-and-drop", async () => {
    const acceptedResult: UploadSourceResult = {
      accepted: true,
      filename: "vmware_export.xlsx",
      detected_source: "rvtools",
      sheet: "vInfo",
      closest_source: null,
      matched_columns: ["VM", "CPUs", "Memory"],
      missing_columns: [],
      message: "Matched RVTools vInfo",
    };
    const rejectedResult: UploadSourceResult = {
      accepted: false,
      filename: "bad_export.xlsx",
      detected_source: null,
      sheet: "Sheet1",
      closest_source: "rvtools",
      matched_columns: ["VM"],
      missing_columns: ["CPUs", "Memory"],
      message: "File headers did not satisfy any required schema.",
    };

    const onUploadFile = vi
      .fn()
      .mockResolvedValueOnce(acceptedResult)
      .mockResolvedValueOnce(rejectedResult);

    render(
      <ExcelUploadSidebar
        sourcesStatus={SAMPLE_STATUS}
        isLoading={false}
        isIngesting={false}
        onUploadFile={onUploadFile}
        onDeleteFile={vi.fn()}
        onRunIngest={vi.fn()}
        onCollapse={vi.fn()}
      />,
    );

    const fileInput = screen.getByLabelText(
      "Upload Excel or CSV source files",
    ) as HTMLInputElement;
    const goodFile = new File(["ok"], "vmware_export.xlsx", {
      type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    });

    fireEvent.change(fileInput, { target: { files: [goodFile] } });

    expect(await screen.findByText("vmware_export.xlsx")).toBeInTheDocument();
    expect(screen.getByText("3 columns matched")).toBeInTheDocument();
    expect(screen.getByText("vInfo")).toBeInTheDocument();

    // Drag and drop rejected file
    const badFile = new File(["bad"], "bad_export.xlsx", {
      type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    });
    const dropzone = screen.getByTestId("excel-dropzone");
    fireEvent.drop(dropzone, { dataTransfer: { files: [badFile] } });

    expect(await screen.findByText("bad_export.xlsx")).toBeInTheDocument();
    expect(
      screen.getByText("File headers did not satisfy any required schema."),
    ).toBeInTheDocument();
    expect(screen.getByText("Missing required columns:")).toBeInTheDocument();
    expect(screen.getByText("CPUs")).toBeInTheDocument();
    expect(screen.getByText("Memory")).toBeInTheDocument();
  });
});
