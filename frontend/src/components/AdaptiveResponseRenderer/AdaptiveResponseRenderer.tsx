import {
  parsePreparationGuide,
  validateStructuredGuide,
} from '../../utils/parseGuide';
import { MarkdownRenderer } from '../MarkdownRenderer/MarkdownRenderer';
import { ServiceGuide } from '../ServiceGuide/ServiceGuide';

interface AdaptiveResponseRendererProps {
  content: string;
  structuredData?: unknown;
  service?: string | null;
  stateName?: string | null;
  district?: string | null;
  hasStructuredSources?: boolean;
}

/**
 * Inspects the LLM response and chooses the cleanest layout:
 * - Validated structured JSON -> ServiceGuide
 * - Multi-section civic guide or converted guide table -> ServiceGuide
 * - Conversational or simple sectioned answer -> MarkdownRenderer (no heavy card chrome)
 */
export function AdaptiveResponseRenderer({
  content,
  structuredData,
  service,
  stateName,
  district,
  hasStructuredSources = false,
}: AdaptiveResponseRendererProps) {
  const validStructured = validateStructuredGuide(structuredData);
  if (validStructured) {
    return (
      <ServiceGuide
        structured={validStructured}
        service={service}
        stateName={stateName}
        district={district}
        hasStructuredSources={hasStructuredSources}
      />
    );
  }

  const parsed = parsePreparationGuide(content, Boolean(service));

  if (parsed.layout === 'service_guide') {
    return (
      <ServiceGuide
        parsed={parsed}
        service={service}
        stateName={stateName}
        district={district}
        hasStructuredSources={hasStructuredSources}
      />
    );
  }

  return <MarkdownRenderer content={parsed.transformedMarkdown} />;
}

