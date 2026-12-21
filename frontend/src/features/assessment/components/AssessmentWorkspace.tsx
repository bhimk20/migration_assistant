import { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Boxes,
  ClipboardList,
  Cpu,
  FileBarChart,
  FileSearch,
  FolderKanban,
  GitBranch,
  LayoutDashboard,
  LogOut,
  Plug,
  Server,
  Settings,
  ShieldCheck,
  X,
} from "lucide-react";

import { fetchAuthProviders, loginAssessment } from "../api";
import { useAssessmentContext } from "../hooks/useAssessmentContext";
import { useAssessmentStore } from "../store/assessmentStore";
import type { AssessmentSection } from "../types";
import { AdminView } from "../views/AdminView";
import { AppDetailView } from "../views/AppDetailView";
import { AssessmentDetailView } from "../views/AssessmentDetailView";
import { AssessmentQueueView } from "../views/AssessmentQueueView";
import { DashboardView } from "../views/DashboardView";
import { DiscoveryView } from "../views/DiscoveryView";
import { DispositionsView } from "../views/DispositionsView";
import { InfrastructureView } from "../views/InfrastructureView";
import { IntegrationsView } from "../views/IntegrationsView";
import { PolicyCenterView } from "../views/PolicyCenterView";
import { PortfolioView } from "../views/PortfolioView";
import { ProgramsView } from "../views/ProgramsView";
import { QuestionnairesView } from "../views/QuestionnairesView";
import { ReportsView } from "../views/ReportsView";
import { Button, Input, Label, Loading, NativeSelect } from "./common";

const NAV_GROUPS: Array<{
  group: string;
  items: Array<{ id: AssessmentSection; label: string; icon: typeof LayoutDashboard }>;
}> = [
  {
    group: "Discovery & Assessment",
    items: [
      { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
      { id: "programs", label: "Migration Programs", icon: FolderKanban },
      { id: "portfolio", label: "Application Portfolio", icon: Boxes },
      { id: "discovery", label: "Application Discovery", icon: FileSearch },
      { id: "questionnaires", label: "Questionnaires", icon: ClipboardList },
      { id: "infrastructure", label: "Infrastructure Inventory", icon: Server },
      { id: "assessment", label: "AI Assessment", icon: Cpu },
      { id: "dispositions", label: "Disposition & Recs", icon: GitBranch },
    ],
  },
  {
    group: "Strategy & Governance",
    items: [
      { id: "policy", label: "Cloud Policy Center", icon: ShieldCheck },
      { id: "integrations", label: "Integrations", icon: Plug },
      { id: "reports", label: "Reports", icon: FileBarChart },
    ],
  },
  {
    group: "Platform",
    items: [{ id: "admin", label: "Administration", icon: Settings }],
  },
];

const DEMO_ROLES = [
  { value: "platform_admin", label: "Platform Administrator" },
  { value: "migration_lead", label: "Migration Lead" },
  { value: "solution_architect", label: "Solution Architect" },
  { value: "app_sme", label: "Application SME" },
  { value: "reviewer", label: "Reviewer" },
  { value: "read_only", label: "Read Only" },
];

function LoginPanel() {
  const queryClient = useQueryClient();
  const setToken = useAssessmentStore((s) => s.setToken);
  const [email, setEmail] = useState("admin@admin.com");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const res = await loginAssessment(email, password);
      setToken(res.token);
      void queryClient.invalidateQueries({ queryKey: ["assessment"] });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign-in failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex-1 flex items-center justify-center p-6 bg-canvas">
      <form
        onSubmit={(e) => void submit(e)}
        className="w-full max-w-sm rounded-lg border border-border bg-surface p-6 shadow-xs space-y-4"
        data-testid="assessment-login-form"
      >
        <div>
          <h2 className="text-lg font-semibold text-ink">Sign in to Discovery &amp; Assessment</h2>
          <p className="text-xs text-ink-muted mt-1">
            Authentication is enabled for this workspace.
          </p>
        </div>
        {error && <p className="text-xs text-crimson">{error}</p>}
        <div className="space-y-1">
          <Label>Email</Label>
          <Input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
            testId="login-email-input"
          />
        </div>
        <div className="space-y-1">
          <Label>Password</Label>
          <Input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            testId="login-password-input"
          />
        </div>
        <Button type="submit" disabled={busy} className="w-full" testId="login-submit-button">
          {busy ? "Signing in…" : "Sign in"}
        </Button>
      </form>
    </div>
  );
}

