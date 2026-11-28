import ReactMarkdown, { type Components } from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { ComparisonTable } from '../ComparisonTable/ComparisonTable';
import { transformOversizedTables } from '../../utils/parseGuide';

interface MarkdownRendererProps {
  content: string;
  className?: string;
}

const components: Components = {
  h1: ({ children }) => (
    <h2 className="font-display mt-5 mb-2 first:mt-0 text-[22px] font-normal leading-7 text-[var(--qm-text-primary)]">
      {children}
    </h2>
  ),
  h2: ({ children }) => (
    <h3 className="mt-5 mb-2 first:mt-0 text-[16px] font-medium leading-6 text-[var(--qm-text-primary)]">
      {children}
    </h3>
  ),
  h3: ({ children }) => (
    <h4 className="mt-4 mb-1.5 first:mt-0 text-[15px] font-medium leading-6 text-[var(--qm-text-primary)]">
      {children}
    </h4>
  ),
  p: ({ children }) => (
    <p className="mb-3 last:mb-0 text-[15px] leading-[1.65] text-[var(--qm-text-primary)]">
      {children}
    </p>
  ),
  ul: ({ children }) => (
    <ul className="mb-3 ml-5 list-disc space-y-1.5 text-[15px] leading-[1.6] text-[var(--qm-text-primary)]">
      {children}
    </ul>
  ),
  ol: ({ children }) => (
    <ol className="mb-3 ml-5 list-decimal space-y-1.5 text-[15px] leading-[1.6] text-[var(--qm-text-primary)]">
      {children}
    </ol>
  ),
  li: ({ children }) => <li className="pl-1">{children}</li>,
  strong: ({ children }) => (
    <strong className="font-medium text-[var(--qm-text-primary)]">{children}</strong>
  ),
  em: ({ children }) => (
    <span className="text-[var(--qm-text-secondary)]">{children}</span>
  ),
  hr: () => <hr className="my-5 border-[var(--qm-border-hairline)]" />,
  blockquote: ({ children }) => (
    <blockquote className="my-3 border-l-2 border-[var(--qm-accent)]/40 pl-3.5 text-[14px] leading-6 text-[var(--qm-text-secondary)]">
      {children}
    </blockquote>
  ),
  a: ({ href, children }) => (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      className="break-words font-medium text-[var(--qm-accent)] underline decoration-[var(--qm-accent)]/35 underline-offset-2 transition-colors duration-150 hover:decoration-[var(--qm-accent)]"
    >
      {children}
    </a>
  ),
  code: ({ children }) => (
    <code className="font-mono-meta rounded bg-[var(--qm-bg-raised)] px-1.5 py-0.5 text-[13px] text-[var(--qm-text-primary)]">
      {children}
    </code>
  ),
  table: ({ children }) => <ComparisonTable>{children}</ComparisonTable>,
  thead: ({ children }) => (
    <thead className="border-b border-[var(--qm-border-hairline)] bg-[var(--qm-bg-raised)]/60 text-[13px] font-medium text-[var(--qm-text-primary)]">
      {children}
    </thead>
  ),
  th: ({ children }) => <th className="px-3.5 py-2.5 font-medium">{children}</th>,
  td: ({ children }) => (
    <td className="border-t border-[var(--qm-border-hairline)] px-3.5 py-2.5 align-top text-[var(--qm-text-secondary)]">
      {children}
    </td>
  ),
};

export function MarkdownRenderer({ content, className = '' }: MarkdownRendererProps) {
  const { text } = transformOversizedTables(content);

  return (
    <div className={`max-w-[68ch] break-words ${className}`}>
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={components}>
        {text}
      </ReactMarkdown>
    </div>
  );
}

