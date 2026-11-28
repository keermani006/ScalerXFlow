import { MapPin } from 'lucide-react';
import type { ParsedGuide, StructuredServiceGuide } from '../../utils/parseGuide';
import { MarkdownRenderer } from '../MarkdownRenderer/MarkdownRenderer';
import { ApplicationSteps } from '../ApplicationSteps/ApplicationSteps';
import { DocumentChecklist } from '../DocumentChecklist/DocumentChecklist';
import { InformationNotice } from '../InformationNotice/InformationNotice';

interface ServiceGuideProps {
  parsed?: ParsedGuide;
  structured?: StructuredServiceGuide;
  service?: string | null;
  stateName?: string | null;
  district?: string | null;
  hasStructuredSources?: boolean;
}

export function ServiceGuide({
  parsed,
  structured,
  service,
  stateName,
  district,
  hasStructuredSources = false,
}: ServiceGuideProps) {
  const jurisdiction = [district, stateName].filter(Boolean).join(', ');
  const displayTitle = structured?.title || service;

  // Render validated structured JSON guide if provided
  if (structured) {
    return (
      <article className="space-y-5">
        {(displayTitle || jurisdiction) && (
          <header className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--qm-border-hairline)] pb-3">
            {displayTitle && (
              <h3 className="font-display text-[22px] font-normal leading-7 capitalize text-[var(--qm-text-primary)]">
                {displayTitle}
              </h3>
            )}
            {jurisdiction && (
              <span className="inline-flex items-center gap-1.5 rounded-md border border-[var(--qm-border-hairline)] bg-[var(--qm-bg-page)] px-2.5 py-1 text-[12px] font-medium text-[var(--qm-text-secondary)]">
                <MapPin className="h-3.5 w-3.5 text-[var(--qm-accent)]" strokeWidth={1.5} />
                {jurisdiction}
              </span>
            )}
          </header>
        )}

        {structured.summary && <MarkdownRenderer content={structured.summary} />}

        <div className="divide-y divide-[var(--qm-border-hairline)]">
          {structured.sections.map((section, idx) => (
            <section key={`${section.type}-${idx}`} className="py-4 first:pt-0 last:pb-0 space-y-2.5">
              <h4 className="text-[15px] font-medium text-[var(--qm-text-primary)]">
                {section.title}
              </h4>
              {section.type === 'steps' && section.items && section.items.length > 0 ? (
                <ApplicationSteps steps={section.items} />
              ) : section.type === 'document_list' && section.items && section.items.length > 0 ? (
                <DocumentChecklist items={section.items} />
              ) : section.type === 'notice' && section.content ? (
                <InformationNotice title={section.title} content={section.content} />
              ) : section.content ? (
                <MarkdownRenderer content={section.content} />
              ) : null}
            </section>
          ))}
        </div>
      </article>
    );
  }

  if (!parsed) return null;

  const visibleSections = parsed.sections.filter(
    (s) => !(s.kind === 'sources' && hasStructuredSources)
  );

  return (
    <article className="space-y-5">
      {(displayTitle || jurisdiction) && (
        <header className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--qm-border-hairline)] pb-3">
          {displayTitle && (
            <h3 className="font-display text-[22px] font-normal leading-7 capitalize text-[var(--qm-text-primary)]">
              {displayTitle}
            </h3>
          )}
          {jurisdiction && (
            <span className="inline-flex items-center gap-1.5 rounded-md border border-[var(--qm-border-hairline)] bg-[var(--qm-bg-page)] px-2.5 py-1 text-[12px] font-medium text-[var(--qm-text-secondary)]">
              <MapPin className="h-3.5 w-3.5 text-[var(--qm-accent)]" strokeWidth={1.5} />
              {jurisdiction}
            </span>
          )}
        </header>
      )}

      {parsed.preamble && <MarkdownRenderer content={parsed.preamble} />}

      <div className="divide-y divide-[var(--qm-border-hairline)]">
        {visibleSections.map((section) => {
          if (section.kind === 'warning') {
            return (
              <section key={section.id} className="py-4 first:pt-0 last:pb-0">
                <InformationNotice title={section.title} content={section.content} />
              </section>
            );
          }

          return (
            <section key={section.id} className="py-4 first:pt-0 last:pb-0 space-y-2.5">
              <h4 className="text-[15px] font-medium text-[var(--qm-text-primary)]">
                {section.title}
              </h4>

              {section.kind === 'steps' && section.steps ? (
                <ApplicationSteps steps={section.steps} />
              ) : section.kind === 'documents' && section.checklistItems ? (
                <DocumentChecklist items={section.checklistItems} />
              ) : (
                <MarkdownRenderer content={section.content} />
              )}
            </section>
          );
        })}
      </div>
    </article>
  );
}

