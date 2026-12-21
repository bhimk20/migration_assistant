import { useState } from "react";
import { Pencil, Plus, Trash2 } from "lucide-react";

import { assessmentDelete, assessmentPost, assessmentPut } from "../api";
import { useAssessmentContext, useAssessmentFetch } from "../hooks/useAssessmentContext";
import { show, SOURCE_LABEL } from "../lib/labels";
import type { AssessmentApplication, InventoryRecord, QuestionnaireTemplate } from "../types";
import { Badge, Button, DataTable, Label, Loading, Modal, StatusBadge } from "./common";
import { EvidencePopover, FieldInput } from "./Questionnaire";

const SUMMARY: Record<string, number> = { infrastructure: 7, database: 6, network: 7 };

function RecordDialog({
  app,
  template,
  record,
  onClose,
  onSaved,
}: {
  app: AssessmentApplication;
  template: QuestionnaireTemplate;
  record: InventoryRecord | null;
  onClose: () => void;
  onSaved: () => void;
}) {
  const { notify } = useAssessmentContext();
  const [vals, setVals] = useState<Record<string, any>>(
    record
      ? Object.fromEntries(template.questions.map((q) => [q.key, record[q.key] ?? ""]))
      : {},
  );
  const [validated, setValidated] = useState(record?.validation_status === "validated");
  const [busy, setBusy] = useState(false);

  const save = async () => {
    setBusy(true);
    try {
      const body = { values: vals, validation_status: validated ? "validated" : "unvalidated" };
      if (record) {
        await assessmentPut(`/applications/${app.id}/records/${template.key}/${record.id}`, body);
      } else {
        await assessmentPost(`/applications/${app.id}/records/${template.key}`, body);
      }
      notify("Record saved");
      onSaved();
      onClose();
    } catch (e) {
      notify(e instanceof Error ? e.message : "Failed to save record", "error");
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal
      title={`${record ? "Edit" : "Add"} ${template.name.toLowerCase()} record`}
      maxWidth="max-w-4xl"
      testId={`${template.key}-record-dialog`}
      onClose={onClose}
      footer={
        <>
          <Button variant="outline" onClick={onClose}>
            Cancel
          </Button>
          <Button onClick={() => void save()} disabled={busy} testId="record-save-button">
            {busy ? "Saving…" : "Save"}
          </Button>
        </>
      }
    >
      <div className="grid md:grid-cols-3 gap-3">
        {template.questions.map((q) => (
          <div key={q.key} className="space-y-1">
            <Label>
              {q.label}
              {q.required && " *"}
            </Label>
            <FieldInput
              q={q}
              value={vals[q.key]}
              onChange={(v) => setVals({ ...vals, [q.key]: v })}
              testId={`record-${q.key}-input`}
            />
          </div>
        ))}
      </div>
      {record && (
        <label className="text-sm flex items-center gap-2 text-ink">
          <input
            type="checkbox"
            checked={validated}
            onChange={(e) => setValidated(e.target.checked)}
            data-testid="record-validated-checkbox"
          />
          Mark as validated
        </label>
      )}
    </Modal>
  );
}

export function RecordsTable({
  app,
  template,
  onChanged,
}: {
  app: AssessmentApplication;
  template: QuestionnaireTemplate;
  onChanged?: () => void;
}) {
  const { can, notify } = useAssessmentContext();
  const { data, loading, reload } = useAssessmentFetch<InventoryRecord[]>(
    `/applications/${app.id}/records/${template.key}`,
  );
  const [editing, setEditing] = useState<InventoryRecord | null | "new">(null);

  const refresh = () => {
    reload();
    onChanged?.();
  };

  const del = async (r: InventoryRecord) => {
    if (!window.confirm("Delete this record? The deletion is recorded in the audit log.")) return;
    try {
      await assessmentDelete(`/applications/${app.id}/records/${template.key}/${r.id}`);
      refresh();
    } catch (e) {
      notify(e instanceof Error ? e.message : "Delete failed", "error");
    }
  };

  if (loading) return <Loading />;
  const cols = template.questions
    .slice(0, SUMMARY[template.key] || 6)
    .map((q) => ({ key: q.key, label: q.label, render: (r: InventoryRecord) => show(r[q.key]) }));

  return (
    <div className="space-y-3">
      {can("record.edit") && (
        <Button
          size="sm"
          onClick={() => setEditing("new")}
          testId={`add-${template.key}-record`}
        >
          <Plus className="h-4 w-4" />
          Add record
        </Button>
      )}
      <DataTable
        testId={`${template.key}-records-table`}
        rows={data ?? []}
        empty={`No ${template.name.toLowerCase()} records. Missing records are treated as unknown, not absent.`}
        columns={[
          ...cols,
          {
            key: "src",
            label: "Source",
            render: (r) => (
              <Badge tone={r.source_type === "extracted" ? "info" : "neutral"}>
                {SOURCE_LABEL[r.source_type || ""] || r.source_type}
              </Badge>
            ),
          },
          {
            key: "val",
            label: "Validation",
            render: (r) => <StatusBadge status={r.validation_status} />,
          },
          {
            key: "ev",
            label: "Evidence",
            render: (r) => (
              <EvidencePopover evidence={r.evidence as Array<Record<string, any>> | undefined} />
            ),
          },
          {
            key: "act",
            label: "",
            render: (r) =>
              can("record.edit") ? (
                <div className="flex gap-1">
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => setEditing(r)}
                    testId={`edit-record-${r.id}`}
                  >
                    <Pencil className="h-3.5 w-3.5" />
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => void del(r)}
                    testId={`delete-record-${r.id}`}
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </Button>
                </div>
              ) : null,
          },
        ]}
      />
      {editing && (
        <RecordDialog
          app={app}
          template={template}
          record={editing === "new" ? null : editing}
          onClose={() => setEditing(null)}
          onSaved={refresh}
        />
      )}
    </div>
  );
}
