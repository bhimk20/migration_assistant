import { useEffect } from "react";
import { Plus, X } from "lucide-react";
import type { ComponentType } from "@/features/estimator/types";
import {
  COMPONENT_CATEGORIES,
  COMPONENT_TYPES_BY_CATEGORY,
} from "./componentMeta";

export interface AddComponentModalProps {
  open: boolean;
  onClose: () => void;
  onSelectType: (type: ComponentType) => void;
}

export function AddComponentModal({
  open,
  onClose,
  onSelectType,
}: AddComponentModalProps) {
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
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-ink/35 p-4"
      onClick={onClose}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="add-component-title"
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-2xl max-h-[85vh] rounded-md border border-border bg-surface shadow-lg flex flex-col overflow-hidden"
      >
        <div className="px-4 py-3 border-b border-border flex items-center justify-between gap-3">
          <div>
            <h2
              id="add-component-title"
              className="text-sm font-semibold text-ink"
            >
              Add component
            </h2>
            <p className="text-xs text-ink-muted">
              Choose a cloud-neutral workload or infrastructure primitive
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="h-7 w-7 inline-flex items-center justify-center rounded border border-border bg-surface hover:bg-canvas text-ink-secondary hover:text-ink"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-4 space-y-5">
          {COMPONENT_CATEGORIES.map((category) => (
            <section key={category} aria-label={category} className="space-y-2">
              <h3 className="text-xs font-semibold text-ink-secondary">
                {category}
              </h3>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                {COMPONENT_TYPES_BY_CATEGORY[category].map((meta) => (
                  <button
                    key={meta.type}
                    type="button"
                    onClick={() => {
                      onSelectType(meta.type);
                      onClose();
                    }}
                    className="group text-left rounded border border-border bg-canvas/50 hover:bg-surface hover:border-cobalt/60 p-3 transition-colors flex items-start justify-between gap-2"
                  >
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="text-xs font-semibold text-ink group-hover:text-cobalt">
                          {meta.label}
                        </span>
                        <span className="font-mono text-[10px] text-ink-muted">
                          {meta.type}
                        </span>
                      </div>
                      <p className="mt-1 text-[11px] leading-snug text-ink-muted">
                        {meta.description}
                      </p>
                    </div>
                    <Plus
                      className="h-3.5 w-3.5 text-ink-muted group-hover:text-cobalt shrink-0 mt-0.5"
                      aria-hidden="true"
                    />
                  </button>
                ))}
              </div>
            </section>
          ))}
        </div>
      </div>
    </div>
  );
}
