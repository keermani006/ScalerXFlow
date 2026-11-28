import { useState } from 'react';
import { ExternalLink, LocateFixed, MapPin, Navigation } from 'lucide-react';
import { getTranslations, type LanguageCode } from '../../i18n';
import type { VisitKitDestination } from '../../types/chat';

interface VisitKitMapProps {
  destination: VisitKitDestination;
  language?: LanguageCode;
}

/**
 * Interactive Route Map for My Visit Kit.
 *
 * Rules:
 * - Never fabricates coordinates or street addresses.
 * - Renders an OpenStreetMap embed when verified coordinates are available.
 * - Allows optional starting location (manual input or explicit user-triggered
 *   browser geolocation) to open external Google Maps directions.
 * - When exact address/coordinates are unavailable, explains what needs confirmation
 *   instead of showing a guessed map pin.
 */
export function VisitKitMap({ destination, language = 'en' }: VisitKitMapProps) {
  const [origin, setOrigin] = useState('');
  const [geoError, setGeoError] = useState<string | null>(null);
  const t = getTranslations(language);

  const hasCoords =
    typeof destination.latitude === 'number' &&
    typeof destination.longitude === 'number';
  const hasVerifiedAddress = Boolean(destination.address && destination.address.trim());
  const canNavigate =
    destination.verification_status === 'verified' && (hasCoords || hasVerifiedAddress);

  const destinationQuery = hasCoords
    ? `${destination.latitude},${destination.longitude}`
    : destination.address || '';

  const googleMapsUrl = canNavigate
    ? origin.trim()
      ? `https://www.google.com/maps/dir/?api=1&origin=${encodeURIComponent(origin.trim())}&destination=${encodeURIComponent(destinationQuery)}`
      : `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(destinationQuery)}`
    : null;

  const handleUseCurrentLocation = () => {
    setGeoError(null);
    if (!navigator.geolocation) {
      setGeoError('Browser location is not available on this device.');
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setOrigin(`${pos.coords.latitude.toFixed(5)},${pos.coords.longitude.toFixed(5)}`);
      },
      () => {
        setGeoError('Location permission denied. Enter your starting area manually instead.');
      },
      { timeout: 8000 }
    );
  };

  if (!canNavigate) {
    const jurisdiction = [
      destination.locality,
      destination.district,
      destination.state,
    ]
      .filter(Boolean)
      .join(', ');

    return (
      <div className="rounded-xl border border-[var(--qm-border-hairline)] bg-[var(--qm-bg-page)] p-4">
        <div className="flex items-start gap-3">
          <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-[var(--qm-warning)]" strokeWidth={1.5} />
          <div className="space-y-1.5 text-[13px] leading-5">
            <p className="font-medium text-[var(--qm-text-primary)]">
              {t.mapAddressUnverified}
            </p>
            <p className="text-[var(--qm-text-secondary)]">
              {destination.confirmation_note || t.mapCategoryFallbackNote}
            </p>
            {jurisdiction && (
              <p className="text-[12px] text-[var(--qm-text-muted)]">
                {t.jurisdictionLabel}: <span className="font-medium text-[var(--qm-text-secondary)]">{jurisdiction}</span>
              </p>
            )}
          </div>
        </div>
      </div>
    );
  }

  // OpenStreetMap bounding box around verified coordinates
  const osmEmbedUrl = hasCoords
    ? (() => {
        const lat = destination.latitude!;
        const lon = destination.longitude!;
        const delta = 0.008;
        const bbox = `${lon - delta},${lat - delta},${lon + delta},${lat + delta}`;
        return `https://www.openstreetmap.org/export/embed.html?bbox=${bbox}&layer=mapnik&marker=${lat},${lon}`;
      })()
    : null;

  return (
    <div className="space-y-3 rounded-xl border border-[var(--qm-border-hairline)] bg-[var(--qm-bg-page)] p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="text-[14px] font-medium text-[var(--qm-text-primary)]">
            {destination.office_name || t.verifiedOfficeDestination}
          </p>
          {destination.address && (
            <p className="mt-0.5 text-[13px] text-[var(--qm-text-secondary)]">
              {destination.address}
            </p>
          )}
        </div>

        {googleMapsUrl && (
          <a
            href={googleMapsUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1.5 rounded-lg bg-[var(--qm-accent)] px-3 py-1.5 text-[12px] font-medium text-[var(--qm-accent-text)] transition-colors duration-150 hover:bg-[var(--qm-accent-hover)]"
          >
            <Navigation className="h-3.5 w-3.5" strokeWidth={1.5} />
            <span>{origin.trim() ? t.getDirections : t.openInGoogleMaps}</span>
            <ExternalLink className="h-3 w-3" strokeWidth={1.5} />
          </a>
        )}
      </div>

      {osmEmbedUrl && (
        <div className="overflow-hidden rounded-lg border border-[var(--qm-border-hairline)]">
          <iframe
            title={`Map showing ${destination.office_name}`}
            src={osmEmbedUrl}
            className="h-56 w-full border-0"
            loading="lazy"
          />
        </div>
      )}

      {/* Optional starting location for directions */}
      <div className="flex flex-col sm:flex-row sm:flex-wrap sm:items-center gap-2 pt-1">
        <input
          type="text"
          value={origin}
          onChange={(e) => setOrigin(e.target.value)}
          placeholder={t.startingAreaPlaceholder}
          aria-label={t.startingAreaPlaceholder}
          className="min-h-[44px] sm:min-h-0 min-w-0 sm:min-w-[200px] flex-1 rounded-lg border border-[var(--qm-border-hairline)] bg-[var(--qm-bg-card)] px-3 py-2 sm:py-1.5 text-[16px] sm:text-[13px] text-[var(--qm-text-primary)] placeholder:text-[var(--qm-text-muted)] focus:border-[var(--qm-accent)] focus:outline-none"
        />
        <button
          type="button"
          onClick={handleUseCurrentLocation}
          className="inline-flex min-h-[44px] sm:min-h-0 w-full sm:w-auto items-center justify-center gap-1.5 rounded-lg border border-[var(--qm-border-strong)] bg-[var(--qm-bg-card)] px-3 py-2 sm:py-1.5 text-[13px] sm:text-[12px] font-medium text-[var(--qm-text-secondary)] transition-colors duration-150 hover:bg-[var(--qm-bg-raised)] hover:text-[var(--qm-text-primary)]"
        >
          <LocateFixed className="h-3.5 w-3.5" strokeWidth={1.5} />
          <span>{t.useCurrentLocation}</span>
        </button>
      </div>

      {geoError && (
        <p className="text-[12px] text-[var(--qm-warning)]">{geoError}</p>
      )}
    </div>
  );
}

