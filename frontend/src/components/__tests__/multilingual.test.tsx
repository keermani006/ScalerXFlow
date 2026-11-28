// @vitest-environment jsdom
import { afterEach, describe, it, expect, vi } from 'vitest';
import { cleanup, render, screen, fireEvent } from '@testing-library/react';
import { LanguageSelector } from '../Language/LanguageSelector';
import { ChatInput } from '../ChatInput/ChatInput';
import { VisitKitView } from '../VisitKit/VisitKitView';
import type { VisitKit } from '../../types/chat';

afterEach(() => cleanup());

describe('Multilingual UI (English, Telugu, Hindi)', () => {
  it('switches languages in LanguageSelector', () => {
    const onChange = vi.fn();
    render(<LanguageSelector value="en" onChange={onChange} />);

    fireEvent.click(screen.getByRole('button', { name: 'తెలుగు' }));
    expect(onChange).toHaveBeenCalledWith('te');

    fireEvent.click(screen.getByRole('button', { name: 'हिन्दी' }));
    expect(onChange).toHaveBeenCalledWith('hi');
  });

  it('localizes ChatInput and preserves Telugu and Hindi Unicode dictation', () => {
    const onSend = vi.fn();
    render(
      <ChatInput
        onSend={onSend}
        location={{}}
        onLocationChange={vi.fn()}
        language="te"
      />
    );

    const textarea = screen.getByLabelText(/ask about an indian government service/i) as HTMLTextAreaElement;
    expect(textarea.placeholder).toContain('ప్రభుత్వ');

    const teluguInput = 'నాకు ఆదాయ ధృవీకరణ పత్రం కావాలి';
    fireEvent.change(textarea, { target: { value: teluguInput } });
    fireEvent.keyDown(textarea, { key: 'Enter', shiftKey: false });
    expect(onSend).toHaveBeenCalledWith(teluguInput, false, {});
  });

  it('offers in-place Visit Kit language switch when preferred language differs', () => {
    const onSwitch = vi.fn().mockResolvedValue(undefined);
    const kit: VisitKit = {
      id: 'k1',
      title: 'Income Certificate',
      service_name: 'Income Certificate',
      service: { name: 'Income Certificate', delivery_mode: 'in_person' },
      destination: { office_name: 'Tahsildar Office', office_type: 'Revenue', department: 'Revenue', verification_status: 'category_only' },
      language: 'en',
      application_steps: ['Visit office'],
      uncertainties: [],
      sources: [],
      checklist_items: [],
      created_at: '2026-11-28T10:00:00Z',
      updated_at: '2026-11-28T10:00:00Z',
    };

    render(
      <VisitKitView
        visitKit={kit}
        language="hi"
        onSwitchKitLanguage={onSwitch}
        onBackToChat={vi.fn()}
        onToggleChecklistItem={vi.fn()}
      />
    );

    const btn = screen.getByRole('button', { name: /हिन्दी/i });
    fireEvent.click(btn);
    expect(onSwitch).toHaveBeenCalledWith('hi');
  });
});

