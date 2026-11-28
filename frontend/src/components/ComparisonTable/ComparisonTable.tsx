import type { ReactNode } from 'react';

interface ComparisonTableProps {
  children: ReactNode;
}

/**
 * Clean, horizontally scrollable table wrapper for short, comparable data
 * (e.g. comparing two application methods or fee categories).
 */
export function ComparisonTable({ children }: ComparisonTableProps) {
  return (
    <div className="my-4 w-full max-w-full overflow-x-auto rounded-xl border border-[var(--qm-border-hairline)] bg-[var(--qm-bg-page)]">
      <table className="w-full min-w-[280px] sm:min-w-[360px] border-collapse text-left text-[13px] sm:text-[14px] leading-5">
        {children}
      </table>
    </div>
  );
}

