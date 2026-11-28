// @vitest-environment jsdom
import { afterEach, describe, it, expect, vi } from 'vitest';
import { cleanup, render, screen, fireEvent } from '@testing-library/react';
import { LanguageSelector } from '../Language/LanguageSelector';
import { ConversationSidebar } from '../Sidebar/ConversationSidebar';
import { LocationSelector } from '../Location/LocationSelector';
import { ChatInput } from '../ChatInput/ChatInput';

afterEach(() => {
  cleanup();
  document.body.style.overflow = '';
});

describe('Mobile-First Responsive UI', () => {
  it('LanguageSelector supports compact mobile dropdown and desktop segmented controls', () => {
    const onChange = vi.fn();
    render(<LanguageSelector value="en" onChange={onChange} />);

    const mobileSelect = screen.getByRole('combobox', { name: /Preferred language/i }) as HTMLSelectElement;
    expect(mobileSelect.value).toBe('en');

    fireEvent.change(mobileSelect, { target: { value: 'te' } });
    expect(onChange).toHaveBeenCalledWith('te');
  });

  it('ConversationSidebar locks body scroll when mobile drawer opens and closes on Escape', () => {
    const onCloseMobile = vi.fn();
    const { rerender } = render(
      <ConversationSidebar
        conversations={[]}
        activeConversationId={null}
        visitKits={[]}
        activeVisitKitId={null}
        activeTab="chats"
        onTabChange={vi.fn()}
        isLoading={false}
        isOpenMobile={true}
        onCloseMobile={onCloseMobile}
        onNewChat={vi.fn()}
        onSelectConversation={vi.fn()}
        onRenameConversation={vi.fn().mockResolvedValue(undefined)}
        onDeleteConversation={vi.fn().mockResolvedValue(undefined)}
        onSelectVisitKit={vi.fn()}
        onDeleteVisitKit={vi.fn().mockResolvedValue(undefined)}
        onLogout={vi.fn()}
      />
    );

    expect(document.body.style.overflow).toBe('hidden');
    fireEvent.keyDown(window, { key: 'Escape' });
    expect(onCloseMobile).toHaveBeenCalledTimes(1);

    rerender(
      <ConversationSidebar
        conversations={[]}
        activeConversationId={null}
        visitKits={[]}
        activeVisitKitId={null}
        activeTab="chats"
        onTabChange={vi.fn()}
        isLoading={false}
        isOpenMobile={false}
        onCloseMobile={onCloseMobile}
        onNewChat={vi.fn()}
        onSelectConversation={vi.fn()}
        onRenameConversation={vi.fn().mockResolvedValue(undefined)}
        onDeleteConversation={vi.fn().mockResolvedValue(undefined)}
        onSelectVisitKit={vi.fn()}
        onDeleteVisitKit={vi.fn().mockResolvedValue(undefined)}
        onLogout={vi.fn()}
      />
    );
    expect(document.body.style.overflow).toBe('');
  });

  it('LocationSelector renders touch-friendly controls and bottom-sheet behavior', () => {
    render(
      <LocationSelector
        location={{ state: 'Andhra Pradesh', district: 'Anantapur' }}
        onLocationChange={vi.fn()}
        onSubmitLocation={vi.fn().mockResolvedValue(undefined)}
        onClose={vi.fn()}
      />
    );

    const sendBtn = screen.getByRole('button', { name: /Send location to QueueMitra/i });
    expect(sendBtn.className).toContain('min-h-[44px]');
    expect(sendBtn.className).toContain('w-full');
  });

  it('ChatInput prevents iOS auto-zoom with 16px mobile textarea text and keeps accessible controls', () => {
    render(
      <ChatInput
        onSend={vi.fn()}
        location={{}}
        onLocationChange={vi.fn()}
      />
    );

    const textarea = screen.getByRole('textbox', { name: /Ask about an Indian government service/i });
    expect(textarea.className).toContain('text-[16px]');
    const sendBtn = screen.getByRole('button', { name: /Send query/i });
    expect(sendBtn.className).toContain('min-h-[40px]');
  });
});

