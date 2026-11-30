import { createClient, type SupabaseClient } from '@supabase/supabase-js';

const supabaseUrl = (import.meta.env.VITE_SUPABASE_URL as string | undefined)?.trim() || '';
const supabasePublishableKey =
  (import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY as string | undefined)?.trim() || '';

export const isSupabaseConfigured = Boolean(supabaseUrl && supabasePublishableKey);

// Create a real client when configured; otherwise create a safe placeholder so the app
// still renders its main screen without .env or secret keys (showing a "key not set" notice).
export const supabase: SupabaseClient = createClient(
  supabaseUrl || 'https://placeholder.supabase.co',
  supabasePublishableKey || 'placeholder-anon-key',
  {
    auth: {
      persistSession: isSupabaseConfigured,
      autoRefreshToken: isSupabaseConfigured,
      detectSessionInUrl: isSupabaseConfigured,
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
    throw new Error('Supabase keys are not set in .env.');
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
