import { useState } from "react";
import { Pencil, Plus } from "lucide-react";

import { assessmentPost, assessmentPut } from "../api";
import { useAssessmentContext } from "../hooks/useAssessmentContext";
import type { MigrationProgram } from "../types";
import {
  Badge,
  Button,
  DataTable,
  Empty,
  Input,
  Label,
  Modal,
  PageHeader,
  Synthetic,
  Textarea,
} from "../components/common";

const FIELDS: Array<[string, string]> = [
  ["name", "Program name"],
  ["program_code", "Program identifier"],
  ["business_unit", "Business unit"],
  ["organization", "Organization / customer"],
  ["source_environment", "Source environment"],
  ["cloud_policy_profile", "Cloud policy profile"],
  ["landing_zone_availability", "Landing zone availability"],
  ["approved_regions", "Approved cloud regions"],
  ["preferred_platform_services", "Preferred platform services"],
  ["security_standards", "Security standards"],
  ["compliance_requirements", "Compliance requirements"],
  ["architecture_standards", "Architecture standards"],
  ["technical_contacts", "Technical contacts"],
  ["status", "Program status"],
];

const EMPTY: Record<string, any> = {
  ...Object.fromEntries(FIELDS.map(([k]) => [k, ""])),
  status: "Active",
  description: "",
  target_cloud_preferences: [] as string[],
};

function ProgramDialog({
  onClose,
  initial,
  onSaved,
}: {
  onClose: () => void;
  initial: MigrationProgram | null;
  onSaved: () => void;
}) {
  const { notify } = useAssessmentContext();
  const [form, setForm] = useState<Record<string, any>>(initial ? { ...EMPTY, ...initial } : EMPTY);
  const [busy, setBusy] = useState(false);
  const set = (k: string, v: any) => setForm((f) => ({ ...f, [k]: v }));

  const save = async () => {
    setBusy(true);
    try {
      const body = Object.fromEntries(Object.keys(EMPTY).map((k) => [k, form[k] ?? EMPTY[k]]));
      if (initial?.id) await assessmentPut(`/programs/${initial.id}`, body);
      else await assessmentPost("/programs", body);
      notify("Program saved");
      onSaved();
      onClose();
    } catch (e) {
      notify(e instanceof Error ? e.message : "Failed to save program", "error");
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal
      title={initial?.id ? "Edit migration program" : "Create migration program"}
      maxWidth="max-w-3xl"
      testId="program-dialog"
      onClose={onClose}
      footer={
        <>
          <Button variant="outline" onClick={onClose}>
            Cancel
          </Button>
          <Button onClick={() => void save()} disabled={busy} testId="program-save-button">
            {busy ? "Saving…" : "Save program"}
          </Button>
        </>
      }
    >
      <div className="grid md:grid-cols-2 gap-3">
        {FIELDS.map(([k, label]) => (
          <div key={k} className="space-y-1">
            <Label>{label}</Label>
            <Input
              value={form[k] || ""}
              onChange={(e) => set(k, e.target.value)}
              disabled={k === "program_code" && Boolean(initial?.id)}
              testId={`program-${k}-input`}
            />
          </div>
        ))}
        <div className="space-y-1">
          <Label>Target cloud preferences</Label>
          <div className="flex gap-3 h-9 items-center">
            {["azure", "aws", "gcp"].map((p) => (
              <label key={p} className="text-sm flex items-center gap-1 text-ink">
                <input
                  type="checkbox"
                  checked={(form.target_cloud_preferences || []).includes(p)}
                  data-testid={`program-pref-${p}`}
                  onChange={(e) =>
                    set(
                      "target_cloud_preferences",
                      e.target.checked
                        ? [...(form.target_cloud_preferences || []), p]
                        : (form.target_cloud_preferences || []).filter((x: string) => x !== p),
                    )
                  }
                />
                {p.toUpperCase()}
              </label>
            ))}
          </div>
        </div>
        <div className="md:col-span-2 space-y-1">
          <Label>Description</Label>
          <Textarea
            value={form.description || ""}
            onChange={(e) => set("description", e.target.value)}
            testId="program-description-input"
          />
        </div>
      </div>
      <p className="text-xs text-ink-muted">
        Detailed provider priority, platform order and hard restrictions are configured per program
        in the Cloud Policy Center.
      </p>
    </Modal>
  );
}

export function ProgramsView() {
  const { programs, refreshPrograms, can, setProgramId } = useAssessmentContext();
  const [editing, setEditing] = useState<MigrationProgram | null | "new">(null);

  return (
    <div>
      <PageHeader
        title="Migration programs"
        subtitle="Each program isolates its applications, documents, policies and assessments. Users only see programs they are assigned to."
        actions={
          can("program.create") ? (
            <Button onClick={() => setEditing("new")} testId="create-program-button">
              <Plus className="h-4 w-4" />
              New program
            </Button>
          ) : null
        }
      />
      {programs.length === 0 ? (
        <Empty
          title="No programs available"
          hint="Ask a Migration Lead or Platform Administrator to grant you program access."
        />
      ) : (
        <DataTable
          testId="programs-table"
          rows={programs}
          columns={[
            {
              key: "program_code",
              label: "ID",
              render: (p) => <span className="font-mono text-xs">{p.program_code}</span>,
            },
            {
              key: "name",
              label: "Program",
              render: (p) => (
                <div>
                  <p className="font-medium text-ink">{p.name}</p>
                  <p className="text-xs text-ink-muted">{p.organization}</p>
                </div>
              ),
            },
            { key: "business_unit", label: "Business unit" },
            {
              key: "prefs",
              label: "Cloud preferences",
              render: (p) => (
                <div className="flex gap-1">
                  {(p.target_cloud_preferences || []).map((c) => (
                    <Badge key={c} tone="primary">
                      {c.toUpperCase()}
                    </Badge>
                  ))}
                </div>
              ),
            },
            { key: "application_count", label: "Applications", right: true },
            {
              key: "status",
              label: "Status",
              render: (p) => (
                <div className="flex gap-1">
                  <Badge tone="success">{p.status}</Badge>
                  {p.synthetic && <Synthetic />}
                </div>
              ),
            },
            {
              key: "a",
              label: "",
              render: (p) => (
                <div className="flex gap-2 justify-end">
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => setProgramId(p.id)}
                    testId={`select-program-${p.program_code}`}
                  >
                    Select
                  </Button>
                  {can("program.edit") && (
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => setEditing(p)}
                      testId={`edit-program-${p.program_code}`}
                    >
                      <Pencil className="h-3.5 w-3.5" />
                    </Button>
                  )}
                </div>
              ),
            },
          ]}
        />
      )}
      {editing && (
        <ProgramDialog
          onClose={() => setEditing(null)}
          initial={editing === "new" ? null : editing}
          onSaved={refreshPrograms}
        />
      )}
    </div>
  );
}
