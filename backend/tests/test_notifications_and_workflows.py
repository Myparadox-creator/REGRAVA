"""
Automated tests for external Issue & PR greeting workflows and live dashboard notifications.

Verifies:
1. GitHub Actions workflow safety and greeting behavior (.github/workflows/ecwoc-welcome.yml
   and .github/workflows/ecwoc-pr-welcome.yml):
   - Excludes repo owner ("Except me") and bots
   - Avoids actions/checkout on pull_request_target
   - Uses idempotent comment markers and prominent GitHub alert boxes
   - Produces 0 SEC-GHA findings under REGRAVA's own SecurityAnalyzer
2. Webhook capture in GitHubWebhookService records external issues/PRs while ignoring repo owner & bots
3. /api/notifications/incoming excludes self-authored items ("Except me") and merges webhook + live items
4. /api/notifications/dismiss persists dismissed keys across requests
"""

from __future__ import annotations

from pathlib import Path
import uuid
import pytest
from fastapi.testclient import TestClient

from app.analyzer.security_analyzer import SecurityAnalyzer
from app.api.notifications import clear_notifications_cache
from app.db.session_db import db
from app.main import app
from app.services.github_webhook_service import github_webhook_service


REPO_ROOT = Path(__file__).resolve().parents[2]
ISSUE_WORKFLOW_PATH = REPO_ROOT / ".github" / "workflows" / "ecwoc-welcome.yml"
PR_WORKFLOW_PATH = REPO_ROOT / ".github" / "workflows" / "ecwoc-pr-welcome.yml"


@pytest.fixture
def client():
    clear_notifications_cache()
    return TestClient(app)


@pytest.fixture
def demo_cookies(client):
    res = client.post("/api/auth/demo-login")
    assert res.status_code == 200
    return res.cookies


def test_workflows_exist_and_exclude_owner_and_bots():
    assert ISSUE_WORKFLOW_PATH.exists(), "ecwoc-welcome.yml should exist"
    assert PR_WORKFLOW_PATH.exists(), "ecwoc-pr-welcome.yml should exist"

    issue_yml = ISSUE_WORKFLOW_PATH.read_text(encoding="utf-8")
    pr_yml = PR_WORKFLOW_PATH.read_text(encoding="utf-8")

    # Both skip bots and repo owner
    assert "context.repo.owner" in issue_yml
    assert "ecwoc-issue-greeting" in issue_yml
    assert "> [!IMPORTANT]" in issue_yml

    assert "pull_request_target" in pr_yml
    assert "context.repo.owner" in pr_yml
    assert "ecwoc-pr-greeting" in pr_yml
    assert "> [!IMPORTANT]" in pr_yml
    # Security guarantee: never checkout untrusted fork code under pull_request_target
    assert "actions/checkout" not in pr_yml


def test_workflows_pass_regrava_security_analyzer():
    analyzer = SecurityAnalyzer()
    for wf_path in (ISSUE_WORKFLOW_PATH, PR_WORKFLOW_PATH):
        rel = wf_path.relative_to(REPO_ROOT).as_posix()
        content = wf_path.read_text(encoding="utf-8")
        findings = analyzer.analyze_file(rel, content)
        gha_findings = [f for f in findings if f.get("rule_id", "").startswith("SEC-GHA")]
        assert gha_findings == [], f"Unexpected SEC-GHA findings in {rel}: {gha_findings}"


@pytest.mark.asyncio
async def test_webhook_records_external_pr_and_issue_but_skips_owner_and_bot(monkeypatch):
    from app.services.github_app_service import github_app_auth

    async def _allow_repo(inst_id, repo_full_name):
        return True

    monkeypatch.setattr(github_app_auth, "verify_repo_accessible_to_installation", _allow_repo)
    unique = uuid.uuid4().hex[:8]
    owner_name = f"owner-{unique}"
    repo_name = f"{owner_name}/demo-repo-{unique}"

    # Ensure auto review and sentinel auto triage remain disabled so we prove notifications still record
    db.upsert_repo_settings(repo_full_name=repo_name, auto_review_enabled=False)
    db.upsert_issue_sentinel_settings(repo_full_name=repo_name, enabled=False, auto_close=False, mode="disabled")

    # 1. External contributor opens an issue -> recorded
    ext_issue_payload = {
        "action": "opened",
        "repository": {"full_name": repo_name, "owner": {"login": owner_name}},
        "sender": {"login": "external-alice", "type": "User"},
        "issue": {
            "number": 10,
            "title": "Bug: Login button stalls on Safari",
            "state": "open",
            "user": {"login": "external-alice", "type": "User", "avatar_url": ""},
            "html_url": f"https://github.com/{repo_name}/issues/10",
            "created_at": "2026-12-25T10:00:00Z",
        },
    }
    await github_webhook_service._handle_issue_lifecycle("opened", ext_issue_payload, background_tasks=None)

    # 2. Owner opens an issue -> must be skipped ("Except me")
    owner_issue_payload = {
        "action": "opened",
        "repository": {"full_name": repo_name, "owner": {"login": owner_name}},
        "sender": {"login": owner_name, "type": "User"},
        "issue": {
            "number": 11,
            "title": "Owner internal roadmap note",
            "state": "open",
            "user": {"login": owner_name, "type": "User"},
            "created_at": "2026-12-25T10:05:00Z",
        },
    }
    await github_webhook_service._handle_issue_lifecycle("opened", owner_issue_payload, background_tasks=None)

    # 3. External contributor opens a PR -> recorded
    ext_pr_payload = {
        "action": "opened",
        "installation": {"id": 12345},
        "repository": {"full_name": repo_name, "owner": {"login": owner_name}},
        "sender": {"login": "external-bob", "type": "User"},
        "pull_request": {
            "number": 25,
            "title": "fix: Handle Safari redirect token",
            "state": "open",
            "draft": False,
            "user": {"login": "external-bob", "type": "User"},
            "html_url": f"https://github.com/{repo_name}/pull/25",
            "created_at": "2026-12-25T10:10:00Z",
        },
    }
    await github_webhook_service._handle_pull_request("opened", ext_pr_payload, background_tasks=None)

    # 4. Bot opens a PR -> must be skipped
    bot_pr_payload = {
        "action": "opened",
        "installation": {"id": 12345},
        "repository": {"full_name": repo_name, "owner": {"login": owner_name}},
        "sender": {"login": "dependabot[bot]", "type": "Bot"},
        "pull_request": {
            "number": 26,
            "title": "chore(deps): bump pytest",
            "state": "open",
            "draft": False,
            "user": {"login": "dependabot[bot]", "type": "Bot"},
            "created_at": "2026-12-25T10:12:00Z",
        },
    }
    await github_webhook_service._handle_pull_request("opened", bot_pr_payload, background_tasks=None)

    events = db.list_incoming_events(repo_full_name=repo_name)
    keys = {e["event_key"] for e in events}
    assert f"issue:{repo_name}#10" in keys
    assert f"pull_request:{repo_name}#25" in keys
    assert f"issue:{repo_name}#11" not in keys
    assert f"pull_request:{repo_name}#26" not in keys


