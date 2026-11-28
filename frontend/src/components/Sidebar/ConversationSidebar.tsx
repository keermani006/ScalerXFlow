import { useEffect, useState } from 'react';
import {
  Briefcase,
  Check,
  Loader2,
  LogOut,
  MessageSquare,
  Pencil,
  Plus,
  RotateCcw,
  Trash2,
  User,
  X,
} from 'lucide-react';
import type { ConversationSummary, VisitKitSummary } from '../../types/chat';

interface ConversationSidebarProps {
  conversations: ConversationSummary[];
  activeConversationId: string | null;
  visitKits: VisitKitSummary[];
  activeVisitKitId: string | null;
  activeTab: 'chats' | 'visit_kits';
  onTabChange: (tab: 'chats' | 'visit_kits') => void;
  isLoading: boolean;
  userEmail?: string;
  isDemoMode?: boolean;
  isResettingDemo?: boolean;
  onResetDemo?: () => Promise<void>;
  isOpenMobile: boolean;
  onCloseMobile: () => void;
  onNewChat: () => void;
  onSelectConversation: (conversationId: string) => void;
  onRenameConversation: (conversationId: string, newTitle: string) => Promise<void>;
  onDeleteConversation: (conversationId: string) => Promise<void>;
  onSelectVisitKit: (visitKitId: string) => void;
  onDeleteVisitKit: (visitKitId: string) => Promise<void>;
  onLogout: () => void;
}

function formatRelativeTime(isoString: string): string {
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return '';
  const diffMs = Date.now() - date.getTime();
  const mins = Math.floor(diffMs / 60000);
  if (mins < 1) return 'Just now';
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  const days = Math.floor(hrs / 24);
  if (days < 7) return `${days}d ago`;
  return date.toLocaleDateString('en-IN', { day: 'numeric', month: 'short' });
}

