import { useRef, useState } from "react";
import { Download, Plus, Trash2, Upload } from "lucide-react";

import { assessmentDownload, assessmentPost, assessmentUpload } from "../api";
import { useAssessmentContext, useAssessmentFetch } from "../hooks/useAssessmentContext";
import { fmtDate } from "../lib/labels";
import type { AnswerRecord, AssessmentApplication, QuestionDef, QuestionnaireTemplate } from "../types";
import { AppPicker } from "../components/AppPicker";
import {
  Badge,
  Button,
  DataTable,
  Input,
  Loading,
  NativeSelect,
  PageHeader,
  Panel,
  StatusBadge,
  TabBar,
} from "../components/common";
import { QuestionnaireForm } from "../components/Questionnaire";
import { RecordsTable } from "../components/RecordsTable";

const TYPES = ["text", "longtext", "single", "multi", "yesno", "numeric", "date", "url", "file", "na", "tbc"];

function Answering({ tpls }: { tpls: QuestionnaireTemplate[] }) {
  const [appId, setAppId] = useState("");
  const [tkey, setTkey] = useState("general");
  const { data: app } = useAssessmentFetch<AssessmentApplication>(
    appId ? `/applications/${appId}` : null,
  );
  const { data: answers, reload } = useAssessmentFetch<AnswerRecord[]>(
    appId ? `/applications/${appId}/answers` : null,
  );
  const tpl = tpls.find((t) => t.key === tkey) ?? tpls[0];

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-2">
        <AppPicker value={appId} onChange={setAppId} testId="q-app-picker" />
        <NativeSelect
          testId="q-template-select"
          value={tkey}
          onChange={setTkey}
          options={tpls.map((t) => ({ value: t.key, label: t.name }))}
        />
      </div>
      {!app || !tpl ? (
        <p className="text-sm text-ink-muted">Select an application to answer its questionnaires.</p>
      ) : (
        <Panel title={`${tpl.name} — ${app.name}`}>
          {tpl.mode === "answers" ? (
            <QuestionnaireForm app={app} template={tpl} answers={answers ?? []} onSaved={reload} />
          ) : (
            <RecordsTable app={app} template={tpl} />
          )}
        </Panel>
      )}
    </div>
  );
}

function Requests() {
  const { can, notify } = useAssessmentContext();
  const { data, reload } = useAssessmentFetch<Array<any>>("/info-requests");

  const respond = async (r: any) => {
    const response = window.prompt("Response / note for the requester");
    if (response === null) return;
    try {
      await assessmentPost(`/info-requests/${r.id}/resolve`, { response });
      notify("Response recorded");
      reload();
    } catch (e) {
      notify(e instanceof Error ? e.message : "Failed to respond", "error");
    }
  };

  return (
    <DataTable
      testId="info-requests-table"
      rows={data ?? []}
      empty="No missing-information requests"
      columns={[
        { key: "app_name", label: "Application" },
        {
          key: "fields",
          label: "Requested fields",
          render: (r) => <span className="text-xs">{r.fields.join(", ")}</span>,
        },
        { key: "message", label: "Message" },
        { key: "status", label: "Status", render: (r) => <StatusBadge status={r.status} /> },
        {
          key: "created",
          label: "Requested",
          render: (r) => (
            <span className="text-xs">
              {fmtDate(r.created_at)} · {r.created_by}
            </span>
          ),
        },
        {
          key: "a",
          label: "",
          render: (r) =>
            can("answer.edit") && r.status === "Open" ? (
              <Button
                size="sm"
                variant="outline"
                onClick={() => void respond(r)}
                testId={`respond-request-${r.id}`}
              >
                Respond
              </Button>
            ) : null,
        },
      ]}
    />
  );
}

