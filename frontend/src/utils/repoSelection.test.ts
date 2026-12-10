import { describe, it, expect, vi } from 'vitest';
import {
  getRepoSelectionPlan,
  applyRepoSelection,
  RepoSelectionSource,
} from './repoSelection';

describe('repoSelection helper', () => {
  it('keeps user on Issue Sentinel without fetching PRs or pushing history', () => {
    const plan = getRepoSelectionPlan('issues');
    expect(plan).toEqual({
      shouldFetchPullRequests: false,
      targetTab: null,
      shouldPushHistory: false,
    });
  });

  it.each<RepoSelectionSource>(['repos', 'pulls', 'security', 'assistant'])(
    'fetches PRs and navigates to #pulls with history push for %s',
    (source) => {
      const plan = getRepoSelectionPlan(source);
      expect(plan).toEqual({
        shouldFetchPullRequests: true,
        targetTab: 'pulls',
        shouldPushHistory: true,
      });
    }
  );

  it('applyRepoSelection("issues", ...) only updates selectedRepo', async () => {
    const repo = { owner: 'org', name: 'repo-b', full_name: 'org/repo-b' };
    const setSelectedRepo = vi.fn();
    const fetchRepoPullRequests = vi.fn();
    const setPullRequests = vi.fn();
    const setCurrentTab = vi.fn();
    const onError = vi.fn();

    await applyRepoSelection('issues', repo, {
      setSelectedRepo,
      fetchRepoPullRequests,
      setPullRequests,
      setCurrentTab,
      onError,
    });

    expect(setSelectedRepo).toHaveBeenCalledTimes(1);
    expect(setSelectedRepo).toHaveBeenCalledWith(repo);
    expect(fetchRepoPullRequests).not.toHaveBeenCalled();
    expect(setPullRequests).not.toHaveBeenCalled();
    expect(setCurrentTab).not.toHaveBeenCalled();
    expect(onError).not.toHaveBeenCalled();
  });

  it('applyRepoSelection("repos", ...) fetches PRs and navigates to pulls with history', async () => {
    const repo = { owner: 'org', name: 'repo-a', full_name: 'org/repo-a' };
    const pulls = [{ number: 42, title: 'Fix bug' }];
    const setSelectedRepo = vi.fn();
    const fetchRepoPullRequests = vi.fn().mockResolvedValue(pulls);
    const setPullRequests = vi.fn();
    const setCurrentTab = vi.fn();
    const onError = vi.fn();

    await applyRepoSelection('repos', repo, {
      setSelectedRepo,
      fetchRepoPullRequests,
      setPullRequests,
      setCurrentTab,
      onError,
    });

    expect(setSelectedRepo).toHaveBeenCalledWith(repo);
    expect(fetchRepoPullRequests).toHaveBeenCalledWith(repo);
    expect(setPullRequests).toHaveBeenCalledWith(pulls);
    expect(setCurrentTab).toHaveBeenCalledWith('pulls', true);
    expect(onError).not.toHaveBeenCalled();
  });

  it('applyRepoSelection("repos", ...) reports errors without switching tabs', async () => {
    const repo = { owner: 'org', name: 'repo-a', full_name: 'org/repo-a' };
    const setSelectedRepo = vi.fn();
    const fetchRepoPullRequests = vi.fn().mockRejectedValue(new Error('Network down'));
    const setPullRequests = vi.fn();
    const setCurrentTab = vi.fn();
    const onError = vi.fn();

    await applyRepoSelection('repos', repo, {
      setSelectedRepo,
      fetchRepoPullRequests,
      setPullRequests,
      setCurrentTab,
      onError,
    });

    expect(setSelectedRepo).toHaveBeenCalledWith(repo);
    expect(setPullRequests).not.toHaveBeenCalled();
    expect(setCurrentTab).not.toHaveBeenCalled();
    expect(onError).toHaveBeenCalledWith('Network down');
  });
});
