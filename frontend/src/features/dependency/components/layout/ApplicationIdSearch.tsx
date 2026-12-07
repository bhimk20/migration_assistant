import { useEffect, useId, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { Loader2, Search, X } from "lucide-react";
import type { ApplicationSummary } from "@/features/dependency/types";

const MAX_VISIBLE_RESULTS = 50;

export interface ApplicationIdSearchProps {
  applications: ApplicationSummary[];
  selectedAppId: string | null;
  searchQuery: string;
  isLoading: boolean;
  needsIngest: boolean;
  onSelectApp: (apmId: string) => void;
  onSearchChange: (query: string) => void;
}

export function ApplicationIdSearch({
  applications,
  selectedAppId,
  searchQuery,
  isLoading,
  needsIngest,
  onSelectApp,
  onSearchChange,
}: ApplicationIdSearchProps) {
  const inputId = useId();
  const listboxId = useId();
  const containerRef = useRef<HTMLDivElement>(null);
  const optionRefs = useRef<Array<HTMLLIElement | null>>([]);

  const [isOpen, setIsOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState(0);

  const trimmedQuery = searchQuery.trim();
  const normalizedQuery = trimmedQuery.toLowerCase();

  const matches = useMemo(() => {
    if (!normalizedQuery) return [];
    return applications.filter((app) =>
      app.application_id.toLowerCase().includes(normalizedQuery),
    );
  }, [applications, normalizedQuery]);

  const visibleMatches = useMemo(
    () => matches.slice(0, MAX_VISIBLE_RESULTS),
    [matches],
  );

  const showDropdown = !needsIngest && isOpen && normalizedQuery.length > 0;

  useEffect(() => {
    setActiveIndex(0);
  }, [normalizedQuery]);

  useEffect(() => {
    if (!showDropdown || activeIndex < 0) return;
    const activeEl = optionRefs.current[activeIndex];
    activeEl?.scrollIntoView?.({ block: "nearest" });
  }, [activeIndex, showDropdown]);

  useEffect(() => {
    const handlePointerDown = (event: MouseEvent) => {
      if (
        containerRef.current &&
        !containerRef.current.contains(event.target as Node)
      ) {
        setIsOpen(false);
      }
    };
    document.addEventListener("mousedown", handlePointerDown);
    return () => document.removeEventListener("mousedown", handlePointerDown);
  }, []);

  const selectApplication = (apmId: string) => {
    onSelectApp(apmId);
    onSearchChange("");
    setIsOpen(false);
    setActiveIndex(0);
  };

  const handleKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.nativeEvent.isComposing) return;

    if (e.key === "ArrowDown") {
      if (!isOpen && normalizedQuery.length > 0) {
        e.preventDefault();
        setIsOpen(true);
        setActiveIndex(0);
        return;
      }
      if (showDropdown && visibleMatches.length > 0) {
        e.preventDefault();
        setActiveIndex((prev) => (prev + 1) % visibleMatches.length);
      }
      return;
    }

    if (e.key === "ArrowUp") {
      if (showDropdown && visibleMatches.length > 0) {
        e.preventDefault();
        setActiveIndex(
          (prev) => (prev - 1 + visibleMatches.length) % visibleMatches.length,
        );
      }
      return;
    }

    if (e.key === "Enter") {
      if (showDropdown && visibleMatches.length > 0) {
        e.preventDefault();
        const target =
          visibleMatches[activeIndex >= 0 ? activeIndex : 0] ?? visibleMatches[0];
        if (target) {
          selectApplication(target.application_id);
        }
      }
      return;
    }

    if (e.key === "Escape") {
      if (showDropdown) {
        e.preventDefault();
        setIsOpen(false);
      } else if (searchQuery) {
        e.preventDefault();
        onSearchChange("");
      }
    }
  };

  const activeOptionId =
    showDropdown && visibleMatches[activeIndex]
      ? `${listboxId}-opt-${activeIndex}`
      : undefined;

  return (
    <div role="search" ref={containerRef} className="relative w-full">
      <label htmlFor={inputId} className="sr-only">
        Search applications by Application ID
      </label>

      <div className="relative flex items-center">
        <Search
          className="h-3.5 w-3.5 text-ink-muted absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none"
          aria-hidden="true"
        />
        <input
          id={inputId}
          type="text"
          role="combobox"
          aria-autocomplete="list"
          aria-expanded={showDropdown}
          aria-controls={showDropdown ? listboxId : undefined}
          aria-activedescendant={activeOptionId}
          value={searchQuery}
          onChange={(e) => {
            const next = e.target.value;
            onSearchChange(next);
            setIsOpen(next.trim().length > 0);
          }}
          onFocus={() => {
            if (normalizedQuery.length > 0) {
              setIsOpen(true);
            }
          }}
          onKeyDown={handleKeyDown}
          disabled={needsIngest}
          autoCorrect="off"
          autoCapitalize="none"
          spellCheck={false}
          placeholder={
            needsIngest
              ? "Run ingest to search Application IDs…"
              : "Search by Application ID (e.g. APM0000001)…"
          }
          className="w-full min-h-9 py-1.5 rounded-md border border-border bg-canvas pl-8 pr-8 font-mono text-xs text-ink placeholder:font-sans placeholder:text-ink-muted focus:border-cobalt focus:bg-surface focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-cobalt disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
        />

        {isLoading && !needsIngest ? (
          <Loader2
            className="h-3.5 w-3.5 text-ink-muted animate-spin absolute right-2.5 top-1/2 -translate-y-1/2 pointer-events-none"
            aria-hidden="true"
          />
        ) : (
          searchQuery &&
          !needsIngest && (
            <button
              type="button"
              onClick={() => {
                onSearchChange("");
                setIsOpen(false);
              }}
              aria-label="Clear Application ID search"
              className="h-6 w-6 rounded-md text-ink-muted hover:text-ink hover:bg-surface-subtle inline-flex items-center justify-center absolute right-1.5 top-1/2 -translate-y-1/2 transition-colors focus-visible:outline-2 focus-visible:outline-cobalt"
            >
              <X className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          )
        )}
      </div>

      {showDropdown && (
        <div className="absolute left-0 right-0 top-full mt-1.5 z-40 rounded-lg border border-border bg-surface shadow-lg overflow-hidden">
          {visibleMatches.length === 0 ? (
            <div className="px-3.5 py-4 text-center text-xs text-ink-secondary">
              No applications matching ID{" "}
              <span className="font-mono font-semibold text-ink">
                &ldquo;{trimmedQuery}&rdquo;
              </span>
            </div>
          ) : (
            <>
              <ul
                id={listboxId}
                role="listbox"
                aria-label="Matching applications"
                className="max-h-72 overflow-y-auto divide-y divide-border/60"
              >
                {visibleMatches.map((app, index) => {
                  const isHighlighted = index === activeIndex;
                  const isCurrent = app.application_id === selectedAppId;
                  return (
                    <li
                      key={app.application_id}
                      id={`${listboxId}-opt-${index}`}
                      ref={(el) => {
                        optionRefs.current[index] = el;
                      }}
                      role="option"
                      aria-selected={isHighlighted}
                      onMouseDown={(e) => e.preventDefault()}
                      onMouseEnter={() => setActiveIndex(index)}
                      onClick={() => selectApplication(app.application_id)}
                      className={`px-3 py-2 cursor-pointer flex items-center justify-between gap-3 transition-colors ${
                        isHighlighted
                          ? "bg-cobalt/[0.06]"
                          : "bg-surface hover:bg-canvas"
                      }`}
                    >
                      <div className="min-w-0 flex items-baseline gap-2.5">
                        <span
                          className={`font-mono text-xs font-semibold shrink-0 ${
                            isHighlighted || isCurrent ? "text-cobalt" : "text-ink"
                          }`}
                        >
                          {app.application_id}
                        </span>
                        <span className="text-xs text-ink-secondary truncate">
                          {app.application_name}
                        </span>
                      </div>

                      <div className="flex items-center gap-1.5 shrink-0">
                        {app.environment && (
                          <span className="rounded-md bg-surface-subtle px-1.5 py-0.5 text-[10px] font-medium text-ink-muted border border-border/80">
                            {app.environment}
                          </span>
                        )}
                        {isCurrent && (
                          <span className="rounded-md border border-cobalt/25 bg-cobalt/[0.06] px-1.5 py-0.5 text-[10px] font-medium text-cobalt">
                            Active
                          </span>
                        )}
                      </div>
                    </li>
                  );
                })}
              </ul>

              {matches.length > MAX_VISIBLE_RESULTS && (
                <div className="border-t border-border bg-canvas px-3 py-1.5 text-[11px] text-ink-muted">
                  Showing {MAX_VISIBLE_RESULTS} of {matches.length} matches — type more
                  of the ID to narrow
                </div>
              )}
            </>
          )}
        </div>
      )}
    </div>
  );
}
