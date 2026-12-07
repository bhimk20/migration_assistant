import { useEffect } from "react";
import { Send, Sparkles, X } from "lucide-react";

export interface AgentPlaceholderProps {
  open: boolean;
  onClose: () => void;
}

const EXAMPLE_PROMPTS = [
  "Cut database costs by 30% without losing HA",
  "Add multi-region HA across primary compute and storage",
  "Switch dev environment workloads to spot & 8h/day schedule",
  "Compare 1-year vs 3-year reserved savings on Azure and AWS",
];

export function AgentPlaceholder({ open, onClose }: AgentPlaceholderProps) {
  useEffect(() => {
    if (!open) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        onClose();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <aside
      aria-label="AI Agent Copilot preview"
      className="w-[320px] shrink-0 border-l border-border bg-surface flex flex-col min-h-0"
    >
      <div className="px-4 py-3 border-b border-border flex items-center justify-between gap-2">
        <div className="flex items-center gap-2 min-w-0">
          <Sparkles className="h-4 w-4 text-cobalt shrink-0" aria-hidden="true" />
          <span className="text-xs font-semibold text-ink truncate">
            Architecture Copilot
          </span>
          <span className="rounded bg-surface-subtle px-1.5 py-0.5 text-[10px] font-medium text-ink-muted border border-border/60 shrink-0">
            Phase 3
          </span>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close Agent drawer"
          className="h-7 w-7 inline-flex items-center justify-center rounded border border-border bg-surface hover:bg-canvas text-ink-secondary hover:text-ink"
        >
          <X className="h-3.5 w-3.5" aria-hidden="true" />
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        <div className="rounded border border-border bg-canvas p-3 space-y-1.5">
          <div className="text-xs font-semibold text-ink">
            Phase 3 roadmap preview
          </div>
          <p className="text-xs text-ink-secondary leading-relaxed">
            Interactive AI architecture editing and cost-optimization reasoning
            are planned for Phase 3. You will be able to propose spec diffs,
            apply rightsizing, and compare commitment strategies in natural
            language.
          </p>
        </div>

        <div className="space-y-2">
          <div className="text-xs font-medium text-ink-secondary">
            Planned prompt examples
          </div>
          <ul className="space-y-1.5">
            {EXAMPLE_PROMPTS.map((prompt) => (
              <li
                key={prompt}
                className="rounded border border-border bg-surface px-3 py-2 text-xs text-ink-secondary"
              >
                “{prompt}”
              </li>
            ))}
          </ul>
        </div>
      </div>

      <div className="p-3 border-t border-border bg-canvas/60">
        <div className="flex items-center gap-2">
          <input
            type="text"
            disabled
            placeholder="Available in Phase 3…"
            aria-label="Copilot prompt input (disabled in Phase 1)"
            className="flex-1 h-8 rounded border border-border bg-surface-subtle px-2.5 text-xs text-ink-muted cursor-not-allowed"
          />
          <button
            type="button"
            disabled
            aria-label="Send prompt"
            className="h-8 w-8 inline-flex items-center justify-center rounded bg-cobalt/40 text-white cursor-not-allowed"
          >
            <Send className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </div>
      </div>
    </aside>
  );
}
