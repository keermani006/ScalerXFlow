import { AlertTriangle } from 'lucide-react';
import { MarkdownRenderer } from '../MarkdownRenderer/MarkdownRenderer';

interface InformationNoticeProps {
  title?: string;
  content: string;
}

/**
 * Restrained notice component for unverified details, missing fees,
 * conflicting sources, or items requiring local confirmation.
 */
export function InformationNotice({
  title = 'Information requiring confirmation',
  content,
}: InformationNoticeProps) {
  return (
    <div
      role="note"
      className="rounded-xl border border-[var(--qm-warning)]/25 bg-[var(--qm-warning-bg)] px-4 py-3"
    >
      <div className="flex items-start gap-2.5">
        <AlertTriangle
          className="mt-0.5 h-4 w-4 shrink-0 text-[var(--qm-warning)]"
          strokeWidth={1.5}
        />
        <div className="min-w-0 flex-1 space-y-1">
          <p className="text-[13px] font-medium text-[var(--qm-warning)]">{title}</p>
          <div className="text-[14px] leading-5 text-[var(--qm-text-secondary)]">
            <MarkdownRenderer content={content} />
          </div>
        </div>
      </div>
    </div>
  );
}

