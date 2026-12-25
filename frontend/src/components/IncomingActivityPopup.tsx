import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  Bell,
  CheckCheck,
  CircleDot,
  ExternalLink,
  GitPullRequest,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  X,
} from 'lucide-react';
import { IncomingNotification } from '../types';

export function formatRelativeTime(isoDate: string): string {
  if (!isoDate) return 'just now';
  const parsed = Date.parse(isoDate);
  if (Number.isNaN(parsed)) return 'recently';
  const diffSec = Math.max(0, Math.floor((Date.now() - parsed) / 1000));
  if (diffSec < 60) return 'just now';
  const diffMin = Math.floor(diffSec / 60);
  if (diffMin < 60) return `${diffMin}m ago`;
  const diffHrs = Math.floor(diffMin / 60);
  if (diffHrs < 24) return `${diffHrs}h ago`;
  const diffDays = Math.floor(diffHrs / 24);
  return `${diffDays}d ago`;
}

interface IncomingActivityPopupProps {
  items: IncomingNotification[];
  onInspect: (item: IncomingNotification) => void;
  onDismiss: (keys: string[]) => void;
  onMuteToast: (key: string) => void;
}

export const IncomingActivityPopup: React.FC<IncomingActivityPopupProps> = ({
  items,
  onInspect,
  onDismiss,
  onMuteToast,
}) => {
  if (items.length === 0) return null;

  const visibleCards = items.slice(0, 3);
  const hiddenCount = Math.max(0, items.length - visibleCards.length);

  return (
    <div
      className="fixed bottom-4 right-4 z-50 w-[calc(100vw-2rem)] max-w-sm flex flex-col gap-2.5 pointer-events-none"
      aria-live="polite"
    >
      {visibleCards.map((item) => {
        const isPR = item.event_type === 'pull_request';
        return (
          <div
            key={item.notification_key}
            className="pointer-events-auto rounded-2xl bg-[#101218]/95 backdrop-blur-md border border-[#7657FF]/45 shadow-[0_14px_40px_rgba(0,0,0,0.65)] p-3.5 text-[#F5F6F8] transition-all"
          >
            <div className="flex items-start justify-between gap-2.5">
              <div className="flex items-center gap-2 min-w-0">
                <span
                  className={`inline-flex items-center justify-center w-7 h-7 rounded-xl border shrink-0 ${
                    isPR
                      ? 'bg-[#7657FF]/15 border-[#7657FF]/40 text-[#A78BFA]'
                      : 'bg-emerald-500/15 border-emerald-500/35 text-emerald-300'
                  }`}
                >
                  {isPR ? (
                    <GitPullRequest className="w-3.5 h-3.5" />
                  ) : (
                    <CircleDot className="w-3.5 h-3.5" />
                  )}
                </span>
                <div className="min-w-0">
                  <div className="flex items-center gap-1.5">
                    <span className="w-1.5 h-1.5 rounded-full bg-[#896EFF] animate-pulse shrink-0" />
                    <span className="text-[10px] font-semibold uppercase tracking-wider text-[#B6A5FF] truncate">
                      {isPR ? 'New Pull Request' : 'New Issue'} #{item.number}
                    </span>
                    <span className="text-[10px] text-[#7D8594] shrink-0">
                      {formatRelativeTime(item.created_at)}
                    </span>
                  </div>
                  <p className="text-[11px] text-[#9299A5] truncate font-mono">
                    {item.repo_full_name}
                  </p>
                </div>
              </div>

              <button
                type="button"
                onClick={() => onDismiss([item.notification_key])}
                title="Dismiss notification"
                aria-label={`Dismiss ${isPR ? 'PR' : 'Issue'} #${item.number}`}
                className="p-1 rounded-lg text-[#7D8594] hover:text-[#F5F6F8] hover:bg-[#1B1F2A] transition-colors shrink-0"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            </div>

            <div className="mt-2.5">
              <p className="text-xs font-medium text-[#F5F6F8] line-clamp-2 leading-snug">
                {item.title}
              </p>
              <p className="mt-1 text-[11px] text-[#9EA6B5]">
                Raised by <span className="text-[#D1D5DC] font-medium">@{item.author_login}</span> — verify validity shortly.
              </p>
            </div>

            <div className="mt-3 flex items-center justify-between gap-2">
              <button
                type="button"
                onClick={() => {
                  onMuteToast(item.notification_key);
                  onInspect(item);
                }}
                className="flex-1 inline-flex items-center justify-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#7657FF] hover:bg-[#896EFF] text-white text-xs font-medium transition-colors"
              >
                <ShieldCheck className="w-3.5 h-3.5" />
                {isPR ? 'Review PR' : 'Validate Issue'}
              </button>

              <a
                href={item.html_url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl bg-[#161922] hover:bg-[#1E222E] border border-[#252932] text-xs text-[#D1D5DC] transition-colors"
                title="Open on GitHub"
              >
                GitHub
                <ExternalLink className="w-3 h-3" />
              </a>
            </div>
          </div>
        );
      })}

      {hiddenCount > 0 && (
        <div className="pointer-events-auto flex items-center justify-between px-3 py-2 rounded-xl bg-[#101218]/95 border border-[#252932] text-[11px] text-[#9299A5] shadow-lg">
          <span>+{hiddenCount} more external alert{hiddenCount > 1 ? 's' : ''} in Bell</span>
          <button
            type="button"
            onClick={() => onDismiss(items.map((i) => i.notification_key))}
            className="text-[#A78BFA] hover:text-white font-medium transition-colors"
          >
            Dismiss all
          </button>
        </div>
      )}
    </div>
  );
};

interface HeaderNotificationBellProps {
  items: IncomingNotification[];
  isRefreshing?: boolean;
  onRefresh: () => void;
  onInspect: (item: IncomingNotification) => void;
  onDismiss: (keys: string[]) => void;
}

export const HeaderNotificationBell: React.FC<HeaderNotificationBellProps> = ({
  items,
  isRefreshing = false,
  onRefresh,
  onInspect,
  onDismiss,
}) => {
  const [open, setOpen] = useState(false);
  const [filter, setFilter] = useState<'all' | 'pull_request' | 'issue'>('all');
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const handleOutside = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false);
    };
    document.addEventListener('mousedown', handleOutside);
    document.addEventListener('keydown', handleKey);
    return () => {
      document.removeEventListener('mousedown', handleOutside);
      document.removeEventListener('keydown', handleKey);
    };
  }, [open]);

  const filtered = useMemo(() => {
    if (filter === 'all') return items;
    return items.filter((item) => item.event_type === filter);
  }, [items, filter]);

  const count = items.length;

  return (
    <div className="relative" ref={containerRef}>
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        title="External Issue & PR Notifications"
        aria-label="External Issue and PR Notifications"
        className="relative p-1.5 sm:p-2 rounded-xl bg-[#111318] border border-[#252932] text-[#D1D5DC] hover:text-[#F5F6F8] hover:border-[#7657FF]/60 transition-colors"
      >
        <Bell className="w-4 h-4" />
        {count > 0 && (
          <span className="absolute -top-1 -right-1 min-w-[18px] h-[18px] px-1 rounded-full bg-[#7657FF] text-white text-[10px] font-bold flex items-center justify-center shadow-[0_0_10px_rgba(118,87,255,0.65)]">
            {count > 9 ? '9+' : count}
          </span>
        )}
      </button>

      {open && (
        <div className="absolute right-0 mt-2 w-[21rem] sm:w-96 rounded-2xl bg-[#111318] border border-[#252932] shadow-[0_18px_48px_rgba(0,0,0,0.75)] z-50 overflow-hidden">
          <div className="flex items-center justify-between px-4 py-3 border-b border-[#1E222B]">
            <div className="flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-[#896EFF]" />
              <span className="text-xs font-semibold text-[#F5F6F8]">
                External Contributor Alerts
              </span>
              {count > 0 && (
                <span className="px-1.5 py-0.5 rounded-full bg-[#7657FF]/20 text-[#B6A5FF] text-[10px] font-semibold">
                  {count}
                </span>
              )}
            </div>
            <div className="flex items-center gap-1">
              <button
                type="button"
                onClick={onRefresh}
                disabled={isRefreshing}
                title="Refresh incoming GitHub issues & PRs"
                className="p-1.5 rounded-lg text-[#9299A5] hover:text-[#F5F6F8] hover:bg-[#191D26] transition-colors disabled:opacity-50"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${isRefreshing ? 'animate-spin' : ''}`} />
              </button>
              {count > 0 && (
                <button
                  type="button"
                  onClick={() => onDismiss(items.map((i) => i.notification_key))}
                  title="Dismiss all alerts"
                  className="inline-flex items-center gap-1 px-2 py-1 rounded-lg text-[11px] text-[#9299A5] hover:text-[#F5F6F8] hover:bg-[#191D26] transition-colors"
                >
                  <CheckCheck className="w-3.5 h-3.5" />
                  Clear
                </button>
              )}
            </div>
          </div>

          <div className="flex items-center gap-1 px-3 py-2 border-b border-[#1E222B] bg-[#0D0F14]">
            {(
              [
                { key: 'all', label: `All (${items.length})` },
                {
                  key: 'pull_request',
                  label: `PRs (${items.filter((i) => i.event_type === 'pull_request').length})`,
                },
                {
                  key: 'issue',
                  label: `Issues (${items.filter((i) => i.event_type === 'issue').length})`,
                },
              ] as const
            ).map((tab) => (
              <button
                key={tab.key}
                type="button"
                onClick={() => setFilter(tab.key)}
                className={`px-2.5 py-1 rounded-lg text-[11px] font-medium transition-colors ${
                  filter === tab.key
                    ? 'bg-[#7657FF]/20 text-[#C4B5FD] border border-[#7657FF]/40'
                    : 'text-[#9299A5] hover:text-[#F5F6F8]'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          <div className="max-h-80 overflow-y-auto divide-y divide-[#1A1D25]">
            {filtered.length === 0 ? (
              <div className="px-4 py-8 text-center">
                <p className="text-xs font-medium text-[#D1D5DC]">All caught up</p>
                <p className="mt-1 text-[11px] text-[#7D8594]">
                  New open Issues and Pull Requests raised by outside contributors appear here automatically.
                </p>
              </div>
            ) : (
              filtered.map((item) => {
                const isPR = item.event_type === 'pull_request';
                return (
                  <div
                    key={item.notification_key}
                    className="px-4 py-3 hover:bg-[#161922] transition-colors flex items-start gap-2.5"
                  >
                    <span
                      className={`mt-0.5 inline-flex items-center justify-center w-6 h-6 rounded-lg shrink-0 ${
                        isPR
                          ? 'bg-[#7657FF]/15 text-[#A78BFA]'
                          : 'bg-emerald-500/15 text-emerald-300'
                      }`}
                    >
                      {isPR ? (
                        <GitPullRequest className="w-3.5 h-3.5" />
                      ) : (
                        <CircleDot className="w-3.5 h-3.5" />
                      )}
                    </span>
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-[10px] font-mono text-[#9299A5] truncate">
                          {item.repo_full_name}#{item.number}
                        </span>
                        <span className="text-[10px] text-[#7D8594] shrink-0">
                          {formatRelativeTime(item.created_at)}
                        </span>
                      </div>
                      <button
                        type="button"
                        onClick={() => {
                          setOpen(false);
                          onInspect(item);
                        }}
                        className="mt-0.5 text-left text-xs font-medium text-[#F5F6F8] hover:text-[#A78BFA] line-clamp-2 transition-colors"
                      >
                        {item.title}
                      </button>
                      <div className="mt-1.5 flex items-center justify-between gap-2">
                        <span className="text-[11px] text-[#8E96A4]">
                          @{item.author_login}
                        </span>
                        <div className="flex items-center gap-2">
                          <a
                            href={item.html_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="text-[11px] text-[#9EA6B5] hover:text-white inline-flex items-center gap-0.5"
                          >
                            GitHub
                            <ExternalLink className="w-2.5 h-2.5" />
                          </a>
                          <button
                            type="button"
                            onClick={() => onDismiss([item.notification_key])}
                            className="text-[11px] text-[#7D8594] hover:text-[#F5F6F8]"
                          >
                            Dismiss
                          </button>
                        </div>
                      </div>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>
      )}
    </div>
  );
};
