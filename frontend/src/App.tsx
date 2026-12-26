import { useState, useEffect, useRef } from 'react';
import { Sidebar } from './components/Sidebar';
import { Header } from './components/Header';
import { FindingDetailModal } from './components/FindingDetailModal';
import { IncomingActivityPopup } from './components/IncomingActivityPopup';
import { AuthPage } from './pages/AuthPage';
import { OverviewPage } from './pages/OverviewPage';
import { SecurityDashboardPage } from './pages/SecurityDashboardPage';
import { RepositoriesPage } from './pages/RepositoriesPage';
import { PullRequestsPage } from './pages/PullRequestsPage';
import { IssuesPage } from './pages/IssuesPage';
import { FindingsPage } from './pages/FindingsPage';
import { AIAssistantPage } from './pages/AIAssistantPage';
import { AnalysisHistoryPage } from './pages/AnalysisHistoryPage';
import { SettingsPage } from './pages/SettingsPage';
import {
  UserProfile,
  GitHubAccount,
  IncomingNotification,
  RepositoryItem,
  PullRequestItem,
  PRAnalysisResult,
  Finding,
  AnalysisHistoryItem,
  FleetSecurityPosture,
  GitHubAppStatus,
  PRReviewsBundle,
  ReviewJobRecord,
  RepoReviewSettings,
  LifecycleStatus,
} from './types';
import {
  fetchAuthStatus,
  loginDemo,
  logout,
  fetchAuthorizedRepositories,
  fetchRepoPullRequests,
  runPullRequestAnalysis,
  fetchPRAnalysis,
  fetchAnalysisHistory,
  updateFindingReview,
  connectGitHubToken,
  disconnectGitHub,
  fetchSecurityPosture,
  triggerRepositoryAudit,
  fetchGitHubAppStatus,
  startPullRequestReview,
  fetchReviewJobProgress,
  fetchPRReviews,
  retryReviewPublication,
  updateRepoReviewSettings,
  updateFindingLifecycleStatus,
  fetchIncomingNotifications,
  dismissIncomingNotifications,
} from './services/api';
import {
  getEmptyPRReviewState,
  isCurrentPullRequestSelection,
  getRepositorySelectionState,
  isCurrentSession,
  isCurrentRepositorySelection,
} from './repositorySelection';

const VALID_TABS = ['overview', 'security', 'repos', 'pulls', 'issues', 'findings', 'assistant', 'history', 'settings'];

function getTabFromHash(): string {
  const path = window.location.pathname.replace('/', '').trim().toLowerCase();
  if (path === 'assistant') return 'assistant';
  if (path === 'issues') return 'issues';
  const hash = window.location.hash.replace('#', '').trim().toLowerCase();
  return VALID_TABS.includes(hash) ? hash : 'overview';
}

