import { useState } from 'react';
import { Check, Copy } from 'lucide-react';

interface MessageActionsProps {
  content: string;
}

export function MessageActions({ content }: MessageActionsProps) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(content);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      // Clipboard API unavailable
    }
  };

  return (
    <div className="flex items-center gap-2">
      <button
        type="button"
        onClick={handleCopy}
        aria-label={copied ? 'Response copied' : 'Copy response'}
        className="inline-flex items-center gap-1.5 rounded-lg px-2 py-1 text-[12px] font-medium text-[var(--qm-text-muted)] transition-colors duration-150 hover:bg-[var(--qm-bg-raised)] hover:text-[var(--qm-text-primary)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--qm-accent)]"
      >
        {copied ? (
          <>
            <Check className="h-3.5 w-3.5 text-[var(--qm-positive)]" strokeWidth={1.75} />
            <span className="text-[var(--qm-positive)]">Copied</span>
          </>
        ) : (
          <>
            <Copy className="h-3.5 w-3.5" strokeWidth={1.5} />
            <span>Copy</span>
          </>
        )}
      </button>
    </div>
  );
}

