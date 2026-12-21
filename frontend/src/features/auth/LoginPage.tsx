import { useState, type FormEvent } from "react";
import { ShieldCheck } from "lucide-react";

import { loginAssessment } from "@/features/assessment/api";
import type { AssessmentUser } from "@/features/assessment/types";

interface LoginPageProps {
  onSuccess: (token: string, user: AssessmentUser) => void;
}

export function LoginPage({ onSuccess }: LoginPageProps) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const res = await loginAssessment(email.trim(), password);
      onSuccess(res.token, res.user);
    } catch (err) {
      setError(
        err instanceof Error && err.message
          ? err.message
          : "Invalid email or password",
      );
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen grid lg:grid-cols-[1.1fr_1fr] bg-surface">
      <div className="hidden lg:flex flex-col justify-between bg-[#0F1E4A] text-white p-12">
        <div className="flex items-center gap-2">
          <div className="h-8 w-8 rounded-md bg-white text-[#1E40AF] grid place-items-center text-xs font-bold">
            AM
          </div>
          <span className="text-sm font-semibold">
            TCS · Internal Architecture Tools
          </span>
        </div>

        <div className="max-w-lg">
          <h1 className="text-4xl font-semibold leading-tight">
            Application Migration Intelligence Platform
          </h1>
          <p className="mt-4 text-slate-300 text-base">
            Evidence-driven discovery, inventory analysis, six-R disposition and
            Azure / AWS / GCP target recommendations for migration programs.
          </p>
          <ul className="mt-8 space-y-2 text-sm text-slate-300">
            <li>· Every recommendation traceable to its source evidence</li>
            <li>· Customer cloud policies enforced before preferences</li>
            <li>· No approval implied — architects review and decide</li>
          </ul>
        </div>

        <p className="text-xs text-slate-400">
          Release 1 · Discovery &amp; Assessment
        </p>
      </div>

      <div className="flex items-center justify-center p-6">
        <form
          onSubmit={handleSubmit}
          className="w-full max-w-sm space-y-5"
          data-testid="login-form"
        >
          <div>
            <h2 className="text-2xl font-semibold text-slate-900">Sign in</h2>
            <p className="text-sm text-slate-500 mt-1">
              Use your AMIP account. Access is limited to authorised migration
              programs.
            </p>
          </div>

          <div className="space-y-1.5">
            <label
              htmlFor="email"
              className="block text-sm font-medium text-slate-700"
            >
              Email
            </label>
            <input
              id="email"
              type="email"
              autoComplete="username"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              className="flex h-10 w-full rounded-md border border-border bg-white px-3 py-2 text-sm text-ink placeholder:text-ink-muted focus:outline-none focus:ring-2 focus:ring-cobalt/30 focus:border-cobalt"
              data-testid="login-email-input"
            />
          </div>

          <div className="space-y-1.5">
            <label
              htmlFor="password"
              className="block text-sm font-medium text-slate-700"
            >
              Password
            </label>
            <input
              id="password"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              className="flex h-10 w-full rounded-md border border-border bg-white px-3 py-2 text-sm text-ink placeholder:text-ink-muted focus:outline-none focus:ring-2 focus:ring-cobalt/30 focus:border-cobalt"
              data-testid="login-password-input"
            />
          </div>

          {error && (
            <p
              className="text-sm text-[#991B1B] bg-[#FEF2F2] border border-[#FECACA] rounded-md px-3 py-2"
              data-testid="login-error"
            >
              {error}
            </p>
          )}

          <button
            type="submit"
            disabled={busy}
            className="w-full h-10 rounded-md bg-cobalt hover:bg-cobalt-hover text-white text-sm font-medium transition-colors disabled:opacity-50"
            data-testid="login-submit-button"
          >
            {busy ? "Signing in…" : "Sign in"}
          </button>

          <p className="flex items-center gap-1.5 text-xs text-slate-500">
            <ShieldCheck className="h-3.5 w-3.5 shrink-0" />
            <span>
              Enterprise SSO (Microsoft Entra ID) can be enabled by a platform
              administrator in a later configuration.
            </span>
          </p>
        </form>
      </div>
    </div>
  );
}