export function App() {
  const [isAuthenticated, setIsAuthenticated] = useState<boolean>(false);
  const [isAuthChecking, setIsAuthChecking] = useState<boolean>(true);
  const [user, setUser] = useState<UserProfile | null>(null);
  const [githubAccount, setGithubAccount] = useState<GitHubAccount | null>(null);
  const [currentTab, setCurrentTabState] = useState<string>(() => getTabFromHash());
  const [repositories, setRepositories] = useState<RepositoryItem[]>([]);
  const [selectedRepo, setSelectedRepo] = useState<RepositoryItem | null>(null);
  const [pullRequests, setPullRequests] = useState<PullRequestItem[]>([]);
  const [currentAnalysis, setCurrentAnalysis] = useState<PRAnalysisResult | null>(null);
  const [history, setHistory] = useState<AnalysisHistoryItem[]>([]);
  const [selectedFinding, setSelectedFinding] = useState<Finding | null>(null);
  const [securityPosture, setSecurityPosture] = useState<FleetSecurityPosture | null>(null);
  const [selectedSecurityRepo, setSelectedSecurityRepo] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [isLoggingIn, setIsLoggingIn] = useState<boolean>(false);
  const [appError, setAppError] = useState<string | null>(null);
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState<boolean>(false);
  const [incomingNotifications, setIncomingNotifications] = useState<IncomingNotification[]>([]);
  const [mutedToastKeys, setMutedToastKeys] = useState<Record<string, boolean>>({});
  const [notificationsRefreshing, setNotificationsRefreshing] = useState<boolean>(false);

  const readDismissedFromStorage = (uid?: string): Set<string> => {
    try {
      const storageKey = uid ? `regrava_dismissed_v1_${uid}` : 'regrava_dismissed_v1';
      const raw = window.localStorage.getItem(storageKey);
      if (!raw) return new Set();
      const parsed = JSON.parse(raw);
      return Array.isArray(parsed) ? new Set(parsed.map(String)) : new Set();
    } catch {
      return new Set();
    }
  };

  const writeDismissedToStorage = (keys: string[], uid?: string) => {
    try {
      const storageKey = uid ? `regrava_dismissed_v1_${uid}` : 'regrava_dismissed_v1';
      const current = readDismissedFromStorage(uid);
      keys.forEach((k) => current.add(k));
      // Keep bounded to last 200 keys
      const bounded = Array.from(current).slice(-200);
      window.localStorage.setItem(storageKey, JSON.stringify(bounded));
    } catch {
      // Ignore storage errors in restricted environments
    }
  };

  const loadIncomingNotifications = async (repoFullName?: string) => {
    if (!isAuthenticated || !user) return;
    setNotificationsRefreshing(true);
    try {
      const res = await fetchIncomingNotifications(repoFullName);
      const localDismissed = readDismissedFromStorage(user.id);
      const filtered = (res.items || []).filter(
        (item) => !item.dismissed && !localDismissed.has(item.notification_key)
      );
      setIncomingNotifications(filtered);
    } catch {
      // Background polling failure should never disrupt active dashboard view
    } finally {
      setNotificationsRefreshing(false);
    }
  };

  useEffect(() => {
    if (!isAuthenticated || !user) {
      setIncomingNotifications([]);
      setMutedToastKeys({});
      return;
    }

    loadIncomingNotifications(selectedRepo?.full_name);

    const intervalId = window.setInterval(() => {
      if (document.visibilityState === 'visible') {
        loadIncomingNotifications(selectedRepo?.full_name);
      }
    }, 45000);

    const onVisibility = () => {
      if (document.visibilityState === 'visible') {
        loadIncomingNotifications(selectedRepo?.full_name);
      }
    };
    document.addEventListener('visibilitychange', onVisibility);

    return () => {
      window.clearInterval(intervalId);
      document.removeEventListener('visibilitychange', onVisibility);
    };
  }, [isAuthenticated, user?.id, githubAccount?.github_username, selectedRepo?.full_name]);

  const handleDismissNotifications = async (keys: string[]) => {
    if (!keys.length) return;
    const keySet = new Set(keys);
    setIncomingNotifications((prev) => prev.filter((item) => !keySet.has(item.notification_key)));
    writeDismissedToStorage(keys, user?.id);
    try {
      await dismissIncomingNotifications(keys);
    } catch {
      // Local storage dismissal still prevents repeat popups on client
    }
  };

  const handleInspectNotification = async (item: IncomingNotification) => {
    const matched = repositories.find(
      (r) => r.full_name.toLowerCase() === item.repo_full_name.toLowerCase()
    );
    const parts = item.repo_full_name.split('/');
    const targetRepo: RepositoryItem = matched || {
      id: String(item.number),
      full_name: item.repo_full_name,
      name: parts[1] || item.repo_full_name,
      owner: parts[0] || '',
      description: '',
      is_private: false,
      default_branch: 'main',
      open_pull_requests_count: 0,
      updated_at: item.created_at,
    };

    if (item.event_type === 'pull_request') {
      await handleSelectRepo(targetRepo);
      return;
    }

    beginRepositorySelection(targetRepo);
    setCurrentTab('issues');
  };
  const [githubAppStatus, setGithubAppStatus] = useState<GitHubAppStatus | null>(null);
  const [prReviewsBundle, setPrReviewsBundle] = useState<PRReviewsBundle | null>(null);
  const [activeReviewJob, setActiveReviewJob] = useState<ReviewJobRecord | null>(null);
  const [repoSettings, setRepoSettings] = useState<RepoReviewSettings | null>(null);
  const repoSelectionGenerationRef = useRef(0);
  const selectedRepoRef = useRef<RepositoryItem | null>(null);
  const selectedPRNumberRef = useRef<number | null>(null);
  const sessionGenerationRef = useRef(0);
  const currentAnalysisRef = useRef(currentAnalysis);
  currentAnalysisRef.current = currentAnalysis;

  const beginRepositorySelection = (repo: RepositoryItem, requestedPRNumber?: number) => {
    const generation = ++repoSelectionGenerationRef.current;
    const next = getRepositorySelectionState(
      currentAnalysisRef.current,
      selectedRepoRef.current?.full_name ?? null,
      repo.full_name,
      requestedPRNumber,
      selectedPRNumberRef.current
    );
    selectedRepoRef.current = repo;
    selectedPRNumberRef.current = next.selectedPRNumber;
    setSelectedRepo(repo);

    if (!next.sameRepository) {
      setPullRequests([]);
      setRepoSettings(null);
    }
    if (!next.currentAnalysis) {
      setCurrentAnalysis(null);
      setSelectedFinding(null);
    }
    if (!next.preserveReviewState) {
      setPrReviewsBundle(null);
      setActiveReviewJob(null);
    }
    setIsLoading(false);

    return generation;
  };

  const isCurrentSelection = (generation: number, owner: string, repo: string) =>
    isCurrentRepositorySelection(
      repoSelectionGenerationRef.current,
      generation,
      selectedRepoRef.current?.full_name ?? null,
      `${owner}/${repo}`
    );

  const isCurrentPRSelection = (
    generation: number,
    owner: string,
    repo: string,
    prNumber: number
  ) =>
    isCurrentPullRequestSelection(
      repoSelectionGenerationRef.current,
      generation,
      selectedRepoRef.current?.full_name ?? null,
      `${owner}/${repo}`,
      selectedPRNumberRef.current,
      prNumber
    );

  // Sync tab changes to URL hash and browser history
  const setCurrentTab = (tab: string, pushHistory = true) => {
    setCurrentTabState(tab);
    if (pushHistory) {
      if (window.location.hash !== `#${tab}`) {
        window.history.pushState(null, '', `#${tab}`);
      }
    }
  };

  // Listen to browser Back / Forward buttons (popstate / hashchange)
  useEffect(() => {
    const handlePopState = () => {
      const tab = getTabFromHash();
      setCurrentTabState(tab);
    };

    window.addEventListener('popstate', handlePopState);
    window.addEventListener('hashchange', handlePopState);

    return () => {
      window.removeEventListener('popstate', handlePopState);
      window.removeEventListener('hashchange', handlePopState);
    };
  }, []);

  // Check auth status on launch and handle GitHub / Google redirect
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const ghAuth = params.get('github_auth');
    const googleAuth = params.get('google_auth');
    const token = params.get('token');

    if (token) {
      localStorage.setItem('regrava_token', token);
    }

    if (ghAuth === 'success' || googleAuth === 'success' || token) {
      window.history.replaceState({}, document.title, window.location.pathname + window.location.hash);
      checkAuth();
    } else if (ghAuth === 'error' || googleAuth === 'error') {
      const msg = params.get('msg') || (googleAuth === 'error' ? 'Google OAuth failed' : 'GitHub OAuth failed');
      setAppError(msg);
      window.history.replaceState({}, document.title, window.location.pathname + window.location.hash);
      checkAuth();
    } else {
      checkAuth();
    }
  }, []);

  const checkAuth = async () => {
    const sessionGeneration = ++sessionGenerationRef.current;
    repoSelectionGenerationRef.current += 1;
    selectedRepoRef.current = null;
    selectedPRNumberRef.current = null;
    setSecurityPosture(null);
    try {
      const data = await fetchAuthStatus();
      if (!isCurrentSession(sessionGenerationRef.current, sessionGeneration)) return;
      if (data.authenticated && data.user) {
        setIsAuthenticated(true);
        setUser(data.user);
        setGithubAccount(data.github_account);
        void loadInitialData(data.github_account, sessionGeneration);
      } else {
        setIsAuthenticated(false);
        setRepositories([]);
        repoSelectionGenerationRef.current += 1;
        selectedRepoRef.current = null;
        selectedPRNumberRef.current = null;
        setSelectedRepo(null);
        setPullRequests([]);
        setCurrentAnalysis(null);
        setSelectedFinding(null);
        setPrReviewsBundle(null);
        setActiveReviewJob(null);
        setRepoSettings(null);
      }
    } catch {
      if (!isCurrentSession(sessionGenerationRef.current, sessionGeneration)) return;
      // If error or unauthenticated, prompt auth
      setIsAuthenticated(false);
    } finally {
      if (isCurrentSession(sessionGenerationRef.current, sessionGeneration)) {
        setIsAuthChecking(false);
      }
    }
  };

  const loadPostureData = async () => {
    const sessionGeneration = sessionGenerationRef.current;
    try {
      const post = await fetchSecurityPosture();
      if (!isCurrentSession(sessionGenerationRef.current, sessionGeneration)) return;
      setSecurityPosture(post);
    } catch {
      // Ignore background posture fetch failures
    }
  };

  const loadInitialData = async (
    activeAccount: GitHubAccount | null | undefined,
    sessionGeneration: number
  ) => {
    try {
      fetchGitHubAppStatus()
        .then((status) => {
          if (isCurrentSession(sessionGenerationRef.current, sessionGeneration)) {
            setGithubAppStatus(status);
          }
        })
        .catch(() => {});
      let repos = await fetchAuthorizedRepositories();
      if (!isCurrentSession(sessionGenerationRef.current, sessionGeneration)) return;

      const account = activeAccount;
      if (account?.authorized_repos && account.authorized_repos.length > 0) {
        const isDemoSet = repos.length === 0 || repos.every((r) => r.full_name.startsWith('demo-org/'));
        if (isDemoSet) {
          // Ensure authorized repositories are displayed when live token expired or serverless refreshed
          repos = account.authorized_repos.map((fn: string) => {
            const parts = fn.split('/');
            const owner = parts[0] || 'unknown';
            const name = parts[1] || fn;
            return {
              id: `auth-${fn.replace('/', '-')}`,
              name,
              full_name: fn,
              owner,
              description: 'Authorized repository via REGRAVA GitHub App',
              is_private: false,
              default_branch: 'main',
              open_pull_requests_count: 0,
              updated_at: '',
            };
          });
        }
      }

      if (!isCurrentSession(sessionGenerationRef.current, sessionGeneration)) return;
      setRepositories(repos);
      if (repos.length > 0) {
        const primaryRepo = repos.find(
          (repo) => repo.full_name.toLowerCase() === selectedRepoRef.current?.full_name.toLowerCase()
        ) ?? repos[0];
        const selectionGeneration = beginRepositorySelection(primaryRepo);
        const pulls = await fetchRepoPullRequests(primaryRepo.owner, primaryRepo.name);
        if (
          isCurrentSession(sessionGenerationRef.current, sessionGeneration) &&
          isCurrentSelection(selectionGeneration, primaryRepo.owner, primaryRepo.name)
        ) {
          setPullRequests(pulls);
          const initialSelection = selectedPRNumberRef.current === null;
          const prNumber = selectedPRNumberRef.current ?? pulls[0]?.number ?? null;
          selectedPRNumberRef.current = prNumber;

          // Only pre-run the demo analysis when no analysis or requested PR was retained.
          if (initialSelection && pulls.some((p) => p.number === 42)) {
            void runScan(primaryRepo.owner, primaryRepo.name, 42);
          } else if (prNumber !== null) {
            void loadPRReviewsFor(primaryRepo.owner, primaryRepo.name, prNumber, selectionGeneration);
          }
        }
      }
      const hist = await fetchAnalysisHistory();
      if (!isCurrentSession(sessionGenerationRef.current, sessionGeneration)) return;
      setHistory(hist);
      await loadPostureData();
    } catch (err: any) {
      if (!isCurrentSession(sessionGenerationRef.current, sessionGeneration)) return;
      if (err.message && err.message.includes('Authentication required')) {
        checkAuth();
      } else {
        setAppError(err.message || 'Failed to load initial data');
      }
    }
  };

  const loadPRReviewsFor = async (
    owner: string,
    repo: string,
    prNumber: number,
    expectedGeneration = repoSelectionGenerationRef.current
  ) => {
    if (!isCurrentSelection(expectedGeneration, owner, repo)) return;
    try {
      const bundle = await fetchPRReviews(owner, repo, prNumber);
      if (!isCurrentPRSelection(expectedGeneration, owner, repo, prNumber)) return;
      setPrReviewsBundle(bundle);
      setRepoSettings(bundle.settings);
      setActiveReviewJob(bundle.latest_job);
    } catch {
      // Ignore background fetch errors
    }
  };

  const handleReviewWithRegrava = async (
    owner: string,
    repo: string,
    prNumber: number,
    options?: { force_re_review?: boolean; dry_run?: boolean }
  ) => {
    const selectionGeneration = repoSelectionGenerationRef.current;
    selectedPRNumberRef.current = prNumber;
    setAppError(null);
    try {
      let job = await startPullRequestReview(owner, repo, prNumber, options);
      if (!isCurrentPRSelection(selectionGeneration, owner, repo, prNumber)) return;
      setActiveReviewJob(job);

      const terminalStates = new Set(['published', 'dry_run', 'failed', 'already_reviewed']);
      let attempts = 0;
      while (!terminalStates.has(job.state) && attempts < 45) {
        await new Promise((resolve) => setTimeout(resolve, 900));
        job = await fetchReviewJobProgress(job.job_id);
        if (!isCurrentPRSelection(selectionGeneration, owner, repo, prNumber)) return;
        setActiveReviewJob(job);
        attempts += 1;
      }

      if (job.analysis_id) {
        try {
          const syncedAnalysis = await fetchPRAnalysis(job.analysis_id);
          if (!isCurrentPRSelection(selectionGeneration, owner, repo, prNumber)) return;
          setCurrentAnalysis(syncedAnalysis);
        } catch {
          // Ignore if analysis was skipped before completion
        }
      }

      await loadPRReviewsFor(owner, repo, prNumber, selectionGeneration);
      if (!isCurrentPRSelection(selectionGeneration, owner, repo, prNumber)) return;
      const updatedHist = await fetchAnalysisHistory();
      if (!isCurrentPRSelection(selectionGeneration, owner, repo, prNumber)) return;
      setHistory(updatedHist);
      loadPostureData();

      if (isCurrentPRSelection(selectionGeneration, owner, repo, prNumber) && job.state === 'failed' && job.error_message) {
        setAppError(job.error_message);
      }
    } catch (err: any) {
      if (isCurrentPRSelection(selectionGeneration, owner, repo, prNumber)) {
        setAppError(err.message || 'Failed to run REGRAVA PR review');
      }
    }
  };

  const handleRetryPublish = async (reviewRecordId: string) => {
    const selectionGeneration = repoSelectionGenerationRef.current;
    const repo = selectedRepoRef.current;
    const prNumber = currentAnalysis?.pr_number || pullRequests[0]?.number;
    setAppError(null);
    try {
      await retryReviewPublication(reviewRecordId);
      if (
        repo &&
        prNumber &&
        isCurrentPRSelection(selectionGeneration, repo.owner, repo.name, prNumber)
      ) {
        await loadPRReviewsFor(repo.owner, repo.name, prNumber, selectionGeneration);
      }
      if (repo && prNumber && !isCurrentPRSelection(selectionGeneration, repo.owner, repo.name, prNumber)) return;
      const updatedHist = await fetchAnalysisHistory();
      setHistory(updatedHist);
    } catch (err: any) {
      if (!repo || !prNumber || isCurrentPRSelection(selectionGeneration, repo.owner, repo.name, prNumber)) {
        setAppError(err.message || 'Retry publication failed');
      }
    }
  };

  const handleToggleAutoReview = async (owner: string, repo: string, enabled: boolean) => {
    const selectionGeneration = repoSelectionGenerationRef.current;
    setAppError(null);
    try {
      const updated = await updateRepoReviewSettings(owner, repo, enabled);
      if (!isCurrentSelection(selectionGeneration, owner, repo)) return;
      setRepoSettings(updated);
      setPrReviewsBundle((prev) => (prev ? { ...prev, settings: updated } : prev));
    } catch (err: any) {
      if (isCurrentSelection(selectionGeneration, owner, repo)) {
        setAppError(err.message || 'Failed to update automatic PR review setting');
      }
    }
  };

  const handleUpdateLifecycleStatus = async (
    recordId: string,
    status: LifecycleStatus,
    notes?: string,
    verificationEvidence?: string
  ) => {
    const selectionGeneration = repoSelectionGenerationRef.current;
    const repo = selectedRepoRef.current;
    const prNumber = currentAnalysis?.pr_number || pullRequests[0]?.number;
    setAppError(null);
    try {
      await updateFindingLifecycleStatus(recordId, status, notes, verificationEvidence);
      if (
        repo &&
        prNumber &&
        isCurrentPRSelection(selectionGeneration, repo.owner, repo.name, prNumber)
      ) {
        await loadPRReviewsFor(repo.owner, repo.name, prNumber, selectionGeneration);
      }
    } catch (err: any) {
      if (!repo || !prNumber || isCurrentPRSelection(selectionGeneration, repo.owner, repo.name, prNumber)) {
        setAppError(err.message || 'Failed to update finding lifecycle status');
      }
    }
  };

  const handleDemoLogin = async () => {
    setIsLoggingIn(true);
    setAppError(null);
    try {
      const res = await loginDemo();
      if (res.token) {
        localStorage.setItem('regrava_token', res.token);
      }
      setUser(res.user);
      setIsAuthenticated(true);
      await checkAuth();
    } catch (err: any) {
      setAppError(err.message || 'Demo login failed');
    } finally {
      setIsLoggingIn(false);
    }
  };

  const handleLogout = async () => {
    sessionGenerationRef.current += 1;
    repoSelectionGenerationRef.current += 1;
    selectedRepoRef.current = null;
    selectedPRNumberRef.current = null;
    setSecurityPosture(null);
    try {
      await logout();
    } catch {
      // Ignore network errors on logout
    }
    localStorage.removeItem('regrava_token');
    setIsAuthenticated(false);
    setUser(null);
    setGithubAccount(null);
    setRepositories([]);
    setSelectedRepo(null);
    setPullRequests([]);
    setSelectedFinding(null);
    setPrReviewsBundle(null);
    setActiveReviewJob(null);
    setRepoSettings(null);
    setCurrentAnalysis(null);
  };

  const handleConnectGitHubToken = async (token: string) => {
    setIsLoggingIn(true);
    setAppError(null);
    try {
      const res = await connectGitHubToken(token);
      if ((res as any).token) {
        localStorage.setItem('regrava_token', (res as any).token);
      }
      if (res.user) {
        setUser(res.user);
      }
      setIsAuthenticated(true);
      await checkAuth();
    } catch (err: any) {
      setAppError(err.message || 'Failed to authenticate with GitHub token');
      throw err;
    } finally {
      setIsLoggingIn(false);
    }
  };

  const handleDisconnectGitHub = async () => {
    try {
      await disconnectGitHub();
      await checkAuth();
    } catch (err: any) {
      setAppError(err.message || 'Failed to disconnect GitHub');
    }
  };

  const runScan = async (owner: string, repo: string, prNumber: number) => {
    const selectionGeneration = repoSelectionGenerationRef.current;
    selectedPRNumberRef.current = prNumber;
    setIsLoading(true);
    setAppError(null);
    try {
      const analysis = await runPullRequestAnalysis(owner, repo, prNumber);
      if (!isCurrentPRSelection(selectionGeneration, owner, repo, prNumber)) return;
      setCurrentAnalysis(analysis);
      const updatedHistory = await fetchAnalysisHistory();
      if (!isCurrentPRSelection(selectionGeneration, owner, repo, prNumber)) return;
      setHistory(updatedHistory);
      loadPostureData();
    } catch (err: any) {
      if (isCurrentPRSelection(selectionGeneration, owner, repo, prNumber)) {
        setAppError(err.message || 'Scan failed');
      }
    } finally {
      if (isCurrentPRSelection(selectionGeneration, owner, repo, prNumber)) {
        setIsLoading(false);
      }
    }
  };

  const handleAuditRepo = async (owner: string, repo: string) => {
    setIsLoading(true);
    setAppError(null);
    try {
      await triggerRepositoryAudit(owner, repo);
      await loadPostureData();
      const hist = await fetchAnalysisHistory();
      setHistory(hist);
    } catch (err: any) {
      setAppError(err.message || `Failed to audit ${owner}/${repo}`);
    } finally {
      setIsLoading(false);
    }
  };

  const handleSelectRepoByName = async (repoFullName: string) => {
    const target = repositories.find(
      (r) => r.full_name.toLowerCase() === repoFullName.toLowerCase()
    );
    if (target) {
      await handleSelectRepo(target);
    } else {
      setCurrentTab('pulls');
    }
  };

  const handleSelectRepo = async (repo: RepositoryItem, requestedPRNumber?: number) => {
    const selectionGeneration = beginRepositorySelection(repo, requestedPRNumber);
    try {
      const pulls = await fetchRepoPullRequests(repo.owner, repo.name);
      if (!isCurrentSelection(selectionGeneration, repo.owner, repo.name)) return;
      setPullRequests(pulls);
      const prNumber = selectedPRNumberRef.current ?? pulls[0]?.number ?? null;
      selectedPRNumberRef.current = prNumber;
      setCurrentTab('pulls');
      if (prNumber !== null) {
        await loadPRReviewsFor(repo.owner, repo.name, prNumber, selectionGeneration);
      } else {
        const emptyReviewState = getEmptyPRReviewState();
        setPrReviewsBundle(emptyReviewState.prReviewsBundle);
        setActiveReviewJob(emptyReviewState.activeReviewJob);
        setRepoSettings(emptyReviewState.repoSettings);
      }
    } catch (err: any) {
      if (isCurrentSelection(selectionGeneration, repo.owner, repo.name)) {
        setAppError(err.message || 'Failed to fetch PRs for repository');
      }
    }
  };

  const handleAnalyzeSecurityForRepo = (repoFullName: string) => {
    setSelectedSecurityRepo(repoFullName);
    setCurrentTab('security');
  };

  const handleTabChange = (tab: string) => {
    if (tab === 'security' && currentTab !== 'security') {
      setSelectedSecurityRepo(null);
    }
    setCurrentTab(tab);
  };

  const handleUpdateFindingStatus = async (
    findingId: string,
    status: 'reviewed' | 'dismissed' | 'open',
    notes?: string
  ) => {
    if (!currentAnalysis) return;
    const selectionGeneration = repoSelectionGenerationRef.current;
    const analysisRepoName = currentAnalysis.repo_name;
    const analysisPRNumber = currentAnalysis.pr_number;
    const analysisId = currentAnalysis.id;
    try {
      await updateFindingReview(analysisId, findingId, status, notes);
      if (!isCurrentPRSelection(
        selectionGeneration,
        analysisRepoName.split('/')[0] || '',
        analysisRepoName.split('/')[1] || '',
        analysisPRNumber
      )) return;

      // Update in currentAnalysis
      setCurrentAnalysis((prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          findings: prev.findings.map((f) =>
            f.id === findingId ? { ...f, review_status: status, review_notes: notes } : f
          ),
        };
      });

      // Update in selectedFinding
      if (selectedFinding && selectedFinding.id === findingId) {
        setSelectedFinding((prev) =>
          prev ? { ...prev, review_status: status, review_notes: notes } : null
        );
      }

      // Refresh posture scores
      loadPostureData();
    } catch (err: any) {
      if (
        isCurrentPRSelection(
          selectionGeneration,
          analysisRepoName.split('/')[0] || '',
          analysisRepoName.split('/')[1] || '',
          analysisPRNumber
        )
      ) {
        setAppError(err.message || 'Failed to update finding status');
      }
    }
  };

  // Loading screen while verifying session/token
  if (isAuthChecking) {
    return (
      <div className="flex h-screen w-screen items-center justify-center bg-[#08090C] text-[#D1D5DC]">
        <div className="flex flex-col items-center gap-3">
          <div className="w-8 h-8 border-2 border-[#7657FF] border-t-transparent rounded-full animate-spin" />
          <span className="text-xs text-[#666D7C] font-mono tracking-wider">INITIALIZING REGRAVA...</span>
        </div>
      </div>
    );
  }

  // If unauthenticated, show standalone AuthPage
  if (!isAuthenticated) {
    return (
      <AuthPage
        onLoginDemo={handleDemoLogin}
        isLoggingIn={isLoggingIn}
        onConnectToken={handleConnectGitHubToken}
      />
    );
  }

  const openFindingsCount =
    currentAnalysis?.findings?.filter((f) => !f.review_status || f.review_status === 'open').length || 0;

  return (
    <div className="flex h-[100dvh] w-full overflow-hidden bg-[#08090C] font-sans text-[#D1D5DC]">
      {/* Sidebar (Desktop permanent + Mobile slide-out drawer + Mobile bottom bar) */}
      <Sidebar
        currentTab={currentTab}
        onTabChange={(tab) => {
          handleTabChange(tab);
          setIsMobileMenuOpen(false);
        }}
        openFindingsCount={openFindingsCount}
        githubAccount={githubAccount}
        user={user}
        isMobileOpen={isMobileMenuOpen}
        onCloseMobile={() => setIsMobileMenuOpen(false)}
        onOpenMobile={() => setIsMobileMenuOpen(true)}
      />

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
        {/* Top Header */}
        <Header
          user={user}
          githubAccount={githubAccount}
          onLogout={handleLogout}
          onOpenGitHubSetup={() => setCurrentTab('settings')}
          onSwitchToDemo={handleDemoLogin}
          onToggleMobileMenu={() => setIsMobileMenuOpen((prev) => !prev)}
          incomingNotifications={incomingNotifications}
          notificationsRefreshing={notificationsRefreshing}
          onRefreshNotifications={() => loadIncomingNotifications(selectedRepo?.full_name)}
          onInspectNotification={handleInspectNotification}
          onDismissNotifications={handleDismissNotifications}
        />

        {/* Global Error Banner */}
        {appError && (
          <div className="bg-[#F04452]/10 border-b border-[#F04452]/25 px-6 py-2.5 text-xs text-[#F04452] flex items-center justify-between">
            <span>{appError}</span>
            <button
              onClick={() => setAppError(null)}
              className="font-bold hover:underline ml-4"
            >
              Dismiss
            </button>
          </div>
        )}

        {/* Active Page View */}
        <main className="flex-1 overflow-y-auto pb-16 md:pb-0">
          {currentTab === 'overview' && (
            <OverviewPage
              repositories={repositories}
              latestAnalysis={currentAnalysis}
              isLoading={isLoading}
              onScanPR={runScan}
              onSelectFinding={setSelectedFinding}
              onNavigateToTab={setCurrentTab}
              onConnectGitHub={() => setCurrentTab('settings')}
              onAnalyzeSecurity={handleAnalyzeSecurityForRepo}
            />
          )}

          {currentTab === 'security' && (
            <SecurityDashboardPage
              posture={securityPosture}
              isLoading={isLoading}
              selectedRepoName={selectedSecurityRepo}
              onSelectRepoName={setSelectedSecurityRepo}
              onRefresh={loadPostureData}
              onAuditRepo={handleAuditRepo}
              onSelectRepoForPRs={handleSelectRepoByName}
              onNavigateToFindings={() => setCurrentTab('findings')}
              onSelectFinding={setSelectedFinding}
            />
          )}

          {currentTab === 'repos' && (
            <RepositoriesPage
              repositories={repositories}
              isLoading={isLoading}
              onRefresh={() => loadInitialData(githubAccount, sessionGenerationRef.current)}
              onSelectRepo={handleSelectRepo}
              onConnectGitHub={() => setCurrentTab('settings')}
              onAnalyzeSecurity={handleAnalyzeSecurityForRepo}
            />
          )}

          {currentTab === 'pulls' && (
            <PullRequestsPage
              repositories={repositories}
              selectedRepo={selectedRepo}
              onSelectRepo={handleSelectRepo}
              pullRequests={pullRequests}
              currentAnalysis={currentAnalysis}
              isLoading={isLoading}
              onAnalyzePR={runScan}
              onSelectFinding={setSelectedFinding}
              prReviewsBundle={prReviewsBundle}
              activeReviewJob={activeReviewJob}
              repoSettings={repoSettings}
              githubAppConfigured={Boolean(githubAppStatus?.is_app_configured)}
              onReviewWithRegrava={handleReviewWithRegrava}
              onRetryPublish={handleRetryPublish}
              onToggleAutoReview={handleToggleAutoReview}
              onLoadPRReviews={loadPRReviewsFor}
              onUpdateLifecycleStatus={handleUpdateLifecycleStatus}
            />
          )}

          {currentTab === 'issues' && (
            <IssuesPage
              repositories={repositories}
              selectedRepo={selectedRepo}
              onSelectRepo={handleSelectRepo}
            />
          )}

          {currentTab === 'findings' && (
            <FindingsPage
              findings={currentAnalysis?.findings || []}
              onSelectFinding={setSelectedFinding}
              prNumber={currentAnalysis?.pr_number}
              lifecycleRecords={prReviewsBundle?.finding_lifecycle || []}
              latestReviewUrl={prReviewsBundle?.reviews?.[0]?.github_review_url}
            />
          )}

          {currentTab === 'assistant' && (
            <AIAssistantPage
              repositories={repositories}
              selectedRepo={selectedRepo}
              onSelectRepo={handleSelectRepo}
              pullRequests={pullRequests}
              currentAnalysis={currentAnalysis}
              selectedFinding={selectedFinding}
              onSelectFinding={setSelectedFinding}
            />
          )}

          {currentTab === 'history' && (
            <AnalysisHistoryPage
              history={history}
              isLoading={isLoading}
              onRefresh={async () => {
                const hist = await fetchAnalysisHistory();
                setHistory(hist);
              }}
              onSelectHistoryItem={async (item) => {
                const matchedRepo = repositories.find(
                  (r) => r.full_name.toLowerCase() === item.repo_name.toLowerCase()
                );
                if (!matchedRepo) return;
                const selectionPromise = handleSelectRepo(matchedRepo, item.pr_number);
                const selectionGeneration = repoSelectionGenerationRef.current;
                try {
                  const full = await fetchPRAnalysis(item.id);
                  if (!isCurrentPRSelection(selectionGeneration, matchedRepo.owner, matchedRepo.name, item.pr_number)) return;
                  setCurrentAnalysis(full);
                  await selectionPromise;

                  if (!isCurrentPRSelection(selectionGeneration, matchedRepo.owner, matchedRepo.name, item.pr_number)) return;
                } catch {
                  // Fallback to tab navigation
                }
                if (isCurrentPRSelection(selectionGeneration, matchedRepo.owner, matchedRepo.name, item.pr_number)) {
                  setCurrentTab('pulls');
                }
              }}
            />
          )}

          {currentTab === 'settings' && (
            <SettingsPage
              user={user}
              githubAccount={githubAccount}
              githubAppStatus={githubAppStatus}
              onLogout={handleLogout}
              onConnectGitHub={() => setCurrentTab('settings')}
              onConnectToken={handleConnectGitHubToken}
              onDisconnectGitHub={handleDisconnectGitHub}
            />
          )}
        </main>
      </div>

      <IncomingActivityPopup
        items={incomingNotifications.filter((item) => !mutedToastKeys[item.notification_key])}
        onInspect={handleInspectNotification}
        onDismiss={handleDismissNotifications}
        onMuteToast={(key) =>
          setMutedToastKeys((prev) => ({
            ...prev,
            [key]: true,
          }))
        }
      />

      {/* Finding Detail Modal with Triage & AI Prompt Steering */}
      <FindingDetailModal
        finding={selectedFinding}
        analysisId={currentAnalysis?.id}
        onClose={() => setSelectedFinding(null)}
        onUpdateStatus={handleUpdateFindingStatus}
      />
    </div>
  );
}

export default App;