export function ConversationSidebar({
  conversations,
  activeConversationId,
  visitKits,
  activeVisitKitId,
  activeTab,
  onTabChange,
  isLoading,
  userEmail,
  isDemoMode = false,
  isResettingDemo = false,
  onResetDemo,
  isOpenMobile,
  onCloseMobile,
  onNewChat,
  onSelectConversation,
  onRenameConversation,
  onDeleteConversation,
  onSelectVisitKit,
  onDeleteVisitKit,
  onLogout,
}: ConversationSidebarProps) {
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editTitle, setEditTitle] = useState('');

  // Lock background scroll & handle Escape key when mobile drawer is open
  useEffect(() => {
    if (!isOpenMobile) return;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onCloseMobile();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => {
      document.body.style.overflow = prevOverflow;
      window.removeEventListener('keydown', onKeyDown);
    };
  }, [isOpenMobile, onCloseMobile]);

  const handleStartEdit = (conv: ConversationSummary) => {
    setEditingId(conv.id);
    setEditTitle(conv.title);
    setConfirmDeleteId(null);
  };

  const handleSaveEdit = async (id: string) => {
    const trimmed = editTitle.trim();
    if (!trimmed) {
      setEditingId(null);
      return;
    }
    await onRenameConversation(id, trimmed);
    setEditingId(null);
  };

  const handleConfirmDelete = async (id: string, kind: 'chat' | 'kit') => {
    setDeletingId(id);
    try {
      if (kind === 'chat') {
        await onDeleteConversation(id);
      } else {
        await onDeleteVisitKit(id);
      }
    } finally {
      setDeletingId(null);
      setConfirmDeleteId(null);
    }
  };

  const sidebarContent = (
    <div className="flex h-full flex-col bg-[#F2EDE3] text-[var(--qm-text-primary)] print:hidden">
      {/* Top header + New Chat + Chats/Visit Kits switcher */}
      <div className="border-b border-[var(--qm-border-hairline)] p-4 space-y-3">
        <div className="flex items-center justify-between lg:hidden">
          <span className="text-[15px] font-medium">Workspace</span>
          <button
            type="button"
            onClick={onCloseMobile}
            aria-label="Close sidebar"
            className="rounded-lg p-1.5 text-[var(--qm-text-muted)] hover:bg-[var(--qm-bg-raised)] hover:text-[var(--qm-text-primary)]"
          >
            <X className="h-4 w-4" strokeWidth={1.5} />
          </button>
        </div>

        <button
          type="button"
          onClick={() => {
            onNewChat();
            onCloseMobile();
          }}
          className="flex h-9 w-full items-center justify-center gap-2 rounded-lg bg-[var(--qm-accent)] px-3 text-[13px] font-medium text-[var(--qm-accent-text)] transition-colors duration-150 hover:bg-[var(--qm-accent-hover)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--qm-accent)]"
        >
          <Plus className="h-4 w-4" strokeWidth={1.75} />
          <span>New chat</span>
        </button>

        {/* Clean 2-tab switcher */}
        <div className="grid grid-cols-2 gap-1 rounded-lg border border-[var(--qm-border-hairline)] bg-[var(--qm-bg-page)] p-0.5">
          <button
            type="button"
            onClick={() => onTabChange('chats')}
            className={`rounded-md py-1.5 text-[12px] font-medium transition-colors duration-150 ${
              activeTab === 'chats'
                ? 'bg-[var(--qm-bg-card)] text-[var(--qm-text-primary)] shadow-[0_1px_2px_rgba(0,0,0,0.04)]'
                : 'text-[var(--qm-text-muted)] hover:text-[var(--qm-text-primary)]'
            }`}
          >
            Chats
          </button>
          <button
            type="button"
            onClick={() => onTabChange('visit_kits')}
            className={`rounded-md py-1.5 text-[12px] font-medium transition-colors duration-150 ${
              activeTab === 'visit_kits'
                ? 'bg-[var(--qm-bg-card)] text-[var(--qm-text-primary)] shadow-[0_1px_2px_rgba(0,0,0,0.04)]'
                : 'text-[var(--qm-text-muted)] hover:text-[var(--qm-text-primary)]'
            }`}
          >
            My Visit Kits
          </button>
        </div>
      </div>

      {/* Scrollable list */}
      <div className="flex-1 overflow-y-auto px-3 py-3">
        {activeTab === 'chats' ? (
          <>
            <p className="mb-2 px-2 text-[12px] font-medium text-[var(--qm-text-muted)]">
              Recent chats
            </p>

            {isLoading ? (
              <div className="flex items-center gap-2 px-2 py-4 text-[13px] text-[var(--qm-text-muted)]">
                <Loader2 className="h-4 w-4 animate-spin" strokeWidth={1.5} />
                <span>Loading history</span>
              </div>
            ) : conversations.length === 0 ? (
              <div className="rounded-xl border border-dashed border-[var(--qm-border-strong)] px-3 py-5 text-center">
                <MessageSquare
                  className="mx-auto mb-2 h-4 w-4 text-[var(--qm-text-muted)]"
                  strokeWidth={1.5}
                />
                <p className="text-[13px] font-medium text-[var(--qm-text-secondary)]">
                  No saved conversations yet
                </p>
                <p className="mt-1 text-[12px] text-[var(--qm-text-muted)]">
                  Ask a question to start your first service guide.
                </p>
              </div>
            ) : (
              <ul className="space-y-1" role="list">
                {conversations.map((conv) => {
                  const isActive = conv.id === activeConversationId && !activeVisitKitId;
                  const isConfirming = confirmDeleteId === conv.id;
                  const isEditing = editingId === conv.id;

                  return (
                    <li key={conv.id}>
                      <div
                        className={`group relative rounded-lg border transition-colors duration-150 ${
                          isActive
                            ? 'border-[var(--qm-border-strong)] bg-[var(--qm-bg-card)] shadow-[0_1px_2px_rgba(0,0,0,0.03)]'
                            : 'border-transparent hover:bg-[var(--qm-bg-raised)]/70'
                        }`}
                      >
                        {isEditing ? (
                          <div className="flex items-center gap-1 p-2">
                            <input
                              type="text"
                              value={editTitle}
                              onChange={(e) => setEditTitle(e.target.value)}
                              onKeyDown={(e) => {
                                if (e.key === 'Enter') handleSaveEdit(conv.id);
                                if (e.key === 'Escape') setEditingId(null);
                              }}
                              autoFocus
                              aria-label="Conversation title"
                              className="min-w-0 flex-1 rounded border border-[var(--qm-accent)] bg-[var(--qm-bg-page)] px-2 py-1 text-[13px] text-[var(--qm-text-primary)] focus:outline-none"
                            />
                            <button
                              type="button"
                              onClick={() => handleSaveEdit(conv.id)}
                              aria-label="Save title"
                              className="rounded p-1 text-[var(--qm-accent)] hover:bg-[var(--qm-accent-tint)]"
                            >
                              <Check className="h-3.5 w-3.5" strokeWidth={1.75} />
                            </button>
                            <button
                              type="button"
                              onClick={() => setEditingId(null)}
                              aria-label="Cancel rename"
                              className="rounded p-1 text-[var(--qm-text-muted)] hover:bg-[var(--qm-bg-raised)]"
                            >
                              <X className="h-3.5 w-3.5" strokeWidth={1.5} />
                            </button>
                          </div>
                        ) : isConfirming ? (
                          <div className="space-y-2 p-2.5">
                            <p className="text-[12px] font-medium text-[var(--qm-error)]">
                              Delete this conversation permanently?
                            </p>
                            <div className="flex items-center gap-1.5">
                              <button
                                type="button"
                                disabled={deletingId === conv.id}
                                onClick={() => handleConfirmDelete(conv.id, 'chat')}
                                className="flex-1 rounded-md bg-[var(--qm-error)] px-2 py-1 text-[12px] font-medium text-white hover:opacity-90 disabled:opacity-60"
                              >
                                {deletingId === conv.id ? 'Deleting' : 'Delete'}
                              </button>
                              <button
                                type="button"
                                onClick={() => setConfirmDeleteId(null)}
                                className="flex-1 rounded-md border border-[var(--qm-border-strong)] bg-[var(--qm-bg-card)] px-2 py-1 text-[12px] font-medium text-[var(--qm-text-secondary)] hover:bg-[var(--qm-bg-raised)]"
                              >
                                Cancel
                              </button>
                            </div>
                          </div>
                        ) : (
                          <div className="flex items-start justify-between gap-1 px-2.5 py-2">
                            <button
                              type="button"
                              onClick={() => {
                                onSelectConversation(conv.id);
                                onCloseMobile();
                              }}
                              className="min-w-0 flex-1 text-left focus-visible:outline-none"
                            >
                              <p
                                className={`truncate text-[13px] leading-5 ${
                                  isActive
                                    ? 'font-medium text-[var(--qm-accent)]'
                                    : 'text-[var(--qm-text-primary)]'
                                }`}
                              >
                                {conv.title}
                              </p>
                              <p className="font-mono-meta mt-0.5 text-[11px] text-[var(--qm-text-muted)]">
                                {formatRelativeTime(conv.updated_at)}
                              </p>
                            </button>

                            <div className="flex shrink-0 items-center gap-0.5 opacity-100 sm:opacity-0 sm:group-hover:opacity-100 sm:focus-within:opacity-100 transition-opacity duration-150">
                              <button
                                type="button"
                                onClick={() => handleStartEdit(conv)}
                                aria-label={`Rename ${conv.title}`}
                                className="rounded p-1 text-[var(--qm-text-muted)] hover:bg-[var(--qm-bg-raised)] hover:text-[var(--qm-text-primary)]"
                              >
                                <Pencil className="h-3.5 w-3.5" strokeWidth={1.5} />
                              </button>
                              {!(isDemoMode && conv.title.startsWith('[Example]')) && (
                                <button
                                  type="button"
                                  onClick={() => setConfirmDeleteId(conv.id)}
                                  aria-label={`Delete ${conv.title}`}
                                  className="rounded p-1 text-[var(--qm-text-muted)] hover:bg-[var(--qm-error-bg)] hover:text-[var(--qm-error)]"
                                >
                                  <Trash2 className="h-3.5 w-3.5" strokeWidth={1.5} />
                                </button>
                              )}
                            </div>
                          </div>
                        )}
                      </div>
                    </li>
                  );
                })}
              </ul>
            )}
          </>
        ) : (
          <>
            <p className="mb-2 px-2 text-[12px] font-medium text-[var(--qm-text-muted)]">
              Saved Visit Kits
            </p>

            {visitKits.length === 0 ? (
              <div className="rounded-xl border border-dashed border-[var(--qm-border-strong)] px-3 py-5 text-center">
                <Briefcase
                  className="mx-auto mb-2 h-4 w-4 text-[var(--qm-text-muted)]"
                  strokeWidth={1.5}
                />
                <p className="text-[13px] font-medium text-[var(--qm-text-secondary)]">
                  No Visit Kits saved yet
                </p>
                <p className="mt-1 text-[12px] text-[var(--qm-text-muted)]">
                  Open any service guide and click Prepare My Visit.
                </p>
              </div>
            ) : (
              <ul className="space-y-1" role="list">
                {visitKits.map((kit) => {
                  const isActive = kit.id === activeVisitKitId;
                  const isConfirming = confirmDeleteId === kit.id;
                  const loc = [kit.district, kit.state].filter(Boolean).join(', ');

                  return (
                    <li key={kit.id}>
                      <div
                        className={`group relative rounded-lg border transition-colors duration-150 ${
                          isActive
                            ? 'border-[var(--qm-border-strong)] bg-[var(--qm-bg-card)] shadow-[0_1px_2px_rgba(0,0,0,0.03)]'
                            : 'border-transparent hover:bg-[var(--qm-bg-raised)]/70'
                        }`}
                      >
                        {isConfirming ? (
                          <div className="space-y-2 p-2.5">
                            <p className="text-[12px] font-medium text-[var(--qm-error)]">
                              Delete this Visit Kit?
                            </p>
                            <div className="flex items-center gap-1.5">
                              <button
                                type="button"
                                disabled={deletingId === kit.id}
                                onClick={() => handleConfirmDelete(kit.id, 'kit')}
                                className="flex-1 rounded-md bg-[var(--qm-error)] px-2 py-1 text-[12px] font-medium text-white hover:opacity-90 disabled:opacity-60"
                              >
                                {deletingId === kit.id ? 'Deleting' : 'Delete'}
                              </button>
                              <button
                                type="button"
                                onClick={() => setConfirmDeleteId(null)}
                                className="flex-1 rounded-md border border-[var(--qm-border-strong)] bg-[var(--qm-bg-card)] px-2 py-1 text-[12px] font-medium text-[var(--qm-text-secondary)] hover:bg-[var(--qm-bg-raised)]"
                              >
                                Cancel
                              </button>
                            </div>
                          </div>
                        ) : (
                          <div className="flex items-start justify-between gap-1 px-2.5 py-2">
                            <button
                              type="button"
                              onClick={() => {
                                onSelectVisitKit(kit.id);
                                onCloseMobile();
                              }}
                              className="min-w-0 flex-1 text-left focus-visible:outline-none"
                            >
                              <p
                                className={`truncate text-[13px] leading-5 ${
                                  isActive
                                    ? 'font-medium text-[var(--qm-accent)]'
                                    : 'text-[var(--qm-text-primary)]'
                                }`}
                              >
                                {kit.title}
                              </p>
                              <p className="font-mono-meta mt-0.5 truncate text-[11px] text-[var(--qm-text-muted)]">
                                {loc || formatRelativeTime(kit.updated_at)}
                              </p>
                            </button>

                            <button
                              type="button"
                              onClick={() => setConfirmDeleteId(kit.id)}
                              aria-label={`Delete ${kit.title}`}
                              className="shrink-0 rounded p-1 text-[var(--qm-text-muted)] opacity-100 sm:opacity-0 sm:group-hover:opacity-100 sm:focus-within:opacity-100 hover:bg-[var(--qm-error-bg)] hover:text-[var(--qm-error)] transition-opacity duration-150"
                            >
                              <Trash2 className="h-3.5 w-3.5" strokeWidth={1.5} />
                            </button>
                          </div>
                        )}
                      </div>
                    </li>
                  );
                })}
              </ul>
            )}
          </>
        )}
      </div>

      {/* Account footer */}
      <div className="border-t border-[var(--qm-border-hairline)] p-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] space-y-2">
        {isDemoMode && (
          <div className="flex items-center justify-between gap-2 rounded-lg border border-[var(--qm-accent)]/25 bg-[var(--qm-accent-tint)] px-2.5 py-1.5 text-[11px]">
            <span className="font-medium text-[var(--qm-accent)]">
              {onResetDemo ? 'Shared Demo Mode' : 'Demo Mode'}
            </span>
            {onResetDemo && (
              <button
                type="button"
                disabled={isResettingDemo}
                onClick={onResetDemo}
                className="inline-flex items-center gap-1 font-medium text-[var(--qm-accent)] hover:underline disabled:opacity-60"
              >
                <RotateCcw className={`h-3 w-3 ${isResettingDemo ? 'animate-spin' : ''}`} strokeWidth={1.75} />
                <span>{isResettingDemo ? 'Resetting' : 'Reset demo'}</span>
              </button>
            )}
          </div>
        )}
        <div className="flex items-center justify-between gap-2 rounded-xl bg-[var(--qm-bg-card)] px-3 py-2.5 border border-[var(--qm-border-hairline)]">
          <div className="flex min-w-0 items-center gap-2">
            <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-[var(--qm-accent-tint)] text-[var(--qm-accent)]">
              <User className="h-4 w-4" strokeWidth={1.5} />
            </div>
            <span className="truncate text-[12px] font-medium text-[var(--qm-text-primary)]">
              {isDemoMode ? 'Demo Evaluator' : userEmail || 'Signed in'}
            </span>
          </div>
          <button
            type="button"
            onClick={onLogout}
            aria-label="Sign out"
            title="Sign out"
            className="inline-flex shrink-0 items-center gap-1 rounded-lg px-2 py-1 text-[12px] font-medium text-[var(--qm-text-secondary)] transition-colors duration-150 hover:bg-[var(--qm-bg-raised)] hover:text-[var(--qm-text-primary)]"
          >
            <LogOut className="h-3.5 w-3.5" strokeWidth={1.5} />
            <span>Sign out</span>
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <>
      <aside className="hidden w-[264px] shrink-0 border-r border-[var(--qm-border-hairline)] lg:block print:hidden">
        <div className="sticky top-0 h-dvh">{sidebarContent}</div>
      </aside>

      {isOpenMobile && (
        <div className="fixed inset-0 z-40 flex lg:hidden print:hidden" role="dialog" aria-modal="true">
          <div
            className="fixed inset-0 bg-[#1F1B16]/30"
            onClick={onCloseMobile}
            aria-hidden="true"
          />
          <aside className="relative z-50 h-full w-[280px] max-w-[85vw] border-r border-[var(--qm-border-hairline)] shadow-lg">
            {sidebarContent}
          </aside>
        </div>
      )}
    </>
  );
}
