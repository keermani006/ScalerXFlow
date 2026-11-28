import { useEffect, useRef } from 'react';
import { ArrowRight } from 'lucide-react';
import type { Message } from '../../types/chat';
import { getTranslations, type LanguageCode } from '../../i18n';
import { MessageBubble } from '../MessageBubble/MessageBubble';
import { LoadingState } from '../LoadingState/LoadingState';

const EXAMPLE_QUERIES: Record<LanguageCode, string[]> = {
  en: [
    'I need an income certificate.',
    'How do I apply for a caste certificate?',
    'Where can I renew my driving licence?',
    'What documents should I carry for a pension application?',
  ],
  te: [
    'నాకు ఆదాయ ధృవీకరణ పత్రం (Income Certificate) కావాలి.',
    'కులం ధృవీకరణ పత్రం (Caste Certificate) కోసం ఎలా దరఖాస్తు చేయాలి?',
    'నా డ్రైవింగ్ లైసెన్స్ ఎక్కడ రెన్యూవల్ చేయాలి?',
    'పెన్షన్ దరఖాస్తుకు ఏ పత్రాలు తీసుకెళ్ళాలి?',
  ],
  hi: [
    'मुझे आय प्रमाण पत्र (Income Certificate) बनवाना है।',
    'जाति प्रमाण पत्र (Caste Certificate) के लिए आवेदन कैसे करें?',
    'मैं अपना ड्राइविंग लाइसेंस कहाँ रिन्यू करा सकता हूँ?',
    'पेंशन आवेदन के लिए कौन से दस्तावेज़ ले जाने चाहिए?',
  ],
};

interface ChatWindowProps {
  messages: Message[];
  isLoading: boolean;
  language?: LanguageCode;
  onSelectExample: (query: string) => void;
  onRetry: (query: string) => void;
  onPrepareVisit?: () => void;
  isPreparingVisit?: boolean;
}

export function ChatWindow({
  messages,
  isLoading,
  language = 'en',
  onSelectExample,
  onRetry,
  onPrepareVisit,
  isPreparingVisit = false,
}: ChatWindowProps) {
  const bottomRef = useRef<HTMLDivElement>(null);
  const t = getTranslations(language);
  const examples = EXAMPLE_QUERIES[language] || EXAMPLE_QUERIES.en;

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [messages, isLoading]);

  if (messages.length === 0 && !isLoading) {
    return (
      <div className="flex flex-1 flex-col justify-center py-6 sm:py-12">
        <div className="space-y-5 sm:space-y-6">
          <div className="space-y-2.5 sm:space-y-3">
            <p className="text-[12px] sm:text-[13px] font-medium text-[var(--qm-accent)]">
              {t.heroEyebrow}
            </p>
            <h1 className="font-display text-[30px] min-[360px]:text-[34px] sm:text-[48px] font-normal leading-[1.1] tracking-[-0.02em] text-[var(--qm-text-primary)]">
              {t.heroTitleLine1}
              <br />
              {t.heroTitleLine2}
            </h1>
            <p className="max-w-[36rem] text-[15px] sm:text-[16px] leading-6 sm:leading-7 text-[var(--qm-text-secondary)]">
              {t.heroSubtitle}
            </p>
          </div>

          <div className="space-y-2.5 pt-1 sm:pt-2">
            <p className="text-[13px] font-medium text-[var(--qm-text-muted)]">
              {t.tryAsking}
            </p>
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
              {examples.map((example) => (
                <button
                  key={example}
                  type="button"
                  onClick={() => onSelectExample(example)}
                  className="group flex min-h-[48px] items-center justify-between gap-3 rounded-xl border border-[var(--qm-border-hairline)] bg-[var(--qm-bg-card)]/92 backdrop-blur-[2px] px-4 py-3 text-left text-[14px] leading-5 text-[var(--qm-text-primary)] transition-colors duration-150 hover:border-[var(--qm-border-strong)] hover:bg-[var(--qm-bg-raised)] active:bg-[var(--qm-bg-raised)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--qm-accent)]"
                >
                  <span>{example}</span>
                  <ArrowRight
                    className="h-4 w-4 shrink-0 text-[var(--qm-text-muted)] transition-transform duration-150 group-hover:translate-x-0.5 group-hover:text-[var(--qm-accent)]"
                    strokeWidth={1.5}
                  />
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="flex-1 space-y-4 py-6" aria-live="polite">
      {messages.map((msg) => (
        <MessageBubble
          key={msg.id}
          message={msg}
          language={language}
          onRetry={onRetry}
          onPrepareVisit={onPrepareVisit}
          isPreparingVisit={isPreparingVisit}
        />
      ))}
      {isLoading && <LoadingState language={language} />}
      <div ref={bottomRef} className="h-2" />
    </div>
  );
}

