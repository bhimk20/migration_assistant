import { useState } from "react";
import { ArrowLeft, Play, Send } from "lucide-react";

import { assessmentPost } from "../api";
import { useAssessmentContext, useAssessmentFetch } from "../hooks/useAssessmentContext";
import { fmtDate, PROVIDER } from "../lib/labels";
import { useAssessmentStore } from "../store/assessmentStore";
import type { AnswerRecord, AssessmentApplication, AssessmentRun, QuestionnaireTemplate } from "../types";
import {
  Badge,
  Button,
  DataTable,
  DispositionBadge,
  KV,
  Loading,
  NativeSelect,
  PageHeader,
  Panel,
  StatusBadge,
  Synthetic,
  TabBar,
  Textarea,
} from "../components/common";
import { DependencyGraph, DependencyList } from "../components/Dependencies";
import { DocumentsTable, ExtractionReview, UploadZone } from "../components/Documents";
import { QuestionnaireForm } from "../components/Questionnaire";
import { RecordsTable } from "../components/RecordsTable";

function Readiness({ app, reloadKey }: { app: AssessmentApplication; reloadKey: number }) {
  const { can, notify } = useAssessmentContext();
  const { data } = useAssessmentFetch<any>(`/applications/${app.id}/readiness`, { _k: reloadKey });
  const { data: reqs, reload } = useAssessmentFetch<Array<any>>("/info-requests", {
    app_id: app.id,
    _k: reloadKey,
  });
  const { data: users } = useAssessmentFetch<Array<any>>("/users");
  const [msg, setMsg] = useState(
    "Please provide the missing mandatory information listed for this application.",
  );
  const [assignee, setAssignee] = useState("");
  if (!data) return <Loading />;

  const requestInfo = async () => {
    try {
      await assessmentPost(`/applications/${app.id}/info-requests`, {
        fields: data.missing_mandatory.map((m: any) => m.field),
        message: msg,
        assignee_id: assignee || null,
      });
      notify("Information request sent to SME queue");
      reload();
    } catch (e) {
      notify(e instanceof Error ? e.message : "Failed to send request", "error");
    }
  };

  return (
    <div className="grid lg:grid-cols-2 gap-4">
      <Panel title="Assessment completeness" testId="readiness-panel">
        <div className="flex items-center gap-3 mb-3">
          <div className="h-2 flex-1 rounded-full bg-surface-subtle overflow-hidden">
            <div className="h-full bg-cobalt" style={{ width: `${data.completeness_pct}%` }} />
          </div>
          <span className="tabular-nums font-semibold text-ink">{data.completeness_pct}%</span>
        </div>
        <p className="text-xs text-ink-muted mb-2">
          {data.required_answered}/{data.required_total} required answers ·{" "}
          {data.unvalidated_answers} unvalidated · {data.conflicts.length} conflicts
        </p>
        <p className="text-sm font-medium text-ink mb-1">
          Missing mandatory ({data.missing_mandatory.length})
        </p>
        <ul className="text-sm list-disc ml-5 text-ink-secondary" data-testid="missing-mandatory-list">
          {data.missing_mandatory.map((m: any) => (
            <li key={m.field}>
              {m.label} <span className="text-xs text-ink-muted">({m.template_key})</span>
            </li>
          ))}
        </ul>
        {data.conflicts.length > 0 && (
          <>
            <p className="text-sm font-medium mt-3 mb-1 text-crimson">Contradictory values</p>
            <ul className="text-sm list-disc ml-5" data-testid="conflict-list">
              {data.conflicts.map((c: any, i: number) => (
                <li key={i}>
                  {c.label}: “{String(c.existing_value)}” vs “{String(c.extracted_value)}” (
                  {c.document})
                </li>
              ))}
            </ul>
          </>
        )}
      </Panel>
      <Panel title="Missing information requests" testId="info-requests-panel">
        {can("info_request.create") && data.missing_mandatory.length > 0 && (
          <div className="space-y-2 mb-4">
            <Textarea value={msg} onChange={(e) => setMsg(e.target.value)} testId="info-request-message" />
            <div className="flex gap-2">
              <NativeSelect
                testId="info-request-assignee"
                value={assignee}
                onChange={setAssignee}
                placeholder="Any SME in program"
                options={(users ?? [])
                  .filter((u) => u.role === "app_sme")
                  .map((u) => ({ value: u.id, label: u.email }))}
              />
              <Button onClick={() => void requestInfo()} testId="send-info-request">
                <Send className="h-4 w-4" />
                Request from SME
              </Button>
            </div>
          </div>
        )}
        <DataTable
          rows={reqs ?? []}
          empty="No requests"
          columns={[
            {
              key: "fields",
              label: "Fields",
              render: (r) => <span className="text-xs">{r.fields.join(", ")}</span>,
            },
            { key: "status", label: "Status", render: (r) => <StatusBadge status={r.status} /> },
            {
              key: "created_at",
              label: "Requested",
              render: (r) => (
                <span className="text-xs">
                  {fmtDate(r.created_at)} · {r.created_by}
                </span>
              ),
            },
            { key: "response", label: "Response" },
          ]}
        />
      </Panel>
    </div>
  );
}

