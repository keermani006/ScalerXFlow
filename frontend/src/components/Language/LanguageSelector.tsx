import { ChevronDown, Languages } from 'lucide-react';
import { SUPPORTED_LANGUAGES, type LanguageCode } from '../../i18n';

interface LanguageSelectorProps {
  value: LanguageCode;
  onChange: (lang: LanguageCode) => void;
}

export function LanguageSelector({ value, onChange }: LanguageSelectorProps) {
  const entries = Object.entries(SUPPORTED_LANGUAGES) as Array<
    [LanguageCode, { label: string; nativeLabel: string }]
  >;

  return (
    <>
      {/* Mobile compact touch-friendly dropdown (< 640px) */}
      <div className="relative inline-flex items-center sm:hidden">
        <Languages
          className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-[var(--qm-accent)]"
          strokeWidth={1.5}
          aria-hidden="true"
        />
        <select
          aria-label="Preferred language"
          value={value}
          onChange={(e) => onChange(e.target.value as LanguageCode)}
          className="min-h-[40px] appearance-none rounded-lg border border-[var(--qm-border-hairline)] bg-[var(--qm-bg-card)] pl-8 pr-7 text-[13px] font-medium text-[var(--qm-text-primary)] focus:border-[var(--qm-accent)] focus:outline-none"
        >
          {entries.map(([code, meta]) => (
            <option key={code} value={code}>
              {meta.nativeLabel}
            </option>
          ))}
        </select>
        <ChevronDown
          className="pointer-events-none absolute right-2 h-3.5 w-3.5 text-[var(--qm-text-muted)]"
          strokeWidth={1.5}
          aria-hidden="true"
        />
      </div>

      {/* Tablet & Desktop segmented selector (>= 640px) */}
      <div
        className="hidden sm:inline-flex items-center gap-1 rounded-lg border border-[var(--qm-border-hairline)] bg-[var(--qm-bg-card)] p-0.5"
        role="group"
        aria-label="Preferred language"
      >
        <Languages
          className="ml-1.5 mr-0.5 h-3.5 w-3.5 text-[var(--qm-text-muted)]"
          strokeWidth={1.5}
        />
        {entries.map(([code, meta]) => {
          const active = value === code;
          return (
            <button
              key={code}
              type="button"
              onClick={() => onChange(code)}
              aria-pressed={active}
              title={meta.label}
              className={`rounded-md px-2 py-1 text-[12px] font-medium transition-colors duration-150 ${
                active
                  ? 'bg-[var(--qm-accent)] text-[var(--qm-accent-text)]'
                  : 'text-[var(--qm-text-secondary)] hover:bg-[var(--qm-bg-raised)] hover:text-[var(--qm-text-primary)]'
              }`}
            >
              {meta.nativeLabel}
            </button>
          );
        })}
      </div>
    </>
  );
}
