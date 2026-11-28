interface WelcomeBackgroundProps {
  visible: boolean;
}

/**
 * Dedicated, non-intrusive background illustration layer shown ONLY on the
 * empty welcome screen (0 messages, no active Visit Kit, not loading).
 *
 * - Mobile: anchored gently at the lower viewport (44vh) with a top fade so
 *   hero typography and the composer stay crisp and uncluttered.
 * - Desktop: full editorial composition with subtle ivory gradient veil.
 * - Solid warm-ivory fallback (`bg-[var(--qm-bg-page)]`) prevents layout shifts.
 * - Respects `prefers-reduced-motion` via `motion-reduce:transition-none`.
 */
export function WelcomeBackground({ visible }: WelcomeBackgroundProps) {
  return (
    <div
      aria-hidden="true"
      data-testid="welcome-background"
      data-visible={visible ? 'true' : 'false'}
      className={`pointer-events-none absolute inset-0 z-0 overflow-hidden bg-[var(--qm-bg-page)] transition-opacity duration-500 ease-out motion-reduce:transition-none print:hidden ${
        visible ? 'opacity-100' : 'opacity-0'
      }`}
    >
      <div className="absolute inset-x-0 bottom-0 h-[44vh] sm:inset-0 sm:h-full">
        <img
          src="/images/welcome-civic-bg.jpg"
          alt=""
          decoding="async"
          fetchPriority="high"
          className="h-full w-full select-none object-cover object-right-bottom opacity-65 sm:object-bottom sm:opacity-95"
        />
        <div className="absolute inset-0 bg-gradient-to-b from-[var(--qm-bg-page)] via-[var(--qm-bg-page)]/65 to-[var(--qm-bg-page)]/88 sm:from-[var(--qm-bg-page)]/80 sm:via-[var(--qm-bg-page)]/52 sm:to-[var(--qm-bg-page)]/70" />
      </div>
    </div>
  );
}
