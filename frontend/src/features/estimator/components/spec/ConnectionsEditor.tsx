import { useState } from "react";
import { ArrowRight, Plus, X } from "lucide-react";
import type { Component, Connection } from "@/features/estimator/types";

export interface ConnectionsEditorProps {
  components: Component[];
  connections: Connection[];
  onAdd: (from: string, to: string) => void;
  onRemove: (index: number) => void;
}

export function ConnectionsEditor({
  components,
  connections,
  onAdd,
  onRemove,
}: ConnectionsEditorProps) {
  const [fromId, setFromId] = useState<string>("");
  const [toId, setToId] = useState<string>("");

  const effectiveFrom =
    fromId && components.some((c) => c.id === fromId)
      ? fromId
      : (components[0]?.id ?? "");
  const effectiveTo =
    toId && components.some((c) => c.id === toId)
      ? toId
      : (components[1]?.id ?? components[0]?.id ?? "");

  const isSelfLoop = Boolean(effectiveFrom && effectiveFrom === effectiveTo);
  const isDuplicate = connections.some(
    (c) => c.from === effectiveFrom && c.to === effectiveTo
  );
  const canAdd =
    components.length >= 2 &&
    Boolean(effectiveFrom) &&
    Boolean(effectiveTo) &&
    !isSelfLoop &&
    !isDuplicate;

  const labelById = new Map(
    components.map((c) => [c.id, c.name ? `${c.name} (${c.id})` : c.id])
  );

  const handleAdd = (e: React.FormEvent) => {
    e.preventDefault();
    if (!canAdd) return;
    onAdd(effectiveFrom, effectiveTo);
  };

  return (
    <div className="rounded border border-border bg-surface">
      <div className="px-4 py-2.5 border-b border-border flex items-center justify-between">
        <div>
          <h3 className="text-xs font-semibold text-ink">Connections</h3>
          <p className="text-[11px] text-ink-muted">
            Directed data and request flows between components
          </p>
        </div>
        <span className="rounded bg-surface-subtle px-1.5 py-0.5 font-mono text-[11px] tabular-nums text-ink-muted">
          {connections.length}
        </span>
      </div>

      <div className="p-4 space-y-3">
        {components.length < 2 ? (
          <p className="text-xs text-ink-muted">
            Add at least two components to define connections.
          </p>
        ) : (
          <form onSubmit={handleAdd} className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <div className="flex-1 min-w-[140px]">
                <label htmlFor="conn-from" className="sr-only">
                  Source component
                </label>
                <select
                  id="conn-from"
                  value={effectiveFrom}
                  onChange={(e) => setFromId(e.target.value)}
                  className="w-full h-8 rounded border border-border bg-canvas px-2 font-mono text-xs text-ink focus:border-cobalt focus:outline-none"
                >
                  {components.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name ? `${c.name} (${c.id})` : c.id}
                    </option>
                  ))}
                </select>
              </div>

              <ArrowRight
                className="h-3.5 w-3.5 text-ink-muted shrink-0"
                aria-hidden="true"
              />

              <div className="flex-1 min-w-[140px]">
                <label htmlFor="conn-to" className="sr-only">
                  Target component
                </label>
                <select
                  id="conn-to"
                  value={effectiveTo}
                  onChange={(e) => setToId(e.target.value)}
                  className="w-full h-8 rounded border border-border bg-canvas px-2 font-mono text-xs text-ink focus:border-cobalt focus:outline-none"
                >
                  {components.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name ? `${c.name} (${c.id})` : c.id}
                    </option>
                  ))}
                </select>
              </div>

              <button
                type="submit"
                disabled={!canAdd}
                className="h-8 px-3 rounded border border-border bg-surface hover:bg-canvas text-xs font-medium text-ink inline-flex items-center gap-1 disabled:opacity-40 disabled:pointer-events-none"
              >
                <Plus className="h-3.5 w-3.5 text-cobalt" aria-hidden="true" />
                <span>Add</span>
              </button>
            </div>

            {isSelfLoop && (
              <p className="text-[11px] text-amber-warn">
                Self-loops are not allowed. Choose two different components.
              </p>
            )}
            {!isSelfLoop && isDuplicate && (
              <p className="text-[11px] text-amber-warn">
                This connection already exists.
              </p>
            )}
          </form>
        )}

        {connections.length > 0 && (
          <ul className="divide-y divide-border rounded border border-border bg-canvas/50">
            {connections.map((conn, idx) => (
              <li
                key={`${conn.from}->${conn.to}-${idx}`}
                className="px-3 py-1.5 flex items-center justify-between gap-2 text-xs"
              >
                <div className="flex items-center gap-2 min-w-0 font-mono text-[11px] text-ink">
                  <span className="truncate">
                    {labelById.get(conn.from) ?? conn.from}
                  </span>
                  <ArrowRight
                    className="h-3 w-3 text-ink-muted shrink-0"
                    aria-hidden="true"
                  />
                  <span className="truncate">
                    {labelById.get(conn.to) ?? conn.to}
                  </span>
                </div>
                <button
                  type="button"
                  onClick={() => onRemove(idx)}
                  aria-label={`Remove connection from ${conn.from} to ${conn.to}`}
                  className="h-6 w-6 inline-flex items-center justify-center rounded text-ink-muted hover:text-crimson hover:bg-crimson/5 shrink-0"
                >
                  <X className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
