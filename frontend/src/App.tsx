import { useCallback, useEffect, useState } from 'react';
import type { Session } from '@supabase/supabase-js';
import { Loader2, Menu, Plus } from 'lucide-react';
import { isSupabaseConfigured, supabase } from './services/supabase';
import {
  checkBackendHealth,
  continueChatQuery,
  createConversation,
  deleteConversation,
  deleteVisitKit,
  fetchAuthMe,
  generateVisitKit,
  getConversationMessages,
  getVisitKit,
  listConversations,
  listVisitKits,
  renameConversation,
  resetDemoWorkspace,
  sendChatQuery,
  submitStructuredLocation,
  switchVisitKitLanguage,
  toggleVisitKitChecklistItem,
} from './services/api';
import {
  getTranslations,
  normalizeLanguageCode,
  type LanguageCode,
} from './i18n';
import type {
  ApiMessage,
  ConversationSummary,
  LocationContext,
  Message,
  VisitKit,
  VisitKitSummary,
} from './types/chat';
import { AuthScreen } from './components/Auth/AuthScreen';
import { ConversationSidebar } from './components/Sidebar/ConversationSidebar';
import { ChatWindow } from './components/ChatWindow/ChatWindow';
import { WelcomeBackground } from './components/ChatWindow/WelcomeBackground';
import { ChatInput } from './components/ChatInput/ChatInput';
import { VisitKitView } from './components/VisitKit/VisitKitView';
import { LanguageSelector } from './components/Language/LanguageSelector';

function makeId(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return `${Date.now()}-${Math.random().toString(36).slice(2, 9)}`;
}

function mapApiMessage(row: ApiMessage): Message {
  const meta = row.metadata || {};
  return {
    id: row.id,
    role: row.role,
    content: row.content,
    voiceInput: Boolean(meta.voice_input),
    timestamp: new Date(row.created_at).getTime(),
    sources: row.sources || [],
    errors: meta.errors || [],
    needsClarification: Boolean(meta.needs_clarification),
    clarificationQuestion: meta.clarification_question || null,
    service: meta.service || null,
    intent: meta.intent || null,
    stateName: meta.state_name || null,
    district: meta.district || null,
    status: meta.status || 'ok',
  };
}

