export function getEmptyPRReviewState() {
  return {
    prReviewsBundle: null,
    activeReviewJob: null,
    repoSettings: null,
  };
}

export function getRepositorySelectionState<TAnalysis extends { repo_name: string; pr_number: number }>(
  currentAnalysis: TAnalysis | null,
  previousRepoFullName: string | null,
  repoFullName: string,
  requestedPRNumber?: number,
  previousPRNumber: number | null = null
) {
  const sameRepository = previousRepoFullName?.toLowerCase() === repoFullName.toLowerCase();
  const preservedAnalysis =
    sameRepository &&
    currentAnalysis &&
    currentAnalysis.repo_name.toLowerCase() === repoFullName.toLowerCase() &&
    (requestedPRNumber === undefined || requestedPRNumber === currentAnalysis.pr_number)
      ? currentAnalysis
      : null;
  const selectedPRNumber = requestedPRNumber ?? preservedAnalysis?.pr_number ?? (sameRepository ? previousPRNumber : null);
  return {
    sameRepository,
    currentAnalysis: preservedAnalysis,
    selectedPRNumber,
    preserveReviewState: sameRepository && selectedPRNumber !== null && selectedPRNumber === previousPRNumber,
  };
}

export function isCurrentRepositorySelection(
  currentGeneration: number,
  expectedGeneration: number,
  currentRepoFullName: string | null,
  expectedRepoFullName: string
): boolean {
  return (
    currentGeneration === expectedGeneration &&
    currentRepoFullName?.toLowerCase() === expectedRepoFullName.toLowerCase()
  );
}

export function isCurrentPullRequestSelection(
  currentGeneration: number,
  expectedGeneration: number,
  currentRepoFullName: string | null,
  expectedRepoFullName: string,
  currentPRNumber: number | null,
  expectedPRNumber: number
): boolean {
  return (
    isCurrentRepositorySelection(
      currentGeneration,
      expectedGeneration,
      currentRepoFullName,
      expectedRepoFullName
    ) && currentPRNumber === expectedPRNumber
  );
}

export function isCurrentSession(
  currentGeneration: number,
  expectedGeneration: number
): boolean {
  return currentGeneration === expectedGeneration;
}
