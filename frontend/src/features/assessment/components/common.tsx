import type { ReactNode } from "react";
import { Inbox, Loader2, X } from "lucide-react";

import { dispTone, PROVIDER, statusTone, toneClass } from "../lib/labels";

export function Button({
  children,
  onClick,
  type = "button",
  variant = "primary",
  size = "md",
  disabled = false,
  className = "",
  testId,
  title,
}: {
  children: ReactNode;
  onClick?: () => void;
  type?: "button" | "submit" | "reset";
  variant?: "primary" | "outline" | "ghost" | "danger";
  size?: "sm" | "md";
  disabled?: boolean;
  className?: string;
  testId?: string;
  title?: string;
}) {
  const base =
    "inline-flex items-center justify-center gap-1.5 rounded-md font-medium transition-colors focus-visible:outline-2 focus-visible:outline-cobalt disabled:opacity-50 disabled:cursor-not-allowed";
  const sizes = size === "sm" ? "h-8 px-2.5 text-xs" : "h-9 px-3.5 text-sm";
  const variants = {
    primary: "bg-cobalt text-white hover:bg-cobalt-hover shadow-2xs",
    outline: "border border-border bg-surface text-ink hover:bg-canvas",
    ghost: "text-ink-secondary hover:bg-surface-subtle hover:text-ink",
    danger: "bg-crimson text-white hover:opacity-90",
  }[variant];
  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled}
      data-testid={testId}
      title={title}
      className={`${base} ${sizes} ${variants} ${className}`}
    >
      {children}
    </button>
  );
}

export function Input({
  className = "",
  testId,
  ...props
}: React.InputHTMLAttributes<HTMLInputElement> & { testId?: string }) {
  return (
    <input
      data-testid={testId}
      {...props}
      className={`h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm text-ink placeholder:text-ink-muted focus:outline-none focus:ring-2 focus:ring-cobalt/25 disabled:bg-canvas disabled:text-ink-muted ${className}`}
    />
  );
}

export function Textarea({
  className = "",
  testId,
  ...props
}: React.TextareaHTMLAttributes<HTMLTextAreaElement> & { testId?: string }) {
  return (
    <textarea
      data-testid={testId}
      {...props}
      className={`w-full rounded-md border border-border bg-surface px-2.5 py-2 text-sm text-ink placeholder:text-ink-muted focus:outline-none focus:ring-2 focus:ring-cobalt/25 disabled:bg-canvas disabled:text-ink-muted ${className}`}
    />
  );
}

export function Label({
  children,
  className = "",
}: {
  children: ReactNode;
  className?: string;
}) {
  return <label className={`block text-xs font-medium text-ink-secondary ${className}`}>{children}</label>;
}

export function Modal({
  title,
  children,
  footer,
  onClose,
  maxWidth = "max-w-2xl",
  testId,
}: {
  title: string;
  children: ReactNode;
  footer?: ReactNode;
  onClose: () => void;
  maxWidth?: string;
  testId?: string;
}) {
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-ink/40 p-4"
      onClick={onClose}
    >
      <div
        data-testid={testId}
        onClick={(e) => e.stopPropagation()}
        className={`w-full ${maxWidth} max-h-[90vh] flex flex-col rounded-lg border border-border bg-surface shadow-xl`}
      >
        <div className="flex items-center justify-between border-b border-border px-4 py-3">
          <h3 className="text-sm font-semibold text-ink">{title}</h3>
          <button
            type="button"
            onClick={onClose}
            className="h-7 w-7 rounded-md inline-flex items-center justify-center text-ink-muted hover:bg-canvas hover:text-ink"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="overflow-y-auto p-4 space-y-3">{children}</div>
        {footer && (
          <div className="flex justify-end gap-2 border-t border-border px-4 py-3">{footer}</div>
        )}
      </div>
    </div>
  );
}

