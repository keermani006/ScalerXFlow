import { useState } from 'react';
import {
  ArrowLeft,
  Building2,
  Check,
  Clock,
  Copy,
  FileCheck2,
  MapPin,
  Phone,
  Printer,
  ShieldCheck,
} from 'lucide-react';
import { getTranslations, SUPPORTED_LANGUAGES, type LanguageCode } from '../../i18n';
import type { VisitKit, VisitKitChecklistItem } from '../../types/chat';
import { ApplicationSteps } from '../ApplicationSteps/ApplicationSteps';
import { InformationNotice } from '../InformationNotice/InformationNotice';
import { SourceList } from '../SourceList/SourceList';
import { VisitKitMap } from './VisitKitMap';

interface VisitKitViewProps {
  visitKit: VisitKit;
  language?: LanguageCode;
  isSwitchingLanguage?: boolean;
  onSwitchKitLanguage?: (lang: LanguageCode) => Promise<void>;
  onBackToChat: () => void;
  onToggleChecklistItem: (itemId: string, nextCompleted: boolean) => Promise<void>;
}

function RequirementTag({
  level,
  t,
}: {
  level?: string;
  t: ReturnType<typeof getTranslations>;
}) {
  if (level === 'mandatory') {
    return (
      <span className="rounded px-1.5 py-0.5 text-[11px] font-medium bg-[var(--qm-positive-bg)] text-[var(--qm-positive)]">
        {t.requirementMandatory}
      </span>
    );
  }
  if (level === 'conditional') {
    return (
      <span className="rounded px-1.5 py-0.5 text-[11px] font-medium bg-[var(--qm-accent-tint)] text-[var(--qm-accent)]">
        {t.requirementConditional}
      </span>
    );
  }
  return (
    <span className="rounded px-1.5 py-0.5 text-[11px] font-medium bg-[var(--qm-warning-bg)] text-[var(--qm-warning)]">
      {t.requirementNeedsConfirmation}
    </span>
  );
}

