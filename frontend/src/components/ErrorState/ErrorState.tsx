import { AlertCircle, RotateCcw } from 'lucide-react';

interface ErrorStateProps {
  message: string;
  onRetry?: () => void;
}

export function ErrorState({ message, onRetry }: ErrorStateProps) {
  return (
    <div
      role="alert"
      className="rounded-xl border border-[var(--qm-error)]/20 bg-[var(--qm-error-bg)] p-4 text-[var(--qm-text-primary)]"
    >
      <div className="flex items-start gap-3">
        <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[var(--qm-error)]" strokeWidth={1.5} />
        <div className="flex-1 space-y-2">
          <p className="text-[14px] font-medium text-[var(--qm-error)]">
            Unable to complete this request
          </p>
          <p className="text-[13px] leading-5 text-[var(--qm-text-secondary)]">
            {message}
          </p>
          {onRetry && (
            <button
              type="button"
              onClick={onRetry}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--qm-border-strong)] bg-[var(--qm-bg-card)] px-3 py-1.5 text-[13px] font-medium text-[var(--qm-text-primary)] transition-colors duration-150 hover:bg-[var(--qm-bg-raised)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--qm-accent)]"
            >
              <RotateCcw className="h-3.5 w-3.5" strokeWidth={1.5} />
              <span>Retry</span>
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

