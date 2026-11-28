import { motion } from 'framer-motion';
import { Briefcase, HelpCircle, Loader2, Mic, AlertTriangle } from 'lucide-react';
import { getTranslations, type LanguageCode } from '../../i18n';
import type { Message } from '../../types/chat';
import { parsePreparationGuide } from '../../utils/parseGuide';
import { AdaptiveResponseRenderer } from '../AdaptiveResponseRenderer/AdaptiveResponseRenderer';
import { SourceList } from '../SourceList/SourceList';
import { ErrorState } from '../ErrorState/ErrorState';
import { MessageActions } from '../MessageActions/MessageActions';

interface MessageBubbleProps {
  message: Message;
  language?: LanguageCode;
  onRetry?: (query: string) => void;
  onPrepareVisit?: () => void;
  isPreparingVisit?: boolean;
}

export function MessageBubble({
  message,
  language = 'en',
  onRetry,
  onPrepareVisit,
  isPreparingVisit = false,
}: MessageBubbleProps) {
  const t = getTranslations(language);
  const isUser = message.role === 'user';

  if (isUser) {
    return (
      <motion.div
        initial={{ opacity: 0, y: 6 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.25, ease: [0.22, 1, 0.36, 1] }}
        className="flex justify-end"
      >
        <div className="max-w-[90%] sm:max-w-[75%] rounded-2xl rounded-tr-sm border border-[var(--qm-border-hairline)] bg-[var(--qm-bg-raised)] px-3.5 py-2.5 sm:px-4 sm:py-3">
          {message.voiceInput && (
            <div className="mb-1 flex items-center gap-1.5 text-[11px] font-medium text-[var(--qm-accent)]">
              <Mic className="h-3 w-3" strokeWidth={1.5} />
              <span>Dictated with Wispr Flow</span>
            </div>
          )}
          <p className="text-[15px] leading-6 text-[var(--qm-text-primary)] whitespace-pre-wrap">
            {message.content}
          </p>
        </div>
      </motion.div>
    );
  }

  if (message.isError) {
    return (
      <motion.div
        initial={{ opacity: 0, y: 6 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.25, ease: [0.22, 1, 0.36, 1] }}
      >
        <ErrorState
          message={message.content}
          onRetry={
            message.retryQuery && onRetry
              ? () => onRetry(message.retryQuery!)
              : undefined
          }
        />
      </motion.div>
    );
  }

  if (message.needsClarification) {
    return (
      <motion.div
        initial={{ opacity: 0, y: 6 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.3, ease: [0.22, 1, 0.36, 1] }}
        className="rounded-xl border border-[var(--qm-accent)]/25 bg-[var(--qm-bg-card)] p-4 sm:p-5"
      >
        <div className="flex items-start gap-3">
          <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-[var(--qm-accent-tint)] text-[var(--qm-accent)]">
            <HelpCircle className="h-4 w-4" strokeWidth={1.5} />
          </div>
          <div className="space-y-1.5">
            <p className="text-[12px] font-medium text-[var(--qm-accent)]">
              One quick detail needed
            </p>
            <p className="font-display text-[19px] leading-7 text-[var(--qm-text-primary)]">
              {message.clarificationQuestion || message.content}
            </p>
            <p className="text-[13px] text-[var(--qm-text-muted)]">
              Speak or type your answer below to continue.
            </p>
          </div>
        </div>
      </motion.div>
    );
  }

  const parsed = parsePreparationGuide(message.content, Boolean(message.service));
  const isServiceGuide = parsed.layout === 'service_guide';

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3, ease: [0.22, 1, 0.36, 1] }}
      className={
        isServiceGuide
          ? 'min-w-0 rounded-2xl border border-[var(--qm-border-hairline)] bg-[var(--qm-bg-card)] p-4 sm:p-6 shadow-[0_1px_2px_rgba(0,0,0,0.03)]'
          : 'min-w-0 py-2 px-1'
      }
    >
      <AdaptiveResponseRenderer
        content={message.content}
        service={message.service}
        stateName={message.stateName}
        district={message.district}
        hasStructuredSources={Boolean(message.sources && message.sources.length > 0)}
      />

      {message.errors && message.errors.length > 0 && (
        <div className="mt-4 flex items-start gap-2 rounded-lg border border-[var(--qm-warning)]/20 bg-[var(--qm-warning-bg)] px-3 py-2 text-[12px] text-[var(--qm-warning)]">
          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" strokeWidth={1.5} />
          <span>
            Some government web searches returned partial results. Verify details with your local office before visiting.
          </span>
        </div>
      )}

      {message.sources && <SourceList sources={message.sources} />}

      <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
        {onPrepareVisit &&
        message.status === 'ok' &&
        Boolean(message.service) ? (
          <button
            type="button"
            disabled={isPreparingVisit}
            onClick={onPrepareVisit}
            className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--qm-accent)]/30 bg-[var(--qm-accent-tint)] px-3 py-1.5 text-[12px] font-medium text-[var(--qm-accent)] transition-colors duration-150 hover:bg-[var(--qm-accent)] hover:text-[var(--qm-accent-text)] disabled:opacity-60 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--qm-accent)]"
          >
            {isPreparingVisit ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" strokeWidth={1.5} />
            ) : (
              <Briefcase className="h-3.5 w-3.5" strokeWidth={1.5} />
            )}
            <span>{isPreparingVisit ? t.preparingVisitBtn : t.prepareVisitBtn}</span>
          </button>
        ) : (
          <span />
        )}
        <MessageActions content={message.content} />
      </div>
    </motion.div>
  );
}