export function VisitKitView({
  visitKit,
  language = 'en',
  isSwitchingLanguage = false,
  onSwitchKitLanguage,
  onBackToChat,
  onToggleChecklistItem,
}: VisitKitViewProps) {
  const [togglingId, setTogglingId] = useState<string | null>(null);
  const [copiedSummary, setCopiedSummary] = useState(false);
  const kitLang: LanguageCode =
    visitKit.language === 'te' || visitKit.language === 'hi' || visitKit.language === 'en'
      ? visitKit.language
      : language;
  const t = getTranslations(kitLang);

  const formatYesNoUnknown = (val?: string) => {
    if (val === 'yes') return t.yesLabel;
    if (val === 'no') return t.noLabel;
    return t.unknownLabel;
  };

  const documents = visitKit.checklist_items.filter((i) => i.item_type === 'document');
  const preVisitItems = visitKit.checklist_items.filter((i) => i.item_type === 'pre_visit');
  const docsReady = documents.filter((d) => d.is_completed).length;

  const jurisdiction = [
    visitKit.destination.locality || visitKit.service.locality,
    visitKit.destination.district || visitKit.service.district,
    visitKit.destination.state || visitKit.service.state,
  ]
    .filter(Boolean)
    .join(', ');

  const handleToggle = async (item: VisitKitChecklistItem) => {
    setTogglingId(item.id);
    try {
      await onToggleChecklistItem(item.id, !item.is_completed);
    } finally {
      setTogglingId(null);
    }
  };

  const handleCopySummary = async () => {
    const lines = [
      visitKit.title,
      jurisdiction ? `Jurisdiction: ${jurisdiction}` : '',
      `Destination: ${visitKit.destination.office_name || visitKit.destination.department}`,
      visitKit.destination.address ? `Address: ${visitKit.destination.address}` : 'Address: Not verified',
      '',
      'Documents to prepare:',
      ...documents.map((d) => `- [${d.is_completed ? 'x' : ' '}] ${d.item_name}`),
      '',
      'Steps:',
      ...visitKit.application_steps.map((s, idx) => `${idx + 1}. ${s}`),
    ]
      .filter((l) => l !== '')
      .join('\n');

    try {
      await navigator.clipboard.writeText(lines);
      setCopiedSummary(true);
      window.setTimeout(() => setCopiedSummary(false), 1800);
    } catch {
      // Clipboard unavailable
    }
  };

  return (
    <div className="py-6 space-y-6">
      {/* Top Action Bar */}
      <div className="flex flex-wrap items-center justify-between gap-2.5 sm:gap-3 print:hidden">
        <button
          type="button"
          onClick={onBackToChat}
          className="inline-flex min-h-[40px] sm:min-h-0 items-center gap-1.5 rounded-lg border border-[var(--qm-border-hairline)] bg-[var(--qm-bg-card)] px-3 py-1.5 text-[13px] font-medium text-[var(--qm-text-secondary)] transition-colors duration-150 hover:bg-[var(--qm-bg-raised)] hover:text-[var(--qm-text-primary)]"
        >
          <ArrowLeft className="h-4 w-4" strokeWidth={1.5} />
          <span>{t.backToConversation}</span>
        </button>

        <div className="flex flex-wrap items-center gap-2">
          {onSwitchKitLanguage && visitKit.language && visitKit.language !== language && (
            <button
              type="button"
              disabled={isSwitchingLanguage}
              onClick={() => onSwitchKitLanguage(language)}
              className="inline-flex min-h-[40px] sm:min-h-0 items-center gap-1.5 rounded-lg border border-[var(--qm-accent)]/35 bg-[var(--qm-accent-tint)] px-3 py-1.5 text-[12px] font-medium text-[var(--qm-accent)] transition-colors duration-150 hover:bg-[var(--qm-accent)] hover:text-[var(--qm-accent-text)] disabled:opacity-60"
            >
              <span>
                {isSwitchingLanguage
                  ? t.preparingVisitBtn
                  : `${t.switchKitLanguage} ${SUPPORTED_LANGUAGES[language].nativeLabel}`}
              </span>
            </button>
          )}
          <button
            type="button"
            onClick={handleCopySummary}
            className="inline-flex min-h-[40px] sm:min-h-0 items-center gap-1.5 rounded-lg border border-[var(--qm-border-hairline)] bg-[var(--qm-bg-card)] px-3 py-1.5 text-[12px] font-medium text-[var(--qm-text-secondary)] transition-colors duration-150 hover:bg-[var(--qm-bg-raised)] hover:text-[var(--qm-text-primary)]"
          >
            {copiedSummary ? (
              <>
                <Check className="h-3.5 w-3.5 text-[var(--qm-positive)]" strokeWidth={1.75} />
                <span className="text-[var(--qm-positive)]">{t.copiedSummary}</span>
              </>
            ) : (
              <>
                <Copy className="h-3.5 w-3.5" strokeWidth={1.5} />
                <span>{t.copySummary}</span>
              </>
            )}
          </button>

          <button
            type="button"
            onClick={() => window.print()}
            className="inline-flex min-h-[40px] sm:min-h-0 items-center gap-1.5 rounded-lg border border-[var(--qm-border-hairline)] bg-[var(--qm-bg-card)] px-3 py-1.5 text-[12px] font-medium text-[var(--qm-text-secondary)] transition-colors duration-150 hover:bg-[var(--qm-bg-raised)] hover:text-[var(--qm-text-primary)]"
          >
            <Printer className="h-3.5 w-3.5" strokeWidth={1.5} />
            <span>{t.printPdf}</span>
          </button>
        </div>
      </div>

      {/* Main Civic Dossier */}
      <article className="rounded-2xl border border-[var(--qm-border-hairline)] bg-[var(--qm-bg-card)] p-5 sm:p-7 space-y-7 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
        {/* Header */}
        <header className="border-b border-[var(--qm-border-hairline)] pb-5 space-y-2.5">
          <div className="flex flex-wrap items-center gap-2 text-[12px] text-[var(--qm-accent)] font-medium">
            <span>{t.myVisitKitBadge}</span>
            {visitKit.service.delivery_mode === 'online_only' && (
              <span className="rounded bg-[var(--qm-positive-bg)] px-2 py-0.5 text-[11px] text-[var(--qm-positive)]">
                {t.onlineServiceAvailable}
              </span>
            )}
          </div>
          <h1 className="font-display text-[28px] sm:text-[32px] font-normal leading-tight text-[var(--qm-text-primary)]">
            {visitKit.title}
          </h1>
          {visitKit.summary && (
            <p className="max-w-[66ch] text-[15px] leading-6 text-[var(--qm-text-secondary)]">
              {visitKit.summary}
            </p>
          )}
          {jurisdiction && (
            <div className="inline-flex items-center gap-1.5 rounded-md border border-[var(--qm-border-hairline)] bg-[var(--qm-bg-page)] px-2.5 py-1 text-[12px] font-medium text-[var(--qm-text-secondary)]">
              <MapPin className="h-3.5 w-3.5 text-[var(--qm-accent)]" strokeWidth={1.5} />
              <span>{jurisdiction}</span>
            </div>
          )}
        </header>

        {/* A. Destination */}
        <section className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-[16px] font-medium text-[var(--qm-text-primary)]">
              {t.whereToGo}
            </h2>
            {visitKit.destination.verification_status === 'verified' ? (
              <span className="inline-flex items-center gap-1 text-[12px] font-medium text-[var(--qm-positive)]">
                <ShieldCheck className="h-3.5 w-3.5" strokeWidth={1.5} />
                {t.verifiedDestination}
              </span>
            ) : (
              <span className="text-[12px] font-medium text-[var(--qm-warning)]">
                {t.officeCategoryOnly}
              </span>
            )}
          </div>

          <div className="grid grid-cols-1 gap-3 rounded-xl border border-[var(--qm-border-hairline)] bg-[var(--qm-bg-page)] p-4 sm:grid-cols-2">
            <div className="space-y-1">
              <p className="text-[12px] text-[var(--qm-text-muted)]">{t.responsibleOffice}</p>
              <p className="flex items-center gap-1.5 text-[14px] font-medium text-[var(--qm-text-primary)]">
                <Building2 className="h-4 w-4 shrink-0 text-[var(--qm-accent)]" strokeWidth={1.5} />
                <span>{visitKit.destination.office_name || t.defaultOfficeName}</span>
              </p>
              {visitKit.destination.department && (
                <p className="text-[13px] text-[var(--qm-text-secondary)]">
                  {visitKit.destination.department}
                </p>
              )}
            </div>

            <div className="space-y-1.5 text-[13px]">
              <p className="text-[12px] text-[var(--qm-text-muted)]">{t.addressAndHours}</p>
              <p className="text-[var(--qm-text-primary)]">
                {visitKit.destination.address || t.addressNotConfirmed}
              </p>
              <div className="flex flex-wrap gap-3 text-[12px] text-[var(--qm-text-secondary)]">
                <span className="inline-flex items-center gap-1">
                  <Clock className="h-3.5 w-3.5" strokeWidth={1.5} />
                  {visitKit.destination.office_hours || t.hoursUnconfirmed}
                </span>
                {visitKit.destination.contact && (
                  <span className="inline-flex items-center gap-1">
                    <Phone className="h-3.5 w-3.5" strokeWidth={1.5} />
                    {visitKit.destination.contact}
                  </span>
                )}
              </div>
            </div>
          </div>

          {/* B. Interactive Route Map */}
          <VisitKitMap destination={visitKit.destination} language={kitLang} />
        </section>

        {/* C. Document Checklist */}
        <section className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <FileCheck2 className="h-4 w-4 text-[var(--qm-accent)]" strokeWidth={1.5} />
              <h2 className="text-[16px] font-medium text-[var(--qm-text-primary)]">
                {t.documentsToCarry}
              </h2>
            </div>
            <span className="font-mono-meta text-[12px] font-medium text-[var(--qm-accent)]">
              {docsReady} / {documents.length} {t.documentsPreparedCount}
            </span>
          </div>

          {/* Progress bar */}
          {documents.length > 0 && (
            <div className="h-1.5 w-full overflow-hidden rounded-full bg-[var(--qm-bg-raised)]">
              <div
                className="h-full bg-[var(--qm-accent)] transition-[width] duration-200"
                style={{ width: `${Math.round((docsReady / documents.length) * 100)}%` }}
              />
            </div>
          )}

          {documents.length === 0 ? (
            <p className="text-[14px] text-[var(--qm-text-secondary)]">
              {t.noDocumentsEstablished}
            </p>
          ) : (
            <ul className="space-y-2" role="list">
              {documents.map((item) => {
                const meta = item.metadata || {};
                return (
                  <li
                    key={item.id}
                    className="rounded-xl border border-[var(--qm-border-hairline)] bg-[var(--qm-bg-page)] px-3.5 py-3"
                  >
                    <button
                      type="button"
                      disabled={togglingId === item.id}
                      onClick={() => handleToggle(item)}
                      aria-pressed={item.is_completed}
                      className="flex min-h-[44px] w-full items-start gap-3 text-left focus-visible:outline-none"
                    >
                      <span
                        className={`mt-0.5 flex h-5 w-5 sm:h-4 sm:w-4 shrink-0 items-center justify-center rounded border transition-colors duration-150 ${
                          item.is_completed
                            ? 'border-[var(--qm-accent)] bg-[var(--qm-accent)] text-[var(--qm-accent-text)]'
                            : 'border-[var(--qm-border-strong)] bg-[var(--qm-bg-card)]'
                        }`}
                      >
                        {item.is_completed && <Check className="h-3 w-3" strokeWidth={2.2} />}
                      </span>

                      <div className="min-w-0 flex-1 space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <span
                            className={`text-[14px] font-medium ${
                              item.is_completed
                                ? 'text-[var(--qm-text-muted)] line-through'
                                : 'text-[var(--qm-text-primary)]'
                            }`}
                          >
                            {item.item_name}
                          </span>
                          <RequirementTag level={meta.requirement_level} t={t} />
                          {meta.source_ref && (
                            <span className="font-mono-meta text-[11px] text-[var(--qm-text-muted)]">
                              {meta.source_ref}
                            </span>
                          )}
                        </div>

                        {(meta.explanation || meta.why_needed) && (
                          <p className="text-[13px] leading-5 text-[var(--qm-text-secondary)]">
                            {meta.explanation}
                            {meta.explanation && meta.why_needed ? ' — ' : ''}
                            {meta.why_needed}
                          </p>
                        )}

                        <div className="flex flex-wrap gap-3 text-[11px] text-[var(--qm-text-muted)]">
                          <span>{t.originalLabel}: {formatYesNoUnknown(meta.original_required)}</span>
                          <span>{t.photocopyLabel}: {formatYesNoUnknown(meta.photocopy_required)}</span>
                          {typeof meta.copy_count === 'number' && (
                            <span>{t.copiesLabel}: {meta.copy_count}</span>
                          )}
                        </div>
                      </div>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </section>

        {/* D. Before You Leave */}
        {preVisitItems.length > 0 && (
          <section className="space-y-3">
            <h2 className="text-[16px] font-medium text-[var(--qm-text-primary)]">
              {t.beforeYouLeave}
            </h2>
            <ul className="space-y-1.5" role="list">
              {preVisitItems.map((item) => (
                <li key={item.id}>
                  <button
                    type="button"
                    disabled={togglingId === item.id}
                    onClick={() => handleToggle(item)}
                    aria-pressed={item.is_completed}
                    className="flex w-full items-start gap-3 rounded-lg border border-[var(--qm-border-hairline)] bg-[var(--qm-bg-page)] px-3.5 py-2.5 text-left transition-colors duration-150 hover:bg-[var(--qm-bg-raised)]/60"
                  >
                    <span
                      className={`mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded border ${
                        item.is_completed
                          ? 'border-[var(--qm-accent)] bg-[var(--qm-accent)] text-[var(--qm-accent-text)]'
                          : 'border-[var(--qm-border-strong)] bg-[var(--qm-bg-card)]'
                      }`}
                    >
                      {item.is_completed && <Check className="h-3 w-3" strokeWidth={2.2} />}
                    </span>
                    <div className="min-w-0 flex-1">
                      <p
                        className={`text-[14px] ${
                          item.is_completed
                            ? 'text-[var(--qm-text-muted)] line-through'
                            : 'text-[var(--qm-text-primary)]'
                        }`}
                      >
                        {item.item_name}
                      </p>
                      {item.metadata?.explanation && (
                        <p className="text-[12px] text-[var(--qm-text-muted)]">
                          {item.metadata.explanation}
                        </p>
                      )}
                    </div>
                  </button>
                </li>
              ))}
            </ul>
          </section>
        )}

        {/* E. What to Do at the Office */}
        {visitKit.application_steps.length > 0 && (
          <section className="space-y-3">
            <h2 className="text-[16px] font-medium text-[var(--qm-text-primary)]">
              {t.whatToDoAtOffice}
            </h2>
            <ApplicationSteps steps={visitKit.application_steps} />
          </section>
        )}

        {/* F. Important Notes and Unverified Information */}
        {visitKit.uncertainties.length > 0 && (
          <section>
            <InformationNotice
              title={t.importantNotes}
              content={visitKit.uncertainties.map((u) => `- ${u}`).join('\n')}
            />
          </section>
        )}

        {/* G. Official Sources */}
        {visitKit.sources.length > 0 && (
          <section>
            <SourceList sources={visitKit.sources} />
          </section>
        )}
      </article>
    </div>
  );
}

