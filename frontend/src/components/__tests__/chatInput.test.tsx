// @vitest-environment jsdom
import { afterEach, describe, it, expect, vi } from 'vitest';
import { cleanup, render, screen, fireEvent } from '@testing-library/react';
import { ChatInput } from '../ChatInput/ChatInput';

afterEach(() => cleanup());

function mockScrollHeight(el: HTMLTextAreaElement, value: number) {
  Object.defineProperty(el, 'scrollHeight', {
    configurable: true,
    get: () => value,
  });
}

describe('Final QueueMitra ChatInput Behaviour', () => {
  it('starts at compact 48px height with hidden overflow', () => {
    render(<ChatInput onSend={vi.fn()} location={{}} onLocationChange={vi.fn()} />);
    const textarea = screen.getByLabelText(/ask about an indian government service/i) as HTMLTextAreaElement;
    expect(textarea.style.height).toBe('48px');
    expect(textarea.style.minHeight).toBe('48px');
    expect(textarea.style.maxHeight).toBe('192px');
    expect(textarea.style.overflowY).toBe('hidden');
  });

  it('auto-expands as user types, clamps at 192px with scroll, and shrinks back on deletion', () => {
    render(<ChatInput onSend={vi.fn()} location={{}} onLocationChange={vi.fn()} />);
    const textarea = screen.getByLabelText(/ask about an indian government service/i) as HTMLTextAreaElement;

    // Simulate typing 3 lines (~96px)
    mockScrollHeight(textarea, 96);
    fireEvent.change(textarea, { target: { value: 'Line 1\nLine 2\nLine 3' } });
    expect(textarea.style.height).toBe('96px');
    expect(textarea.style.overflowY).toBe('hidden');

    // Simulate pasting very long text (> 192px)
    mockScrollHeight(textarea, 280);
    fireEvent.paste(textarea);
    fireEvent.change(textarea, { target: { value: 'Very long text '.repeat(40) } });
    expect(textarea.style.height).toBe('192px');
    expect(textarea.style.overflowY).toBe('auto');

    // Simulate deleting text back down
    mockScrollHeight(textarea, 40);
    fireEvent.change(textarea, { target: { value: '' } });
    expect(textarea.style.height).toBe('48px');
    expect(textarea.style.overflowY).toBe('hidden');
  });

  it('submits on Enter, prevents submission on Shift+Enter and whitespace-only input, and resets height', () => {
    const onSend = vi.fn();
    render(
      <ChatInput
        onSend={onSend}
        location={{ state: 'Andhra Pradesh', district: 'Anantapur' }}
        onLocationChange={vi.fn()}
      />
    );
    const textarea = screen.getByLabelText(/ask about an indian government service/i) as HTMLTextAreaElement;
    const sendBtn = screen.getByRole('button', { name: /send query/i }) as HTMLButtonElement;

    // Whitespace-only disabled
    fireEvent.change(textarea, { target: { value: '   \n  ' } });
    expect(sendBtn.disabled).toBe(true);
    fireEvent.keyDown(textarea, { key: 'Enter', shiftKey: false });
    expect(onSend).not.toHaveBeenCalled();

    // Valid multiline input
    mockScrollHeight(textarea, 110);
    fireEvent.change(textarea, { target: { value: 'Line 1\nLine 2' } });
    expect(textarea.style.height).toBe('110px');

    // Shift+Enter does not submit
    fireEvent.keyDown(textarea, { key: 'Enter', shiftKey: true });
    expect(onSend).not.toHaveBeenCalled();

    // Enter submits and resets height back to 48px
    mockScrollHeight(textarea, 40);
    fireEvent.keyDown(textarea, { key: 'Enter', shiftKey: false });
    expect(onSend).toHaveBeenCalledTimes(1);
    expect(onSend).toHaveBeenCalledWith('Line 1\nLine 2', false, {
      state: 'Andhra Pradesh',
      district: 'Anantapur',
    });
    expect(textarea.value).toBe('');
    expect(textarea.style.height).toBe('48px');
  });

  it('supports Wispr Flow dictation input, triggers auto-resize, and keeps toolbar buttons accessible', () => {
    const onSend = vi.fn();
    render(<ChatInput onSend={onSend} location={{}} onLocationChange={vi.fn()} />);

    const voiceBtn = screen.getByRole('button', { name: /speak with wispr flow/i });
    const locationBtn = screen.getByRole('button', { name: /location/i });
    const infoBtn = screen.getByRole('button', { name: /how wispr flow works/i });
    const sendBtn = screen.getByRole('button', { name: /send query/i });

    expect(voiceBtn).toBeTruthy();
    expect(locationBtn).toBeTruthy();
    expect(infoBtn).toBeTruthy();
    expect(sendBtn).toBeTruthy();

    fireEvent.click(voiceBtn);
    expect(voiceBtn.getAttribute('aria-pressed')).toBe('true');

    const textarea = screen.getByLabelText(/ask about an indian government service/i) as HTMLTextAreaElement;
    mockScrollHeight(textarea, 88);
    fireEvent.change(textarea, { target: { value: 'I need an income certificate in Tamil Nadu' } });
    expect(textarea.style.height).toBe('88px');

    fireEvent.click(sendBtn);
    expect(onSend).toHaveBeenCalledWith('I need an income certificate in Tamil Nadu', true, {});
  });
});
