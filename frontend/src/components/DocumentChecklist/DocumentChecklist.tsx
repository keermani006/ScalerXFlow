import { useState } from 'react';
import { Check, FileCheck2 } from 'lucide-react';

interface DocumentChecklistProps {
  items: string[];
}

export function DocumentChecklist({ items }: DocumentChecklistProps) {
  const [checked, setChecked] = useState<Record<number, boolean>>({});

  if (items.length === 0) return null;

  const readyCount = Object.values(checked).filter(Boolean).length;

  const toggle = (index: number) => {
    setChecked((prev) => ({ ...prev, [index]: !prev[index] }));
  };

  return (
    <div className="rounded-xl border border-[var(--qm-border-hairline)] bg-[var(--qm-bg-page)] p-4">
      <div className="mb-3 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-[14px] font-medium text-[var(--qm-text-primary)]">
          <FileCheck2 className="h-4 w-4 text-[var(--qm-accent)]" strokeWidth={1.5} />
          <span>Document readiness checklist</span>
        </div>
        <span className="font-mono-meta text-[12px] text-[var(--qm-text-muted)]">
          {readyCount} of {items.length} ready
        </span>
      </div>

      <ul className="space-y-2" role="list">
        {items.map((item, idx) => {
          const isChecked = Boolean(checked[idx]);
          return (
            <li key={idx}>
              <button
                type="button"
                onClick={() => toggle(idx)}
                aria-pressed={isChecked}
                className="flex w-full items-start gap-3 rounded-lg px-2.5 py-2 text-left transition-colors duration-150 hover:bg-[var(--qm-bg-raised)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--qm-accent)]"
              >
                <span
                  className={`mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded border transition-colors duration-150 ${
                    isChecked
                      ? 'border-[var(--qm-accent)] bg-[var(--qm-accent)] text-[var(--qm-accent-text)]'
                      : 'border-[var(--qm-border-strong)] bg-[var(--qm-bg-card)]'
                  }`}
                >
                  {isChecked && <Check className="h-3 w-3" strokeWidth={2.2} />}
                </span>
                <span
                  className={`text-[14px] leading-5 transition-colors duration-150 ${
                    isChecked
                      ? 'text-[var(--qm-text-muted)] line-through'
                      : 'text-[var(--qm-text-primary)]'
                  }`}
                >
                  {item}
                </span>
              </button>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

