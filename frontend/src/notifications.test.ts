import { describe, it, expect, vi, afterEach } from 'vitest';
import { formatRelativeTime } from './components/IncomingActivityPopup';

describe('IncomingActivityPopup utilities', () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it('formats recent ISO timestamps cleanly', () => {
    vi.useFakeTimers();
    const now = new Date('2026-12-25T12:00:00Z');
    vi.setSystemTime(now);

    expect(formatRelativeTime('2026-12-25T11:59:30Z')).toBe('just now');
    expect(formatRelativeTime('2026-12-25T11:55:00Z')).toBe('5m ago');
    expect(formatRelativeTime('2026-12-25T09:00:00Z')).toBe('3h ago');
    expect(formatRelativeTime('2026-12-23T12:00:00Z')).toBe('2d ago');
  });

  it('handles empty or invalid timestamps safely', () => {
    expect(formatRelativeTime('')).toBe('just now');
    expect(formatRelativeTime('not-a-date')).toBe('recently');
  });
});
