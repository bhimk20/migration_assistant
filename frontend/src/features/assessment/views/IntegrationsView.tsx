import { useState } from "react";
import { File, Folder, KeyRound, RefreshCw } from "lucide-react";

import { assessmentGet, assessmentPost, assessmentPut } from "../api";
import { useAssessmentContext, useAssessmentFetch } from "../hooks/useAssessmentContext";
import { fmtDate } from "../lib/labels";
import { AppPicker } from "../components/AppPicker";
import {
  Button,
  Input,
  KV,
  Label,
  Loading,
  NativeSelect,
  PageHeader,
  Panel,
  StatusBadge,
} from "../components/common";

const LABELS: Record<string, string> = {
  site_url: "SharePoint site URL",
  site_id: "Site identifier (optional)",
  library: "Document library",
  folder_path: "Folder / document location",
  tenant_id: "Entra tenant ID",
  client_id: "App (client) ID",
  base_url: "Confluence base URL (cloud: https://x.atlassian.net/wiki)",
  deployment: "Deployment type",
  space_key: "Space key",
  page_url: "Page URL",
  page_id: "Page identifier",
  username: "Account email (Cloud)",
};

function Browser({ programId, kind }: { programId: string; kind: string }) {
  const { notify } = useAssessmentContext();
  const [items, setItems] = useState<Array<any> | null>(null);
  const [sel, setSel] = useState<string[]>([]);
  const [appId, setAppId] = useState("");
  const [busy, setBusy] = useState(false);

  const browse = async (itemId?: string) => {
    setBusy(true);
    try {
      const r = await assessmentGet<Array<any>>(
        `/programs/${programId}/integrations/${kind}/browse`,
        { item_id: itemId },
      );
      setItems(r);
    } catch (e) {
      notify(e instanceof Error ? e.message : "Browse failed", "error");
    } finally {
      setBusy(false);
    }
  };

  const ingest = async () => {
    setBusy(true);
    try {
      const r = await assessmentPost<Array<any>>(
        `/programs/${programId}/integrations/${kind}/ingest`,
        { items: sel, app_id: appId || null },
      );
      r.forEach((x) =>
        x.error
          ? notify(`${x.item}: ${x.error}`, "error")
          : notify(`${x.document.filename} ingested`),
      );
      setSel([]);
    } catch (e) {
      notify(e instanceof Error ? e.message : "Ingest failed", "error");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-2 mt-3 border-t border-border/60 pt-3">
      <Button
        size="sm"
        variant="outline"
        onClick={() => void browse()}
        disabled={busy}
        testId={`${kind}-browse`}
      >
        {busy ? "Working…" : "Browse source"}
      </Button>
      {items && (
        <div className="space-y-1 max-h-64 overflow-y-auto">
          {items.map((it) => (
            <div key={it.id} className="flex items-center gap-2 text-sm text-ink">
              {it.kind === "folder" || (kind === "confluence" && it.kind === "page") ? (
                <button
                  type="button"
                  onClick={() => void browse(it.id)}
                  className="text-cobalt"
                >
                  <Folder className="h-4 w-4" />
                </button>
              ) : (
                <File className="h-4 w-4 text-ink-muted" />
              )}
              {it.kind !== "folder" && (
                <input
                  type="checkbox"
                  checked={sel.includes(it.id)}
                  onChange={(e) =>
                    setSel(e.target.checked ? [...sel, it.id] : sel.filter((x) => x !== it.id))
                  }
                />
              )}
              <span className="break-all">{it.name}</span>
              <span className="text-[11px] text-ink-muted">{it.kind}</span>
            </div>
          ))}
          {!items.length && <p className="text-xs text-ink-muted">No items</p>}
        </div>
      )}
      {sel.length > 0 && (
        <div className="flex gap-2 items-center">
          <AppPicker value={appId} onChange={setAppId} allowNone />
          <Button
            size="sm"
            onClick={() => void ingest()}
            disabled={busy}
            testId={`${kind}-ingest`}
          >
            Ingest {sel.length} item(s)
          </Button>
        </div>
      )}
    </div>
  );
}

function ConnectorCard({
  conn,
  programId,
  reload,
}: {
  conn: any;
  programId: string;
  reload: () => void;
}) {
  const { can, notify } = useAssessmentContext();
  const [cfg, setCfg] = useState<Record<string, any>>({ deployment: "cloud", ...conn.config });
  const [secret, setSecret] = useState("");
  const [busy, setBusy] = useState(false);
  const title =
    conn.type === "sharepoint" ? "SharePoint (Microsoft Graph)" : "Confluence (REST API)";

  const save = async () => {
    try {
      await assessmentPut(`/programs/${programId}/integrations/${conn.type}`, {
        config: cfg,
        secret: secret || null,
      });
      setSecret("");
      notify("Configuration saved");
      reload();
    } catch (e) {
      notify(e instanceof Error ? e.message : "Failed to save configuration", "error");
    }
  };

  const test = async () => {
    setBusy(true);
    try {
      const r = await assessmentPost<any>(
        `/programs/${programId}/integrations/${conn.type}/test`,
      );
      if (r.status === "Connected") notify("Connected");
      else notify(r.last_error || "Connection failed", "error");
      reload();
    } catch (e) {
      notify(e instanceof Error ? e.message : "Test failed", "error");
    } finally {
      setBusy(false);
    }
  };

  const ro = !can("integration.manage");

  return (
    <Panel
      title={title}
      testId={`${conn.type}-card`}
      actions={<StatusBadge status={conn.status} testId={`${conn.type}-status`} />}
    >
      <div className="grid md:grid-cols-2 gap-3">
        {conn.fields.map((f: string) => (
          <div key={f} className="space-y-1">
            <Label>
              {LABELS[f]}
              {conn.required_fields.includes(f) && " *"}
            </Label>
            {f === "deployment" ? (
              <NativeSelect
                className="w-full"
                testId={`${conn.type}-deployment`}
                value={cfg.deployment}
                onChange={(v) => setCfg({ ...cfg, deployment: v })}
                options={[
                  { value: "cloud", label: "Cloud" },
                  { value: "datacenter", label: "Data Center" },
                ]}
              />
            ) : (
              <Input
                disabled={ro}
                value={cfg[f] || ""}
                onChange={(e) => setCfg({ ...cfg, [f]: e.target.value })}
                testId={`${conn.type}-${f}-input`}
              />
            )}
          </div>
        ))}
        <div className="space-y-1">
          <Label className="flex items-center gap-1">
            <KeyRound className="h-3 w-3" />
            {conn.type === "sharepoint" ? "Client secret" : "API token / PAT"}{" "}
            {conn.secret_configured && "(stored encrypted — leave blank to keep)"}
          </Label>
          <Input
            disabled={ro}
            type="password"
            autoComplete="new-password"
            value={secret}
            onChange={(e) => setSecret(e.target.value)}
            testId={`${conn.type}-secret-input`}
          />
        </div>
      </div>
      <p className="text-xs text-ink-muted mt-3">
        {conn.permissions_note} Secrets are encrypted server-side and never returned to the browser.
      </p>
      {conn.last_error && (
        <p className="text-xs text-crimson mt-2" data-testid={`${conn.type}-last-error`}>
          {conn.last_error}
        </p>
      )}
      {conn.last_tested_at && (
        <div className="mt-2">
          <KV
            items={[
              ["Last tested", fmtDate(conn.last_tested_at)],
              ...(conn.connection_info ? Object.entries(conn.connection_info) : []),
            ] as Array<[string, React.ReactNode]>}
          />
        </div>
      )}
      {!ro && (
        <div className="flex gap-2 mt-3">
          <Button onClick={() => void save()} testId={`${conn.type}-save`}>
            Save configuration
          </Button>
          <Button
            variant="outline"
            onClick={() => void test()}
            disabled={busy || !conn.secret_configured}
            testId={`${conn.type}-test`}
          >
            <RefreshCw className="h-4 w-4" />
            {busy ? "Testing…" : "Test connection"}
          </Button>
        </div>
      )}
      {conn.status === "Connected" && can("integration.ingest") && (
        <Browser programId={programId} kind={conn.type} />
      )}
    </Panel>
  );
}

export function IntegrationsView() {
  const { programId } = useAssessmentContext();
  const { data, loading, reload } = useAssessmentFetch<Array<any>>(
    programId ? `/programs/${programId}/integrations` : null,
  );
  if (loading || !data) return <Loading />;

  return (
    <div className="space-y-4">
      <PageHeader
        title="Integrations"
        subtitle="Read-only, server-side connectors per program. They work only when the source API is reachable from the backend with valid credentials; document upload works independently."
      />
      <div className="grid xl:grid-cols-2 gap-4">
        {data.map((c) => (
          <ConnectorCard key={c.type} conn={c} programId={programId} reload={reload} />
        ))}
      </div>
      <p className="text-xs text-ink-muted">
        Private corporate endpoints are not assumed to be publicly reachable. A secure
        private-network gateway can be added to the connector transport layer in a future release.
      </p>
    </div>
  );
}
