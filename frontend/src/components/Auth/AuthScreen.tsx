import { useState } from 'react';
import { Loader2, AlertCircle, CheckCircle2, Sparkles } from 'lucide-react';
import { demoLogin } from '../../services/api';
import { isSupabaseConfigured, supabase } from '../../services/supabase';

interface AuthScreenProps {
  onPreviewMode?: () => void;
}

export function AuthScreen({ onPreviewMode }: AuthScreenProps = {}) {
  const [mode, setMode] = useState<'login' | 'signup'>('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [isDemoLoading, setIsDemoLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [infoMsg, setInfoMsg] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setInfoMsg(null);

    const trimmedEmail = email.trim();
    if (!trimmedEmail || !password) {
      setErrorMsg('Please enter both your email address and password.');
      return;
    }

    if (mode === 'signup' && password.length < 6) {
      setErrorMsg('Password must be at least 6 characters long.');
      return;
    }

    if (!isSupabaseConfigured) {
      setErrorMsg('Sign-in is unavailable because Supabase is not configured for this preview.');
      return;
    }

    setIsLoading(true);
    try {
      if (mode === 'login') {
        const { error } = await supabase.auth.signInWithPassword({
          email: trimmedEmail,
          password,
        });
        if (error) throw error;
      } else {
        const { data, error } = await supabase.auth.signUp({
          email: trimmedEmail,
          password,
        });
        if (error) throw error;
        if (!data.session) {
          setInfoMsg(
            'Account created. Check your email to confirm your address before signing in.'
          );
          setMode('login');
        }
      }
    } catch (err) {
      const msg =
        err instanceof Error ? err.message : 'Authentication failed. Please try again.';
      setErrorMsg(msg);
    } finally {
      setIsLoading(false);
    }
  };

  const handleDemoLogin = async () => {
    if (isLoading || isDemoLoading) return;
    setErrorMsg(null);
    setInfoMsg(null);
    if (!isSupabaseConfigured) {
      if (onPreviewMode) {
        onPreviewMode();
      } else {
        setErrorMsg('Demo sign-in is unavailable because Supabase keys are not set in .env.');
      }
      return;
    }
    setIsDemoLoading(true);
    try {
      // Primary: Supabase Anonymous Sign-In (isolated per-judge user)
      if (typeof supabase.auth.signInAnonymously === 'function') {
        const { data: anonData, error: anonError } = await supabase.auth.signInAnonymously();
        if (!anonError && anonData?.session) {
          return;
        }
      }

      // Fallback: Backend-mediated Demo User session when Anonymous Sign-Ins are disabled
      const demoSession = await demoLogin();
      const { error } = await supabase.auth.setSession({
        access_token: demoSession.access_token,
        refresh_token: demoSession.refresh_token,
      });
      if (error) throw error;
    } catch (err) {
      const msg =
        err instanceof Error
          ? err.message
          : 'Unable to start demo session right now. Please try again.';
      setErrorMsg(msg);
    } finally {
      setIsDemoLoading(false);
    }
  };

  return (
    <div className="flex min-h-dvh flex-col justify-center bg-[var(--qm-bg-page)] px-4 py-8 pb-[max(2rem,env(safe-area-inset-bottom))] text-[var(--qm-text-primary)]">
      <div className="mx-auto w-full max-w-md space-y-6">
        {/* Wordmark */}
        <div className="space-y-2 text-center">
          <div className="inline-flex items-center gap-2.5">
            <svg
              width="24"
              height="24"
              viewBox="0 0 24 24"
              fill="none"
              aria-hidden="true"
              className="text-[var(--qm-accent)]"
            >
              <rect
                x="3"
                y="4"
                width="18"
                height="16"
                rx="3"
                stroke="currentColor"
                strokeWidth="1.75"
              />
              <path
                d="M8 10h8M8 14h5"
                stroke="currentColor"
                strokeWidth="1.75"
                strokeLinecap="round"
              />
            </svg>
            <span className="text-[20px] font-medium tracking-[-0.01em] text-[var(--qm-text-primary)]">
              QueueMitra
            </span>
          </div>
          <p className="text-[14px] text-[var(--qm-text-secondary)]">
            Speak your problem. Know what to do before you go.
          </p>
        </div>

        {/* Auth Card */}
        <div className="rounded-2xl border border-[var(--qm-border-hairline)] bg-[var(--qm-bg-card)] p-6 shadow-[0_1px_3px_rgba(0,0,0,0.04)]">
          {/* Mode Tabs */}
          <div className="mb-6 grid grid-cols-2 gap-1 rounded-xl border border-[var(--qm-border-hairline)] bg-[var(--qm-bg-page)] p-1">
            <button
              type="button"
              onClick={() => {
                setMode('login');
                setErrorMsg(null);
              }}
              className={`rounded-lg py-2 text-[13px] font-medium transition-colors duration-150 ${
                mode === 'login'
                  ? 'bg-[var(--qm-bg-card)] text-[var(--qm-text-primary)] shadow-[0_1px_2px_rgba(0,0,0,0.05)]'
                  : 'text-[var(--qm-text-muted)] hover:text-[var(--qm-text-primary)]'
              }`}
            >
              Sign in
            </button>
            <button
              type="button"
              onClick={() => {
                setMode('signup');
                setErrorMsg(null);
                setInfoMsg(null);
              }}
              className={`rounded-lg py-2 text-[13px] font-medium transition-colors duration-150 ${
                mode === 'signup'
                  ? 'bg-[var(--qm-bg-card)] text-[var(--qm-text-primary)] shadow-[0_1px_2px_rgba(0,0,0,0.05)]'
                  : 'text-[var(--qm-text-muted)] hover:text-[var(--qm-text-primary)]'
              }`}
            >
              Create account
            </button>
          </div>

          <h1 className="font-display mb-1 text-[24px] font-normal text-[var(--qm-text-primary)]">
            {mode === 'login' ? 'Sign in to your workspace' : 'Create your QueueMitra account'}
          </h1>
          <p className="mb-5 text-[13px] text-[var(--qm-text-secondary)]">
            {mode === 'login'
              ? 'Your saved service guides and conversations stay private to your account.'
              : 'Save your government service checklists and return to them anytime.'}
          </p>

          {errorMsg && (
            <div
              role="alert"
              className="mb-4 flex items-start gap-2.5 rounded-xl border border-[var(--qm-error)]/20 bg-[var(--qm-error-bg)] px-3.5 py-2.5 text-[13px] text-[var(--qm-error)]"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" strokeWidth={1.5} />
              <span>{errorMsg}</span>
            </div>
          )}

          {infoMsg && (
            <div
              role="status"
              className="mb-4 flex items-start gap-2.5 rounded-xl border border-[var(--qm-positive)]/25 bg-[var(--qm-positive-bg)] px-3.5 py-2.5 text-[13px] text-[var(--qm-positive)]"
            >
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" strokeWidth={1.5} />
              <span>{infoMsg}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="space-y-1.5">
              <label
                htmlFor="auth-email"
                className="block text-[13px] font-medium text-[var(--qm-text-primary)]"
              >
                Email address
              </label>
              <input
                id="auth-email"
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="citizen@example.com"
                disabled={isLoading}
                className="min-h-[44px] w-full rounded-xl border border-[var(--qm-border-strong)] bg-[var(--qm-bg-page)] px-3.5 py-2.5 text-[16px] sm:text-[14px] text-[var(--qm-text-primary)] placeholder:text-[var(--qm-text-muted)] focus:border-[var(--qm-accent)] focus:outline-none disabled:opacity-60"
              />
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="auth-password"
                className="block text-[13px] font-medium text-[var(--qm-text-primary)]"
              >
                Password
              </label>
              <input
                id="auth-password"
                type="password"
                autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                required
                minLength={6}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder={mode === 'signup' ? 'At least 6 characters' : 'Enter your password'}
                disabled={isLoading}
                className="min-h-[44px] w-full rounded-xl border border-[var(--qm-border-strong)] bg-[var(--qm-bg-page)] px-3.5 py-2.5 text-[16px] sm:text-[14px] text-[var(--qm-text-primary)] placeholder:text-[var(--qm-text-muted)] focus:border-[var(--qm-accent)] focus:outline-none disabled:opacity-60"
              />
            </div>

            <button
              type="submit"
              disabled={isLoading || isDemoLoading}
              className="flex min-h-[44px] w-full items-center justify-center gap-2 rounded-xl bg-[var(--qm-accent)] px-4 text-[14px] font-medium text-[var(--qm-accent-text)] transition-colors duration-150 hover:bg-[var(--qm-accent-hover)] disabled:opacity-60 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--qm-accent)]"
            >
              {isLoading && <Loader2 className="h-4 w-4 animate-spin" strokeWidth={1.5} />}
              <span>
                {isLoading
                  ? mode === 'login'
                    ? 'Signing in'
                    : 'Creating account'
                  : mode === 'login'
                    ? 'Sign in'
                    : 'Create account'}
              </span>
            </button>
          </form>

          {/* Secondary Demo Access for Hackathon Evaluators */}
          <div className="mt-6 border-t border-[var(--qm-border-hairline)] pt-5">
            <div className="mb-2.5 flex items-center justify-between text-[12px]">
              <span className="font-medium text-[var(--qm-text-secondary)]">
                For evaluators
              </span>
              <span className="text-[var(--qm-text-muted)]">
                Explore QueueMitra
              </span>
            </div>
            <button
              type="button"
              onClick={handleDemoLogin}
              disabled={isLoading || isDemoLoading}
              className="flex min-h-[44px] w-full items-center justify-center gap-2 rounded-xl border border-[var(--qm-border-strong)] bg-[var(--qm-bg-page)] px-4 text-[14px] font-medium text-[var(--qm-text-primary)] transition-colors duration-150 hover:bg-[var(--qm-bg-raised)] disabled:opacity-60 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--qm-accent)]"
            >
              {isDemoLoading ? (
                <Loader2 className="h-4 w-4 animate-spin text-[var(--qm-accent)]" strokeWidth={1.5} />
              ) : (
                <Sparkles className="h-4 w-4 text-[var(--qm-accent)]" strokeWidth={1.5} />
              )}
              <span>
                {isDemoLoading ? 'Starting demo session' : 'Continue as Demo User'}
              </span>
            </button>
            <p className="mt-2 text-center text-[11px] leading-4 text-[var(--qm-text-muted)]">
              Explore QueueMitra instantly. No registration required.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}

