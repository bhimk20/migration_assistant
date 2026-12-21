import { useState } from "react";
import { Plus, Search } from "lucide-react";

import { assessmentPost } from "../api";
import { useAssessmentContext, useAssessmentFetch } from "../hooks/useAssessmentContext";
import type { AssessmentApplication } from "../types";
import {
  Badge,
  Button,
  CloudBadge,
  DataTable,
  DispositionBadge,
  Input,
  Label,
  Loading,
  Modal,
  NativeSelect,
  PageHeader,
  StatusBadge,
  Synthetic,
  Textarea,
} from "../components/common";

function OnboardDialog({
  onClose,
  programId,
  onSaved,
}: {
  onClose: () => void;
  programId: string;
  onSaved: (app: AssessmentApplication) => void;
}) {
  const { notify } = useAssessmentContext();
  const [f, setF] = useState({
    name: "",
    app_code: "",
    business_unit: "",
    owner: "",
    criticality: "",
    current_hosting: "On-premises",
    description: "",
  });
  const [busy, setBusy] = useState(false);

  const save = async () => {
    setBusy(true);
    try {
      const app = await assessmentPost<AssessmentApplication>("/applications", {
        ...f,
        program_id: programId,
      });
      notify("Application onboarded");
      onSaved(app);
    } catch (e) {
      notify(e instanceof Error ? e.message : "Failed to onboard application", "error");
    } finally {
      setBusy(false);
    }
  };

  const inp = (k: keyof typeof f, label: string) => (
    <div className="space-y-1">
      <Label>{label}</Label>
      <Input
        value={f[k]}
        onChange={(e) => setF({ ...f, [k]: e.target.value })}
        testId={`onboard-${k}-input`}
      />
    </div>
  );

  return (
    <Modal
      title="Onboard application"
      maxWidth="max-w-2xl"
      testId="onboard-dialog"
      onClose={onClose}
      footer={
        <>
          <Button variant="outline" onClick={onClose}>
            Cancel
          </Button>
          <Button onClick={() => void save()} disabled={busy || !programId} testId="onboard-save-button">
            {busy ? "Saving…" : "Onboard"}
          </Button>
        </>
      }
    >
      <div className="grid md:grid-cols-2 gap-3">
        {inp("name", "Application name")}
        {inp("app_code", "Application ID (unique in program)")}
        {inp("business_unit", "Business unit")}
        {inp("owner", "Application owner")}
        <div className="space-y-1">
          <Label>Business criticality</Label>
          <NativeSelect
            testId="onboard-criticality"
            value={f.criticality}
            onChange={(v) => setF({ ...f, criticality: v })}
            placeholder="Select"
            options={["Critical", "High", "Medium", "Low"]}
            className="w-full"
          />
        </div>
        <div className="space-y-1">
          <Label>Current hosting</Label>
          <NativeSelect
            testId="onboard-hosting"
            value={f.current_hosting}
            onChange={(v) => setF({ ...f, current_hosting: v })}
            options={["On-premises", "Azure", "AWS", "GCP"]}
            className="w-full"
          />
        </div>
        <div className="md:col-span-2 space-y-1">
          <Label>Description</Label>
          <Textarea
            value={f.description}
            onChange={(e) => setF({ ...f, description: e.target.value })}
            testId="onboard-description-input"
          />
        </div>
      </div>
    </Modal>
  );
}

export function PortfolioView() {
  const { programId, programs, can, openAppDetail } = useAssessmentContext();
  const program = programs.find((p) => p.id === programId);
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [open, setOpen] = useState(false);

  const { data, loading } = useAssessmentFetch<AssessmentApplication[]>(
    programId ? "/applications" : null,
    { program_id: programId, q: q || undefined, status: status || undefined },
  );

  return (
    <div>
      <PageHeader
        title="Application portfolio"
        subtitle={program ? program.name : "Select a program"}
        actions={
          can("app.create") ? (
            <Button
              onClick={() => setOpen(true)}
              disabled={!programId}
              testId="onboard-app-button"
            >
              <Plus className="h-4 w-4" />
              Onboard application
            </Button>
          ) : null
        }
      />
      <div className="flex flex-wrap gap-2 mb-4">
        <div className="relative">
          <Search className="h-4 w-4 absolute left-2.5 top-2.5 text-ink-muted" />
          <Input
            className="pl-8 w-64"
            placeholder="Search name or ID"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            testId="portfolio-search-input"
          />
        </div>
        <NativeSelect
          testId="portfolio-status-filter"
          value={status}
          onChange={setStatus}
          placeholder="All statuses"
          options={[
            "Draft",
            "Data Collection",
            "Needs Information",
            "Ready for Assessment",
            "Architect Review Required",
            "Reviewed",
          ]}
        />
      </div>
      {loading ? (
        <Loading />
      ) : (
        <DataTable
          testId="portfolio-table"
          rows={data ?? []}
          onRowClick={(a) => openAppDetail(a.id)}
          empty="No applications in this program yet"
          columns={[
            {
              key: "app_code",
              label: "ID",
              render: (a) => <span className="font-mono text-xs">{a.app_code}</span>,
            },
            {
              key: "name",
              label: "Application",
              render: (a) => (
                <div className="flex items-center gap-2">
                  <span
                    className="font-medium text-cobalt"
                    data-testid={`portfolio-app-${a.app_code}`}
                  >
                    {a.name}
                  </span>
                  {a.synthetic && <Synthetic />}
                </div>
              ),
            },
            { key: "business_unit", label: "Business unit" },
            {
              key: "criticality",
              label: "Criticality",
              render: (a) =>
                a.criticality ? (
                  <Badge
                    tone={
                      a.criticality === "Critical"
                        ? "error"
                        : a.criticality === "High"
                          ? "warning"
                          : "neutral"
                    }
                  >
                    {a.criticality}
                  </Badge>
                ) : (
                  "—"
                ),
            },
            { key: "technology", label: "Technology" },
            { key: "current_hosting", label: "Hosting" },
            {
              key: "completeness_pct",
              label: "Complete",
              right: true,
              render: (a) => `${a.completeness_pct ?? 0}%`,
            },
            { key: "status", label: "Status", render: (a) => <StatusBadge status={a.status} /> },
            {
              key: "disposition",
              label: "AI disposition",
              render: (a) => <DispositionBadge value={a.disposition} />,
            },
            {
              key: "human_disposition",
              label: "Architect decision",
              render: (a) => <DispositionBadge value={a.human_disposition} />,
            },
            {
              key: "target_cloud",
              label: "Target cloud",
              render: (a) => <CloudBadge value={a.target_cloud} />,
            },
          ]}
        />
      )}
      {open && (
        <OnboardDialog
          programId={programId}
          onClose={() => setOpen(false)}
          onSaved={(a) => {
            setOpen(false);
            openAppDetail(a.id);
          }}
        />
      )}
    </div>
  );
}
