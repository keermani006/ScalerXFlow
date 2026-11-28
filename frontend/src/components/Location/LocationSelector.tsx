import { useState } from 'react';
import { Loader2, LocateFixed, MapPin, Search, Send, X } from 'lucide-react';
import { reverseGeocodeLocation, searchIndianLocations } from '../../services/api';
import type { LocationContext, LocationMatch } from '../../types/chat';

interface LocationSelectorProps {
  location: LocationContext;
  accessToken?: string;
  onLocationChange: (next: LocationContext) => void;
  onSubmitLocation?: (
    loc: LocationContext,
    locationType: 'service_jurisdiction' | 'current_location',
    source: 'manual_location_selector' | 'gps_user_confirmed'
  ) => Promise<void>;
  isSubmittingLocation?: boolean;
  onClose: () => void;
}

/**
 * Optional GPS & Manual Location Selector.
 *
 * Privacy & separation rules:
 * - Never requests GPS automatically; only when the user clicks "Use my current location".
 * - Distinguishes "Current location" (for nearby search) from "Service jurisdiction"
 *   (where the government application belongs).
 * - Never stores raw coordinates in conversation history.
 */
export function LocationSelector({
  location,
  accessToken,
  onLocationChange,
  onSubmitLocation,
  isSubmittingLocation = false,
  onClose,
}: LocationSelectorProps) {
  const [searchQuery, setSearchQuery] = useState('');
  const [results, setResults] = useState<LocationMatch[]>([]);
  const [isSearching, setIsSearching] = useState(false);
  const [isLocating, setIsLocating] = useState(false);
  const [statusError, setStatusError] = useState<string | null>(null);
  const [targetMode, setTargetMode] = useState<'service' | 'current'>('service');
  const [lastInputSource, setLastInputSource] = useState<'manual_location_selector' | 'gps_user_confirmed'>('manual_location_selector');

  const applyMatch = (match: LocationMatch, mode: 'service' | 'current') => {
    setLastInputSource('manual_location_selector');
    if (mode === 'current') {
      onLocationChange({
        ...location,
        currentLocationLabel: match.label,
      });
    } else {
      onLocationChange({
        ...location,
        state: match.state || location.state,
        district: match.district || location.district,
        locality: match.locality || undefined,
      });
    }
    setResults([]);
    setSearchQuery('');
  };

  const handleUseCurrentLocation = () => {
    setStatusError(null);
    if (!navigator.geolocation) {
      setStatusError('GPS is not supported by this browser. Search manually below.');
      return;
    }

    setIsLocating(true);
    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        try {
          if (!accessToken) {
            setStatusError('Sign in to resolve GPS coordinates.');
            return;
          }
          const match = await reverseGeocodeLocation(
            pos.coords.latitude,
            pos.coords.longitude,
            accessToken
          );
          setLastInputSource('gps_user_confirmed');
          onLocationChange({
            ...location,
            currentLocationLabel: match.label,
            // Only populate service jurisdiction if empty and user chose service mode
            ...(targetMode === 'service'
              ? {
                  state: match.state || location.state,
                  district: match.district || location.district,
                  locality: match.locality || location.locality,
                }
              : {}),
          });
        } catch (err) {
          setStatusError(
            err instanceof Error
              ? err.message
              : 'Could not determine place name from GPS. Please search manually.'
          );
        } finally {
          setIsLocating(false);
        }
      },
      () => {
        setIsLocating(false);
        setStatusError(
          'Location permission denied. You can still search for your village, town, or district manually.'
        );
      },
      { timeout: 8000 }
    );
  };

  const handleManualSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    const q = searchQuery.trim();
    if (q.length < 2 || !accessToken) return;
    setStatusError(null);
    setIsSearching(true);
    try {
      const matches = await searchIndianLocations(q, accessToken);
      setResults(matches);
      if (matches.length === 0) {
        setStatusError('No matching Indian location found. Try entering State and District directly.');
      }
    } catch (err) {
      setStatusError(
        err instanceof Error ? err.message : 'Location search unavailable.'
      );
    } finally {
      setIsSearching(false);
    }
  };

  const handleClearAll = () => {
    onLocationChange({});
    setResults([]);
    setSearchQuery('');
    setStatusError(null);
  };

  return (
    <>
      <div
        className="fixed inset-0 z-40 bg-[#1F1B16]/30 sm:hidden"
        onClick={onClose}
        aria-hidden="true"
      />
      <div className="fixed inset-x-0 bottom-0 z-50 max-h-[85dvh] overflow-y-auto rounded-t-2xl border-t border-[var(--qm-border-hairline)] bg-[var(--qm-bg-page)] p-4 pb-[max(1rem,env(safe-area-inset-bottom))] space-y-3 shadow-2xl sm:static sm:z-auto sm:mb-2 sm:max-h-none sm:overflow-visible sm:rounded-xl sm:border sm:p-3 sm:shadow-none">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-1.5 text-[13px] sm:text-[12px] font-medium text-[var(--qm-text-primary)]">
          <MapPin className="h-4 w-4 sm:h-3.5 sm:w-3.5 text-[var(--qm-accent)]" strokeWidth={1.5} />
          <span>Optional location</span>
        </div>

        <div className="flex items-center gap-2">
          {(location.state || location.district || location.currentLocationLabel) && (
            <button
              type="button"
              onClick={handleClearAll}
              className="min-h-[36px] sm:min-h-0 px-2 text-[12px] sm:text-[11px] text-[var(--qm-text-muted)] hover:text-[var(--qm-error)]"
            >
              Clear
            </button>
          )}
          <button
            type="button"
            onClick={onClose}
            aria-label="Close location selector"
            className="inline-flex min-h-[36px] min-w-[36px] sm:min-h-0 sm:min-w-0 items-center justify-center rounded p-1 sm:p-0.5 text-[var(--qm-text-muted)] hover:text-[var(--qm-text-primary)]"
          >
            <X className="h-4 w-4 sm:h-3.5 sm:w-3.5" strokeWidth={1.5} />
          </button>
        </div>
      </div>

      {/* Distinguish Service Jurisdiction vs Current Location */}
      <div className="flex flex-wrap items-center gap-2 text-[12px] sm:text-[11px]">
        <span className="text-[var(--qm-text-muted)]">Apply selection to:</span>
        <button
          type="button"
          onClick={() => setTargetMode('service')}
          className={`min-h-[36px] sm:min-h-0 rounded-md px-2.5 py-1 sm:px-2 sm:py-0.5 font-medium transition-colors ${
            targetMode === 'service'
              ? 'bg-[var(--qm-accent)] text-[var(--qm-accent-text)]'
              : 'bg-[var(--qm-bg-card)] text-[var(--qm-text-secondary)] border border-[var(--qm-border-hairline)]'
          }`}
        >
          Service jurisdiction
        </button>
        <button
          type="button"
          onClick={() => setTargetMode('current')}
          className={`min-h-[36px] sm:min-h-0 rounded-md px-2.5 py-1 sm:px-2 sm:py-0.5 font-medium transition-colors ${
            targetMode === 'current'
              ? 'bg-[var(--qm-accent)] text-[var(--qm-accent-text)]'
              : 'bg-[var(--qm-bg-card)] text-[var(--qm-text-secondary)] border border-[var(--qm-border-hairline)]'
          }`}
        >
          Current location only
        </button>
      </div>

      {/* Option A: GPS + Option B: Manual Search */}
      <div className="flex flex-col gap-2 sm:flex-row">
        <button
          type="button"
          disabled={isLocating}
          onClick={handleUseCurrentLocation}
          className="inline-flex min-h-[44px] sm:h-8 sm:min-h-0 shrink-0 items-center justify-center gap-1.5 rounded-lg border border-[var(--qm-border-strong)] bg-[var(--qm-bg-card)] px-3 text-[13px] sm:text-[12px] font-medium text-[var(--qm-text-primary)] transition-colors duration-150 hover:bg-[var(--qm-bg-raised)] disabled:opacity-60"
        >
          {isLocating ? (
            <Loader2 className="h-3.5 w-3.5 animate-spin" strokeWidth={1.5} />
          ) : (
            <LocateFixed className="h-3.5 w-3.5 text-[var(--qm-accent)]" strokeWidth={1.5} />
          )}
          <span>{isLocating ? 'Locating' : 'Use my current location'}</span>
        </button>

        <form onSubmit={handleManualSearch} className="flex flex-1 gap-1.5">
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search village, city, district, state or PIN"
            aria-label="Search Indian location"
            className="min-h-[44px] sm:min-h-0 min-w-0 flex-1 rounded-lg border border-[var(--qm-border-hairline)] bg-[var(--qm-bg-card)] px-3 sm:px-2.5 py-1.5 sm:py-1 text-[16px] sm:text-[12px] text-[var(--qm-text-primary)] placeholder:text-[var(--qm-text-muted)] focus:border-[var(--qm-accent)] focus:outline-none"
          />
          <button
            type="submit"
            disabled={isSearching || searchQuery.trim().length < 2}
            aria-label="Search location"
            className="inline-flex min-h-[44px] min-w-[44px] sm:h-8 sm:min-h-0 sm:min-w-0 items-center justify-center gap-1 rounded-lg border border-[var(--qm-border-strong)] bg-[var(--qm-bg-card)] px-3 sm:px-2.5 text-[12px] font-medium text-[var(--qm-text-secondary)] hover:bg-[var(--qm-bg-raised)] disabled:opacity-50"
          >
            {isSearching ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" strokeWidth={1.5} />
            ) : (
              <Search className="h-3.5 w-3.5" strokeWidth={1.5} />
            )}
          </button>
        </form>
      </div>

      {statusError && (
        <p role="alert" className="text-[12px] text-[var(--qm-warning)]">
          {statusError}
        </p>
      )}

      {results.length > 0 && (
        <ul className="max-h-36 overflow-y-auto divide-y divide-[var(--qm-border-hairline)] rounded-lg border border-[var(--qm-border-hairline)] bg-[var(--qm-bg-card)]">
          {results.map((match, idx) => (
            <li key={`${match.label}-${idx}`}>
              <button
                type="button"
                onClick={() => applyMatch(match, targetMode)}
                className="flex w-full items-center justify-between px-3 py-2 text-left text-[12px] text-[var(--qm-text-primary)] hover:bg-[var(--qm-bg-raised)]"
              >
                <span className="truncate">{match.label}</span>
                {match.postcode && (
                  <span className="font-mono-meta ml-2 shrink-0 text-[11px] text-[var(--qm-text-muted)]">
                    {match.postcode}
                  </span>
                )}
              </button>
            </li>
          ))}
        </ul>
      )}

      {/* Direct editable fields for Service Jurisdiction */}
      <div className="grid grid-cols-1 gap-2 sm:gap-1.5 sm:grid-cols-3">
        <input
          type="text"
          value={location.state ?? ''}
          onChange={(e) => onLocationChange({ ...location, state: e.target.value })}
          placeholder="Service State"
          aria-label="State hint"
          className="min-h-[42px] sm:min-h-0 rounded-lg border border-[var(--qm-border-hairline)] bg-[var(--qm-bg-card)] px-3 sm:px-2.5 py-2 sm:py-1.5 text-[16px] sm:text-[12px] text-[var(--qm-text-primary)] placeholder:text-[var(--qm-text-muted)] focus:border-[var(--qm-accent)] focus:outline-none"
        />
        <input
          type="text"
          value={location.district ?? ''}
          onChange={(e) => onLocationChange({ ...location, district: e.target.value })}
          placeholder="Service District"
          aria-label="District hint"
          className="min-h-[42px] sm:min-h-0 rounded-lg border border-[var(--qm-border-hairline)] bg-[var(--qm-bg-card)] px-3 sm:px-2.5 py-2 sm:py-1.5 text-[16px] sm:text-[12px] text-[var(--qm-text-primary)] placeholder:text-[var(--qm-text-muted)] focus:border-[var(--qm-accent)] focus:outline-none"
        />
        <input
          type="text"
          value={location.locality ?? ''}
          onChange={(e) => onLocationChange({ ...location, locality: e.target.value })}
          placeholder="Village / Mandal"
          aria-label="Locality hint"
          className="min-h-[42px] sm:min-h-0 rounded-lg border border-[var(--qm-border-hairline)] bg-[var(--qm-bg-card)] px-3 sm:px-2.5 py-2 sm:py-1.5 text-[16px] sm:text-[12px] text-[var(--qm-text-primary)] placeholder:text-[var(--qm-text-muted)] focus:border-[var(--qm-accent)] focus:outline-none"
        />
      </div>

      {/* Selected summary + Send location to QueueMitra action */}
      {((targetMode === 'service' && Boolean(location.state?.trim())) ||
        (targetMode === 'current' && Boolean(location.currentLocationLabel?.trim()))) && (
        <div className="flex flex-col sm:flex-row sm:flex-wrap sm:items-center sm:justify-between gap-2.5 sm:gap-2 rounded-lg border border-[var(--qm-accent)]/25 bg-[var(--qm-bg-card)] px-3 py-2.5 sm:py-2">
          <div className="min-w-0 text-[12px]">
            <span className="text-[var(--qm-text-muted)]">
              {targetMode === 'service' ? 'Service jurisdiction: ' : 'Current location: '}
            </span>
            <span className="font-medium text-[var(--qm-text-primary)]">
              {targetMode === 'service'
                ? [location.locality, location.district, location.state].filter(Boolean).join(', ')
                : location.currentLocationLabel}
            </span>
          </div>

          {onSubmitLocation && (
            <button
              type="button"
              disabled={isSubmittingLocation}
              onClick={async () => {
                setStatusError(null);
                try {
                  await onSubmitLocation(
                    location,
                    targetMode === 'service' ? 'service_jurisdiction' : 'current_location',
                    lastInputSource
                  );
                  onClose();
                } catch (err) {
                  setStatusError(
                    err instanceof Error ? err.message : 'Failed to send location to QueueMitra.'
                  );
                }
              }}
              className="inline-flex w-full sm:w-auto min-h-[44px] sm:h-8 sm:min-h-0 shrink-0 items-center justify-center gap-1.5 rounded-lg bg-[var(--qm-accent)] px-3 text-[13px] sm:text-[12px] font-medium text-[var(--qm-accent-text)] transition-colors duration-150 hover:bg-[var(--qm-accent-hover)] disabled:opacity-60"
            >
              {isSubmittingLocation ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" strokeWidth={1.5} />
              ) : (
                <Send className="h-3.5 w-3.5" strokeWidth={1.5} />
              )}
              <span>
                {isSubmittingLocation ? 'Sending location' : 'Send location to QueueMitra'}
              </span>
            </button>
          )}
        </div>
      )}

      {/* Footer status & optional preferred location toggle */}
      <div className="flex flex-wrap items-center justify-between gap-2 pt-0.5 text-[11px] text-[var(--qm-text-muted)]">
        <label className="inline-flex cursor-pointer items-center gap-1.5">
          <input
            type="checkbox"
            checked={Boolean(location.saveAsPreferred)}
            onChange={(e) =>
              onLocationChange({ ...location, saveAsPreferred: e.target.checked })
            }
            className="accent-[var(--qm-accent)]"
          />
          <span>Remember as preferred location</span>
        </label>

        {location.currentLocationLabel && (
          <span className="truncate max-w-[240px]">
            Current: <strong className="font-medium text-[var(--qm-text-secondary)]">{location.currentLocationLabel}</strong>
          </span>
        )}
      </div>
    </div>
    </>
  );
}