export function App() {
  const [session, setSession] = useState<Session | null>(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [isPreviewMode, setIsPreviewMode] = useState(false);
  const [isDemoMode, setIsDemoMode] = useState(false);
  const [isAnonymousDemo, setIsAnonymousDemo] = useState(false);
  const [isResettingDemo, setIsResettingDemo] = useState(false);

  const [sidebarTab, setSidebarTab] = useState<'chats' | 'visit_kits'>('chats');
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [visitKits, setVisitKits] = useState<VisitKitSummary[]>([]);
  const [historyLoading, setHistoryLoading] = useState(false);

  const [activeConversationId, setActiveConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [messagesLoading, setMessagesLoading] = useState(false);

  const [activeVisitKit, setActiveVisitKit] = useState<VisitKit | null>(null);
  const [visitKitLoading, setVisitKitLoading] = useState(false);
  const [isPreparingVisit, setIsPreparingVisit] = useState(false);
  const [visitKitError, setVisitKitError] = useState<string | null>(null);

  const [isSending, setIsSending] = useState(false);
  const [isSubmittingLocation, setIsSubmittingLocation] = useState(false);
  const [isSwitchingKitLanguage, setIsSwitchingKitLanguage] = useState(false);
  const [preferredLanguage, setPreferredLanguage] = useState<LanguageCode>(() => {
    try {
      return normalizeLanguageCode(localStorage.getItem('qm_preferred_language'));
    } catch {
      return 'en';
    }
  });
  const [location, setLocation] = useState<LocationContext>({});
  const [backendStatus, setBackendStatus] = useState<'checking' | 'ok' | 'offline'>('checking');
  const [mobileDrawerOpen, setMobileDrawerOpen] = useState(false);

  // 1. Auth session lifecycle
  useEffect(() => {
    if (!isSupabaseConfigured) {
      setAuthLoading(false);
      return;
    }
    let mounted = true;
    supabase.auth.getSession().then(({ data }) => {
      if (!mounted) return;
      setSession(data.session ?? null);
      setAuthLoading(false);
    });

    const { data: sub } = supabase.auth.onAuthStateChange((_event, nextSession) => {
      if (!mounted) return;
      setSession(nextSession);
      setAuthLoading(false);
      if (!nextSession) {
        setIsDemoMode(false);
        setIsAnonymousDemo(false);
        setConversations([]);
        setVisitKits([]);
        setActiveConversationId(null);
        setActiveVisitKit(null);
        setMessages([]);
        setLocation({});
      }
    });

    return () => {
      mounted = false;
      sub.subscription.unsubscribe();
    };
  }, []);

  // 2. Backend health check
  useEffect(() => {
    let active = true;
    checkBackendHealth()
      .then((res) => {
        if (!active) return;
        setBackendStatus(res.status === 'ok' || res.status === 'degraded' ? 'ok' : 'offline');
      })
      .catch(() => {
        if (!active) return;
        setBackendStatus('offline');
      });
    return () => {
      active = false;
    };
  }, []);

  // 3. Load conversations & Visit Kits for authenticated user
  const refreshSidebarData = useCallback(async (accessToken: string) => {
    setHistoryLoading(true);
    try {
      const [convItems, kitItems] = await Promise.all([
        listConversations(accessToken),
        listVisitKits(accessToken).catch(() => []),
      ]);
      setConversations(convItems);
      setVisitKits(kitItems);
    } catch {
      // Keep existing list on transient error
    } finally {
      setHistoryLoading(false);
    }
  }, []);

  useEffect(() => {
    if (session?.access_token) {
      const anon = Boolean(session.user.is_anonymous);
      if (anon) {
        setIsDemoMode(true);
        setIsAnonymousDemo(true);
      }
      refreshSidebarData(session.access_token);
      fetchAuthMe(session.access_token)
        .then((me) => {
          setIsDemoMode(Boolean(me.is_demo) || anon);
          setIsAnonymousDemo(Boolean(me.is_anonymous) || anon);
        })
        .catch(() => {
          setIsDemoMode(anon);
          setIsAnonymousDemo(anon);
        });
      // Restore preferred language from Supabase user_metadata if set
      const metaLang = session.user.user_metadata?.preferred_language as string | undefined;
      if (metaLang) {
        const normalized = normalizeLanguageCode(metaLang);
        setPreferredLanguage(normalized);
        try {
          localStorage.setItem('qm_preferred_language', normalized);
        } catch {
          // Ignore storage errors
        }
      }
      // Load optional preferred location if saved by this user
      try {
        const raw = localStorage.getItem(`qm_pref_loc_${session.user.id}`);
        if (raw) {
          const parsed = JSON.parse(raw) as LocationContext;
          if (parsed && typeof parsed === 'object') {
            setLocation(parsed);
          }
        }
      } catch {
        // Ignore storage errors
      }
    }
  }, [session?.access_token, session?.user.id, refreshSidebarData]);

  const handleLocationChange = (nextLoc: LocationContext) => {
    setLocation(nextLoc);
    if (!session?.user.id) return;
    const key = `qm_pref_loc_${session.user.id}`;
    try {
      if (nextLoc.saveAsPreferred && (nextLoc.state || nextLoc.district || nextLoc.currentLocationLabel)) {
        localStorage.setItem(key, JSON.stringify(nextLoc));
      } else {
        localStorage.removeItem(key);
      }
    } catch {
      // Ignore storage errors
    }
  };

  const handleResetDemo = async () => {
    if (!session?.access_token || !isDemoMode) return;
    setIsResettingDemo(true);
    try {
      await resetDemoWorkspace(session.access_token);
      setActiveConversationId(null);
      setActiveVisitKit(null);
      setMessages([]);
      setLocation({});
      await refreshSidebarData(session.access_token);
    } finally {
      setIsResettingDemo(false);
    }
  };

  // 4. Select & restore an existing conversation
  const handleSelectConversation = async (conversationId: string) => {
    if (!session?.access_token) return;
    setActiveVisitKit(null);
    setVisitKitError(null);
    setActiveConversationId(conversationId);
    setMessagesLoading(true);
    setLocation({});

    try {
      const rows = await getConversationMessages(conversationId, session.access_token);
      const mapped = rows.map(mapApiMessage);
      setMessages(mapped);

      const lastAssistant = [...mapped].reverse().find((m) => m.role === 'assistant');
      if (lastAssistant?.stateName || lastAssistant?.district) {
        setLocation({
          state: lastAssistant.stateName || undefined,
          district: lastAssistant.district || undefined,
        });
      }
    } catch (err) {
      const message =
        err instanceof Error ? err.message : 'Unable to load conversation messages.';
      setMessages([
        {
          id: makeId(),
          role: 'assistant',
          content: message,
          timestamp: Date.now(),
          isError: true,
        },
      ]);
    } finally {
      setMessagesLoading(false);
    }
  };

  // 5. Create a fresh conversation
  const handleNewChat = async () => {
    setActiveVisitKit(null);
    setVisitKitError(null);
    setSidebarTab('chats');
    setActiveConversationId(null);
    setMessages([]);
    setLocation({});
    if (!session?.access_token) return;

    try {
      const created = await createConversation(session.access_token);
      setActiveConversationId(created.id);
      setConversations((prev) => [created, ...prev]);
    } catch {
      // Fallback: first sendChatQuery will create it
    }
  };

  const handleRenameConversation = async (conversationId: string, newTitle: string) => {
    if (!session?.access_token) return;
    const updated = await renameConversation(conversationId, newTitle, session.access_token);
    setConversations((prev) =>
      prev.map((c) => (c.id === conversationId ? updated : c))
    );
  };

  const handleDeleteConversation = async (conversationId: string) => {
    if (!session?.access_token) return;
    await deleteConversation(conversationId, session.access_token);
    setConversations((prev) => prev.filter((c) => c.id !== conversationId));
    if (activeConversationId === conversationId) {
      setActiveConversationId(null);
      setMessages([]);
      setLocation({});
    }
  };

  const handleLanguageChange = async (lang: LanguageCode) => {
    setPreferredLanguage(lang);
    try {
      localStorage.setItem('qm_preferred_language', lang);
    } catch {
      // Ignore storage errors
    }
    if (session) {
      supabase.auth.updateUser({ data: { preferred_language: lang } }).catch(() => {});
    }
  };

  const handleSwitchKitLanguage = async (lang: LanguageCode) => {
    if (!session?.access_token || !activeVisitKit || isSwitchingKitLanguage) return;
    setIsSwitchingKitLanguage(true);
    try {
      const updated = await switchVisitKitLanguage(
        activeVisitKit.id,
        lang,
        session.access_token
      );
      setActiveVisitKit(updated);
    } catch (err) {
      setVisitKitError(
        err instanceof Error ? err.message : 'Unable to switch Visit Kit language.'
      );
    } finally {
      setIsSwitchingKitLanguage(false);
    }
  };

  // 6. Visit Kit actions
  const handlePrepareVisit = async () => {
    if (!session?.access_token || !activeConversationId || isPreparingVisit) return;
    setIsPreparingVisit(true);
    setVisitKitError(null);
    try {
      const kit = await generateVisitKit(
        activeConversationId,
        session.access_token,
        location.currentLocationLabel,
        preferredLanguage
      );
      setActiveVisitKit(kit);
      setSidebarTab('visit_kits');
      refreshSidebarData(session.access_token);
    } catch (err) {
      setVisitKitError(
        err instanceof Error ? err.message : 'Unable to generate Visit Kit.'
      );
    } finally {
      setIsPreparingVisit(false);
    }
  };

  const handleSelectVisitKit = async (visitKitId: string) => {
    if (!session?.access_token) return;
    setVisitKitLoading(true);
    setVisitKitError(null);
    try {
      const kit = await getVisitKit(visitKitId, session.access_token);
      setActiveVisitKit(kit);
    } catch (err) {
      setVisitKitError(
        err instanceof Error ? err.message : 'Unable to load Visit Kit.'
      );
    } finally {
      setVisitKitLoading(false);
    }
  };

  const handleToggleChecklistItem = async (itemId: string, nextCompleted: boolean) => {
    if (!session?.access_token || !activeVisitKit) return;
    const updated = await toggleVisitKitChecklistItem(
      activeVisitKit.id,
      itemId,
      nextCompleted,
      session.access_token
    );
    setActiveVisitKit((prev) =>
      prev
        ? {
            ...prev,
            checklist_items: prev.checklist_items.map((item) =>
              item.id === itemId ? { ...item, is_completed: updated.is_completed } : item
            ),
          }
        : null
    );
  };

  const handleDeleteVisitKit = async (visitKitId: string) => {
    if (!session?.access_token) return;
    await deleteVisitKit(visitKitId, session.access_token);
    setVisitKits((prev) => prev.filter((k) => k.id !== visitKitId));
    if (activeVisitKit?.id === visitKitId) {
      setActiveVisitKit(null);
    }
  };

  const handleBackToChat = async () => {
    const sourceConvId = activeVisitKit?.conversation_id;
    setActiveVisitKit(null);
    setSidebarTab('chats');
    if (sourceConvId && sourceConvId !== activeConversationId) {
      await handleSelectConversation(sourceConvId);
    }
  };

  const handleLogout = async () => {
    await supabase.auth.signOut();
  };

  // Structured location submission ("Send location to QueueMitra")
  const handleSubmitStructuredLocation = async (
    loc: LocationContext,
    locationType: 'service_jurisdiction' | 'current_location',
    source: 'manual_location_selector' | 'gps_user_confirmed'
  ) => {
    if (!session?.access_token || isSubmittingLocation) return;
    setIsSubmittingLocation(true);
    setVisitKitError(null);

    try {
      let convId = activeConversationId;
      if (!convId) {
        const created = await createConversation(session.access_token);
        convId = created.id;
        setActiveConversationId(convId);
        setConversations((prev) => [created, ...prev]);
      }

      const res = await submitStructuredLocation(
        {
          conversation_id: convId,
          location_type: locationType,
          state: loc.state?.trim() || null,
          district: loc.district?.trim() || null,
          locality: loc.locality?.trim() || null,
          current_location_label: loc.currentLocationLabel?.trim() || null,
          source,
        },
        session.access_token
      );

      const displayLoc =
        locationType === 'service_jurisdiction'
          ? `Service location: ${[loc.locality, loc.district, loc.state].filter(Boolean).join(', ')}`
          : `Current location noted: ${loc.currentLocationLabel}`;

      const newMessages: Message[] = [
        {
          id: makeId(),
          role: 'user',
          content: displayLoc,
          timestamp: Date.now(),
        },
      ];

      if (res.resumed_chat) {
        const chatRes = res.resumed_chat;
        newMessages.push({
          id: makeId(),
          role: 'assistant',
          content: chatRes.answer,
          timestamp: Date.now(),
          sources: chatRes.sources,
          errors: chatRes.errors,
          needsClarification: chatRes.needs_clarification,
          clarificationQuestion: chatRes.clarification_question,
          service: chatRes.service,
          intent: chatRes.intent,
          stateName: chatRes.state_name,
          district: chatRes.district,
          status: chatRes.status,
        });
      } else {
        newMessages.push({
          id: makeId(),
          role: 'assistant',
          content: res.message,
          timestamp: Date.now(),
          stateName: res.service_state,
          district: res.service_district,
          status: 'ok',
        });
      }

      setMessages((prev) => [...prev, ...newMessages]);
      refreshSidebarData(session.access_token);
    } finally {
      setIsSubmittingLocation(false);
    }
  };

  // 7. Send query or continue pending clarification
  const handleSend = async (
    query: string,
    voiceInput: boolean,
    loc: LocationContext = location
  ) => {
    const trimmed = query.trim();
    if (!trimmed || isSending) return;
    if (!session?.access_token) {
      setMessages((prev) => [
        ...prev,
        {
          id: makeId(),
          role: 'user',
          content: trimmed,
          voiceInput,
          timestamp: Date.now(),
        },
        {
          id: makeId(),
          role: 'assistant',
          content:
            'API keys are not set in .env (GROQ_API_KEY, TAVILY_API_KEY, SUPABASE_URL). Configure .env to enable live government-service responses.',
          timestamp: Date.now(),
          status: 'ok',
        },
      ]);
      return;
    }

    setActiveVisitKit(null);
    setVisitKitError(null);

    const userMsg: Message = {
      id: makeId(),
      role: 'user',
      content: trimmed,
      voiceInput,
      timestamp: Date.now(),
    };

    setMessages((prev) => [...prev, userMsg]);
    setIsSending(true);

    try {
      const response = activeConversationId
        ? await continueChatQuery(
            {
              conversation_id: activeConversationId,
              query: trimmed,
              voice_input: voiceInput,
              preferred_language: preferredLanguage,
            },
            session.access_token
          )
        : await sendChatQuery(
            {
              query: trimmed,
              conversation_id: null,
              state_hint: loc.state?.trim() || null,
              district_hint: loc.district?.trim() || null,
              locality_hint: loc.locality?.trim() || null,
              voice_input: voiceInput,
              preferred_language: preferredLanguage,
            },
            session.access_token
          );

      setActiveConversationId(response.conversation_id);

      if (response.state_name || response.district) {
        setLocation((prev) => ({
          ...prev,
          state: response.state_name || prev.state,
          district: response.district || prev.district,
        }));
      }

      const assistantMsg: Message = {
        id: makeId(),
        role: 'assistant',
        content: response.answer,
        timestamp: Date.now(),
        sources: response.sources,
        errors: response.errors,
        needsClarification: response.needs_clarification,
        clarificationQuestion: response.clarification_question,
        service: response.service,
        intent: response.intent,
        stateName: response.state_name,
        district: response.district,
        status: response.status,
      };

      setMessages((prev) => [...prev, assistantMsg]);
      setBackendStatus('ok');
      refreshSidebarData(session.access_token);
    } catch (err) {
      const message =
        err instanceof Error
          ? err.message
          : 'Could not reach the QueueMitra backend. Check that the FastAPI server is running.';

      setMessages((prev) => [
        ...prev,
        {
          id: makeId(),
          role: 'assistant',
          content: message,
          timestamp: Date.now(),
          isError: true,
          retryQuery: trimmed,
        },
      ]);
    } finally {
      setIsSending(false);
    }
  };

  if (authLoading) {
    return (
      <div className="flex min-h-dvh items-center justify-center bg-[var(--qm-bg-page)] text-[var(--qm-text-secondary)]">
        <div className="flex items-center gap-2.5 text-[14px]">
          <Loader2 className="h-4 w-4 animate-spin text-[var(--qm-accent)]" strokeWidth={1.5} />
          <span>Checking session</span>
        </div>
      </div>
    );
  }

  if (!session && !isPreviewMode) {
    return <AuthScreen onPreviewMode={() => { setIsPreviewMode(true); setIsDemoMode(true); }} />;
  }

  const lastMessage = messages[messages.length - 1];
  const pendingClarification =
    lastMessage?.role === 'assistant' && lastMessage.needsClarification
      ? lastMessage.clarificationQuestion || lastMessage.content
      : null;

  const showWelcomeBackground =
    !visitKitLoading &&
    !activeVisitKit &&
    !messagesLoading &&
    messages.length === 0 &&
    !isSending;

  return (
    <div className="flex min-h-dvh bg-[var(--qm-bg-page)] text-[var(--qm-text-primary)]">
      <ConversationSidebar
        conversations={conversations}
        activeConversationId={activeConversationId}
        visitKits={visitKits}
        activeVisitKitId={activeVisitKit?.id ?? null}
        activeTab={sidebarTab}
        onTabChange={setSidebarTab}
        isLoading={historyLoading}
        userEmail={isAnonymousDemo || isPreviewMode ? undefined : session?.user?.email}
        isDemoMode={isDemoMode}
        isResettingDemo={isResettingDemo}
        onResetDemo={isAnonymousDemo || isPreviewMode ? undefined : handleResetDemo}
        isOpenMobile={mobileDrawerOpen}
        onCloseMobile={() => setMobileDrawerOpen(false)}
        onNewChat={handleNewChat}
        onSelectConversation={handleSelectConversation}
        onRenameConversation={handleRenameConversation}
        onDeleteConversation={handleDeleteConversation}
        onSelectVisitKit={handleSelectVisitKit}
        onDeleteVisitKit={handleDeleteVisitKit}
        onLogout={handleLogout}
      />

      <div className="relative isolate flex min-w-0 flex-1 flex-col bg-[var(--qm-bg-page)]">
        <WelcomeBackground visible={showWelcomeBackground} />

        {/* Top bar */}
        <header className="sticky top-0 z-20 border-b border-[var(--qm-border-hairline)] bg-[var(--qm-bg-page)]/90 backdrop-blur-xs print:hidden">
          <div className="mx-auto flex h-14 max-w-3xl items-center justify-between gap-2 px-3 sm:px-6">
            <div className="flex min-w-0 items-center gap-1.5 sm:gap-2.5">
              <button
                type="button"
                onClick={() => setMobileDrawerOpen(true)}
                aria-label="Open conversations"
                className="inline-flex min-h-[44px] min-w-[44px] items-center justify-center rounded-lg text-[var(--qm-text-secondary)] hover:bg-[var(--qm-bg-raised)] lg:hidden"
              >
                <Menu className="h-5 w-5" strokeWidth={1.5} />
              </button>

              <svg
                width="22"
                height="22"
                viewBox="0 0 24 24"
                fill="none"
                aria-hidden="true"
                className="shrink-0 text-[var(--qm-accent)]"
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
              <span className="truncate text-[16px] sm:text-[17px] font-medium tracking-[-0.01em] text-[var(--qm-text-primary)]">
                QueueMitra
              </span>
              {isDemoMode && (
                <span className="shrink-0 rounded-full border border-[var(--qm-accent)]/30 bg-[var(--qm-accent-tint)] px-1.5 sm:px-2 py-0.5 text-[10px] sm:text-[11px] font-medium text-[var(--qm-accent)]">
                  <span className="sm:hidden">DEMO</span>
                  <span className="hidden sm:inline">DEMO MODE</span>
                </span>
              )}
            </div>

            <div className="flex shrink-0 items-center gap-1.5 sm:gap-2.5">
              <LanguageSelector
                value={preferredLanguage}
                onChange={handleLanguageChange}
              />

              <div className="hidden md:flex items-center gap-1.5 text-[12px] text-[var(--qm-text-muted)]">
                <span
                  className={`h-2 w-2 rounded-full ${
                    backendStatus === 'ok'
                      ? 'bg-[var(--qm-positive)]'
                      : backendStatus === 'offline'
                        ? 'bg-[var(--qm-error)]'
                        : 'bg-[var(--qm-text-muted)]'
                  }`}
                  aria-hidden="true"
                />
                <span>
                  {backendStatus === 'ok'
                    ? getTranslations(preferredLanguage).serviceReady
                    : backendStatus === 'offline'
                      ? getTranslations(preferredLanguage).backendOffline
                      : getTranslations(preferredLanguage).connecting}
                </span>
              </div>

              <button
                type="button"
                onClick={handleNewChat}
                aria-label={getTranslations(preferredLanguage).newChat}
                className="inline-flex min-h-[40px] items-center gap-1.5 rounded-lg border border-[var(--qm-border-hairline)] bg-[var(--qm-bg-card)] px-2.5 py-1.5 text-[12px] font-medium text-[var(--qm-text-secondary)] transition-colors duration-150 hover:bg-[var(--qm-bg-raised)] hover:text-[var(--qm-text-primary)] lg:hidden"
              >
                <Plus className="h-4 w-4" strokeWidth={1.5} />
                <span className="hidden min-[400px]:inline">{getTranslations(preferredLanguage).newChat}</span>
              </button>
            </div>
          </div>
        </header>

        {/* Main workspace */}
        <main className="relative z-10 mx-auto flex w-full max-w-3xl flex-1 flex-col px-4 sm:px-6">
          {visitKitError && (
            <div
              role="alert"
              className="mt-4 rounded-xl border border-[var(--qm-error)]/20 bg-[var(--qm-error-bg)] px-4 py-3 text-[13px] text-[var(--qm-error)]"
            >
              {visitKitError}
            </div>
          )}

          {visitKitLoading ? (
            <div className="flex flex-1 items-center justify-center py-12 text-[14px] text-[var(--qm-text-muted)]">
              <Loader2 className="mr-2 h-4 w-4 animate-spin text-[var(--qm-accent)]" strokeWidth={1.5} />
              <span>Loading Visit Kit</span>
            </div>
          ) : activeVisitKit ? (
            <VisitKitView
              visitKit={activeVisitKit}
              language={preferredLanguage}
              isSwitchingLanguage={isSwitchingKitLanguage}
              onSwitchKitLanguage={handleSwitchKitLanguage}
              onBackToChat={handleBackToChat}
              onToggleChecklistItem={handleToggleChecklistItem}
            />
          ) : messagesLoading ? (
            <div className="flex flex-1 items-center justify-center py-12 text-[14px] text-[var(--qm-text-muted)]">
              <Loader2 className="mr-2 h-4 w-4 animate-spin text-[var(--qm-accent)]" strokeWidth={1.5} />
              <span>Loading conversation</span>
            </div>
          ) : (
            <>
              <ChatWindow
                messages={messages}
                isLoading={isSending}
                language={preferredLanguage}
                onSelectExample={(q) => handleSend(q, false)}
                onRetry={(q) => handleSend(q, false)}
                onPrepareVisit={handlePrepareVisit}
                isPreparingVisit={isPreparingVisit}
              />

              {/* Sticky composer at bottom */}
              <div
                className={`sticky bottom-0 z-10 pb-[max(0.75rem,env(safe-area-inset-bottom))] pt-3 sm:pb-6 ${
                  showWelcomeBackground
                    ? 'bg-gradient-to-t from-[var(--qm-bg-page)]/95 via-[var(--qm-bg-page)]/75 to-transparent'
                    : 'bg-gradient-to-t from-[var(--qm-bg-page)] via-[var(--qm-bg-page)] to-transparent'
                }`}
              >
                <ChatInput
                  onSend={handleSend}
                  disabled={isSending || messagesLoading || isSubmittingLocation}
                  pendingClarification={pendingClarification}
                  location={location}
                  onLocationChange={handleLocationChange}
                  onSubmitLocation={handleSubmitStructuredLocation}
                  isSubmittingLocation={isSubmittingLocation}
                  accessToken={session?.access_token}
                  language={preferredLanguage}
                />
                <p className="mt-2 text-center text-[11px] text-[var(--qm-text-muted)]">
                  {getTranslations(preferredLanguage).disclaimerFooter}
                </p>
              </div>
            </>
          )}
        </main>
      </div>
    </div>
  );
}

export default App;
