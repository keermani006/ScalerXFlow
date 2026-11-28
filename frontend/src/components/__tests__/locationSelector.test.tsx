// @vitest-environment jsdom
import { afterEach, describe, it, expect, vi } from 'vitest';
import { cleanup, render, screen, fireEvent, waitFor } from '@testing-library/react';
import { LocationSelector } from '../Location/LocationSelector';
import { VisitKitMap } from '../VisitKit/VisitKitMap';
import * as api from '../../services/api';

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe('Optional GPS & Manual Location Selector (Part D)', () => {
  it('handles GPS permission granted and updates location', async () => {
    const onLocationChange = vi.fn();
    vi.spyOn(api, 'reverseGeocodeLocation').mockResolvedValue({
      label: 'Chennai, Tamil Nadu',
      city: 'Chennai',
      district: 'Chennai',
      state: 'Tamil Nadu',
    });

    Object.defineProperty(navigator, 'geolocation', {
      configurable: true,
      value: {
        getCurrentPosition: (success: PositionCallback) =>
          success({ coords: { latitude: 13.0827, longitude: 80.2707 } } as GeolocationPosition),
      },
    });

    render(
      <LocationSelector
        location={{}}
        accessToken="tok"
        onLocationChange={onLocationChange}
        onClose={vi.fn()}
      />
    );

    fireEvent.click(screen.getByRole('button', { name: /use my current location/i }));
    await waitFor(() => expect(onLocationChange).toHaveBeenCalled());
    expect(onLocationChange.mock.calls[0][0].currentLocationLabel).toBe('Chennai, Tamil Nadu');
  });

  it('handles GPS permission denied gracefully without crashing', () => {
    Object.defineProperty(navigator, 'geolocation', {
      configurable: true,
      value: {
        getCurrentPosition: (_success: PositionCallback, error: PositionErrorCallback) =>
          error({ code: 1, message: 'Denied' } as GeolocationPositionError),
      },
    });

    render(
      <LocationSelector
        location={{}}
        accessToken="tok"
        onLocationChange={vi.fn()}
        onClose={vi.fn()}
      />
    );

    fireEvent.click(screen.getByRole('button', { name: /use my current location/i }));
    expect(screen.getByRole('alert').textContent).toMatch(/permission denied/i);
  });

  it('supports manual search and keeps current location separate from service jurisdiction', async () => {
    const onLocationChange = vi.fn();
    vi.spyOn(api, 'searchIndianLocations').mockResolvedValue([
      {
        label: 'Bukkaraya Samudram, Anantapur, Andhra Pradesh',
        locality: 'Bukkaraya Samudram',
        district: 'Anantapur',
        state: 'Andhra Pradesh',
        postcode: '515701',
      },
    ]);

    render(
      <LocationSelector
        location={{ currentLocationLabel: 'Chennai, Tamil Nadu' }}
        accessToken="tok"
        onLocationChange={onLocationChange}
        onClose={vi.fn()}
      />
    );

    const input = screen.getByLabelText(/search indian location/i);
    fireEvent.change(input, { target: { value: 'Bukkaraya Samudram' } });
    fireEvent.submit(input.closest('form')!);

    const resultBtn = await screen.findByText('Bukkaraya Samudram, Anantapur, Andhra Pradesh');
    fireEvent.click(resultBtn);

    expect(onLocationChange).toHaveBeenCalledWith(
      expect.objectContaining({
        currentLocationLabel: 'Chennai, Tamil Nadu',
        state: 'Andhra Pradesh',
        district: 'Anantapur',
        locality: 'Bukkaraya Samudram',
      })
    );
  });

  it('allows Google Maps navigation with verified address even when coordinates are null', () => {
    render(
      <VisitKitMap
        destination={{
          office_name: 'Tahsildar Office, Anantapur',
          office_type: 'Revenue',
          department: 'Revenue Department',
          address: 'Subhash Road, Anantapur, Andhra Pradesh 515001',
          latitude: null,
          longitude: null,
          verification_status: 'verified',
        }}
      />
    );

    const link = screen.getByText('Open in Google Maps').closest('a');
    expect(link?.getAttribute('href')).toContain('Subhash%20Road');
  });
});


  it('displays and submits via "Send location to QueueMitra" button when state is selected', async () => {
    const onSubmitLocation = vi.fn().mockResolvedValue(undefined);
    const onClose = vi.fn();

    render(
      <LocationSelector
        location={{ state: 'Andhra Pradesh', district: 'Anantapur', locality: 'Vadiyampeta' }}
        accessToken="tok"
        onLocationChange={vi.fn()}
        onSubmitLocation={onSubmitLocation}
        onClose={onClose}
      />
    );

    const sendBtn = screen.getByRole('button', { name: /send location to queuemitra/i });
    expect(sendBtn).toBeTruthy();
    fireEvent.click(sendBtn);

    await waitFor(() => expect(onSubmitLocation).toHaveBeenCalledTimes(1));
    expect(onSubmitLocation).toHaveBeenCalledWith(
      { state: 'Andhra Pradesh', district: 'Anantapur', locality: 'Vadiyampeta' },
      'service_jurisdiction',
      'manual_location_selector'
    );
    expect(onClose).toHaveBeenCalledTimes(1);
  });
