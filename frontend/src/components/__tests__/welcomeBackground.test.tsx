// @vitest-environment jsdom
import { afterEach, describe, it, expect, vi } from 'vitest';
import { cleanup, render, screen } from '@testing-library/react';
import { WelcomeBackground } from '../ChatWindow/WelcomeBackground';
import { ChatWindow } from '../ChatWindow/ChatWindow';

afterEach(() => cleanup());

describe('WelcomeBackground & Empty State', () => {
  it('shows the background layer only when visible is true and respects reduced motion', () => {
    const { rerender } = render(<WelcomeBackground visible={true} />);
    const layer = screen.getByTestId('welcome-background');
    expect(layer.getAttribute('aria-hidden')).toBe('true');
    expect(layer.getAttribute('data-visible')).toBe('true');
    expect(layer.className).toContain('opacity-100');
    expect(layer.className).toContain('motion-reduce:transition-none');
    expect(layer.className).toContain('bg-[var(--qm-bg-page)]');

    rerender(<WelcomeBackground visible={false} />);
    expect(layer.getAttribute('data-visible')).toBe('false');
    expect(layer.className).toContain('opacity-0');
  });

  it('transitions ChatWindow out of welcome hero when first message is submitted', () => {
    Element.prototype.scrollIntoView = vi.fn();
    const { rerender } = render(
      <ChatWindow
        messages={[]}
        isLoading={false}
        onSelectExample={vi.fn()}
        onRetry={vi.fn()}
      />
    );

    expect(screen.getByText('All-India citizen preparation assistant')).toBeTruthy();

    rerender(
      <ChatWindow
        messages={[
          {
            id: 'm1',
            role: 'user',
            content: 'I need an income certificate.',
            timestamp: Date.now(),
          },
        ]}
        isLoading={false}
        onSelectExample={vi.fn()}
        onRetry={vi.fn()}
      />
    );

    expect(screen.queryByText('All-India citizen preparation assistant')).toBeNull();
    expect(screen.getByText('I need an income certificate.')).toBeTruthy();
  });
});
