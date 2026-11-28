import { MarkdownRenderer } from '../MarkdownRenderer/MarkdownRenderer';

interface ApplicationStepsProps {
  steps: string[];
}

/**
 * Vertical numbered timeline for step-by-step government application procedures.
 */
export function ApplicationSteps({ steps }: ApplicationStepsProps) {
  if (steps.length === 0) return null;

  return (
    <ol className="relative space-y-4 border-l border-[var(--qm-border-strong)] pl-5 ml-2.5">
      {steps.map((step, index) => (
        <li key={index} className="relative">
          <span
            aria-hidden="true"
            className="font-mono-meta absolute -left-[31px] top-0.5 flex h-5 w-5 items-center justify-center rounded-full border border-[var(--qm-accent)]/40 bg-[var(--qm-bg-card)] text-[11px] font-medium text-[var(--qm-accent)]"
          >
            {index + 1}
          </span>
          <div className="text-[15px] leading-6 text-[var(--qm-text-primary)]">
            <MarkdownRenderer content={step} />
          </div>
        </li>
      ))}
    </ol>
  );
}

