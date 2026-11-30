import { getValidAccessToken } from './supabase';
import type {
  ApiMessage,
  ChatRequest,
  ChatResponse,
  ContinueRequest,
  ConversationSummary,
  HealthResponse,
  LocationMatch,
  LocationUpdateRequest,
  LocationUpdateResponse,
  VisitKit,
  VisitKitChecklistItem,
  VisitKitSummary,
} from '../types/chat';

const API_BASE_URL = (() => {
  const configuredUrl = import.meta.env.VITE_API_BASE_URL as string | undefined;
  if (!configuredUrl) return '';

  const absoluteUrl = /^https?:\/\//i.test(configuredUrl)
    ? configuredUrl
    : `https://${configuredUrl}`;
  return absoluteUrl.replace(/\/+$/, '');
})();

export class ApiError extends Error {
  status: number;
  isAuthError: boolean;

  constructor(message: string, status: number) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.isAuthError = status === 401 || status === 403;
  }
}

function getBaseUrl(): string {
  // Empty string uses same-origin `/api/*`, which Vite proxies to FastAPI (ideal for VS Code port forwarding & LAN).
  return API_BASE_URL;
}

function authHeaders(accessToken: string): Record<string, string> {
  return {
    'Content-Type': 'application/json',
    Authorization: `Bearer ${accessToken}`,
  };
}

async function parseErrorDetail(response: Response): Promise<string> {
  try {
    const data = await response.json();
    if (typeof data?.detail === 'string') {
      return data.detail;
    }
    if (Array.isArray(data?.detail) && data.detail[0]?.msg) {
      return data.detail[0].msg;
    }
  } catch {
    // Ignore JSON parse errors on error bodies
  }
  return `Server responded with status ${response.status}`;
}

async function resolveFreshToken(fallbackToken?: string, forceRefresh = false): Promise<string> {
  try {
    return await getValidAccessToken(forceRefresh);
  } catch (err) {
    if (!forceRefresh && fallbackToken) {
      return fallbackToken;
    }
    throw new ApiError(
      err instanceof Error ? err.message : 'Your session has expired. Please sign in again.',
      401
    );
  }
}

async function authorizedFetch(
  path: string,
  init: RequestInit,
  fallbackToken?: string
): Promise<Response> {
  const token = await resolveFreshToken(fallbackToken, false);
  const response = await fetch(`${getBaseUrl()}${path}`, {
    ...init,
    headers: {
      ...authHeaders(token),
      ...(init.headers as Record<string, string> | undefined),
    },
  });

  if (response.status !== 401) {
    if (!response.ok) {
      throw new ApiError(await parseErrorDetail(response), response.status);
    }
    return response;
  }

  // Single-flight token refresh + single retry on 401
  const refreshedToken = await resolveFreshToken(undefined, true);
  const retryResponse = await fetch(`${getBaseUrl()}${path}`, {
    ...init,
    headers: {
      ...authHeaders(refreshedToken),
      ...(init.headers as Record<string, string> | undefined),
    },
  });

  if (!retryResponse.ok) {
    throw new ApiError(await parseErrorDetail(retryResponse), retryResponse.status);
  }
  return retryResponse;
}

export async function sendChatQuery(
  payload: ChatRequest,
  accessToken: string
): Promise<ChatResponse> {
  const response = await authorizedFetch(
    '/api/chat',
    { method: 'POST', body: JSON.stringify(payload) },
    accessToken
  );
  return response.json() as Promise<ChatResponse>;
}

export async function continueChatQuery(
  payload: ContinueRequest,
  accessToken: string
): Promise<ChatResponse> {
  const response = await authorizedFetch(
    '/api/chat/continue',
    { method: 'POST', body: JSON.stringify(payload) },
    accessToken
  );
  return response.json() as Promise<ChatResponse>;
}

export async function submitStructuredLocation(
  payload: LocationUpdateRequest,
  accessToken: string
): Promise<LocationUpdateResponse> {
  const response = await authorizedFetch(
    '/api/chat/location',
    { method: 'POST', body: JSON.stringify(payload) },
    accessToken
  );
  return response.json() as Promise<LocationUpdateResponse>;
}

export async function listConversations(accessToken: string): Promise<ConversationSummary[]> {
  const response = await authorizedFetch('/api/conversations', { method: 'GET' }, accessToken);
  return response.json() as Promise<ConversationSummary[]>;
}

export async function createConversation(
  accessToken: string,
  title?: string
): Promise<ConversationSummary> {
  const response = await authorizedFetch(
    '/api/conversations',
    { method: 'POST', body: JSON.stringify(title ? { title } : {}) },
    accessToken
  );
  return response.json() as Promise<ConversationSummary>;
}

export async function getConversationMessages(
  conversationId: string,
  accessToken: string
): Promise<ApiMessage[]> {
  const response = await authorizedFetch(
    `/api/conversations/${conversationId}/messages`,
    { method: 'GET' },
    accessToken
  );
  return response.json() as Promise<ApiMessage[]>;
}