def test_notifications_api_excludes_self_and_persists_dismissal(client, demo_cookies, monkeypatch):
    # Create an isolated non-demo user session and mock GitHub Search response
    user_id = f"user-{uuid.uuid4().hex[:8]}"
    db.upsert_user(
        email=f"{user_id}@example.com",
        name="Aditya Test",
        auth_provider="google",
        is_demo=False,
        user_id=user_id,
    )
    db.save_github_account(
        user_id=user_id,
        github_user_id="99999",
        github_username="Myparadox-creator",
        installation_id="12345",
        authorized_repos=["Myparadox-creator/REGRAVA"],
        access_token="gho_fake_test_token",
    )

    class _FakeResp:
        def __init__(self, status_code, payload):
            self.status_code = status_code
            self._payload = payload

        def json(self):
            return self._payload

    async def _fake_get(self, url, **kwargs):
        if "search/issues" in url:
            return _FakeResp(
                200,
                {
                    "items": [
                        {
                            "number": 88,
                            "title": "External PR: Fix dark mode focus outline",
                            "user": {"login": "contributor-one", "type": "User", "avatar_url": ""},
                            "html_url": "https://github.com/Myparadox-creator/REGRAVA/pull/88",
                            "repository_url": "https://api.github.com/repos/Myparadox-creator/REGRAVA",
                            "created_at": "2026-12-25T11:00:00Z",
                            "body": "Closes #40",
                            "pull_request": {"url": "https://api.github.com/repos/Myparadox-creator/REGRAVA/pulls/88"},
                        },
                        {
                            "number": 89,
                            "title": "Owner Issue: Internal checklist",
                            "user": {"login": "myparadox-creator", "type": "User", "avatar_url": ""},
                            "html_url": "https://github.com/Myparadox-creator/REGRAVA/issues/89",
                            "repository_url": "https://api.github.com/repos/Myparadox-creator/REGRAVA",
                            "created_at": "2026-12-25T11:01:00Z",
                            "body": "Created by owner",
                        },
                        {
                            "number": 90,
                            "title": "External Issue: CSV export fails on empty rows",
                            "user": {"login": "contributor-two", "type": "User", "avatar_url": ""},
                            "html_url": "https://github.com/Myparadox-creator/REGRAVA/issues/90",
                            "repository_url": "https://api.github.com/repos/Myparadox-creator/REGRAVA",
                            "created_at": "2026-12-25T11:02:00Z",
                            "body": "Steps to reproduce...",
                        },
                    ]
                },
            )
        return _FakeResp(200, [])

    async def _fake_repos(self, uid):
        return [{"full_name": "Myparadox-creator/REGRAVA", "owner": "Myparadox-creator"}]

    import httpx
    from app.services.github_service import github_service
    from app.api import notifications as notif_module

    monkeypatch.setattr(httpx.AsyncClient, "get", _fake_get)
    monkeypatch.setattr(github_service, "list_authorized_repositories", _fake_repos.__get__(github_service, type(github_service)))
    app.dependency_overrides[notif_module.get_current_user] = lambda: {
        "id": user_id,
        "email": f"{user_id}@example.com",
        "is_demo": False,
    }
    try:
        res = client.get("/api/notifications/incoming")
        assert res.status_code == 200
        data = res.json()
        keys = [item["notification_key"] for item in data["items"]]
        assert "pull_request:Myparadox-creator/REGRAVA#88" in keys
        assert "issue:Myparadox-creator/REGRAVA#90" in keys
        # Owner-created issue (#89) must NEVER appear ("Except me")
        assert "issue:Myparadox-creator/REGRAVA#89" not in keys

        # Dismiss #90 and confirm it stays hidden
        dis = client.post(
            "/api/notifications/dismiss",
            json={"notification_keys": ["issue:Myparadox-creator/REGRAVA#90"]},
        )
        assert dis.status_code == 200

        res2 = client.get("/api/notifications/incoming")
        assert res2.status_code == 200
        keys2 = [item["notification_key"] for item in res2.json()["items"]]
        assert "issue:Myparadox-creator/REGRAVA#90" not in keys2
        assert "pull_request:Myparadox-creator/REGRAVA#88" in keys2
    finally:
        app.dependency_overrides.clear()