function TemplateManager({
  tpls,
  reload,
}: {
  tpls: QuestionnaireTemplate[];
  reload: () => void;
}) {
  const { can, notify } = useAssessmentContext();
  const [tkey, setTkey] = useState("general");
  const tpl = tpls.find((t) => t.key === tkey) ?? tpls[0];
  const [draft, setDraft] = useState<QuestionDef[] | null>(null);
  const { data: versions, reload: reloadV } = useAssessmentFetch<Array<any>>(
    `/questionnaire-templates/${tkey}/versions`,
  );
  const fileRef = useRef<HTMLInputElement>(null);

  if (!tpl) return null;
  const qs = draft ?? tpl.questions;
  const upd = (i: number, k: keyof QuestionDef, v: any) =>
    setDraft(qs.map((q, j) => (j === i ? { ...q, [k]: v } : q)));

  const save = async () => {
    try {
      const r = await assessmentPost<any>(`/questionnaire-templates/${tkey}/versions`, {
        questions: qs,
        notes: "Edited in template manager",
      });
      notify(`Version ${r.version} published`);
      setDraft(null);
      reload();
      reloadV();
    } catch (e) {
      notify(e instanceof Error ? e.message : "Failed to publish version", "error");
    }
  };

  const imp = async (f: File | undefined) => {
    if (!f) return;
    const fd = new FormData();
    fd.append("file", f);
    try {
      const r = await assessmentUpload<any>(`/questionnaire-templates/${tkey}/import`, fd);
      notify(`Imported as version ${r.version}`);
      reload();
      reloadV();
    } catch (e) {
      notify(e instanceof Error ? e.message : "Import failed", "error");
    }
  };

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-2 items-center">
        <NativeSelect
          testId="tm-template-select"
          value={tkey}
          onChange={(v) => {
            setTkey(v);
            setDraft(null);
          }}
          options={tpls.map((t) => ({ value: t.key, label: t.name }))}
        />
        <Badge tone="primary">v{tpl.current_version}</Badge>
        <Button
          size="sm"
          variant="outline"
          onClick={() =>
            void assessmentDownload(
              `/questionnaire-templates/${tkey}/export`,
              `${tkey}_template.xlsx`,
            )
          }
          testId="export-template-button"
        >
          <Download className="h-3.5 w-3.5" />
          Export Excel
        </Button>
        {can("template.manage") && (
          <>
            <Button
              size="sm"
              variant="outline"
              onClick={() => fileRef.current?.click()}
              testId="import-template-button"
            >
              <Upload className="h-3.5 w-3.5" />
              Import Excel
            </Button>
            <input
              ref={fileRef}
              type="file"
              accept=".xlsx"
              className="hidden"
              onChange={(e) => {
                void imp(e.target.files?.[0]);
                e.target.value = "";
              }}
              data-testid="import-template-input"
            />
            <Button
              size="sm"
              variant="outline"
              onClick={() =>
                setDraft([
                  ...qs,
                  {
                    key: "new_question",
                    label: "New question",
                    type: "text",
                    required: false,
                    options: [],
                    aliases: [],
                  },
                ])
              }
              testId="add-question-button"
            >
              <Plus className="h-3.5 w-3.5" />
              Add question
            </Button>
            <Button
              size="sm"
              disabled={!draft}
              onClick={() => void save()}
              testId="publish-version-button"
            >
              Publish new version
            </Button>
          </>
        )}
      </div>
      <DataTable
        testId="template-questions-table"
        rows={qs.map((q, i) => ({ ...q, i }))}
        rowKey={(q) => q.i}
        columns={[
          {
            key: "key",
            label: "Question ID",
            render: (q) =>
              can("template.manage") ? (
                <Input
                  className="h-8 font-mono text-xs"
                  value={q.key}
                  onChange={(e) => upd(q.i, "key", e.target.value)}
                />
              ) : (
                <span className="font-mono text-xs">{q.key}</span>
              ),
          },
          {
            key: "label",
            label: "Question",
            render: (q) =>
              can("template.manage") ? (
                <Input
                  className="h-8"
                  value={q.label}
                  onChange={(e) => upd(q.i, "label", e.target.value)}
                />
              ) : (
                q.label
              ),
          },
          {
            key: "type",
            label: "Input type",
            render: (q) =>
              can("template.manage") ? (
                <NativeSelect
                  value={q.type}
                  onChange={(v) => upd(q.i, "type", v)}
                  options={TYPES}
                />
              ) : (
                q.type
              ),
          },
          {
            key: "required",
            label: "Required",
            render: (q) => (
              <input
                type="checkbox"
                disabled={!can("template.manage")}
                checked={Boolean(q.required)}
                onChange={(e) => upd(q.i, "required", e.target.checked)}
              />
            ),
          },
          {
            key: "options",
            label: "Options (;)",
            render: (q) =>
              can("template.manage") && ["single", "multi"].includes(q.type) ? (
                <Input
                  className="h-8 text-xs"
                  value={(q.options ?? []).join("; ")}
                  onChange={(e) =>
                    upd(
                      q.i,
                      "options",
                      e.target.value
                        .split(";")
                        .map((x) => x.trim())
                        .filter(Boolean),
                    )
                  }
                />
              ) : (
                <span className="text-xs">{(q.options ?? []).join(", ")}</span>
              ),
          },
          {
            key: "del",
            label: "",
            render: (q) =>
              can("template.manage") ? (
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => setDraft(qs.filter((_, j) => j !== q.i))}
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </Button>
              ) : null,
          },
        ]}
      />
      <Panel title="Version history">
        <DataTable
          rows={versions ?? []}
          rowKey={(v) => v.version}
          columns={[
            { key: "version", label: "Version" },
            { key: "questions", label: "Questions", render: (v) => v.questions.length },
            { key: "notes", label: "Notes" },
            { key: "created_by", label: "By" },
            { key: "created_at", label: "At", render: (v) => fmtDate(v.created_at) },
          ]}
        />
      </Panel>
    </div>
  );
}

export function QuestionnairesView() {
  const { data: tpls, reload } = useAssessmentFetch<QuestionnaireTemplate[]>(
    "/questionnaire-templates",
  );
  const [tab, setTab] = useState("answer");
  if (!tpls) return <Loading />;

  return (
    <div>
      <PageHeader
        title="Questionnaires"
        subtitle="Seven version-controlled standard questionnaires. Answers can be partial — incomplete information is highlighted and tracked, never assumed."
      />
      <TabBar
        value={tab}
        onChange={setTab}
        testIdPrefix="q-tab"
        tabs={[
          { id: "answer", label: "Answer questionnaires" },
          { id: "requests", label: "Missing information requests" },
          { id: "templates", label: "Templates" },
        ]}
      />
      {tab === "answer" && <Answering tpls={tpls} />}
      {tab === "requests" && <Requests />}
      {tab === "templates" && <TemplateManager tpls={tpls} reload={reload} />}
    </div>
  );
}
