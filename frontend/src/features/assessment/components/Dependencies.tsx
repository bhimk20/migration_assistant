import { useState } from "react";
import { Pencil, Plus, Trash2 } from "lucide-react";

import { assessmentDelete, assessmentPost, assessmentPut } from "../api";
import { useAssessmentContext, useAssessmentFetch } from "../hooks/useAssessmentContext";
import type { AssessmentApplication, DependencyItem } from "../types";
import {
  Badge,
  Button,
  DataTable,
  Input,
  Label,
  Loading,
  Modal,
  NativeSelect,
  StatusBadge,
} from "./common";

const CLOUD_COLOR: Record<string, string> = {
  Azure: "#0284C7",
  AWS: "#D97706",
  GCP: "#0D9488",
  "On-premises": "#475569",
  SaaS: "#6366F1",
};
const TYPES = [
  "Application",
  "API",
  "Database",
  "Middleware",
  "Message broker",
  "File transfer",
  "Shared service",
  "External vendor",
  "Network",
  "Authentication",
];
const EMPTY = {
  target_app_id: "",
  target_name: "",
  target_type: "Application",
  direction: "Outbound",
  protocol: "",
  port: "",
  data_exchanged: "",
  business_purpose: "",
  hosting_environment: "",
  current_cloud: "Unknown",
  target_cloud: "",
  criticality: "Medium",
  latency_sensitive: "Unknown",
  evidence: "",
  classification: "To Be Confirmed",
  validation_status: "unvalidated",
};

function DepDialog({
  app,
  dep,
  apps,
  onClose,
  onSaved,
}: {
  app: AssessmentApplication;
  dep: DependencyItem | null;
  apps: AssessmentApplication[];
  onClose: () => void;
  onSaved: () => void;
}) {
  const { notify } = useAssessmentContext();
  const [f, setF] = useState<Record<string, any>>(
    dep ? { ...EMPTY, ...dep, target_app_id: dep.target_app_id || "" } : EMPTY,
  );
  const set = (k: string) => (v: string) => setF({ ...f, [k]: v });

  const save = async () => {
    try {
      const body: Record<string, any> = {
        ...f,
        target_app_id: f.target_app_id || null,
        target_name: f.target_app_id
          ? apps.find((a) => a.id === f.target_app_id)?.name
          : f.target_name,
      };
      Object.keys(body).forEach((k) => {
        if (!(k in EMPTY)) delete body[k];
      });
      if (dep) await assessmentPut(`/dependencies/${dep.id}`, body);
      else await assessmentPost(`/applications/${app.id}/dependencies`, body);
      notify("Dependency saved");
      onSaved();
      onClose();
    } catch (e) {
      notify(e instanceof Error ? e.message : "Failed to save dependency", "error");
    }
  };

  const sel = (k: string, label: string, opts: string[]) => (
    <div className="space-y-1">
      <Label>{label}</Label>
      <NativeSelect className="w-full" testId={`dep-${k}`} value={f[k]} onChange={set(k)} options={opts} />
    </div>
  );
  const inp = (k: string, label: string) => (
    <div className="space-y-1">
      <Label>{label}</Label>
      <Input value={f[k] || ""} onChange={(e) => set(k)(e.target.value)} testId={`dep-${k}-input`} />
    </div>
  );

  return (
    <Modal
      title={`${dep ? "Edit" : "Add"} dependency from ${app.name}`}
      maxWidth="max-w-3xl"
      testId="dependency-dialog"
      onClose={onClose}
      footer={
        <>
          <Button variant="outline" onClick={onClose}>
            Cancel
          </Button>
          <Button onClick={() => void save()} testId="dep-save-button">
            Save dependency
          </Button>
        </>
      }
    >
      <div className="grid md:grid-cols-3 gap-3">
        <div className="space-y-1">
          <Label>Target application (in program)</Label>
          <NativeSelect
            className="w-full"
            testId="dep-target_app_id"
            value={f.target_app_id}
            onChange={set("target_app_id")}
            placeholder="External / other service"
            options={apps
              .filter((a) => a.id !== app.id)
              .map((a) => ({ value: a.id, label: a.name }))}
          />
        </div>
        {!f.target_app_id && inp("target_name", "Target service name")}
        {sel("target_type", "Type", TYPES)}
        {sel("direction", "Direction", ["Outbound", "Inbound", "Bidirectional"])}
        {inp("protocol", "Protocol")}
        {inp("port", "Port")}
        {inp("data_exchanged", "Data exchanged")}
        {inp("business_purpose", "Business purpose")}
        {inp("hosting_environment", "Hosting environment")}
        {!f.target_app_id &&
          sel("current_cloud", "Current cloud", ["Unknown", "On-premises", "Azure", "AWS", "GCP", "SaaS"])}
        {sel("target_cloud", "Target cloud (if known)", ["", "Azure", "AWS", "GCP"])}
        {sel("criticality", "Criticality", ["High", "Medium", "Low"])}
        {sel("latency_sensitive", "Latency sensitive", ["Unknown", "Yes", "No"])}
        {sel("classification", "Classification", ["Confirmed", "Inferred", "To Be Confirmed"])}
        {sel("validation_status", "Validation", ["unvalidated", "validated"])}
        {inp("evidence", "Evidence / source")}
      </div>
    </Modal>
  );
}

