import { useEffect, useState } from 'react';
import { Loader2 } from 'lucide-react';
import { getTranslations, type LanguageCode } from '../../i18n';

interface LoadingStateProps {
  language?: LanguageCode;
}

export function LoadingState({ language = 'en' }: LoadingStateProps) {
  const [stageIndex, setStageIndex] = useState(0);
  const t = getTranslations(language);
  const stages = [t.loadingStage1, t.loadingStage2, t.loadingStage3];

  useEffect(() => {
    const timer = window.setInterval(() => {
      setStageIndex((prev) => (prev + 1 < stages.length ? prev + 1 : prev));
    }, 2400);
    return () => window.clearInterval(timer);
  }, [stages.length]);

  return (
    <div
      role="status"
      aria-live="polite"
      className="flex items-center gap-3 rounded-xl border border-[var(--qm-border-hairline)] bg-[var(--qm-bg-card)] px-4 py-3.5"
    >
      <Loader2
        className="h-4 w-4 shrink-0 animate-spin text-[var(--qm-accent)]"
        strokeWidth={1.5}
      />
      <div className="min-w-0 flex-1">
        <p className="text-[14px] font-medium text-[var(--qm-text-primary)]">
          {stages[stageIndex]}
        </p>
        <p className="text-[12px] text-[var(--qm-text-muted)]">
          {t.loadingSub}
        </p>
      </div>
    </div>
  );
}

