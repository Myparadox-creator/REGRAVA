import { describe, expect, it } from 'vitest';
import {
  getEmptyPRReviewState,
  getRepositorySelectionState,
  isCurrentPullRequestSelection,
  isCurrentSession,
  isCurrentRepositorySelection,
} from './repositorySelection';

describe('repository selection state', () => {
  it('clears analysis and review state when switching repositories', () => {
    const analysis = { repo_name: 'owner-a/repo-a', pr_number: 7, findings: [{ id: 'finding-a' }] };
    const nextState = getRepositorySelectionState(analysis, 'owner-a/repo-a', 'owner-b/repo-b', undefined, 7);

    expect(nextState).toEqual({
      sameRepository: false,
      currentAnalysis: null,
      selectedPRNumber: null,
      preserveReviewState: false,
    });
  });

  it('keeps the current analysis and PR when reselecting the same repository or refreshing', () => {
    const analysis = { repo_name: 'Owner/Repo', pr_number: 21 };
    expect(getRepositorySelectionState(analysis, 'OWNER/REPO', 'owner/repo', undefined, 21)).toEqual({
      sameRepository: true,
      currentAnalysis: analysis,
      selectedPRNumber: 21,
      preserveReviewState: true,
    });
    expect(isCurrentRepositorySelection(2, 1, 'owner-b/repo-b', 'owner-a/repo-a')).toBe(false);
    expect(isCurrentRepositorySelection(2, 2, 'Owner-B/Repo-B', 'owner-b/repo-b')).toBe(true);
  });

  it('preserves a selected PR without analysis when refreshing or reselecting the same repository', () => {
    expect(getRepositorySelectionState(null, 'Owner/Repo', 'owner/repo', undefined, 22)).toEqual({
      sameRepository: true,
      currentAnalysis: null,
      selectedPRNumber: 22,
      preserveReviewState: true,
    });
    expect(getRepositorySelectionState(null, 'owner/repo', 'owner/repo', 23, 22).selectedPRNumber).toBe(23);
    expect(getRepositorySelectionState(null, 'owner/repo', 'other/repo', undefined, 22).selectedPRNumber).toBeNull();
    expect(getRepositorySelectionState(null, null, 'owner/repo', undefined, 22).selectedPRNumber).toBeNull();
  });

  it('clears a different PR analysis when selecting a history item, and keeps the requested PR', () => {
    const analysis = { repo_name: 'owner/repo', pr_number: 21 };
    expect(getRepositorySelectionState(analysis, 'owner/repo', 'owner/repo', 22, 21)).toEqual({
      sameRepository: true,
      currentAnalysis: null,
      selectedPRNumber: 22,
      preserveReviewState: false,
    });
    expect(getRepositorySelectionState(analysis, 'owner/repo', 'owner/repo', 21, 21).currentAnalysis).toBe(analysis);
  });

  it('never retains a previous session analysis when the previous repository reference has been reset', () => {
    const analysis = { repo_name: 'owner/repo', pr_number: 21 };
    expect(getRepositorySelectionState(analysis, null, 'owner/repo', undefined, null).currentAnalysis).toBeNull();
  });

  it('does not retain a review bundle for a different PR even when preserving analysis', () => {
    const analysis = { repo_name: 'owner/repo', pr_number: 21 };
    const next = getRepositorySelectionState(analysis, 'owner/repo', 'owner/repo', undefined, 22);
    expect(next.selectedPRNumber).toBe(21);
    expect(next.currentAnalysis).toBe(analysis);
    expect(next.preserveReviewState).toBe(false);
  });

  it('keeps review state empty when the selected repository has no pull requests', () => {
    expect(getEmptyPRReviewState()).toEqual({
      prReviewsBundle: null,
      activeReviewJob: null,
      repoSettings: null,
    });
  });

  it('does not apply an analysis response delayed from repository A after switching to B', async () => {
    let currentGeneration = 1;
    let currentRepo = 'owner-a/repo-a';
    const state = { currentAnalysis: null as string | null };
    let resolveResponse!: (analysis: string) => void;
    const delayedResponse = new Promise<string>((resolve) => {
      resolveResponse = resolve;
    });
    const request = delayedResponse.then((analysis) => {
      if (
        isCurrentRepositorySelection(
          currentGeneration,
          1,
          currentRepo,
          'owner-a/repo-a'
        )
      ) {
        state.currentAnalysis = analysis;
      }
    });

    currentGeneration = 2;
    currentRepo = 'owner-b/repo-b';
    resolveResponse('analysis-a');
    await request;

    expect(state.currentAnalysis).toBeNull();
  });

  it('does not apply review data delayed from an earlier PR in the same repository', async () => {
    let activePRNumber = 21;
    const state = { reviewPRNumber: null as number | null };
    let resolveResponse!: (prNumber: number) => void;
    const delayedResponse = new Promise<number>((resolve) => {
      resolveResponse = resolve;
    });
    const request = delayedResponse.then((prNumber) => {
      if (
        isCurrentPullRequestSelection(
          3,
          3,
          'owner/repo',
          'owner/repo',
          activePRNumber,
          prNumber
        )
      ) {
        state.reviewPRNumber = prNumber;
      }
    });

    activePRNumber = 22;
    resolveResponse(21);
    await request;

    expect(state.reviewPRNumber).toBeNull();
  });

  it('does not repopulate repositories from an initial load after the session changes', async () => {
    let sessionGeneration = 3;
    const state = { repositories: [] as string[] };
    let resolveResponse!: (repositories: string[]) => void;
    const delayedResponse = new Promise<string[]>((resolve) => {
      resolveResponse = resolve;
    });
    const request = delayedResponse.then((repositories) => {
      if (isCurrentSession(sessionGeneration, 3)) {
        state.repositories = repositories;
      }
    });

    sessionGeneration = 4;
    resolveResponse(['old-account/repo']);
    await request;

    expect(state.repositories).toEqual([]);
  });
});
