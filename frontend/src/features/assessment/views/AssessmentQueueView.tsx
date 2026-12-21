import { useState } from "react";
import { Play } from "lucide-react";

import { assessmentPost } from "../api";
import { useAssessmentContext, useAssessmentFetch } from "../hooks/useAssessmentContext";
import type { AssessmentApplication, AssessmentRun } from "../types";
import {
  Button,
  DataTable,
  DispositionBadge,
  Loading,
  PageHeader,
  Panel,
  StatusBadge,
  Synthetic,
} from "../components/common";

const AGENTS = [
  "Discovery",
  "Infrastructure inventory",
  "Dependency analysis",
  "Technical assessment",
  "Migration disposition (6R)",
  "Cloud strategy & platform",
  "Governance & framework",
];

export function AssessmentQueueView() {
  const { programId, can, notify, openAppDetail, openAssessmentDetail } = useAssessmentContext();
  const { data, loading, reload } = useAssessmentFetch<AssessmentApplication[]>(
    programId ? "/applications" : null,
    { program_id: programId },
  );
  const { data: settings } = useAssessmentFetch<any>("/settings");
  const [busy, setBusy] = useState<string | null>(null);

  const run = async (a: AssessmentApplication) => {
    setBusy(a.id);
    try {
      const r = await assessmentPost<AssessmentRun>(`/applications/${a.id}/assessments`);
      notify(`${a.name}: v${r.version} → ${r.agents.disposition.primary}`);
      reload();
    } catch (e) {
      notify(e instanceof Error ? e.message : "Assessment failed", "error");
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="space-y-4">
      <PageHeader
        title="AI assessment"
        subtitle="Seven orchestrated agents share one application data model and evidence repository. Every run creates a new version; earlier versions are retained."
      />
      <Panel title="Orchestration">
        <ol className="flex flex-wrap gap-2 text-xs mb-3">
          {AGENTS.map((a, i) => (
            <li key={a} className="border border-border rounded-full px-3 py-1 bg-canvas text-ink">
              <span className="font-semibold text-cobalt">{i + 1}</span> {a}
            </li>
          ))}
        </ol>
        <p className="text-xs text-ink-secondary" data-testid="ai-provider-status">
          Engine: {settings?.ai_provider}. External AI processing of customer material:{" "}
          <b>{settings?.external_ai_processing_allowed ? "permitted by policy" : "not permitted"}</b>
          . Customer documents are never used for model training.
        </p>
      </Panel>
      {loading ? (
        <Loading />
      ) : (
        <DataTable
          testId="assessment-queue-table"
          rows={data ?? []}
          columns={[
            {
              key: "name",
              label: "Application",
              render: (a) => (
                <button
                  type="button"
                  className="text-cobalt font-medium hover:underline text-left inline-flex items-center gap-1.5"
                  onClick={() => openAppDetail(a.id)}
                >
                  {a.name} {a.synthetic && <Synthetic />}
                </button>
              ),
            },
            { key: "status", label: "Status", render: (a) => <StatusBadge status={a.status} /> },
            {
              key: "completeness_pct",
              label: "Completeness",
              right: true,
              render: (a) => `${a.completeness_pct ?? 0}%`,
            },
            { key: "missing_count", label: "Missing mandatory", right: true },
            { key: "conflict_count", label: "Conflicts", right: true },
            {
              key: "disposition",
              label: "Latest AI disposition",
              render: (a) => <DispositionBadge value={a.disposition} />,
            },
            { key: "confidence", label: "Confidence" },
            {
              key: "act",
              label: "",
              render: (a) => (
                <div className="flex gap-2 justify-end">
                  {a.latest_run_id && (
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => openAssessmentDetail(a.latest_run_id!)}
                      testId={`view-run-${a.app_code}`}
                    >
                      View
                    </Button>
                  )}
                  {can("assessment.run") && (
                    <Button
                      size="sm"
                      onClick={() => void run(a)}
                      disabled={busy === a.id}
                      testId={`run-assessment-${a.app_code}`}
                    >
                      <Play className="h-3.5 w-3.5" />
                      {busy === a.id ? "Running…" : "Run"}
                    </Button>
                  )}
                </div>
              ),
            },
          ]}
        />
      )}
      <p className="text-xs text-ink-muted">
        Assessments may run with incomplete data; when mandatory information is missing or
        contradictory the disposition is NEEDS_INFORMATION rather than a fabricated recommendation.
      </p>
    </div>
  );
}
