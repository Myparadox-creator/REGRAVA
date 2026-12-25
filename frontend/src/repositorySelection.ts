export function getEmptyPRReviewState() {
  return {
    prReviewsBundle: null,
    activeReviewJob: null,
    repoSettings: null,
  };
}

export function getRepositorySelectionState<TAnalysis>(
  currentAnalysis: TAnalysis | null,
  analysisRepoName: string | null | undefined,
  repoFullName: string
) {
  return {
    pullRequests: [],
    selectedFinding: null,
    ...getEmptyPRReviewState(),
    currentAnalysis:
      currentAnalysis && analysisRepoName?.toLowerCase() === repoFullName.toLowerCase()
        ? currentAnalysis
        : null,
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