export function AssessmentWorkspace() {
  const activeSection = useAssessmentStore((s) => s.activeSection);
  const setActiveSection = useAssessmentStore((s) => s.setActiveSection);
  const token = useAssessmentStore((s) => s.token);
  const toast = useAssessmentStore((s) => s.toast);
  const clearToast = useAssessmentStore((s) => s.clearToast);

  const authProvidersQuery = useQuery({
    queryKey: ["assessment", "auth-providers"],
    queryFn: fetchAuthProviders,
  });

  const {
    user,
    userLoading,
    programs,
    programId,
    setProgramId,
    demoRole,
    setDemoRole,
    logout,
  } = useAssessmentContext();

  useEffect(() => {
    if (!toast) return;
    const t = window.setTimeout(clearToast, 4000);
    return () => window.clearTimeout(t);
  }, [toast, clearToast]);

  const authRequired = authProvidersQuery.data?.auth_required ?? false;

  if (authProvidersQuery.isLoading || userLoading) {
    return (
      <div className="flex-1 flex items-center justify-center bg-canvas">
        <Loading label="Loading Discovery & Assessment" />
      </div>
    );
  }

  if (authRequired && !user) {
    return <LoginPanel />;
  }

  const renderSection = () => {
    switch (activeSection) {
      case "dashboard":
        return <DashboardView />;
      case "programs":
        return <ProgramsView />;
      case "portfolio":
        return <PortfolioView />;
      case "app-detail":
        return <AppDetailView />;
      case "discovery":
        return <DiscoveryView />;
      case "questionnaires":
        return <QuestionnairesView />;
      case "infrastructure":
        return <InfrastructureView />;
      case "assessment":
        return <AssessmentQueueView />;
      case "dispositions":
        return <DispositionsView />;
      case "assessment-detail":
        return <AssessmentDetailView />;
      case "policy":
        return <PolicyCenterView />;
      case "integrations":
        return <IntegrationsView />;
      case "reports":
        return <ReportsView />;
      case "admin":
        return <AdminView />;
      default:
        return <DashboardView />;
    }
  };

  return (
    <div className="flex-1 flex min-h-0 overflow-hidden bg-canvas">
      {/* Assessment secondary navigation sidebar */}
      <aside className="w-56 shrink-0 bg-surface border-r border-border flex flex-col overflow-y-auto">
        <div className="h-12 px-4 flex items-center border-b border-border shrink-0">
          <div className="leading-tight">
            <p className="text-xs font-semibold text-ink">Discovery &amp; Assessment</p>
            <p className="text-[11px] text-ink-muted">AMIP · 6R &amp; Cloud Policy</p>
          </div>
        </div>
        <nav className="flex-1 px-2.5 py-3 space-y-4 overflow-y-auto">
          {NAV_GROUPS.map(({ group, items }) => (
            <div key={group}>
              <p className="px-2 mb-1 text-[10px] font-semibold uppercase tracking-wider text-ink-muted">
                {group}
              </p>
              <div className="space-y-0.5">
                {items.map(({ id, label, icon: Icon }) => {
                  const active =
                    activeSection === id ||
                    (id === "portfolio" && activeSection === "app-detail") ||
                    (id === "dispositions" && activeSection === "assessment-detail");
                  return (
                    <button
                      key={id}
                      type="button"
                      data-testid={`assessment-nav-${id}`}
                      onClick={() => setActiveSection(id)}
                      className={`w-full flex items-center gap-2 rounded-md px-2.5 py-1.5 text-xs transition-colors ${
                        active
                          ? "bg-cobalt/[0.08] text-cobalt font-semibold"
                          : "text-ink-secondary hover:bg-canvas hover:text-ink font-medium"
                      }`}
                    >
                      <Icon className="h-3.5 w-3.5 shrink-0" />
                      <span className="truncate">{label}</span>
                    </button>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>
      </aside>

      {/* Main content area */}
      <div className="flex-1 flex flex-col min-w-0 min-h-0 overflow-hidden">
        <header className="h-12 shrink-0 bg-surface border-b border-border px-5 flex items-center gap-3">
          <span className="text-xs font-medium text-ink-muted">Program</span>
          <NativeSelect
            testId="program-switcher"
            value={programId}
            onChange={setProgramId}
            className="h-8 text-xs max-w-[320px] min-w-0"
            options={programs.map((p) => ({
              value: p.id,
              label: `${p.program_code} · ${p.name}`,
            }))}
            placeholder={programs.length ? undefined : "No programs"}
          />

          <div className="ml-auto flex items-center gap-2.5">
            {!authRequired && !token && (
              <div className="flex items-center gap-1.5">
                <span className="text-[11px] text-ink-muted hidden md:inline">Role</span>
                <NativeSelect
                  testId="role-switcher"
                  value={demoRole}
                  onChange={setDemoRole}
                  className="h-8 text-xs"
                  options={DEMO_ROLES}
                />
              </div>
            )}
            {user && (
              <div className="text-right hidden sm:block">
                <p className="text-xs font-medium text-ink leading-tight" data-testid="current-user-email">
                  {user.email}
                </p>
                <p className="text-[10px] text-ink-muted leading-tight" data-testid="current-user-role">
                  {user.role_label}
                </p>
              </div>
            )}
            {(authRequired || token) && (
              <button
                type="button"
                onClick={logout}
                data-testid="logout-button"
                title="Sign out"
                className="h-8 w-8 rounded-md border border-border inline-flex items-center justify-center text-ink-secondary hover:bg-canvas hover:text-ink"
              >
                <LogOut className="h-3.5 w-3.5" />
              </button>
            )}
          </div>
        </header>

        <main className="flex-1 overflow-y-auto px-5 py-5">
          <div className="max-w-[1400px] mx-auto">{renderSection()}</div>
        </main>
      </div>

      {/* Inline toast notification */}
      {toast && (
        <div
          role="status"
          className={`fixed bottom-4 right-4 z-50 flex items-center gap-2 rounded-lg border px-3.5 py-2.5 text-xs font-medium shadow-lg ${
            toast.tone === "error"
              ? "bg-[#FEF2F2] border-[#FECACA] text-crimson"
              : "bg-surface border-border text-ink"
          }`}
        >
          <span>{toast.message}</span>
          <button
            type="button"
            onClick={clearToast}
            className="text-ink-muted hover:text-ink"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      )}
    </div>
  );
}
