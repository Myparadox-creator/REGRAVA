export type RepoSelectionSource = 'issues' | 'repos' | 'pulls' | 'security' | 'assistant';

export interface RepoSelectionPlan {
  shouldFetchPullRequests: boolean;
  targetTab: 'pulls' | null;
  shouldPushHistory: boolean;
}

export interface RepoSelectionDependencies<TRepo, TPullRequest> {
  setSelectedRepo: (repo: TRepo) => void;
  fetchRepoPullRequests: (repo: TRepo) => Promise<TPullRequest[]>;
  setPullRequests: (pulls: TPullRequest[]) => void;
  setCurrentTab: (tab: string, pushHistory?: boolean) => void;
  onError: (message: string) => void;
}

/**
 * Pure decision helper determining whether selecting a repository from a given
 * view should fetch pull requests and navigate to the Pull Requests tab.
 */
export function getRepoSelectionPlan(source: RepoSelectionSource): RepoSelectionPlan {
  if (source === 'issues') {
    return {
      shouldFetchPullRequests: false,
      targetTab: null,
      shouldPushHistory: false,
    };
  }

  return {
    shouldFetchPullRequests: true,
    targetTab: 'pulls',
    shouldPushHistory: true,
  };
}

/**
 * Executes repository selection according to the source view's navigation plan.
 */
export async function applyRepoSelection<TRepo, TPullRequest>(
  source: RepoSelectionSource,
  repo: TRepo,
  deps: RepoSelectionDependencies<TRepo, TPullRequest>
): Promise<void> {
  const plan = getRepoSelectionPlan(source);
  deps.setSelectedRepo(repo);

  if (!plan.shouldFetchPullRequests) {
    return;
  }

  try {
    const pulls = await deps.fetchRepoPullRequests(repo);
    deps.setPullRequests(pulls);
    if (plan.targetTab) {
      deps.setCurrentTab(plan.targetTab, plan.shouldPushHistory);
    }
  } catch (err: unknown) {
    const message =
      err instanceof Error && err.message
        ? err.message
        : 'Failed to fetch PRs for repository';
    deps.onError(message);
  }
}
