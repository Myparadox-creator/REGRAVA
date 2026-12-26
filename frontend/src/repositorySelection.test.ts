import { describe, expect, it } from 'vitest';
import {
  getEmptyPRReviewState,
  getRepositorySelectionState,
  isCurrentPullRequestSelection,
  isCurrentSession,
  isCurrentRepositorySelection,
} from './repositorySelection';

describe('repository selection state', () => {
  it('clears repository-scoped findings and review state when switching repositories', () => {
    const analysis = { repo_name: 'owner-a/repo-a', findings: [{ id: 'finding-a' }] };
    const nextState = getRepositorySelectionState(analysis, analysis.repo_name, 'owner-b/repo-b');

    expect(nextState).toEqual({
      pullRequests: [],
      selectedFinding: null,
      prReviewsBundle: null,
      activeReviewJob: null,
      repoSettings: null,
      currentAnalysis: null,
    });
  });

  it('preserves analysis for a case-insensitive match and rejects delayed results from older selections', () => {
    const analysis = { repo_name: 'Owner/Repo' };

    expect(getRepositorySelectionState(analysis, analysis.repo_name, 'owner/repo').currentAnalysis).toBe(analysis);
    expect(isCurrentRepositorySelection(2, 1, 'owner-b/repo-b', 'owner-a/repo-a')).toBe(false);
    expect(isCurrentRepositorySelection(2, 2, 'Owner-B/Repo-B', 'owner-b/repo-b')).toBe(true);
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
