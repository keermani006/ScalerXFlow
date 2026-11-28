/**
 * Parses QueueMitra LLM responses into adaptive presentation structures:
 * - Transforms oversized explanatory Markdown tables into readable headings & prose
 *   while preserving every cell, citation, and unverified limitation.
 * - Preserves short comparison tables as genuine tables.
 * - Classifies responses into 'conversational', 'sectioned', or 'service_guide'.
 * - Validates optional structured JSON service guides with graceful Markdown fallback.
 */

export interface GuideSection {
  id: string;
  title: string;
  content: string;
  kind: 'location' | 'department' | 'documents' | 'steps' | 'fees' | 'eligibility' | 'warning' | 'sources' | 'general';
  steps?: string[];
  checklistItems?: string[];
}

export interface ParsedGuide {
  layout: 'conversational' | 'service_guide' | 'sectioned';
  transformedMarkdown: string;
  preamble: string;
  sections: GuideSection[];
  documentItems: string[];
  hadOversizedTable: boolean;
}

export interface StructuredGuideSection {
  type: string;
  title: string;
  content?: string;
  items?: string[];
}

export interface StructuredServiceGuide {
  type: 'service_guide';
  title: string;
  summary?: string;
  sections: StructuredGuideSection[];
  sources?: Array<{ title?: string; url?: string; official_domain?: boolean; score?: number }>;
}

const SECTION_HEADING_RE = /^(?:#{1,3}\s+|(?:\d+\.)\s+|\*\*)([^*:\n]+?)(?:\*\*)?:?\s*$/;

const EXPLANATORY_COL1_NAMES = new Set([
  'section',
  'topic',
  'category',
  'aspect',
  'area',
  'item',
  'field',
  'detail',
  'parameter',
]);

function splitTableRow(line: string): string[] {
  const trimmed = line.trim().replace(/^\|/, '').replace(/\|$/, '');
  return trimmed.split('|').map((cell) => cell.trim());
}

function isSeparatorRow(line: string): boolean {
  const cells = splitTableRow(line);
  return cells.length > 0 && cells.every((c) => /^:?-{2,}:?$/.test(c));
}

function cleanCellText(cell: string): string {
  return cell
    .replace(/<br\s*\/?>/gi, '\n')
    .replace(/\s+\n/g, '\n')
    .trim();
}

function isOversizedExplanatoryTable(headers: string[], rows: string[][]): boolean {
  if (rows.length === 0 || headers.length < 2) return false;

  const firstHeader = headers[0].replace(/\*/g, '').trim().toLowerCase();
  const bodyCells = rows.flatMap((r) => r.slice(1)).map(cleanCellText);
  const maxLen = Math.max(0, ...bodyCells.map((c) => c.length));
  const avgLen =
    bodyCells.length > 0
      ? bodyCells.reduce((acc, c) => acc + c.length, 0) / bodyCells.length
      : 0;

  const hasMultiSentenceOrBreaks = bodyCells.some(
    (c) => c.includes('\n') || /\.\s+[A-Z0-9]/.test(c)
  );

  if (EXPLANATORY_COL1_NAMES.has(firstHeader) && (maxLen > 70 || hasMultiSentenceOrBreaks)) {
    return true;
  }
  if (maxLen > 120 || avgLen > 70 || (hasMultiSentenceOrBreaks && rows.length >= 3)) {
    return true;
  }
  return false;
}

/**
 * Detects oversized explanatory Markdown tables and converts them into
 * readable Markdown headings + paragraphs/lists while keeping every piece
 * of evidence, citations, and notes intact. Short comparison tables are untouched.
 */
export function transformOversizedTables(markdown: string): {
  text: string;
  transformed: boolean;
} {
  const lines = markdown.split('\n');
  const out: string[] = [];
  let i = 0;
  let transformed = false;

  while (i < lines.length) {
    const line = lines[i];
    if (
      line.trim().startsWith('|') &&
      i + 1 < lines.length &&
      lines[i + 1].trim().startsWith('|') &&
      isSeparatorRow(lines[i + 1])
    ) {
      const headers = splitTableRow(line);
      const rows: string[][] = [];
      let j = i + 2;
      while (j < lines.length && lines[j].trim().startsWith('|')) {
        if (!isSeparatorRow(lines[j])) {
          rows.push(splitTableRow(lines[j]));
        }
        j += 1;
      }

      if (isOversizedExplanatoryTable(headers, rows)) {
        transformed = true;
        for (const row of rows) {
          const heading = cleanCellText(row[0] || '').replace(/\*\*/g, '');
          const mainBody = cleanCellText(row[1] || '');
          const extraNotes = row
            .slice(2)
            .map((cell, idx) => {
              const val = cleanCellText(cell);
              if (!val || val === '-' || val === '—') return '';
              const colName = headers[idx + 2]?.replace(/\*\*/g, '').trim();
              if (colName && !/^notes?$/i.test(colName)) {
                return `**${colName}:** ${val}`;
              }
              return val;
            })
            .filter(Boolean);

          if (heading) {
            out.push(`## ${heading}`);
          }
          if (mainBody) {
            out.push(mainBody);
          }
          if (extraNotes.length > 0) {
            out.push(`*${extraNotes.join(' · ')}*`);
          }
          out.push('');
        }
        i = j;
        continue;
      }
    }

    out.push(line);
    i += 1;
  }

  return { text: out.join('\n').trim(), transformed };
}

function classifySection(title: string): GuideSection['kind'] {
  const lower = title.toLowerCase();
  if (lower.includes('where to apply') || lower.includes('application location')) {
    return 'location';
  }
  if (lower.includes('office') || lower.includes('department') || lower.includes('authority')) {
    return 'department';
  }
  if (lower.includes('document') || lower.includes('original') || lower.includes('photocop')) {
    return 'documents';
  }
  if (lower.includes('step') || lower.includes('procedure') || lower.includes('how to apply')) {
    return 'steps';
  }
  if (lower.includes('fee') || lower.includes('cost') || lower.includes('processing time')) {
    return 'fees';
  }
  if (lower.includes('eligib')) {
    return 'eligibility';
  }
  if (
    lower.includes('confirm') ||
    lower.includes('remember') ||
    lower.includes('reject') ||
    lower.includes('note') ||
    lower.includes('unverified') ||
    lower.includes('limitation') ||
    lower.includes('warning')
  ) {
    return 'warning';
  }
  if (lower.includes('source') || lower.includes('reference')) {
    return 'sources';
  }
  return 'general';
}

export function extractListItems(markdown: string): string[] {
  const lines = markdown.split('\n');
  const items: string[] = [];

  for (const rawLine of lines) {
    const line = rawLine.trim();
    const match = line.match(/^(?:[-*]|\d+[.)])\s+(?:\[[ xX]\]\s+)?(.+)$/);
    if (match && match[1]) {
      const cleaned = match[1].trim();
      if (cleaned.length > 2) {
        items.push(cleaned);
      }
    }
  }

  return items;
}

