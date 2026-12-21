import { useState } from "react";

import { useAssessmentContext } from "../hooks/useAssessmentContext";
import { AppPicker } from "../components/AppPicker";
import { PageHeader, Panel } from "../components/common";
import { DocumentsTable, ExtractionReview, UploadZone } from "../components/Documents";

const STEPS = [
  "Collect source documentation",
  "Connect SharePoint / Confluence (optional)",
  "Upload documents",
  "Extract inventory",
  "Populate questionnaire answers from evidence",
  "Validate extracted values & resolve conflicts",
];

export function DiscoveryView() {
  const { programId, can, setActiveSection } = useAssessmentContext();
  const [appId, setAppId] = useState("");
  const [k, setK] = useState(0);
  const params = { program_id: programId, ...(appId ? { app_id: appId } : {}) };

  return (
    <div className="space-y-4">
      <PageHeader
        title="Application discovery"
        subtitle="Ingest documentation, extract application information with provenance, and validate it before it is used in assessments. Validated values are never silently overwritten."
      />
      <ol className="flex flex-wrap gap-2 text-xs">
        {STEPS.map((s, i) => (
          <li key={s} className="bg-surface border border-border rounded-full px-3 py-1 text-ink">
            <span className="font-semibold text-cobalt mr-1">{i + 1}</span>
            {s}
          </li>
        ))}
      </ol>
      <div className="flex flex-wrap items-center gap-3">
        <span className="text-sm text-ink-secondary">Associate with application</span>
        <AppPicker value={appId} onChange={setAppId} allowNone />
        <button
          type="button"
          onClick={() => setActiveSection("integrations")}
          className="text-sm text-cobalt hover:underline"
          data-testid="discovery-integrations-link"
        >
          Ingest from SharePoint / Confluence →
        </button>
      </div>
      {can("doc.upload") && programId && (
        <Panel title="Upload documents">
          <UploadZone programId={programId} appId={appId || undefined} onDone={() => setK(k + 1)} />
          {!appId && (
            <p className="text-xs text-amber-warn mt-2">
              Without an application association, extracted values are stored but not mapped to
              questionnaires.
            </p>
          )}
        </Panel>
      )}
      <Panel title="Documents">
        <DocumentsTable params={params} reloadKey={k} />
      </Panel>
      <Panel title="Extraction results & validation queue">
        <ExtractionReview params={params} reloadKey={k} onChanged={() => setK(k + 1)} />
      </Panel>
    </div>
  );
}
