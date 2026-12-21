import { useRef, useState } from "react";
import { Upload } from "lucide-react";

import { assessmentPatch, assessmentUpload } from "../api";
import { useAssessmentContext, useAssessmentFetch } from "../hooks/useAssessmentContext";
import { show, SOURCE_LABEL } from "../lib/labels";
import type { AssessmentApplication, InventoryRecord } from "../types";
import {
  Badge,
  Button,
  DataTable,
  Loading,
  NativeSelect,
  PageHeader,
  Panel,
  Stat,
  StatusBadge,
} from "../components/common";

export function InfrastructureView() {
  const { programId, can, notify } = useAssessmentContext();
  const { data, loading, reload } = useAssessmentFetch<InventoryRecord[]>(
    programId ? "/records/infrastructure" : null,
    { program_id: programId },
  );
  const { data: apps } = useAssessmentFetch<AssessmentApplication[]>(
    programId ? "/applications" : null,
    { program_id: programId },
  );
  const [result, setResult] = useState<any>(null);
  const ref = useRef<HTMLInputElement>(null);

  const imp = async (f: File | undefined) => {
    if (!f) return;
    const fd = new FormData();
    fd.append("file", f);
    try {
      const r = await assessmentUpload<any>(`/programs/${programId}/infrastructure/import`, fd);
      setResult(r);
      notify(`${r.created.length} servers imported`);
      reload();
    } catch (e) {
      notify(e instanceof Error ? e.message : "Import failed", "error");
    }
  };

  const assign = async (rec: InventoryRecord, appId: string) => {
    try {
      await assessmentPatch(`/records/infrastructure/${rec.id}/assign`, { app_id: appId || null });
      reload();
    } catch (e) {
      notify(e instanceof Error ? e.message : "Assignment failed", "error");
    }
  };

  if (loading || !data) return <Loading />;
  const sum = (k: string) => data.reduce((s, r) => s + (Number(r[k]) || 0), 0);

  return (
    <div className="space-y-4">
      <PageHeader
        title="Infrastructure inventory"
        subtitle="On-premises server inventory for the program. Bulk import from Excel/CSV maps columns to the standard model; existing servers are never overwritten — differences are reported."
        actions={
          can("record.edit") ? (
            <>
              <Button onClick={() => ref.current?.click()} testId="import-inventory-button">
                <Upload className="h-4 w-4" />
                Bulk import CSV / Excel
              </Button>
              <input
                ref={ref}
                type="file"
                accept=".csv,.xlsx,.xls"
                className="hidden"
                onChange={(e) => {
                  void imp(e.target.files?.[0]);
                  e.target.value = "";
                }}
                data-testid="import-inventory-input"
              />
            </>
          ) : null
        }
      />
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <Stat label="Servers" value={data.length} testId="infra-count" />
        <Stat label="vCPU allocated" value={sum("vcpu")} />
        <Stat label="Memory (GB)" value={sum("memory_gb")} />
        <Stat label="Storage (GB)" value={sum("storage_gb")} />
      </div>
      {result && (
        <Panel title="Import result" testId="import-result">
          <p className="text-sm text-ink">
            Created: {result.created.length} · Duplicates: {result.duplicates.length} · Conflicts:{" "}
            {result.conflicts.length} · Not mapped to an application: {result.unmapped.length}
          </p>
          {result.conflicts.map((c: any) => (
            <p key={c.server_name} className="text-xs text-crimson mt-1">
              {c.server_name} (row {c.row}):{" "}
              {Object.entries(c.differences)
                .map(([k, [a, b]]: [string, any]) => `${k}: existing “${a ?? "—"}” vs file “${b}”`)
                .join("; ")}
            </p>
          ))}
        </Panel>
      )}
      <p className="text-xs text-ink-muted">
        Expected columns include: Server name, Environment, Operating system, OS version, vCPU,
        Memory (GB), Storage (GB), IP address, Application hosted, Data centre / location.
      </p>
      <DataTable
        testId="infrastructure-table"
        rows={data}
        empty="No servers recorded"
        columns={[
          {
            key: "server_name",
            label: "Server",
            render: (r) => <span className="font-mono text-xs">{String(r.server_name || "")}</span>,
          },
          { key: "environment", label: "Env" },
          {
            key: "os",
            label: "OS",
            render: (r) => `${r.operating_system || ""} ${r.os_version || ""}`,
          },
          { key: "vcpu", label: "vCPU", right: true },
          { key: "memory_gb", label: "RAM GB", right: true },
          { key: "storage_gb", label: "Storage GB", right: true },
          { key: "datacenter", label: "Location" },
          {
            key: "app",
            label: "Application",
            render: (r) =>
              can("record.edit") ? (
                <NativeSelect
                  value={r.app_id || ""}
                  onChange={(v) => void assign(r, v)}
                  placeholder="Unassigned"
                  options={(apps ?? []).map((a) => ({ value: a.id, label: a.name }))}
                  testId={`assign-${r.server_name}`}
                />
              ) : (
                show(apps?.find((a) => a.id === r.app_id)?.name)
              ),
          },
          {
            key: "src",
            label: "Source",
            render: (r) => (
              <Badge tone="neutral">{SOURCE_LABEL[r.source_type || ""] || r.source_type}</Badge>
            ),
          },
          { key: "v", label: "Validation", render: (r) => <StatusBadge status={r.validation_status} /> },
        ]}
      />
    </div>
  );
}
