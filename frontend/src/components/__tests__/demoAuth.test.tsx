// @vitest-environment jsdom
import { afterEach, describe, it, expect, vi } from 'vitest';
import { cleanup, render, screen, fireEvent, waitFor } from '@testing-library/react';
import { AuthScreen } from '../Auth/AuthScreen';
import { ConversationSidebar } from '../Sidebar/ConversationSidebar';

const { mockSetSession, mockSignInAnonymously, mockDemoLogin } = vi.hoisted(() => ({
  mockSetSession: vi.fn().mockResolvedValue({ data: { session: {} }, error: null }),
  mockSignInAnonymously: vi.fn(),
  mockDemoLogin: vi.fn().mockResolvedValue({
    access_token: 'demo-access-token',
    refresh_token: 'demo-refresh-token',
    expires_in: 3600,
    token_type: 'bearer',
    is_demo: true,
    user: { id: 'demo-id', email: 'demo@queuemitra.in' },
  }),
}));

vi.mock('../../services/supabase', () => ({
  isSupabaseConfigured: true,
  supabase: {
    auth: {
      signInWithPassword: vi.fn(),
      signUp: vi.fn(),
      signInAnonymously: mockSignInAnonymously,
      setSession: mockSetSession,
    },
  },
  getValidAccessToken: vi.fn().mockResolvedValue('valid-token'),
}));

vi.mock('../../services/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../services/api')>();
  return {
    ...actual,
    demoLogin: mockDemoLogin,
  };
});

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe('Demo Login UI & Sidebar Safeguards', () => {
  it('uses Supabase Anonymous Sign-In when enabled on the project', async () => {
    mockSignInAnonymously.mockResolvedValueOnce({
      data: { session: { access_token: 'anon-jwt', user: { id: 'anon-1', is_anonymous: true } } },
      error: null,
    });
    render(<AuthScreen />);
    fireEvent.click(screen.getByRole('button', { name: /Continue as Demo User/i }));

    await waitFor(() => {
      expect(mockSignInAnonymously).toHaveBeenCalledTimes(1);
      expect(mockDemoLogin).not.toHaveBeenCalled();
    });
  });

  it('falls back to backend demo session when Anonymous Sign-Ins are disabled', async () => {
    mockSignInAnonymously.mockResolvedValueOnce({
      data: { session: null },
      error: { message: 'Anonymous sign-ins are disabled' },
    });
    render(<AuthScreen />);

    expect(screen.getByText('For evaluators')).toBeTruthy();
    const demoBtn = screen.getByRole('button', { name: /Continue as Demo User/i });
    expect(demoBtn).toBeTruthy();

    // Existing normal login & signup tabs remain intact
    expect(screen.getByRole('button', { name: 'Create account' })).toBeTruthy();

    fireEvent.click(demoBtn);

    await waitFor(() => {
      expect(mockDemoLogin).toHaveBeenCalledTimes(1);
      expect(mockSetSession).toHaveBeenCalledWith({
        access_token: 'demo-access-token',
        refresh_token: 'demo-refresh-token',
      });
    });
  });

  it('displays Shared Demo Mode badge, Reset demo button, and protects [Example] conversations in sidebar', () => {
    const onResetDemo = vi.fn().mockResolvedValue(undefined);
    render(
      <ConversationSidebar
        conversations={[
          {
            id: 'c1',
            user_id: 'demo-id',
            title: '[Example] Income Certificate',
            created_at: '2026-11-28T10:00:00Z',
            updated_at: '2026-11-28T10:00:00Z',
          },
          {
            id: 'c2',
            user_id: 'demo-id',
            title: 'My Custom Query',
            created_at: '2026-11-28T10:05:00Z',
            updated_at: '2026-11-28T10:05:00Z',
          },
        ]}
        activeConversationId="c1"
        visitKits={[]}
        activeVisitKitId={null}
        activeTab="chats"
        onTabChange={vi.fn()}
        isLoading={false}
        userEmail="demo@queuemitra.in"
        isDemoMode={true}
        onResetDemo={onResetDemo}
        isOpenMobile={false}
        onCloseMobile={vi.fn()}
        onNewChat={vi.fn()}
        onSelectConversation={vi.fn()}
        onRenameConversation={vi.fn().mockResolvedValue(undefined)}
        onDeleteConversation={vi.fn().mockResolvedValue(undefined)}
        onSelectVisitKit={vi.fn()}
        onDeleteVisitKit={vi.fn().mockResolvedValue(undefined)}
        onLogout={vi.fn()}
      />
    );

    expect(screen.getByText('Shared Demo Mode')).toBeTruthy();
    expect(screen.getByText('Demo Evaluator')).toBeTruthy();
    expect(screen.queryByLabelText('Delete [Example] Income Certificate')).toBeNull();
    expect(screen.getByLabelText('Delete My Custom Query')).toBeTruthy();

    fireEvent.click(screen.getByRole('button', { name: /Reset demo/i }));
    expect(onResetDemo).toHaveBeenCalledTimes(1);
  });
});
