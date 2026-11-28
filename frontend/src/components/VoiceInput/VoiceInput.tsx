import { Mic, Info, X } from 'lucide-react';
import { useState } from 'react';

interface VoiceInputProps {
  isDictationReady: boolean;
  hasText: boolean;
  onActivateDictation: () => void;
  onStopDictation: () => void;
}

/**
 * Wispr Flow Voice-First Dock
 *
 * Wispr Flow operates as a system-level dictation engine across macOS, Windows, and iOS,
 * typing natural speech directly into whichever text input currently holds cursor focus.
 * Because Wispr Flow does not expose a public client-side JavaScript SDK for arbitrary web
 * origins, QueueMitra pairs an explicit "Ready for Wispr Flow" cursor-focus dock with
 * live input detection—never faking a browser microphone API as Wispr Flow.
 */
export function VoiceInput({
  isDictationReady,
  hasText,
  onActivateDictation,
  onStopDictation,
}: VoiceInputProps) {
  const [showInfo, setShowInfo] = useState(false);

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={isDictationReady ? onStopDictation : onActivateDictation}
            aria-pressed={isDictationReady}
            className={`inline-flex items-center gap-2 rounded-lg px-3 py-2 text-[13px] font-medium transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--qm-accent)] ${
              isDictationReady
                ? 'bg-[var(--qm-accent)] text-[var(--qm-accent-text)]'
                : 'border border-[var(--qm-border-strong)] bg-[var(--qm-bg-page)] text-[var(--qm-text-primary)] hover:bg-[var(--qm-bg-raised)]'
            }`}
          >
            <Mic className="h-4 w-4" strokeWidth={1.5} />
            <span>
              {isDictationReady
                ? hasText
                  ? 'Wispr Flow active — review or send'
                  : 'Waiting for Wispr Flow voice input'
                : 'Speak with Wispr Flow'}
            </span>
          </button>

          {isDictationReady && (
            <span className="hidden sm:inline-flex items-center gap-1.5 text-[12px] text-[var(--qm-text-secondary)]">
              <span>Press</span>
              <kbd className="font-mono-meta rounded border border-[var(--qm-border-strong)] bg-[var(--qm-bg-page)] px-1.5 py-0.5 text-[11px] text-[var(--qm-text-primary)]">
                Fn
              </kbd>
              <span>or your Wispr Flow hotkey and speak</span>
            </span>
          )}
        </div>

        <button
          type="button"
          onClick={() => setShowInfo((prev) => !prev)}
          aria-expanded={showInfo}
          aria-label="How Wispr Flow works with QueueMitra"
          className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-[12px] text-[var(--qm-text-muted)] transition-colors duration-150 hover:bg-[var(--qm-bg-raised)] hover:text-[var(--qm-text-primary)]"
        >
          <Info className="h-3.5 w-3.5" strokeWidth={1.5} />
          <span className="hidden sm:inline">How Wispr Flow works</span>
        </button>
      </div>

      {showInfo && (
        <div className="flex items-start justify-between gap-3 rounded-lg border border-[var(--qm-border-hairline)] bg-[var(--qm-bg-page)] px-3 py-2.5 text-[12px] leading-5 text-[var(--qm-text-secondary)]">
          <p>
            Click <strong>Speak with Wispr Flow</strong> to focus the text box, then trigger Wispr Flow on your device (for example, hold <kbd className="font-mono-meta rounded border border-[var(--qm-border-strong)] px-1 text-[11px]">Fn</kbd> on macOS or use the Wispr Flow keyboard on mobile). Your spoken words appear directly here in English, Hindi, or regional languages for review before sending.
          </p>
          <button
            type="button"
            onClick={() => setShowInfo(false)}
            aria-label="Close Wispr Flow instructions"
            className="shrink-0 rounded p-0.5 text-[var(--qm-text-muted)] hover:text-[var(--qm-text-primary)]"
          >
            <X className="h-3.5 w-3.5" strokeWidth={1.5} />
          </button>
        </div>
      )}
    </div>
  );
}

