import { useEffect, useState } from "react";
import { Plus } from "lucide-react";

import { assessmentPatch, assessmentPost, assessmentPut } from "../api";
import { useAssessmentContext, useAssessmentFetch } from "../hooks/useAssessmentContext";
import { fmtDate } from "../lib/labels";
import {
  Badge,
  Button,
  DataTable,
  Input,
  Label,
  Loading,
  NativeSelect,
  PageHeader,
  Panel,
  TabBar,
  Textarea,
} from "../components/common";

function Users() {
  const { can, programs, meta, notify } = useAssessmentContext();
  const { data: users, reload } = useAssessmentFetch<Array<any>>("/users");
  const [f, setF] = useState({
    email: "",
    name: "",
    role: "read_only",
    program_ids: [] as string[],
    password: "",
  });

  const create = async () => {
    try {
      await assessmentPost("/users", f);
      notify("User created");
      setF({ ...f, email: "", name: "", password: "" });
      reload();
    } catch (e) {
      notify(e instanceof Error ? e.message : "Failed to create user", "error");
    }
  };

  const patch = async (u: any, body: Record<string, any>) => {
    try {
      await assessmentPatch(`/users/${u.id}`, body);
      notify("User updated");
      reload();
    } catch (e) {
      notify(e instanceof Error ? e.message : "Update failed", "error");
    }
  };

  const admin = can("users.manage");
  return (
    <div className="space-y-4">
      {admin && (
        <Panel title="Add user">
          <div className="grid md:grid-cols-5 gap-2">
            <Input
              placeholder="Email"
              value={f.email}
              onChange={(e) => setF({ ...f, email: e.target.value })}
              testId="new-user-email"
            />
            <Input
              placeholder="Name"
              value={f.name}
              onChange={(e) => setF({ ...f, name: e.target.value })}
              testId="new-user-name"
            />
            <NativeSelect
              testId="new-user-role"
              value={f.role}
              onChange={(v) => setF({ ...f, role: v })}
              options={(meta?.roles ?? []).map((r) => ({ value: r.id, label: r.label }))}
            />
            <Input
              type="password"
              placeholder="Temporary password (10+)"
              value={f.password}
              onChange={(e) => setF({ ...f, password: e.target.value })}
              testId="new-user-password"
            />
            <Button onClick={() => void create()} testId="create-user-button">
              <Plus className="h-4 w-4" />
              Create
            </Button>
          </div>
          <div className="flex flex-wrap gap-3 mt-2 text-sm text-ink">
            {programs.map((p) => (
              <label key={p.id} className="flex items-center gap-1">
                <input
                  type="checkbox"
                  checked={f.program_ids.includes(p.id)}
                  onChange={(e) =>
                    setF({
                      ...f,
                      program_ids: e.target.checked
                        ? [...f.program_ids, p.id]
                        : f.program_ids.filter((x) => x !== p.id),
                    })
                  }
                />
                {p.program_code}
              </label>
            ))}
          </div>
        </Panel>
      )}
      <DataTable
        testId="users-table"
        rows={users ?? []}
        columns={[
          { key: "email", label: "Email" },
          { key: "name", label: "Name" },
          {
            key: "role",
            label: "Role",
            render: (u) =>
              admin ? (
                <NativeSelect
                  testId={`role-${u.email}`}
                  value={u.role}
                  onChange={(v) => void patch(u, { role: v })}
                  options={(meta?.roles ?? []).map((r) => ({ value: r.id, label: r.label }))}
                />
              ) : (
                u.role_label
              ),
          },
          {
            key: "programs",
            label: "Program access",
            render: (u) =>
              u.role === "platform_admin" ? (
                <Badge tone="primary">All programs</Badge>
              ) : (
                <div className="flex flex-wrap gap-2 text-xs">
                  {programs.map((p) => (
                    <label key={p.id} className="flex items-center gap-1">
                      <input
                        type="checkbox"
                        disabled={!admin}
                        checked={(u.program_ids || []).includes(p.id)}
                        onChange={(e) =>
                          void patch(u, {
                            program_ids: e.target.checked
                              ? [...(u.program_ids || []), p.id]
                              : u.program_ids.filter((x: string) => x !== p.id),
                          })
                        }
                      />
                      {p.program_code}
                    </label>
                  ))}
                </div>
              ),
          },
          {
            key: "active",
            label: "Active",
            render: (u) =>
              admin ? (
                <input
                  type="checkbox"
                  checked={u.active}
                  onChange={(e) => void patch(u, { active: e.target.checked })}
                  data-testid={`active-${u.email}`}
                />
              ) : (
                String(u.active)
              ),
          },
        ]}
      />
    </div>
  );
}