function Assessments({ app, onRan }: { app: AssessmentApplication; onRan: () => void }) {
  const { can, notify, openAssessmentDetail } = useAssessmentContext();
  const { data, reload } = useAssessmentFetch<AssessmentRun[]>(
    `/applications/${app.id}/assessments`,
  );
  const [busy, setBusy] = useState(false);

  const run = async () => {
    setBusy(true);
    try {
      const r = await assessmentPost<AssessmentRun>(`/applications/${app.id}/assessments`);
      notify(`Assessment v${r.version} completed`);
      reload();
      onRan();
      openAssessmentDetail(r.id);
    } catch (e) {
      notify(e instanceof Error ? e.message : "Assessment failed", "error");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-3">
      {can("assessment.run") && (
        <Button onClick={() => void run()} disabled={busy} testId="run-assessment-button">
          <Play className="h-4 w-4" />
          {busy ? "Running agents…" : "Run assessment (new version)"}
        </Button>
      )}
      <DataTable
        testId="assessment-versions-table"
        rows={data ?? []}
        onRowClick={(r) => openAssessmentDetail(r.id)}
        empty="No assessments yet"
        columns={[
          { key: "version", label: "Version", render: (r) => <span className="font-semibold">v{r.version}</span> },
          { key: "status", label: "Status", render: (r) => <StatusBadge status={r.status} /> },
          {
            key: "d",
            label: "AI disposition",
            render: (r) => <DispositionBadge value={r.agents?.disposition?.primary} />,
          },
          {
            key: "h",
            label: "Architect decision",
            render: (r) => <DispositionBadge value={r.human_decision?.disposition} />,
          },
          { key: "c", label: "Cloud", render: (r) => PROVIDER[r.agents?.cloud?.preferred] || "—" },
          { key: "p", label: "Platform", render: (r) => r.agents?.platform?.selected?.service || "—" },
          {
            key: "completeness_pct",
            label: "Complete",
            right: true,
            render: (r) => `${r.completeness_pct}%`,
          },
          {
            key: "created_at",
            label: "Run",
            render: (r) => (
              <span className="text-xs">
                {fmtDate(r.created_at)} · {r.created_by}
              </span>
            ),
          },
        ]}
      />
      <p className="text-xs text-ink-muted">
        Previous versions are retained as Superseded and never deleted.
      </p>
    </div>
  );
}

export function AppDetailView() {
  const id = useAssessmentStore((s) => s.selectedAppId);
  const { can, setActiveSection } = useAssessmentContext();
  const { data: app, reload, error } = useAssessmentFetch<AssessmentApplication>(
    id ? `/applications/${id}` : null,
  );
  const { data: tpls } = useAssessmentFetch<QuestionnaireTemplate[]>("/questionnaire-templates");
  const { data: answers, reload: reloadAnswers } = useAssessmentFetch<AnswerRecord[]>(
    id ? `/applications/${id}/answers` : null,
  );
  const { data: history } = useAssessmentFetch<Array<any>>(
    id ? `/applications/${id}/history` : null,
  );
  const [tab, setTab] = useState("overview");
  const [tkey, setTkey] = useState("general");
  const [k, setK] = useState(0);

  if (error) return <p className="text-sm text-crimson" data-testid="app-error">{error}</p>;
  if (!app || !tpls) return <Loading />;

  const bump = () => {
    setK((x) => x + 1);
    reload();
    reloadAnswers();
  };
  const tpl = tpls.find((t) => t.key === tkey) ?? tpls[0];
  const infraTpl = tpls.find((t) => t.key === "infrastructure");

  return (
    <div>
      <button
        type="button"
        onClick={() => setActiveSection("portfolio")}
        className="text-xs text-ink-muted flex items-center gap-1 mb-2 hover:text-ink"
      >
        <ArrowLeft className="h-3 w-3" />
        Portfolio
      </button>
      <PageHeader
        title={
          <span className="flex items-center gap-2 flex-wrap">
            {app.name} <span className="font-mono text-sm text-ink-muted">{app.app_code}</span>
            {app.synthetic && <Synthetic />}
          </span>
        }
        subtitle={app.description}
        actions={
          <div className="flex gap-2 items-center">
            <StatusBadge status={app.status} testId="app-status" />
            <DispositionBadge value={app.disposition} />
            {app.data_changed_since_assessment && (
              <Badge tone="warning" testId="data-changed-badge">
                Data changed since last assessment
              </Badge>
            )}
          </div>
        }
      />
      <TabBar
        value={tab}
        onChange={setTab}
        testIdPrefix="app-tab"
        tabs={[
          { id: "overview", label: "Overview" },
          { id: "questionnaires", label: "Questionnaires" },
          { id: "documents", label: "Documents & evidence" },
          { id: "infrastructure", label: "Infrastructure" },
          { id: "dependencies", label: "Dependencies" },
          { id: "assessments", label: "Assessments" },
          { id: "history", label: "Audit history" },
        ]}
      />
      {tab === "overview" && (
        <div className="space-y-4">
          <Panel title="Application">
            <KV
              items={[
                ["Business unit", app.business_unit],
                ["Owner", app.owner],
                ["Criticality", app.criticality],
                ["Technology", app.technology],
                ["Current hosting", app.current_hosting],
                ["Dependencies", app.dependency_count],
                ["Target cloud (AI)", PROVIDER[app.target_cloud || ""] || "—"],
                ["Target platform (AI)", app.target_platform || "—"],
                ["Architect decision", app.human_disposition || "—"],
                ["Lifecycle stage", app.lifecycle_stage],
              ]}
            />
          </Panel>
          <Readiness app={app} reloadKey={k} />
        </div>
      )}
      {tab === "questionnaires" && tpl && (
        <div>
          <div className="flex gap-2 items-center mb-3">
            <NativeSelect
              testId="template-select"
              value={tkey}
              onChange={setTkey}
              options={tpls.map((t) => ({ value: t.key, label: t.name }))}
            />
          </div>
          <Panel title={tpl.name}>
            {tpl.mode === "answers" ? (
              <QuestionnaireForm app={app} template={tpl} answers={answers ?? []} onSaved={bump} />
            ) : (
              <RecordsTable app={app} template={tpl} onChanged={bump} />
            )}
          </Panel>
        </div>
      )}
      {tab === "documents" && (
        <div className="space-y-4">
          {can("doc.upload") && (
            <Panel title="Upload documentation">
              <UploadZone programId={app.program_id} appId={app.id} onDone={bump} />
            </Panel>
          )}
          <Panel title="Source documents">
            <DocumentsTable params={{ app_id: app.id }} reloadKey={k} />
          </Panel>
          <Panel title="Extracted values — human validation & conflict resolution">
            <ExtractionReview params={{ app_id: app.id }} reloadKey={k} onChanged={bump} />
          </Panel>
        </div>
      )}
      {tab === "infrastructure" && infraTpl && (
        <Panel title="Servers hosting this application">
          <RecordsTable app={app} template={infraTpl} onChanged={bump} />
        </Panel>
      )}
      {tab === "dependencies" && (
        <div className="space-y-4">
          <Panel title="Dependencies">
            <DependencyList app={app} onChanged={bump} />
          </Panel>
          <Panel title="Program dependency relationships">
            <DependencyGraph programId={app.program_id} focusId={app.id} />
          </Panel>
        </div>
      )}
      {tab === "assessments" && <Assessments app={app} onRan={bump} />}
      {tab === "history" && (
        <DataTable
          testId="app-history-table"
          rows={history ?? []}
          columns={[
            { key: "at", label: "When", render: (h) => <span className="text-xs">{fmtDate(h.at)}</span> },
            { key: "user_email", label: "User" },
            { key: "action", label: "Action", render: (h) => <span className="font-mono text-xs">{h.action}</span> },
            {
              key: "details",
              label: "Details",
              render: (h) => (
                <span className="text-xs text-ink-muted break-all">
                  {JSON.stringify(h.details).slice(0, 160)}
                </span>
              ),
            },
          ]}
        />
      )}
    </div>
  );
}
