import { useCallback, useEffect, useRef, useState } from 'react';
import { ArrowUp, Info, MapPin, Mic, X } from 'lucide-react';
import { getTranslations, type LanguageCode } from '../../i18n';
import { LocationSelector } from '../Location/LocationSelector';
import type { LocationContext } from '../../types/chat';

const MIN_TEXTAREA_HEIGHT = 48;
const MAX_TEXTAREA_HEIGHT = 192;

interface ChatInputProps {
  onSend: (query: string, voiceInput: boolean, location: LocationContext) => void;
  disabled?: boolean;
  pendingClarification?: string | null;
  location: LocationContext;
  onLocationChange: (loc: LocationContext) => void;
  onSubmitLocation?: (
    loc: LocationContext,
    locationType: 'service_jurisdiction' | 'current_location',
    source: 'manual_location_selector' | 'gps_user_confirmed'
  ) => Promise<void>;
  isSubmittingLocation?: boolean;
  accessToken?: string;
  language?: LanguageCode;
}

export function ChatInput({
  onSend,
  disabled = false,
  pendingClarification,
  location,
  onLocationChange,
  onSubmitLocation,
  isSubmittingLocation = false,
  accessToken,
  language = 'en',
}: ChatInputProps) {
  const t = getTranslations(language);
  const [text, setText] = useState('');
  const [isDictationReady, setIsDictationReady] = useState(false);
  const [usedVoice, setUsedVoice] = useState(false);
  const [showLocationBar, setShowLocationBar] = useState(false);
  const [showWisprInfo, setShowWisprInfo] = useState(false);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const adjustHeight = useCallback(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = 'auto';
    const nextHeight = Math.min(
      Math.max(el.scrollHeight, MIN_TEXTAREA_HEIGHT),
      MAX_TEXTAREA_HEIGHT
    );
    el.style.height = `${nextHeight}px`;
    el.style.overflowY = el.scrollHeight > MAX_TEXTAREA_HEIGHT ? 'auto' : 'hidden';
  }, []);

  // Re-measure whenever `text` changes (keyboard, paste, or Wispr Flow dictation)
  useEffect(() => {
    adjustHeight();
  }, [text, adjustHeight]);

  const handleToggleDictation = () => {
    if (isDictationReady) {
      setIsDictationReady(false);
    } else {
      setIsDictationReady(true);
      setUsedVoice(true);
      textareaRef.current?.focus();
    }
  };

  const handleChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    const next = e.target.value;
    setText(next);
    if (isDictationReady && next.trim().length > 0) {
      setUsedVoice(true);
    }
    if (next.length === 0 && !isDictationReady) {
      setUsedVoice(false);
    }
  };

  const submit = () => {
    const trimmed = text.trim();
    if (!trimmed || disabled) return;
    onSend(trimmed, usedVoice || isDictationReady, location);
    setText('');
    setIsDictationReady(false);
    setUsedVoice(false);
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      submit();
    }
  };

  const wordCount = text.trim() ? text.trim().split(/\s+/).length : 0;
  const hasLocation = Boolean(location.state || location.district);

  return (
    <div
      className={`rounded-2xl border bg-[var(--qm-bg-card)] px-3 pt-2.5 pb-2 sm:px-3.5 transition-colors duration-150 ${
        isDictationReady
          ? 'border-[var(--qm-accent)] shadow-[0_2px_10px_rgba(23,59,45,0.08)]'
          : 'border-[var(--qm-border-strong)] shadow-[0_1px_3px_rgba(0,0,0,0.04)]'
      }`}
    >
      {/* Pending clarification context (compact single line) */}
      {pendingClarification && (
        <div className="mb-1.5 truncate rounded-md bg-[var(--qm-accent-tint)] px-2.5 py-1 text-[12px] text-[var(--qm-accent)]">
          Replying to: <span className="font-medium">{pendingClarification}</span>
        </div>
      )}

      {/* Collapsible Wispr Flow instructions */}
      {showWisprInfo && (
        <div className="mb-2 flex items-start justify-between gap-2 rounded-lg border border-[var(--qm-border-hairline)] bg-[var(--qm-bg-page)] px-3 py-2 text-[12px] leading-5 text-[var(--qm-text-secondary)]">
          <div className="space-y-1">
            <p className="font-medium text-[var(--qm-text-primary)]">{t.wisprStepsTitle}</p>
            <ul className="space-y-0.5 text-[12px]">
              <li>{t.wisprStep1}</li>
              <li>{t.wisprStep2}</li>
              <li>{t.wisprStep3}</li>
              <li>{t.wisprStep4}</li>
            </ul>
          </div>
          <button
            type="button"
            onClick={() => setShowWisprInfo(false)}
            aria-label="Close Wispr Flow instructions"
            className="shrink-0 rounded p-0.5 text-[var(--qm-text-muted)] hover:text-[var(--qm-text-primary)]"
          >
            <X className="h-3.5 w-3.5" strokeWidth={1.5} />
          </button>
        </div>
      )}

      {/* Auto-growing controlled textarea (48px initial -> 192px max) */}
      <div>
        <label htmlFor="queuemitra-query-input" className="sr-only">
          Ask about an Indian government service
        </label>
        <textarea
          id="queuemitra-query-input"
          ref={textareaRef}
          rows={1}
          value={text}
          onChange={handleChange}
          onInput={adjustHeight}
          onPaste={() => requestAnimationFrame(adjustHeight)}
          onKeyDown={handleKeyDown}
          onFocus={() => {
            if (isDictationReady) setUsedVoice(true);
          }}
          disabled={disabled}
          style={{
            height: `${MIN_TEXTAREA_HEIGHT}px`,
            minHeight: `${MIN_TEXTAREA_HEIGHT}px`,
            maxHeight: `${MAX_TEXTAREA_HEIGHT}px`,
            overflowY: 'hidden',
          }}
          placeholder={
            isDictationReady
              ? t.wisprPlaceholder
              : pendingClarification
                ? t.clarificationPlaceholder
                : t.askPlaceholder
          }
          className="w-full resize-none bg-transparent py-2 text-[16px] sm:text-[15px] leading-6 text-[var(--qm-text-primary)] placeholder:text-[var(--qm-text-muted)] transition-[height] duration-100 ease-out focus:outline-none disabled:opacity-60"
        />
      </div>

      {/* Optional GPS & manual location selector */}
      {showLocationBar && (
        <LocationSelector
          location={location}
          accessToken={accessToken}
          onLocationChange={onLocationChange}
          onSubmitLocation={onSubmitLocation}
          isSubmittingLocation={isSubmittingLocation}
          onClose={() => setShowLocationBar(false)}
        />
      )}

      {/* Compact bottom toolbar: Voice input, Location, Subtle info, Word count, Send */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--qm-border-hairline)] pt-2">
        <div className="flex flex-wrap items-center gap-1.5 min-w-0">
          <button
            type="button"
            onClick={handleToggleDictation}
            aria-pressed={isDictationReady}
            className={`inline-flex min-h-[40px] sm:h-8 sm:min-h-0 items-center gap-1.5 rounded-lg px-2.5 text-[12px] font-medium transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--qm-accent)] ${
              isDictationReady
                ? 'bg-[var(--qm-accent)] text-[var(--qm-accent-text)]'
                : 'border border-[var(--qm-border-strong)] bg-[var(--qm-bg-page)] text-[var(--qm-text-primary)] hover:bg-[var(--qm-bg-raised)]'
            }`}
          >
            <Mic className="h-3.5 w-3.5 shrink-0" strokeWidth={1.5} />
            <span className="truncate">
              {isDictationReady
                ? text.trim()
                  ? t.wisprActive
                  : t.waitingForVoice
                : t.speakWithWispr}
            </span>
          </button>

          <button
            type="button"
            onClick={() => setShowLocationBar((prev) => !prev)}
            className={`inline-flex min-h-[40px] sm:h-8 sm:min-h-0 items-center gap-1 rounded-lg px-2.5 sm:px-2 text-[12px] font-medium transition-colors duration-150 ${
              hasLocation || showLocationBar
                ? 'bg-[var(--qm-accent-tint)] text-[var(--qm-accent)]'
                : 'text-[var(--qm-text-muted)] hover:bg-[var(--qm-bg-raised)] hover:text-[var(--qm-text-primary)]'
            }`}
          >
            <MapPin className="h-3.5 w-3.5 shrink-0" strokeWidth={1.5} />
            <span className="max-w-[110px] sm:max-w-[140px] truncate">
              {hasLocation
                ? [location.district, location.state].filter(Boolean).join(', ')
                : t.locationBtn}
            </span>
          </button>

          <button
            type="button"
            onClick={() => setShowWisprInfo((prev) => !prev)}
            aria-expanded={showWisprInfo}
            aria-label={t.howWisprWorks}
            className="inline-flex min-h-[40px] min-w-[40px] sm:h-8 sm:min-h-0 sm:min-w-0 items-center justify-center gap-1 rounded-lg px-1.5 text-[11px] text-[var(--qm-text-muted)] transition-colors duration-150 hover:bg-[var(--qm-bg-raised)] hover:text-[var(--qm-text-secondary)]"
          >
            <Info className="h-3.5 w-3.5" strokeWidth={1.5} />
            <span className="hidden sm:inline">{t.howWisprWorks}</span>
          </button>
        </div>

        <div className="flex items-center gap-2 ml-auto">
          {wordCount > 0 && (
            <span className="font-mono-meta hidden sm:inline text-[11px] text-[var(--qm-text-muted)]">
              {wordCount} {wordCount === 1 ? 'word' : 'words'}
            </span>
          )}

          <button
            type="button"
            onClick={submit}
            disabled={disabled || !text.trim()}
            aria-label="Send query"
            className="inline-flex min-h-[40px] sm:h-8 sm:min-h-0 items-center gap-1.5 rounded-lg bg-[var(--qm-accent)] px-4 sm:px-3.5 text-[13px] font-medium text-[var(--qm-accent-text)] transition-colors duration-150 hover:bg-[var(--qm-accent-hover)] disabled:cursor-not-allowed disabled:opacity-40 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--qm-accent)]"
          >
            <span>{t.sendBtn}</span>
            <ArrowUp className="h-3.5 w-3.5" strokeWidth={1.75} />
          </button>
        </div>
      </div>
    </div>
  );
}