export function extractNumberedSteps(markdown: string): string[] {
  const lines = markdown.split('\n');
  const steps: string[] = [];

  for (const rawLine of lines) {
    const line = rawLine.trim();
    const match = line.match(/^\d+[.)]\s+(.+)$/);
    if (match && match[1]) {
      steps.push(match[1].trim());
    }
  }

  return steps;
}

export function validateStructuredGuide(input: unknown): StructuredServiceGuide | null {
  if (!input || typeof input !== 'object') return null;
  const obj = input as Record<string, unknown>;
  if (obj.type !== 'service_guide' || typeof obj.title !== 'string' || !Array.isArray(obj.sections)) {
    return null;
  }
  const validSections = obj.sections.filter(
    (s): s is StructuredGuideSection =>
      Boolean(s) &&
      typeof s === 'object' &&
      typeof (s as Record<string, unknown>).type === 'string' &&
      typeof (s as Record<string, unknown>).title === 'string'
  );
  if (validSections.length === 0) return null;
  return {
    type: 'service_guide',
    title: obj.title,
    summary: typeof obj.summary === 'string' ? obj.summary : undefined,
    sections: validSections,
    sources: Array.isArray(obj.sources) ? (obj.sources as StructuredServiceGuide['sources']) : undefined,
  };
}

export function parsePreparationGuide(
  rawAnswer: string,
  hasServiceContext = false
): ParsedGuide {
  const { text: answer, transformed: hadOversizedTable } = transformOversizedTables(rawAnswer);
  const lines = answer.split('\n');
  const sections: GuideSection[] = [];
  const preambleLines: string[] = [];
  let currentTitle: string | null = null;
  let currentLines: string[] = [];

  const flush = () => {
    if (currentTitle) {
      const content = currentLines.join('\n').trim();
      if (content) {
        const kind = classifySection(currentTitle);
        const steps = kind === 'steps' ? extractNumberedSteps(content) : undefined;
        const checklistItems = kind === 'documents' ? extractListItems(content) : undefined;
        sections.push({
          id: `${sections.length}-${currentTitle.toLowerCase().replace(/[^a-z0-9]+/g, '-')}`,
          title: currentTitle.replace(/^\d+\.\s*/, '').trim(),
          content,
          kind,
          steps: steps && steps.length >= 2 ? steps : undefined,
          checklistItems: checklistItems && checklistItems.length >= 2 ? checklistItems : undefined,
        });
      }
    }
  };

  for (const line of lines) {
    const trimmed = line.trim();
    const headingMatch = trimmed.match(SECTION_HEADING_RE);

    const isMarkdownHeading = /^#{1,3}\s+/.test(trimmed);
    const isBoldHeading = /^\*\*[^*]+\*\*:?$/.test(trimmed);
    const isNumberedBoldHeading = /^(?:\*\*)?\d+\.\s+(?:Where to apply|Which office|Online application|Documents required|Originals and photocopies|Fees and processing|Application steps|What to do if rejected|Things to confirm|Sources)/i.test(
      trimmed
    );

    if (headingMatch && (isMarkdownHeading || isBoldHeading || isNumberedBoldHeading)) {
      flush();
      currentTitle = headingMatch[1].replace(/\*\*/g, '').trim();
      currentLines = [];
    } else if (currentTitle) {
      currentLines.push(line);
    } else {
      preambleLines.push(line);
    }
  }

  flush();

  const documentItems = sections
    .filter((s) => s.kind === 'documents')
    .flatMap((s) => s.checklistItems || extractListItems(s.content));

  const hasCivicSections = sections.some((s) =>
    ['location', 'department', 'documents', 'steps', 'fees', 'warning'].includes(s.kind)
  );

  let layout: ParsedGuide['layout'] = 'conversational';
  if (sections.length >= 2 && (hasCivicSections || hasServiceContext || hadOversizedTable)) {
    layout = 'service_guide';
  } else if (sections.length >= 1 || answer.length > 520) {
    layout = 'sectioned';
  }

  return {
    layout,
    transformedMarkdown: answer,
    preamble: preambleLines.join('\n').trim(),
    sections,
    documentItems,
    hadOversizedTable,
  };
}