export function DependencyList({
  app,
  onChanged,
}: {
  app: AssessmentApplication;
  onChanged?: () => void;
}) {
  const { can, notify } = useAssessmentContext();
  const { data, loading, reload } = useAssessmentFetch<DependencyItem[]>(
    `/applications/${app.id}/dependencies`,
  );
  const { data: apps } = useAssessmentFetch<AssessmentApplication[]>("/applications", {
    program_id: app.program_id,
  });
  const [editing, setEditing] = useState<DependencyItem | null | "new">(null);

  const refresh = () => {
    reload();
    onChanged?.();
  };

  const del = async (d: DependencyItem) => {
    if (window.confirm("Delete dependency?")) {
      try {
        await assessmentDelete(`/dependencies/${d.id}`);
        refresh();
      } catch (e) {
        notify(e instanceof Error ? e.message : "Delete failed", "error");
      }
    }
  };

  if (loading) return <Loading />;
  const name = (id: string) => apps?.find((a) => a.id === id)?.name || id;

  return (
    <div className="space-y-3">
      {can("record.edit") && (
        <Button size="sm" onClick={() => setEditing("new")} testId="add-dependency-button">
          <Plus className="h-4 w-4" />
          Add dependency
        </Button>
      )}
      <DataTable
        testId="dependencies-table"
        rows={data ?? []}
        empty="No dependencies recorded. This is treated as unknown — not as 'no dependencies'."
        columns={[
          {
            key: "dir",
            label: "Relationship",
            render: (d) =>
              d.source_app_id === app.id ? (
                <Badge tone="primary">Downstream</Badge>
              ) : (
                <Badge tone="info">Upstream from {name(d.source_app_id)}</Badge>
              ),
          },
          {
            key: "target_name",
            label: "Target",
            render: (d) => (
              <div>
                <p className="font-medium text-ink">
                  {d.source_app_id === app.id ? d.target_name : name(d.source_app_id)}
                </p>
                <p className="text-[11px] text-ink-muted">{d.target_type}</p>
              </div>
            ),
          },
          { key: "pp", label: "Protocol / port", render: (d) => `${d.protocol || "?"} / ${d.port || "?"}` },
          { key: "current_cloud", label: "Current cloud" },
          { key: "criticality", label: "Criticality" },
          { key: "latency_sensitive", label: "Latency" },
          {
            key: "classification",
            label: "Classification",
            render: (d) => <StatusBadge status={d.classification} />,
          },
          {
            key: "validation_status",
            label: "Validation",
            render: (d) => <StatusBadge status={d.validation_status} />,
          },
          {
            key: "act",
            label: "",
            render: (d) =>
              can("record.edit") && d.source_app_id === app.id ? (
                <div className="flex gap-1">
                  <Button size="sm" variant="ghost" onClick={() => setEditing(d)} testId={`edit-dep-${d.id}`}>
                    <Pencil className="h-3.5 w-3.5" />
                  </Button>
                  <Button size="sm" variant="ghost" onClick={() => void del(d)} testId={`delete-dep-${d.id}`}>
                    <Trash2 className="h-3.5 w-3.5" />
                  </Button>
                </div>
              ) : null,
          },
        ]}
      />
      {editing && (
        <DepDialog
          app={app}
          dep={editing === "new" ? null : editing}
          apps={apps ?? []}
          onClose={() => setEditing(null)}
          onSaved={refresh}
        />
      )}
    </div>
  );
}

