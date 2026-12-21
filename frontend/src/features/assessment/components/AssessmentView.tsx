import { useState } from "react";
import { Download } from "lucide-react";

import { assessmentDownload, assessmentPost } from "../api";
import { useAssessmentContext, useAssessmentFetch } from "../hooks/useAssessmentContext";
import { fmtDate, PROVIDER, show, SOURCE_LABEL } from "../lib/labels";
import type { AssessmentRun } from "../types";
import {
  Badge,
  Button,
  DataTable,
  DispositionBadge,
  Input,
  KV,
  Label,
  Loading,
  NativeSelect,
  Panel,
  StatusBadge,
  TabBar,
  Textarea,
} from "./common";

function EvidenceRefs({ refs = [] }: { refs?: Array<any> }) {
  return (
    <div className="flex flex-wrap gap-1">
      {refs.filter(Boolean).map((r, i) => (
        <span
          key={i}
          title={(r.evidence || [])
            .map((e: any) => `${e.document_name} · ${e.location}`)
            .join("\n")}
          className="text-[11px] bg-canvas border border-border rounded px-1.5 py-0.5 text-ink-secondary"
        >
          {r.label}
          {r.kind === "answer" ? `: ${show(r.value)}` : ""}
          {r.source_type
            ? ` (${SOURCE_LABEL[r.source_type] || r.source_type}${
                r.validation_status === "validated" ? ", validated" : ""
              })`
            : ""}
        </span>
      ))}
    </div>
  );
}

function CriteriaTable({ criteria, testId }: { criteria: Array<any>; testId?: string }) {
  return (
    <DataTable
      testId={testId}
      rows={criteria}
      rowKey={(c) => c.criterion}
      columns={[
        { key: "criterion", label: "Criterion" },
        { key: "status", label: "Status", render: (c) => <StatusBadge status={c.status} /> },
        { key: "evidence", label: "Evidence", render: (c) => <EvidenceRefs refs={c.evidence} /> },
        { key: "note", label: "Note" },
      ]}
    />
  );
}

function Summary({ run }: { run: AssessmentRun }) {
  const a = run.agents;
  const plat = a.platform;
  const h: any = run.human_decision;
  const Card = ({
    label,
    children,
    testId,
  }: {
    label: string;
    children: React.ReactNode;
    testId?: string;
  }) => (
    <div className="bg-surface border border-border rounded-lg p-3" data-testid={testId}>
      <p className="text-xs text-ink-muted mb-1">{label}</p>
      {children}
    </div>
  );
  return (
    <div className="grid grid-cols-2 lg:grid-cols-6 gap-3">
      <Card label="AI disposition" testId="summary-disposition">
        <DispositionBadge value={a.disposition.primary} />
        <p className="text-[11px] text-ink-muted mt-1">
          Alternative: {a.disposition.alternative || "—"}
        </p>
      </Card>
      <Card label="Preferred cloud" testId="summary-cloud">
        <p className="font-semibold text-ink">
          {PROVIDER[a.cloud.preferred] || "None eligible"}
          {a.cloud.indicative_only && (
            <span className="text-[11px] font-normal text-amber-warn"> (indicative only)</span>
          )}
        </p>
        <p className="text-[11px] text-ink-muted">
          Alternative: {PROVIDER[a.cloud.alternative] || "—"}
        </p>
      </Card>
      <Card label="Target platform" testId="summary-platform">
        <p className="font-semibold text-sm text-ink">
          {plat?.selected?.service || "—"}
          {a.disposition.primary === "NEEDS_INFORMATION" && (
            <span className="text-[11px] font-normal text-amber-warn"> (indicative only)</span>
          )}
        </p>
        <p className="text-[11px] text-ink-muted">
          Alternative: {plat?.alternative?.service || "—"}
        </p>
      </Card>
      <Card label="Completeness" testId="summary-completeness">
        <p className="text-xl font-semibold tabular-nums text-ink">{run.completeness_pct}%</p>
      </Card>
      <Card label="Confidence" testId="summary-confidence">
        <StatusBadge status={run.confidence.level} />
        <p className="text-[11px] text-ink-muted mt-1">{(run.confidence as any).basis}</p>
      </Card>
      <Card label="Architect decision" testId="summary-human">
        {h ? (
          <>
            <DispositionBadge value={h.disposition} />
            <p className="text-[11px] text-ink-muted mt-1">
              {PROVIDER[h.cloud] || "—"} · {h.platform || "—"} · {h.by_email}
            </p>
          </>
        ) : (
          <p className="text-xs text-ink-muted">Not recorded</p>
        )}
      </Card>
    </div>
  );
}