export async function renameConversation(
  conversationId: string,
  title: string,
  accessToken: string
): Promise<ConversationSummary> {
  const response = await authorizedFetch(
    `/api/conversations/${conversationId}`,
    { method: 'PATCH', body: JSON.stringify({ title }) },
    accessToken
  );
  return response.json() as Promise<ConversationSummary>;
}

export async function deleteConversation(
  conversationId: string,
  accessToken: string
): Promise<void> {
  await authorizedFetch(`/api/conversations/${conversationId}`, { method: 'DELETE' }, accessToken);
}

export async function checkBackendHealth(): Promise<HealthResponse> {
  const response = await fetch(`${getBaseUrl()}/api/health`, {
    method: 'GET',
  });

  if (!response.ok) {
    throw new Error(await parseErrorDetail(response));
  }

  return response.json() as Promise<HealthResponse>;
}

// ---------------------------------------------------------------------------
// My Visit Kit API
// ---------------------------------------------------------------------------

export async function generateVisitKit(
  conversationId: string,
  accessToken: string,
  currentLocationLabel?: string,
  language: string = 'en'
): Promise<VisitKit> {
  const response = await authorizedFetch(
    '/api/visit-kits/generate',
    {
      method: 'POST',
      body: JSON.stringify({
        conversation_id: conversationId,
        current_location_label: currentLocationLabel || null,
        language,
      }),
    },
    accessToken
  );
  return response.json() as Promise<VisitKit>;
}

export async function switchVisitKitLanguage(
  visitKitId: string,
  language: string,
  accessToken: string
): Promise<VisitKit> {
  const response = await authorizedFetch(
    `/api/visit-kits/${visitKitId}/language`,
    { method: 'POST', body: JSON.stringify({ language }) },
    accessToken
  );
  return response.json() as Promise<VisitKit>;
}

// ---------------------------------------------------------------------------
// Optional Location API (GPS reverse-geocode & manual search)
// ---------------------------------------------------------------------------

export async function reverseGeocodeLocation(
  lat: number,
  lon: number,
  accessToken: string
): Promise<LocationMatch> {
  const response = await authorizedFetch(
    `/api/location/reverse?lat=${encodeURIComponent(lat)}&lon=${encodeURIComponent(lon)}`,
    { method: 'GET' },
    accessToken
  );
  return response.json() as Promise<LocationMatch>;
}

export async function searchIndianLocations(
  query: string,
  accessToken: string
): Promise<LocationMatch[]> {
  const response = await authorizedFetch(
    `/api/location/search?q=${encodeURIComponent(query)}`,
    { method: 'GET' },
    accessToken
  );
  return response.json() as Promise<LocationMatch[]>;
}

export async function listVisitKits(accessToken: string): Promise<VisitKitSummary[]> {
  const response = await authorizedFetch('/api/visit-kits', { method: 'GET' }, accessToken);
  return response.json() as Promise<VisitKitSummary[]>;
}

export async function getVisitKit(
  visitKitId: string,
  accessToken: string
): Promise<VisitKit> {
  const response = await authorizedFetch(
    `/api/visit-kits/${visitKitId}`,
    { method: 'GET' },
    accessToken
  );
  return response.json() as Promise<VisitKit>;
}

export async function toggleVisitKitChecklistItem(
  visitKitId: string,
  itemId: string,
  isCompleted: boolean,
  accessToken: string
): Promise<VisitKitChecklistItem> {
  const response = await authorizedFetch(
    `/api/visit-kits/${visitKitId}/checklist/${itemId}`,
    { method: 'PATCH', body: JSON.stringify({ is_completed: isCompleted }) },
    accessToken
  );
  return response.json() as Promise<VisitKitChecklistItem>;
}

export async function deleteVisitKit(
  visitKitId: string,
  accessToken: string
): Promise<void> {
  await authorizedFetch(`/api/visit-kits/${visitKitId}`, { method: 'DELETE' }, accessToken);
}

export interface DemoLoginResponse {
  access_token: string;
  refresh_token: string;
  expires_in: number;
  token_type: string;
  is_demo: boolean;
  user: {
    id: string;
    email?: string | null;
  };
}

export interface AuthMeResponse {
  id: string;
  email?: string | null;
  is_demo: boolean;
  is_anonymous?: boolean;
}

export async function demoLogin(): Promise<DemoLoginResponse> {
  const response = await fetch(`${getBaseUrl()}/api/auth/demo-login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
  });

  if (!response.ok) {
    throw new ApiError(await parseErrorDetail(response), response.status);
  }

  return response.json() as Promise<DemoLoginResponse>;
}

export async function fetchAuthMe(accessToken: string): Promise<AuthMeResponse> {
  const response = await authorizedFetch('/api/auth/me', { method: 'GET' }, accessToken);
  return response.json() as Promise<AuthMeResponse>;
}

export async function resetDemoWorkspace(accessToken: string): Promise<void> {
  await authorizedFetch('/api/auth/demo-reset', { method: 'POST' }, accessToken);
}
