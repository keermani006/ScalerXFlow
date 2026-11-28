import { useState } from 'react';
import { ChevronDown, ChevronUp, ExternalLink, ShieldCheck, Globe } from 'lucide-react';
import type { SourceRef } from '../../types/chat';

interface SourceListProps {
  sources: SourceRef[];
}

export function SourceList({ sources }: SourceListProps) {
  const [expanded, setExpanded] = useState(false);

  if (!sources || sources.length === 0) return null;

  const officialCount = sources.filter((s) => s.official_domain).length;

  return (
    <div className="mt-4 border-t border-[var(--qm-border-hairline)] pt-3">
      <button
        type="button"
        onClick={() => setExpanded((prev) => !prev)}
        aria-expanded={expanded}
        className="flex w-full items-center justify-between gap-2 rounded-lg py-1.5 text-left text-[13px] text-[var(--qm-text-secondary)] transition-colors duration-150 hover:text-[var(--qm-text-primary)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--qm-accent)]"
      >
        <div className="flex items-center gap-2">
          <span className="font-medium text-[var(--qm-text-primary)]">
            Sources ({sources.length})
          </span>
          {officialCount > 0 && (
            <span className="font-mono-meta text-[12px] text-[var(--qm-positive)]">
              {officialCount} .gov.in / .nic.in
            </span>
          )}
        </div>
        {expanded ? (
          <ChevronUp className="h-4 w-4 text-[var(--qm-text-muted)]" strokeWidth={1.5} />
        ) : (
          <ChevronDown className="h-4 w-4 text-[var(--qm-text-muted)]" strokeWidth={1.5} />
        )}
      </button>

      {expanded && (
        <div className="mt-2 space-y-2">
          <p className="text-[12px] leading-4 text-[var(--qm-text-muted)]">
            A .gov.in or .nic.in domain indicates a government portal, though individual pages should still be checked for recent updates.
          </p>
          <ul className="space-y-1.5" role="list">
            {sources.map((source, idx) => {
              let hostname = '';
              try {
                hostname = new URL(source.url).hostname;
              } catch {
                hostname = source.url;
              }

              return (
                <li
                  key={`${source.url}-${idx}`}
                  className="flex items-start justify-between gap-3 rounded-lg border border-[var(--qm-border-hairline)] bg-[var(--qm-bg-page)] px-3 py-2.5"
                >
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <span className="font-mono-meta text-[12px] text-[var(--qm-text-muted)]">
                        [{idx + 1}]
                      </span>
                      <a
                        href={source.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="truncate text-[13px] font-medium text-[var(--qm-text-primary)] underline decoration-[var(--qm-border-strong)] underline-offset-2 transition-colors duration-150 hover:text-[var(--qm-accent)]"
                      >
                        {source.title || hostname}
                      </a>
                    </div>
                    <div className="mt-1 flex flex-wrap items-center gap-2 pl-6">
                      <span className="font-mono-meta truncate text-[11px] text-[var(--qm-text-muted)]">
                        {hostname}
                      </span>
                      <span className="text-[var(--qm-border-strong)]">·</span>
                      {source.official_domain ? (
                        <span className="inline-flex items-center gap-1 text-[11px] font-medium text-[var(--qm-positive)]">
                          <ShieldCheck className="h-3.5 w-3.5" strokeWidth={1.5} />
                          Government domain indicator
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 text-[11px] text-[var(--qm-text-muted)]">
                          <Globe className="h-3.5 w-3.5" strokeWidth={1.5} />
                          Other domain — verify authority
                        </span>
                      )}
                    </div>
                  </div>
                  <a
                    href={source.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    aria-label={`Open ${source.title || hostname} in new tab`}
                    className="mt-0.5 shrink-0 rounded p-1 text-[var(--qm-text-muted)] transition-colors duration-150 hover:bg-[var(--qm-bg-raised)] hover:text-[var(--qm-text-primary)]"
                  >
                    <ExternalLink className="h-3.5 w-3.5" strokeWidth={1.5} />
                  </a>
                </li>
              );
            })}
          </ul>
        </div>
      )}
    </div>
  );
}