function DispositionTab({ d }: { d: any }) {
  return (
    <div className="space-y-4">
      <Panel title="Reasoning">
        <KV
          items={[
            ["Primary", <DispositionBadge key="p" value={d.primary} />],
            ["Alternative", d.alternative || "—"],
            ["Reasoning", d.reasoning],
            ["Technical justification", d.technical_justification],
            ["Business justification", d.business_justification],
            ["Complexity", d.complexity],
            ["Effort category", d.effort_category],
            ["Blockers", show(d.blockers)],
            ["Business considerations", show(d.business_considerations)],
            ["Security considerations", show(d.security_considerations)],
            ["Database considerations", show(d.database_considerations)],
            ["Network considerations", show(d.network_considerations)],
            ["Dependency considerations", show(d.dependency_considerations)],
            ["Prerequisites", show(d.prerequisites)],
            ["Assumptions", show(d.assumptions)],
            ["Required decisions", show(d.required_decisions)],
            ["Open questions", show(d.open_questions)],
          ]}
        />
      </Panel>
      <div className="grid lg:grid-cols-2 gap-4">
        {Object.entries(d.matrix).map(([r, crit]: [string, any]) => (
          <Panel key={r} title={`${r} · score ${d.scores[r]}`} testId={`disposition-matrix-${r}`}>
            <CriteriaTable criteria={crit} />
          </Panel>
        ))}
      </div>
    </div>
  );
}