export function TabBar({
  tabs,
  value,
  onChange,
  testIdPrefix,
}: {
  tabs: Array<{ id: string; label: string }>;
  value: string;
  onChange: (id: string) => void;
  testIdPrefix?: string;
}) {
  return (
    <div className="flex flex-wrap items-center gap-1 border-b border-border mb-4">
      {tabs.map((t) => {
        const active = value === t.id;
        return (
          <button
            key={t.id}
            type="button"
            data-testid={testIdPrefix ? `${testIdPrefix}-${t.id}` : undefined}
            onClick={() => onChange(t.id)}
            className={`px-3 py-2 text-xs font-medium border-b-2 -mb-px transition-colors ${
              active
                ? "border-cobalt text-cobalt font-semibold"
                : "border-transparent text-ink-secondary hover:text-ink"
            }`}
          >
            {t.label}
          </button>
        );
      })}
    </div>
  );
}

export function Badge({
  tone = "neutral",
  children,
  testId,
  className = "",
}: {
  tone?: string;
  children: ReactNode;
  testId?: string;
  className?: string;
}) {
  return (
    <span
      data-testid={testId}
      className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs font-medium whitespace-nowrap ${toneClass(tone)} ${className}`}
    >
      {children}
    </span>
  );
}

export function StatusBadge({ status, testId }: { status?: string | null; testId?: string }) {
  return (
    <Badge tone={statusTone(status)} testId={testId}>
      {status || "—"}
    </Badge>
  );
}

export function DispositionBadge({ value, testId }: { value?: string | null; testId?: string }) {
  return value ? (
    <Badge tone={dispTone(value)} testId={testId}>
      {value === "NEEDS_INFORMATION" ? "Needs information" : value}
    </Badge>
  ) : (
    <span className="text-ink-muted text-xs">—</span>
  );
}

export function CloudBadge({ value }: { value?: string | null }) {
  return value ? (
    <Badge tone="primary">{PROVIDER[value] || value}</Badge>
  ) : (
    <span className="text-ink-muted text-xs">—</span>
  );
}

export function Synthetic() {
  return (
    <Badge tone="warning" testId="synthetic-badge">
      SYNTHETIC
    </Badge>
  );
}

export function PageHeader({
  title,
  subtitle,
  actions,
}: {
  title: ReactNode;
  subtitle?: string;
  actions?: ReactNode;
}) {
  return (
    <div className="flex flex-col gap-3 md:flex-row md:items-end md:justify-between mb-5">
      <div>
        <h1 className="text-xl font-semibold tracking-[-0.02em] text-ink" data-testid="page-title">
          {title}
        </h1>
        {subtitle && <p className="text-xs text-ink-muted mt-1 max-w-3xl">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  );
}

export function Panel({
  title,
  actions,
  children,
  className = "",
  testId,
}: {
  title?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
  testId?: string;
}) {
  return (
    <section
      data-testid={testId}
      className={`bg-surface border border-border rounded-lg ${className}`}
    >
      {(title || actions) && (
        <div className="flex items-center justify-between gap-2 px-4 py-2.5 border-b border-border">
          <h2 className="text-sm font-semibold text-ink">{title}</h2>
          <div className="flex gap-2">{actions}</div>
        </div>
      )}
      <div className="p-4">{children}</div>
    </section>
  );
}

export function Loading({ label = "Loading" }: { label?: string }) {
  return (
    <div
      className="flex items-center gap-2 text-sm text-ink-muted py-10 justify-center"
      data-testid="loading-state"
    >
      <Loader2 className="h-4 w-4 animate-spin" /> {label}…
    </div>
  );
}

export function Empty({
  title,
  hint,
  action,
}: {
  title: string;
  hint?: string;
  action?: ReactNode;
}) {
  return (
    <div
      className="flex flex-col items-center text-center py-10 gap-2"
      data-testid="empty-state"
    >
      <Inbox className="h-6 w-6 text-ink-muted" />
      <p className="text-sm font-medium text-ink">{title}</p>
      {hint && <p className="text-xs text-ink-muted max-w-md">{hint}</p>}
      {action}
    </div>
  );
}

export function KV({ items }: { items: Array<[string, ReactNode]> }) {
  return (
    <dl className="grid grid-cols-1 sm:grid-cols-[200px_1fr] gap-x-4 gap-y-2 text-sm">
      {items.map(([k, v]) => (
        <div key={k} className="contents">
          <dt className="text-ink-muted text-xs font-medium pt-0.5">{k}</dt>
          <dd className="text-ink break-words">{v ?? "—"}</dd>
        </div>
      ))}
    </dl>
  );
}

export interface DataTableColumn<T> {
  key: string;
  label: string;
  right?: boolean;
  render?: (row: T) => ReactNode;
}

export function DataTable<T extends Record<string, any>>({
  columns,
  rows,
  empty = "No records",
  testId,
  rowKey = (r, i) => String(r.id ?? i),
  onRowClick,
}: {
  columns: Array<DataTableColumn<T>>;
  rows: T[];
  empty?: string;
  testId?: string;
  rowKey?: (row: T, index: number) => string | number;
  onRowClick?: (row: T) => void;
}) {
  return (
    <div
      className="overflow-x-auto border border-border rounded-lg bg-surface"
      data-testid={testId}
    >
      <table className="w-full text-sm">
        <thead>
          <tr className="bg-surface-subtle text-ink-secondary text-xs">
            {columns.map((c) => (
              <th
                key={c.key}
                className={`px-3 py-2 font-medium text-left whitespace-nowrap ${
                  c.right ? "text-right" : ""
                }`}
              >
                {c.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.length === 0 && (
            <tr>
              <td colSpan={columns.length} className="px-3 py-8 text-center text-ink-muted text-sm">
                {empty}
              </td>
            </tr>
          )}
          {rows.map((r, i) => (
            <tr
              key={rowKey(r, i)}
              onClick={onRowClick ? () => onRowClick(r) : undefined}
              className={`border-t border-border/60 ${
                onRowClick ? "cursor-pointer hover:bg-canvas" : ""
              }`}
            >
              {columns.map((c) => (
                <td
                  key={c.key}
                  className={`px-3 py-2 align-top ${c.right ? "text-right tabular-nums" : ""}`}
                >
                  {c.render ? c.render(r) : (r[c.key] ?? "—")}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Stat({
  label,
  value,
  hint,
  testId,
}: {
  label: string;
  value: ReactNode;
  hint?: string;
  testId?: string;
}) {
  return (
    <div className="bg-surface border border-border rounded-lg p-3.5" data-testid={testId}>
      <p className="text-xs font-medium text-ink-muted">{label}</p>
      <p className="text-2xl font-semibold tabular-nums text-ink leading-tight mt-1">{value}</p>
      {hint && <p className="text-xs text-ink-muted mt-1">{hint}</p>}
    </div>
  );
}

export function NativeSelect({
  value,
  onChange,
  options,
  placeholder,
  testId,
  className = "",
}: {
  value: string | null | undefined;
  onChange: (val: string) => void;
  options: Array<string | { value: string; label: string }>;
  placeholder?: string;
  testId?: string;
  className?: string;
}) {
  return (
    <select
      data-testid={testId}
      value={value ?? ""}
      onChange={(e) => onChange(e.target.value)}
      className={`h-9 rounded-md border border-border bg-surface px-2.5 text-sm text-ink focus:outline-none focus:ring-2 focus:ring-cobalt/25 ${className}`}
    >
      {placeholder !== undefined && <option value="">{placeholder}</option>}
      {options.map((o) =>
        typeof o === "string" ? (
          <option key={o} value={o}>
            {o}
          </option>
        ) : (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ),
      )}
    </select>
  );
}