export function DependencyGraph({
  programId,
  focusId,
}: {
  programId: string;
  focusId?: string;
}) {
  const { data, loading } = useAssessmentFetch<any>(
    programId ? `/programs/${programId}/dependency-graph` : null,
  );
  const [sel, setSel] = useState<string | null>(focusId || null);
  if (loading || !data) return <Loading />;

  const W = 760;
  const H = 440;
  const cx = W / 2;
  const cy = H / 2;
  const R = Math.min(W, H) / 2 - 60;
  const nodes: Array<any> = data.nodes || [];
  const edges: Array<any> = data.edges || [];
  const pos: Record<string, { x: number; y: number }> = Object.fromEntries(
    nodes.map((n, i) => [
      n.id,
      {
        x: cx + R * Math.cos((2 * Math.PI * i) / Math.max(nodes.length, 1) - Math.PI / 2),
        y: cy + R * Math.sin((2 * Math.PI * i) / Math.max(nodes.length, 1) - Math.PI / 2),
      },
    ]),
  );
  const linked = new Set(
    edges
      .filter((e) => e.source === sel || e.target === sel)
      .flatMap((e) => [e.source, e.target]),
  );

  return (
    <div className="space-y-4" data-testid="dependency-graph">
      <div className="overflow-x-auto border border-border rounded-lg bg-surface">
        <svg viewBox={`0 0 ${W} ${H}`} className="w-full min-w-[600px]">
          <defs>
            <marker id="arr" markerWidth="8" markerHeight="8" refX="18" refY="4" orient="auto">
              <path d="M0,0 L8,4 L0,8 z" fill="#94A3B8" />
            </marker>
          </defs>
          {edges.map((e) => {
            const a = pos[e.source];
            const b = pos[e.target];
            if (!a || !b) return null;
            const on = !sel || e.source === sel || e.target === sel;
            return (
              <line
                key={e.id}
                x1={a.x}
                y1={a.y}
                x2={b.x}
                y2={b.y}
                markerEnd="url(#arr)"
                stroke={e.criticality === "High" ? "#B91C1C" : "#94A3B8"}
                strokeWidth={on ? 2 : 1}
                strokeDasharray={e.classification === "Confirmed" ? "" : "5 4"}
                opacity={on ? 0.9 : 0.15}
              />
            );
          })}
          {nodes.map((n) => {
            const p = pos[n.id];
            const on = !sel || n.id === sel || linked.has(n.id);
            return (
              <g
                key={n.id}
                onClick={() => setSel(sel === n.id ? null : n.id)}
                className="cursor-pointer"
                opacity={on ? 1 : 0.25}
                data-testid={`graph-node-${String(n.label).replace(/\W+/g, "-")}`}
              >
                <circle
                  cx={p.x}
                  cy={p.y}
                  r={n.kind === "application" ? 14 : 10}
                  fill={CLOUD_COLOR[n.cloud] || "#CBD5E1"}
                  stroke={n.id === sel ? "#141920" : "white"}
                  strokeWidth="2"
                />
                <text
                  x={p.x}
                  y={p.y + 26}
                  textAnchor="middle"
                  fontSize="11"
                  fill="#141920"
                  fontWeight={n.kind === "application" ? 600 : 400}
                >
                  {n.label.length > 26 ? `${n.label.slice(0, 25)}…` : n.label}
                </text>
              </g>
            );
          })}
        </svg>
      </div>
      <div className="flex flex-wrap gap-3 text-xs text-ink-secondary">
        {Object.entries(CLOUD_COLOR).map(([k, c]) => (
          <span key={k} className="flex items-center gap-1">
            <span className="h-2.5 w-2.5 rounded-full" style={{ background: c }} />
            {k}
          </span>
        ))}
        <span>— confirmed · - - inferred / to be confirmed · red = high criticality · click a node to focus</span>
      </div>
      {data.matrix?.apps?.length > 0 && (
        <div>
          <p className="text-sm font-semibold text-ink mb-2">Application dependency matrix</p>
          <div className="overflow-x-auto border border-border rounded-lg bg-surface" data-testid="dependency-matrix">
            <table className="text-xs">
              <thead>
                <tr className="bg-surface-subtle">
                  <th className="p-2 text-left text-ink-secondary">Source ↓ / Target →</th>
                  {data.matrix.apps.map((a: any) => (
                    <th key={a.id} className="p-2 font-medium min-w-[90px] text-ink">
                      {a.name}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {data.matrix.apps.map((s: any) => (
                  <tr key={s.id} className="border-t border-border/60">
                    <td className="p-2 font-medium whitespace-nowrap text-ink">{s.name}</td>
                    {data.matrix.apps.map((t: any) => {
                      const c = data.matrix.cells.find(
                        (x: any) => x.source === s.id && x.target === t.id,
                      );
                      return (
                        <td key={t.id} className="p-2 text-center">
                          {c ? <StatusBadge status={c.classification} /> : s.id === t.id ? "·" : ""}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