function CloudTab({ c }: { c: any }) {
  return (
    <div className="space-y-4">
      <Panel title="Recommendation">
        <KV
          items={[
            ["Preferred", PROVIDER[c.preferred] || "None eligible"],
            ["Alternative", PROVIDER[c.alternative] || "—"],
            ["Rationale", show(c.rationale)],
            [
              "Group rule",
              c.group_rule_applied
                ? `${c.group_rule_applied.field} = ${c.group_rule_applied.value} → ${c.group_rule_applied.provider}`
                : "None",
            ],
            ["Constraints", show(c.constraints)],
            ["Validations required", show(c.validations_required)],
            ["Note", c.note || "—"],
          ]}
        />
      </Panel>
      <div className="grid lg:grid-cols-3 gap-4">
        {Object.values(c.providers).map((p: any) => (
          <Panel
            key={p.provider}
            testId={`cloud-card-${p.provider}`}
            title={
              <span className="flex items-center gap-2">
                {p.label}{" "}
                {p.eligible ? (
                  <Badge tone="success">Eligible</Badge>
                ) : (
                  <Badge tone="error">Ineligible</Badge>
                )}
              </span>
            }
            actions={
              <span className="text-xl font-semibold tabular-nums" data-testid={`cloud-score-${p.provider}`}>
                {p.overall_score}
              </span>
            }
          >
            <div className="space-y-3">
              {p.factors.map((f: any) => (
                <div key={f.factor} className="text-sm">
                  <div className="flex justify-between">
                    <span className="font-medium text-ink">{f.factor}</span>
                    <span className="tabular-nums text-ink-secondary">
                      {f.score ?? f.result}
                      {f.weight != null && (
                        <span className="text-[11px] text-ink-muted"> × w{f.weight}</span>
                      )}
                    </span>
                  </div>
                  <ul className="text-xs text-ink-muted list-disc ml-4">
                    {f.detail.map((x: string, i: number) => (
                      <li key={i}>{x}</li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          </Panel>
        ))}
      </div>
      <p className="text-xs text-ink-muted">
        Overall = Σ(weight × factor score) / Σ weights, computed only for providers that pass hard
        policy eligibility. A score is not an approval.
      </p>
    </div>
  );
}

function PlatformTab({ c }: { c: any }) {
  return (
    <div className="space-y-4">
      {Object.values(c.providers).map((p: any) => (
        <Panel
          key={p.provider}
          title={`${p.label} — policy preference order evaluation`}
          testId={`platform-eval-${p.provider}`}
        >
          <DataTable
            rows={p.platform.evaluated}
            rowKey={(e) => e.category}
            columns={[
              { key: "rank", label: "Policy rank", right: true },
              { key: "service", label: "Platform" },
              { key: "category_label", label: "Category" },
              {
                key: "status",
                label: "Technical suitability",
                render: (e) => <StatusBadge status={e.status} />,
              },
              { key: "score", label: "Score", right: true },
              {
                key: "eligible",
                label: "Selected?",
                render: (e) =>
                  p.platform.selected?.category === e.category ? (
                    <Badge tone="success">Selected</Badge>
                  ) : p.platform.alternative?.category === e.category ? (
                    <Badge tone="info">Alternative</Badge>
                  ) : e.eligible ? (
                    "Eligible"
                  ) : (
                    "—"
                  ),
              },
              { key: "reason", label: "Reason" },
            ]}
          />
        </Panel>
      ))}
    </div>
  );
}

function TechnicalTab({ t }: { t: any }) {
  return (
    <div className="space-y-4">
      <Panel title="Runtime profile">
        <KV
          items={[
            ["Runtime", t.runtime_profile.runtime_text || "Unknown"],
            ["Operating system", t.runtime_profile.os_text || "Unknown"],
            ["Family", t.runtime_profile.family || "Unknown"],
            ["Legacy OS", String(t.runtime_profile.legacy_os)],
            ["Legacy runtime", String(t.runtime_profile.legacy_runtime)],
            ["Modernization complexity", t.modernization_complexity],
          ]}
        />
      </Panel>
      <div className="grid lg:grid-cols-2 gap-4">
        <Panel title={`Container suitability · ${t.container_suitability.status}`}>
          <CriteriaTable criteria={t.container_suitability.criteria} testId="container-criteria" />
        </Panel>
        <Panel title={`Kubernetes suitability · ${t.kubernetes_suitability.status}`}>
          <CriteriaTable criteria={t.kubernetes_suitability.criteria} testId="k8s-criteria" />
        </Panel>
        {Object.entries(t.app_paas_suitability).map(([p, s]: [string, any]) => (
          <Panel key={p} title={`${PROVIDER[p]} application PaaS · ${s.status}`}>
            <CriteriaTable criteria={s.criteria} />
          </Panel>
        ))}
        <Panel title="IaaS suitability (fallback)">
          <CriteriaTable criteria={t.iaas_suitability.criteria} />
          <p className="text-xs text-ink-muted mt-2">{t.iaas_suitability.note}</p>
        </Panel>
      </div>
      <Panel title="Database compatibility">
        <DataTable
          rows={t.database_compatibility}
          empty="No databases recorded — not assessed"
          columns={[
            { key: "db_name", label: "Database" },
            { key: "engine", label: "Engine" },
            {
              key: "candidates",
              label: "Candidate targets",
              render: (d) =>
                Object.entries(d.candidates)
                  .map(([p, l]: [string, any]) => `${PROVIDER[p]}: ${l.join(", ")}`)
                  .join(" | ") || "No managed candidate",
            },
            { key: "compatibility_status", label: "Status" },
            { key: "concerns", label: "Concerns", render: (d) => show(d.concerns) },
          ]}
        />
      </Panel>
      <Panel title="Findings">
        <DataTable
          testId="findings-table"
          rows={t.findings}
          rowKey={(_f, i) => i}
          columns={[
            { key: "severity", label: "Severity", render: (f) => <StatusBadge status={f.severity} /> },
            { key: "category", label: "Category" },
            { key: "title", label: "Finding" },
            { key: "detail", label: "Detail" },
            { key: "evidence", label: "Evidence", render: (f) => <EvidenceRefs refs={f.evidence} /> },
          ]}
        />
      </Panel>
    </div>
  );
}

function GovernanceTab({ g }: { g: any }) {
  if (!g.pillars?.length) return <p className="text-sm text-ink-muted">{g.note}</p>;
  return (
    <div className="space-y-3">
      <p className="text-sm text-ink-secondary">
        {g.frameworks.adoption} · {g.frameworks.wellarchitected}
      </p>
      <DataTable
        testId="governance-table"
        rows={g.pillars}
        rowKey={(p) => p.pillar}
        columns={[
          { key: "pillar", label: "Pillar" },
          { key: "status", label: "Status", render: (p) => <StatusBadge status={p.status} /> },
          { key: "gaps", label: "Gaps", render: (p) => show(p.gaps) },
          { key: "recommendation", label: "Recommendation" },
          { key: "framework_reference", label: "Reference" },
          { key: "evidence", label: "Evidence", render: (p) => <EvidenceRefs refs={p.evidence} /> },
        ]}
      />
      <p className="text-xs text-amber-warn bg-amber-tint border border-amber-warn/25 rounded p-2">
        {g.disclaimer}
      </p>
    </div>
  );
}

function DiscoveryTab({ d, deps }: { d: any; deps: any }) {
  return (
    <div className="grid lg:grid-cols-2 gap-4">
      <Panel title={`Missing mandatory information (${d.missing_mandatory.length})`}>
        <DataTable
          testId="missing-info-table"
          rows={d.missing_mandatory}
          rowKey={(m) => m.field}
          empty="None"
          columns={[
            { key: "label", label: "Field" },
            { key: "template_key", label: "Questionnaire" },
          ]}
        />
      </Panel>
      <Panel title={`Unresolved conflicts (${d.conflicts.length})`}>
        <DataTable
          testId="conflicts-table"
          rows={d.conflicts}
          rowKey={(_c, i) => i}
          empty="None"
          columns={[
            { key: "label", label: "Field" },
            { key: "existing_value", label: "Existing", render: (c) => show(c.existing_value) },
            { key: "extracted_value", label: "Extracted", render: (c) => show(c.extracted_value) },
            { key: "document", label: "Source", render: (c) => `${c.document} · ${c.location}` },
          ]}
        />
      </Panel>
      <Panel title="Answers by source">
        <KV
          items={Object.entries(d.answers_by_source)
            .map(([k, v]): [string, React.ReactNode] => [SOURCE_LABEL[k] || k, String(v)])
            .concat([
              ["Unvalidated answers", d.unvalidated_answers],
              ["Documents processed", d.documents_processed],
            ])}
        />
      </Panel>
      <Panel title="Dependency analysis">
        <KV
          items={[
            ["Upstream", deps.upstream.length],
            ["Downstream", deps.downstream.length],
            ["Incomplete mappings", deps.incomplete.length],
            ["Affinity group", show(deps.affinity_group)],
            ["Notes", show(deps.notes)],
          ]}
        />
      </Panel>
    </div>
  );
}

function ReviewTab({ run, onChange }: { run: AssessmentRun; onChange: () => void }) {
  const { can, notify } = useAssessmentContext();
  const { data: comments, reload } = useAssessmentFetch<Array<any>>(`/assessments/${run.id}/comments`);
  const plat = run.agents.cloud.providers;
  const h: any = run.human_decision;
  const [o, setO] = useState({
    disposition: h?.disposition || "",
    cloud: h?.cloud || "",
    platform: h?.platform || "",
    justification: "",
  });
  const [notes, setNotes] = useState("");
  const [comment, setComment] = useState("");

  const call = async (path: string, body: unknown, msg: string) => {
    try {
      await assessmentPost(`/assessments/${run.id}/${path}`, body);
      notify(msg);
      onChange();
      return true;
    } catch (e) {
      notify(e instanceof Error ? e.message : "Action failed", "error");
      return false;
    }
  };

  const platforms: string[] = o.cloud
    ? plat[o.cloud]?.platform?.evaluated?.map((e: any) => e.service) ?? []
    : [];
  const locked = run.status === "Superseded";

  return (
    <div className="grid lg:grid-cols-2 gap-4">
      {can("assessment.override") && !locked && (
        <Panel title="Challenge / override AI recommendation" testId="override-panel">
          <div className="space-y-3">
            <div className="grid grid-cols-3 gap-2">
              <div className="space-y-1">
                <Label>Disposition</Label>
                <NativeSelect
                  className="w-full"
                  testId="override-disposition"
                  value={o.disposition}
                  onChange={(v) => setO({ ...o, disposition: v })}
                  placeholder="Select"
                  options={["Retain", "Retire", "Rehost", "Replatform", "Refactor", "Rearchitect"]}
                />
              </div>
              <div className="space-y-1">
                <Label>Cloud</Label>
                <NativeSelect
                  className="w-full"
                  testId="override-cloud"
                  value={o.cloud}
                  onChange={(v) => setO({ ...o, cloud: v, platform: "" })}
                  placeholder="—"
                  options={["azure", "aws", "gcp"].map((p) => ({ value: p, label: PROVIDER[p] }))}
                />
              </div>
              <div className="space-y-1">
                <Label>Platform</Label>
                <NativeSelect
                  className="w-full"
                  testId="override-platform"
                  value={o.platform}
                  onChange={(v) => setO({ ...o, platform: v })}
                  placeholder="—"
                  options={platforms}
                />
              </div>
            </div>
            <Textarea
              placeholder="Justification (min 20 characters) — stored separately from the AI recommendation"
              value={o.justification}
              onChange={(e) => setO({ ...o, justification: e.target.value })}
              testId="override-justification"
            />
            <Button
              disabled={!o.disposition}
              onClick={() =>
                void call(
                  "override",
                  { ...o, cloud: o.cloud || null, platform: o.platform || null },
                  "Architect decision recorded",
                )
              }
              testId="override-submit"
            >
              Record architect decision
            </Button>
            {run.override_history && run.override_history.length > 0 && (
              <div className="text-xs text-ink-muted space-y-1">
                {run.override_history.map((hist, i) => (
                  <p key={i}>
                    {fmtDate(hist.at)} · {hist.by_email}: AI {hist.ai_disposition} →{" "}
                    {hist.disposition}. “{hist.justification}”
                  </p>
                ))}
              </div>
            )}
          </div>
        </Panel>
      )}
      {can("assessment.review") && !locked && run.status !== "Reviewed" && (
        <Panel title="Architect review" testId="review-panel">
          <Textarea
            placeholder="Review notes"
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            testId="review-notes"
          />
          <Button
            className="mt-2"
            onClick={() => void call("review", { notes }, "Marked as reviewed")}
            testId="review-submit"
          >
            Mark reviewed
          </Button>
          <p className="text-xs text-ink-muted mt-2">
            Reviewed ≠ approved. Formal sponsor and architecture approval is a later release.
          </p>
        </Panel>
      )}
      {run.status === "Reviewed" && (
        <Panel title="Review">
          <KV
            items={[
              ["Reviewed by", run.reviewed_by],
              ["Notes", run.review_notes],
            ]}
          />
        </Panel>
      )}
      <Panel title="Review comments" testId="comments-panel" className="lg:col-span-2">
        <div className="space-y-2 mb-3">
          {(comments ?? []).map((c) => (
            <div key={c.id} className="text-sm border-b border-border/60 pb-2">
              <p className="text-ink">{c.text}</p>
              <p className="text-[11px] text-ink-muted">
                {c.by} · {c.role} · {fmtDate(c.at)}
              </p>
            </div>
          ))}
          {!comments?.length && <p className="text-xs text-ink-muted">No comments yet.</p>}
        </div>
        {can("comment.add") && (
          <div className="flex gap-2">
            <Input
              value={comment}
              onChange={(e) => setComment(e.target.value)}
              placeholder="Add an observation or review comment"
              testId="comment-input"
            />
            <Button
              onClick={async () => {
                if (await call("comments", { text: comment }, "Comment added")) {
                  setComment("");
                  reload();
                }
              }}
              disabled={comment.length < 2}
              testId="comment-submit"
            >
              Post
            </Button>
          </div>
        )}
      </Panel>
    </div>
  );
}

export function ReportView({ runId }: { runId: string }) {
  const { can, notify } = useAssessmentContext();
  const { data, loading } = useAssessmentFetch<any>(`/assessments/${runId}/report`);
  if (loading || !data) return <Loading />;
  const exp = (fmt: string) =>
    void assessmentDownload(
      `/assessments/${runId}/export/${fmt}`,
      `AMIP_${data.app_code}_v${data.version}.${fmt}`,
    ).catch((e) => notify(e instanceof Error ? e.message : "Export failed", "error"));

  return (
    <div className="space-y-4" data-testid="report-view">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="font-semibold text-ink">{data.title}</p>
          <p className="text-xs text-ink-muted">
            {data.program} · v{data.version} · {fmtDate(data.generated_at)} · {data.engine}
          </p>
        </div>
        {can("report.export") && (
          <div className="flex gap-2">
            {["pdf", "xlsx", "json"].map((f) => (
              <Button
                key={f}
                size="sm"
                variant="outline"
                onClick={() => exp(f)}
                testId={`export-${f}`}
              >
                <Download className="h-3.5 w-3.5" />
                {f.toUpperCase()}
              </Button>
            ))}
          </div>
        )}
      </div>
      {data.synthetic && (
        <Badge tone="warning">SYNTHETIC DEMO DATA — not real customer information</Badge>
      )}
      {data.sections.map((s: any) => (
        <Panel key={s.id} title={s.title}>
          <div className="space-y-3">
            {s.blocks.map((b: any, i: number) =>
              b.type === "kv" ? (
                <KV key={i} items={b.items} />
              ) : b.type === "table" ? (
                <DataTable
                  key={i}
                  rows={b.rows.map((r: any[]) =>
                    Object.fromEntries(r.map((c, j) => [String(j), c])),
                  )}
                  rowKey={(_r, k) => k}
                  columns={b.columns.map((c: string, j: number) => ({ key: String(j), label: c }))}
                />
              ) : b.type === "list" ? (
                <ul key={i} className="list-disc ml-5 text-sm space-y-0.5 text-ink">
                  {b.items.map((x: string, k: number) => (
                    <li key={k}>{x}</li>
                  ))}
                </ul>
              ) : (
                <p key={i} className="text-sm text-ink-secondary">
                  {b.text}
                </p>
              ),
            )}
          </div>
        </Panel>
      ))}
    </div>
  );
}

export function AssessmentView({ run, onChange }: { run: AssessmentRun; onChange: () => void }) {
  const [tab, setTab] = useState("disposition");
  const a = run.agents;
  return (
    <div className="space-y-4">
      <Summary run={run} />
      <TabBar
        value={tab}
        onChange={setTab}
        testIdPrefix="assessment-tab"
        tabs={[
          { id: "disposition", label: "Six-R disposition" },
          { id: "cloud", label: "Cloud comparison" },
          { id: "platform", label: "Platform suitability" },
          { id: "technical", label: "Technical" },
          { id: "governance", label: "CAF / WAF" },
          { id: "discovery", label: "Completeness & dependencies" },
          { id: "log", label: "Execution log" },
          { id: "review", label: "Review & override" },
          { id: "report", label: "Report" },
        ]}
      />
      {tab === "disposition" && <DispositionTab d={a.disposition} />}
      {tab === "cloud" && <CloudTab c={a.cloud} />}
      {tab === "platform" && <PlatformTab c={a.cloud} />}
      {tab === "technical" && <TechnicalTab t={a.technical} />}
      {tab === "governance" && <GovernanceTab g={a.governance} />}
      {tab === "discovery" && <DiscoveryTab d={a.discovery} deps={a.dependency} />}
      {tab === "log" && (
        <Panel title="Agent execution log">
          <ol className="text-sm space-y-1 font-mono">
            {(run.log ?? []).map((l, i) => (
              <li key={i}>
                <span className="text-ink-muted">{fmtDate(l.at)}</span>{" "}
                <Badge tone="primary">{l.agent}</Badge> {l.message}
              </li>
            ))}
          </ol>
          <p className="text-xs text-ink-muted mt-3">
            Engine: {(run as any).engine} · Rule pack v{run.rule_pack_version} · Policy snapshot
            captured at run time.
          </p>
        </Panel>
      )}
      {tab === "review" && <ReviewTab run={run} onChange={onChange} />}
      {tab === "report" && <ReportView runId={run.id} />}
    </div>
  );
}
