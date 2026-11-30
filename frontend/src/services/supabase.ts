import { createClient } from '@supabase/supabase-js';

const supabaseUrl = import.meta.env.VITE_SUPABASE_URL as string | undefined;
const supabasePublishableKey = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY as string | undefined;

export const isSupabaseConfigured = Boolean(supabaseUrl && supabasePublishableKey);

// Keep the app shell available in previews without credentials; auth actions are
// guarded below and never send requests to this fallback endpoint.
export const supabase = createClient(
  supabaseUrl || 'https://placeholder.supabase.co',
  supabasePublishableKey || 'unconfigured',
  {
    auth: {
      persistSession: true,
      autoRefreshToken: true,
      detectSessionInUrl: true,
    },
  }
);

const TOKEN_EXPIRY_BUFFER_MS = 60_000;
let activeRefreshPromise: Promise<string> | null = null;

/**
 * Retrieve the latest valid Supabase user access token.
 * Automatically performs a single-flight session refresh when the token is
 * near expiry or when forceRefresh is requested (e.g. after a 401 response).
 */
export async function getValidAccessToken(forceRefresh = false): Promise<string> {
  if (!isSupabaseConfigured) {
    throw new Error('This action requires Supabase, which is not configured for this preview.');
  }

  if (forceRefresh) {
    return refreshAccessTokenSingleFlight();
  }

  const { data, error } = await supabase.auth.getSession();
  if (error) {
    throw new Error('Unable to read authentication session. Please sign in again.');
  }

  const session = data.session;
  if (!session?.access_token) {
    throw new Error('Authentication session expired. Please sign in again.');
  }

  const expiresAtMs = (session.expires_at ?? 0) * 1000;
  if (expiresAtMs > 0 && expiresAtMs - Date.now() <= TOKEN_EXPIRY_BUFFER_MS) {
    return refreshAccessTokenSingleFlight();
  }

  return session.access_token;
}

async function refreshAccessTokenSingleFlight(): Promise<string> {
  if (activeRefreshPromise) {
    return activeRefreshPromise;
  }

  activeRefreshPromise = (async () => {
    try {
      const { data, error } = await supabase.auth.refreshSession();
      if (error || !data.session?.access_token) {
        await supabase.auth.signOut().catch(() => {});
        throw new Error('Your session has expired. Please sign in again.');
      }
      return data.session.access_token;
    } finally {
      activeRefreshPromise = null;
    }
  })();

  return activeRefreshPromise;
}
