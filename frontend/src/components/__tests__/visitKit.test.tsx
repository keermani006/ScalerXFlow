// @vitest-environment jsdom
import { afterEach, describe, it, expect, vi } from 'vitest';
import { cleanup, render, screen, fireEvent } from '@testing-library/react';
import { VisitKitView } from '../VisitKit/VisitKitView';
import { VisitKitMap } from '../VisitKit/VisitKitMap';
import type { VisitKit } from '../../types/chat';

afterEach(() => cleanup());

const SAMPLE_KIT: VisitKit = {
  id: 'kit-1',
  conversation_id: 'conv-1',
  title: 'Income Certificate — Bukkaraya Samudram, Anantapur',
  service_name: 'Income Certificate',
  service: {
    name: 'Income Certificate',
    state: 'Andhra Pradesh',
    district: 'Anantapur',
    locality: 'Bukkaraya Samudram',
    delivery_mode: 'online_and_in_person',
  },
  destination: {
    office_name: 'Tahsildar Office / MeeSeva Centre',
    office_type: 'Revenue Office',
    department: 'Revenue Department',
    state: 'Andhra Pradesh',
    district: 'Anantapur',
    locality: 'Bukkaraya Samudram',
    address: null,
    latitude: null,
    longitude: null,
    contact: null,
    office_hours: null,
    verification_status: 'category_only',
    confirmation_note: 'Confirm exact MeeSeva branch address in Bukkaraya Samudram.',
  },
  summary: 'Preparation plan for your income certificate application.',
  application_steps: ['Visit the Tahsildar office or MeeSeva centre.', 'Collect your acknowledgement number.'],
  uncertainties: ['Exact street address not confirmed.', 'Application fee not confirmed.'],
  sources: [{ title: 'AP MeeSeva', url: 'https://ap.meeseva.gov.in', official_domain: true, score: 0.9 }],
  checklist_items: [
    {
      id: 'item-1',
      visit_kit_id: 'kit-1',
      item_type: 'document',
      item_name: 'Aadhaar Card',
      is_completed: true,
      verification_status: 'verified',
      metadata: {
        explanation: 'Identity proof',
        requirement_level: 'mandatory',
        original_required: 'unknown',
        photocopy_required: 'unknown',
        source_ref: '[1]',
      },
      sort_order: 0,
    },
    {
      id: 'item-2',
      visit_kit_id: 'kit-1',
      item_type: 'document',
      item_name: 'Ration Card',
      is_completed: false,
      verification_status: 'conditional',
      metadata: {
        explanation: 'Address proof',
        requirement_level: 'conditional',
      },
      sort_order: 1,
    },
    {
      id: 'item-3',
      visit_kit_id: 'kit-1',
      item_type: 'pre_visit',
      item_name: 'Confirm office hours before leaving',
      is_completed: false,
      verification_status: 'needs_confirmation',
      metadata: { explanation: 'Hours were not confirmed in sources.' },
      sort_order: 2,
    },
  ],
  created_at: '2026-11-27T10:00:00Z',
  updated_at: '2026-11-27T10:00:00Z',
};

describe('My Visit Kit UI', () => {
  it('renders jurisdiction, unverified address notice, checklist progress, and steps', () => {
    const onToggle = vi.fn().mockResolvedValue(undefined);
    render(
      <VisitKitView
        visitKit={SAMPLE_KIT}
        onBackToChat={vi.fn()}
        onToggleChecklistItem={onToggle}
      />
    );

    expect(screen.getByText('Income Certificate — Bukkaraya Samudram, Anantapur')).toBeTruthy();
    expect(screen.getAllByText('Bukkaraya Samudram, Anantapur, Andhra Pradesh').length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText('1 / 2 documents prepared')).toBeTruthy();
    expect(screen.getByText(/Exact office address not yet verified/i)).toBeTruthy();

    fireEvent.click(screen.getByText('Ration Card').closest('button')!);
    expect(onToggle).toHaveBeenCalledWith('item-2', true);
  });

  it('renders OpenStreetMap and Google Maps link when verified coordinates are provided', () => {
    render(
      <VisitKitMap
        destination={{
          office_name: 'Anantapur Collectorate',
          office_type: 'District Office',
          department: 'Revenue',
          address: 'Collectorate Road, Anantapur, Andhra Pradesh',
          latitude: 14.6819,
          longitude: 77.6006,
          verification_status: 'verified',
        }}
      />
    );

    expect(screen.getByTitle('Map showing Anantapur Collectorate')).toBeTruthy();
    const link = screen.getByText('Open in Google Maps').closest('a');
    expect(link?.getAttribute('href')).toContain('google.com/maps');
  });

  it('keeps a Telugu Visit Kit rendered in Telugu even when chat language switches to English', () => {
    const onSwitchKitLanguage = vi.fn().mockResolvedValue(undefined);
    const teluguKit: VisitKit = {
      ...SAMPLE_KIT,
      language: 'te',
      title: 'ఆదాయ ధృవీకరణ పత్రం — అనంతపురం',
      summary: 'అనంతపురం కోసం తయారీ ప్రణాళిక.',
    };

    render(
      <VisitKitView
        visitKit={teluguKit}
        language="en"
        onSwitchKitLanguage={onSwitchKitLanguage}
        onBackToChat={vi.fn()}
        onToggleChecklistItem={vi.fn().mockResolvedValue(undefined)}
      />
    );

    expect(screen.getByText('మీరు వెళ్ళవలసిన కార్యాలయం')).toBeTruthy();
    expect(screen.getByText('తీసుకెళ్ళవలసిన పత్రాలు')).toBeTruthy();
    expect(screen.getByText('తప్పనిసరి')).toBeTruthy();
    expect(screen.getAllByText(/అసలు \(Original\):/).length).toBeGreaterThanOrEqual(1);
    const switchBtn = screen.getByText(/ఈ భాషలో చూడండి: English/);
    expect(switchBtn).toBeTruthy();
    fireEvent.click(switchBtn);
    expect(onSwitchKitLanguage).toHaveBeenCalledWith('en');
  });

  it('renders Hindi Visit Kit headings and labels when visitKit.language is hi', () => {
    const hindiKit: VisitKit = {
      ...SAMPLE_KIT,
      language: 'hi',
      title: 'आय प्रमाण पत्र — लखनऊ',
    };

    render(
      <VisitKitView
        visitKit={hindiKit}
        language="hi"
        onBackToChat={vi.fn()}
        onToggleChecklistItem={vi.fn().mockResolvedValue(undefined)}
      />
    );

    expect(screen.getByText('आपको कहाँ जाना है')).toBeTruthy();
    expect(screen.getByText('साथ ले जाने वाले दस्तावेज़')).toBeTruthy();
    expect(screen.getByText('अनिवार्य')).toBeTruthy();
  });
});
