export interface SourceRef {
  title: string;
  url: string;
  official_domain: boolean;
  score: number;
}

export type ChatStatus = 'ok' | 'error' | 'clarification_needed' | 'out_of_scope';

export interface ConversationSummary {
  id: string;
  user_id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface ApiMessage {
  id: string;
  conversation_id: string;
  role: 'user' | 'assistant';
  content: string;
  sources?: SourceRef[] | null;
  metadata?: {
    voice_input?: boolean;
    needs_clarification?: boolean;
    clarification_question?: string | null;
    service?: string | null;
    intent?: string | null;
    state_name?: string | null;
    district?: string | null;
    errors?: string[];
    status?: ChatStatus;
  } | null;
  created_at: string;
}

export interface ChatRequest {
  query: string;
  conversation_id?: string | null;
  state_hint?: string | null;
  district_hint?: string | null;
  locality_hint?: string | null;
  voice_input: boolean;
  preferred_language?: string;
  response_language?: string | null;
}

export interface ContinueRequest {
  conversation_id: string;
  query: string;
  state_hint?: string | null;
  district_hint?: string | null;
  locality_hint?: string | null;
  voice_input: boolean;
  preferred_language?: string;
  response_language?: string | null;
}

export interface LocationUpdateRequest {
  conversation_id: string;
  location_type: 'service_jurisdiction' | 'current_location';
  state?: string | null;
  district?: string | null;
  locality?: string | null;
  current_location_label?: string | null;
  source: 'manual_location_selector' | 'gps_user_confirmed';
}

export interface LocationUpdateResponse {
  conversation_id: string;
  location_type: string;
  service_state?: string | null;
  service_district?: string | null;
  service_locality?: string | null;
  location_source: string;
  location_confirmed: boolean;
  resumed_chat?: ChatResponse | null;
  message: string;
}

export interface ChatResponse {
  conversation_id: string;
  answer: string;
  needs_clarification: boolean;
  clarification_question?: string | null;
  sources: SourceRef[];
  errors: string[];
  service?: string | null;
  intent?: string | null;
  state_name?: string | null;
  district?: string | null;
  status: ChatStatus;
}

export interface HealthResponse {
  status: string;
  groq: string;
  tavily: string;
  supabase: string;
  version: string;
}

export interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  voiceInput?: boolean;
  timestamp: number;
  sources?: SourceRef[];
  errors?: string[];
  needsClarification?: boolean;
  clarificationQuestion?: string | null;
  service?: string | null;
  intent?: string | null;
  stateName?: string | null;
  district?: string | null;
  status?: ChatStatus;
  isError?: boolean;
  retryQuery?: string;
}

export interface LocationMatch {
  label: string;
  locality?: string | null;
  city?: string | null;
  district?: string | null;
  state?: string | null;
  postcode?: string | null;
}

export interface LocationContext {
  state?: string;
  district?: string;
  locality?: string;
  /** Optional current/search location (kept distinct from service jurisdiction) */
  currentLocationLabel?: string;
  saveAsPreferred?: boolean;
}

// ---------------------------------------------------------------------------
// My Visit Kit types
// ---------------------------------------------------------------------------

export interface VisitKitServiceInfo {
  name: string;
  state?: string | null;
  district?: string | null;
  locality?: string | null;
  delivery_mode: 'in_person' | 'online_and_in_person' | 'online_only' | 'unknown';
}

export interface VisitKitDestination {
  office_name: string;
  office_type: string;
  department: string;
  state?: string | null;
  district?: string | null;
  locality?: string | null;
  address?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  contact?: string | null;
  office_hours?: string | null;
  verification_status: 'verified' | 'category_only' | 'unknown';
  confirmation_note?: string | null;
}

export interface VisitKitChecklistItem {
  id: string;
  visit_kit_id: string;
  item_type: 'document' | 'pre_visit';
  item_name: string;
  is_completed: boolean;
  verification_status: 'verified' | 'conditional' | 'needs_confirmation';
  metadata: {
    explanation?: string;
    why_needed?: string;
    requirement_level?: 'mandatory' | 'conditional' | 'needs_confirmation';
    original_required?: 'yes' | 'no' | 'unknown';
    photocopy_required?: 'yes' | 'no' | 'unknown';
    copy_count?: number | null;
    source_ref?: string | null;
  };
  sort_order: number;
}

export interface VisitKit {
  id: string;
  conversation_id?: string | null;
  title: string;
  service_name: string;
  service: VisitKitServiceInfo;
  destination: VisitKitDestination;
  summary?: string | null;
  language?: string;
  application_steps: string[];
  uncertainties: string[];
  sources: SourceRef[];
  checklist_items: VisitKitChecklistItem[];
  created_at: string;
  updated_at: string;
}

export interface VisitKitSummary {
  id: string;
  conversation_id?: string | null;
  title: string;
  service_name: string;
  state?: string | null;
  district?: string | null;
  created_at: string;
  updated_at: string;
}