function RulesAndSettings() {
  const { can, notify } = useAssessmentContext();
  const { data: packs, reload } = useAssessmentFetch<Array<any>>("/rule-packs");
  const { data: settings, reload: reloadS } = useAssessmentFetch<any>("/settings");
  const { data: fw } = useAssessmentFetch<Array<any>>("/framework-references");
  const [json, setJson] = useState("");
  const [s, setS] = useState<any>(null);
  const active = packs?.find((p) => p.active);

  useEffect(() => {
    if (active) setJson(JSON.stringify(active.rules, null, 2));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [active?.id]);

  useEffect(() => {
    if (settings) setS(settings);
  }, [settings]);

  if (!packs || !s) return <Loading />;

  const savePack = async () => {
    try {
      await assessmentPost("/rule-packs", {
        rules: JSON.parse(json),
        notes: "Edited by administrator",
      });
      notify("New rule pack version activated");
      reload();
    } catch (e) {
      notify(e instanceof SyntaxError ? "Invalid JSON" : e instanceof Error ? e.message : "Failed", "error");
    }
  };

  const saveSettings = async () => {
    try {
      await assessmentPut("/settings", s);
      notify("Settings saved");
      reloadS();
    } catch (e) {
      notify(e instanceof Error ? e.message : "Failed to save settings", "error");
    }
  };

  return (
    <div className="grid lg:grid-cols-2 gap-4">
      <Panel
        title={`Assessment rule pack · active v${active?.version}`}
        testId="rule-pack-panel"
        actions={
          can("rules.manage") ? (
            <Button size="sm" onClick={() => void savePack()} testId="save-rule-pack">
              Activate new version
            </Button>
          ) : null
        }
      >
        <Textarea
          className="font-mono text-xs h-96"
          value={json}
          onChange={(e) => setJson(e.target.value)}
          disabled={!can("rules.manage")}
          testId="rule-pack-json"
        />
        <p className="text-xs text-ink-muted mt-2">
          Thresholds, legacy patterns, mandatory fields, platform catalog and database target
          candidates used by the agents. Previous versions are retained.
        </p>
      </Panel>
      <div className="space-y-4">
        <Panel
          title="Data retention & AI data processing"
          testId="settings-panel"
          actions={
            can("settings.manage") ? (
              <Button size="sm" onClick={() => void saveSettings()} testId="save-settings">
                Save
              </Button>
            ) : null
          }
        >
          <div className="grid grid-cols-2 gap-3">
            {[
              ["document_retention_days", "Documents (days)"],
              ["extraction_retention_days", "Extracted content (days)"],
              ["assessment_history_retention_days", "Assessment history (days)"],
            ].map(([k, l]) => (
              <div key={k} className="space-y-1">
                <Label>{l}</Label>
                <Input
                  type="number"
                  disabled={!can("settings.manage")}
                  value={s[k]}
                  onChange={(e) => setS({ ...s, [k]: Number(e.target.value) })}
                  testId={`setting-${k}`}
                />
              </div>
            ))}
          </div>
          <label className="text-sm flex items-center gap-2 mt-3 text-ink">
            <input
              type="checkbox"
              disabled={!can("settings.manage")}
              checked={s.external_ai_processing_allowed}
              onChange={(e) => setS({ ...s, external_ai_processing_allowed: e.target.checked })}
              data-testid="setting-external-ai"
            />
            Data-processing policy permits sending customer material to an external AI provider
          </label>
          <p className="text-xs text-ink-muted mt-2">
            Current engine: {s.ai_provider}. Model training on customer documents is always
            prohibited.
          </p>
        </Panel>
        <Panel title="Framework references">
          <ul className="text-sm space-y-1">
            {(fw ?? []).map((f) => (
              <li key={f.id}>
                <Badge tone="primary">{f.provider.toUpperCase()}</Badge>{" "}
                <a
                  href={f.url}
                  target="_blank"
                  rel="noreferrer"
                  className="text-cobalt hover:underline"
                >
                  {f.name}
                </a>
              </li>
            ))}
          </ul>
        </Panel>
      </div>
    </div>
  );
}

function Audit() {
  const { data } = useAssessmentFetch<Array<any>>("/audit-logs", { limit: 300 });
  return (
    <DataTable
      testId="audit-table"
      rows={data ?? []}
      columns={[
        { key: "at", label: "When", render: (a) => <span className="text-xs">{fmtDate(a.at)}</span> },
        { key: "user_email", label: "User" },
        { key: "action", label: "Action", render: (a) => <span className="font-mono text-xs">{a.action}</span> },
        { key: "entity_type", label: "Entity" },
        {
          key: "details",
          label: "Details",
          render: (a) => (
            <span className="text-xs text-ink-muted break-all">
              {JSON.stringify(a.details).slice(0, 180)}
            </span>
          ),
        },
      ]}
    />
  );
}

export function AdminView() {
  const { can } = useAssessmentContext();
  const [tab, setTab] = useState(can("users.manage") ? "users" : "audit");

  if (!can("users.manage") && !can("audit.view")) {
    return (
      <div>
        <PageHeader title="Administration" />
        <p className="text-sm text-ink-secondary" data-testid="admin-forbidden">
          Administration is available to Platform Administrators (audit log also to Migration
          Leads).
        </p>
      </div>
    );
  }

  const tabs = [
    ...(can("users.manage")
      ? [
          { id: "users", label: "Users & roles" },
          { id: "rules", label: "Rules & settings" },
        ]
      : []),
    { id: "audit", label: "Audit log" },
  ];

  return (
    <div>
      <PageHeader
        title="Administration"
        subtitle="Users and roles, assessment rules, data retention and the audit trail."
      />
      <TabBar value={tab} onChange={setTab} testIdPrefix="admin-tab" tabs={tabs} />
      {tab === "users" && can("users.manage") && <Users />}
      {tab === "rules" && can("users.manage") && <RulesAndSettings />}
      {tab === "audit" && <Audit />}
    </div>
  );
}
