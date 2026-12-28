"""
Automated Test Suite for REGRAVA Issue Sentinel.
Verifies:
1. Claim and context extraction from issue title and body.
2. Grounding against codebase AST:
   - ALREADY_IMPLEMENTED: Endpoint / function already exists in code.
   - NON_EXISTENT_CONTEXT: Issue references files / tech that do not exist (hallucinated / spam).
   - VALID_OPEN_ISSUE: Genuine security finding or unaddressed bug.
   - NEEDS_MORE_INFO: Underspecified questions or vague text.
3. Action execution and automated issue closing.
4. Issue reopening via maintainer override.
5. REST API endpoints (/api/repos/{owner}/{repo}/issues, triage, stats, settings).
6. Webhook triggers for issues.opened and issue_comment @regrava reopen.
"""

import uuid
import pytest
import httpx
from fastapi.testclient import TestClient
from app.main import app
from app.db.session_db import db
from app.services.github_service import DEMO_ISSUES, github_service
from app.services.issue_verifier_service import issue_verifier_service
from app.services.issue_action_service import issue_action_service
from app.services.github_webhook_service import github_webhook_service
from app.services.github_app_service import github_app_auth
import app.services.github_service as github_service_module


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def auth_headers(client):
    """Authenticate via demo-login to acquire a valid session cookie."""
    res = client.post("/api/auth/demo-login")
    assert res.status_code == 200
    return res.cookies


def test_1_extract_claims():
    title = "feat: Add endpoint to download payment receipts"
    body = "Please add an endpoint `/api/receipts/download` or `download_receipt` in `backend/routes/payment.py`."
    claims = issue_verifier_service.extract_claims(title, body)

    assert "backend/routes/payment.py" in claims["files"]
    assert "/api/receipts/download" in claims["routes"]
    assert "download_receipt" in claims["symbols"]
    assert claims["is_feature"] is True
    assert claims["is_security"] is False


@pytest.mark.asyncio
async def test_2_detect_already_implemented_issue():
    issue = {
        "number": 101,
        "title": "feat: Add endpoint to download payment receipts",
        "body": "It would be great to have an endpoint like `/api/receipts/download` or `download_receipt` handler that reads receipts.",
        "author": "open-contributor-42",
    }
    triage = await issue_verifier_service.verify_issue("demo-org/payment-service", issue)

    assert triage["classification"] == "ALREADY_IMPLEMENTED"
    assert triage["confidence"] == "HIGH"
    assert triage["auto_close_eligible"] is True
    assert len(triage["evidence"]) >= 1
    assert triage["evidence"][0]["file_path"] == "backend/routes/payment.py"
    assert triage["evidence"][0]["line_start"] > 0
    assert "download_receipt" in triage["evidence"][0]["code_snippet"]


@pytest.mark.asyncio
async def test_3_detect_non_existent_context_issue():
    issue = {
        "number": 102,
        "title": "bug: NullPointerException in PaymentsLegacyHelper.java line 85",
        "body": "Running customer billing throws a NullPointerException in `src/main/java/com/payments/PaymentsLegacyHelper.java` at line 85.",
        "author": "spam-bot-bot",
    }
    triage = await issue_verifier_service.verify_issue("demo-org/payment-service", issue)

    assert triage["classification"] == "NON_EXISTENT_CONTEXT"
    assert triage["confidence"] == "HIGH"
    assert triage["auto_close_eligible"] is True
    assert len(triage["evidence"]) >= 1
    assert "PaymentsLegacyHelper.java" in triage["evidence"][0]["referenced_files"][0]


@pytest.mark.asyncio
async def test_4_detect_valid_open_security_issue():
    issue = {
        "number": 103,
        "title": "security: Path traversal in /api/receipts/download allows arbitrary file read",
        "body": "In `backend/routes/payment.py`, the `download_receipt` function opens `f'/var/receipts/{filename}'` without validation.",
        "author": "security-researcher-pro",
    }
    triage = await issue_verifier_service.verify_issue("demo-org/payment-service", issue)

    assert triage["classification"] == "VALID_OPEN_ISSUE"
    assert triage["confidence"] == "HIGH"
    assert triage["auto_close_eligible"] is False
    assert len(triage["evidence"]) >= 1
    assert "Path Traversal" in triage["evidence"][0]["vulnerability_type"]


@pytest.mark.asyncio
async def test_5_detect_needs_more_info():
    issue = {
        "number": 104,
        "title": "question: How to configure",
        "body": "Could someone explain?",
        "author": "newbie-coder",
    }
    triage = await issue_verifier_service.verify_issue("demo-org/payment-service", issue)

    assert triage["classification"] == "NEEDS_MORE_INFO"
    assert triage["auto_close_eligible"] is False


@pytest.mark.asyncio
async def test_6_execute_triage_and_auto_close():
    # Reset issue 101 state
    for item in DEMO_ISSUES["demo-org/payment-service"]:
        if item["number"] == 101:
            item["state"] = "open"

    res = await issue_action_service.execute_triage(
        repo_full_name="demo-org/payment-service",
        issue_number=101,
        auto_close_override=True,
    )

    assert res["classification"] == "ALREADY_IMPLEMENTED"
    assert res["action_taken"] == "CLOSED"
    assert res["github_comment_id"] is not None
    assert "REGRAVA Issue Sentinel Analysis" in res["comment_body"]

    # Verify state updated in demo repo
    for item in DEMO_ISSUES["demo-org/payment-service"]:
        if item["number"] == 101:
            assert item["state"] == "closed"

    # Verify stored in DB
    record = db.get_issue_triage("demo-org/payment-service", 101)
    assert record is not None
    assert record["classification"] == "ALREADY_IMPLEMENTED"
    assert record["action_taken"] == "CLOSED"


@pytest.mark.asyncio
async def test_7_reopen_issue_workflow():
    reopen_res = await issue_action_service.reopen_issue(
        repo_full_name="demo-org/payment-service",
        issue_number=101,
        reopened_by="maintainer_alice",
    )
    assert reopen_res["status"] == "reopened"

    # Check demo state is now open
    for item in DEMO_ISSUES["demo-org/payment-service"]:
        if item["number"] == 101:
            assert item["state"] == "open"

    record = db.get_issue_triage("demo-org/payment-service", 101)
    assert record["action_taken"] == "REOPENED"


def test_8_issues_api_endpoints(client, auth_headers):
    # 1. List issues
    res = client.get("/api/repos/demo-org/payment-service/issues", cookies=auth_headers)
    assert res.status_code == 200
    issues = res.json()
    assert len(issues) >= 4
    assert any(i["number"] == 101 for i in issues)

    # 2. Get single issue
    res = client.get("/api/repos/demo-org/payment-service/issues/101", cookies=auth_headers)
    assert res.status_code == 200
    assert res.json()["number"] == 101

    # 3. Trigger triage via API
    res = client.post(
        "/api/repos/demo-org/payment-service/issues/102/triage",
        json={"auto_close": True, "dry_run": False},
        cookies=auth_headers,
    )
    assert res.status_code == 200
    triage_data = res.json()
    assert triage_data["classification"] == "NON_EXISTENT_CONTEXT"
    assert triage_data["action_taken"] == "CLOSED"

    # 4. Get stats
    res = client.get("/api/issues/stats", cookies=auth_headers)
    assert res.status_code == 200
    stats = res.json()
    assert stats["total_triaged"] >= 1
    assert stats["hours_saved"] >= 0.7

    # 5. Get and update repo settings
    res = client.get("/api/repos/demo-org/payment-service/issues/settings", cookies=auth_headers)
    assert res.status_code == 200
    settings_data = res.json()
    assert "enabled" in settings_data

    res = client.post(
        "/api/repos/demo-org/payment-service/issues/settings",
        json={"enabled": True, "auto_close": True, "mode": "comment_and_close"},
        cookies=auth_headers,
    )
    assert res.status_code == 200
    assert res.json()["auto_close"] is True


@pytest.mark.asyncio
async def test_9_webhook_issues_opened_triggers_triage():
    payload = {
        "action": "opened",
        "repository": {"full_name": "demo-org/payment-service"},
        "issue": {"number": 101, "title": "feat: Add endpoint to download payment receipts"},
    }
    res = await github_webhook_service.process_event(
        event_type="issues",
        delivery_id=f"deliv-test-issue-opened-{uuid.uuid4()}",
        payload=payload,
        run_sync=True,
    )
    assert res["status"] == "issue_triaged"
    assert res["issue_number"] == 101


@pytest.mark.asyncio
async def test_10_webhook_issue_comment_reopen():
    payload = {
        "action": "created",
        "repository": {"full_name": "demo-org/payment-service"},
        "issue": {"number": 102},  # not a PR
        "comment": {"body": "@regrava reopen please this was a mistake", "user": {"login": "senior-eng"}},
    }
    res = await github_webhook_service.process_event(
        event_type="issue_comment",
        delivery_id=f"deliv-test-issue-reopen-{uuid.uuid4()}",
        payload=payload,
        run_sync=True,
    )
    assert res["status"] == "issue_reopened"
    assert res["issue_number"] == 102


def _mock_github_http(monkeypatch, handler):
    real_async_client = httpx.AsyncClient
    transport = httpx.MockTransport(handler)

    def client_factory(*args, **kwargs):
        return real_async_client(*args, transport=transport, **kwargs)

    monkeypatch.setattr(github_service_module.httpx, "AsyncClient", client_factory)


def _tree_response():
    return {
        "sha": "tree-sha-456",
        "truncated": False,
        "tree": [
            {"path": "src/backend/routes/widgets.py", "type": "blob", "size": 200},
            {"path": "src/frontend/WidgetList.tsx", "type": "blob", "size": 100},
            {"path": "src/frontend/widgets.ts", "type": "blob", "size": 50},
            {"path": "src/frontend/widgets.js", "type": "blob", "size": 50},
            {"path": "src/frontend/widgets.jsx", "type": "blob", "size": 50},
            {"path": "docs/reference.md", "type": "blob", "size": 40},
            {"path": "node_modules/pkg/index.js", "type": "blob", "size": 50},
            {"path": "dist/generated.py", "type": "blob", "size": 50},
        ],
    }


def _issue_source_handler(request):
    if request.url.path == "/repos/acme/widgets":
        return httpx.Response(200, json={"default_branch": "release/2026"})
    if "/commits/" in request.url.path:
        return httpx.Response(200, json={"sha": "commit-sha-123"})
    if "/git/trees/" in request.url.path:
        assert request.url.params.get("recursive") == "1"
        assert request.url.path.endswith("/commit-sha-123")
        return httpx.Response(200, json=_tree_response())
    if "/contents/" in request.url.path:
        assert request.url.params.get("ref") == "commit-sha-123"
        if request.url.path.endswith("widgets.py"):
            return httpx.Response(
                200,
                text=(
                    'from fastapi import APIRouter\n'
                    'router = APIRouter()\n'
                    '@router.get("/api/widgets")\n'
                    'def list_widgets():\n'
                    '    return []\n'
                ),
            )
        if request.url.path.endswith("WidgetList.tsx"):
            return httpx.Response(200, text="export const WidgetList = () => null;")
        return httpx.Response(200, text="export const helper = () => null;")
    return httpx.Response(404)


@pytest.mark.asyncio
async def test_live_repository_tree_grounds_implemented_route(monkeypatch):
    requests = []

    def handler(request):
        requests.append(request)
        assert request.headers.get("Authorization") == "Bearer dashboard-token"
        return _issue_source_handler(request)

    _mock_github_http(monkeypatch, handler)
    monkeypatch.setattr(db, "check_repo_access", lambda user_id, repo: True)
    monkeypatch.setattr(
        db,
        "get_github_account",
        lambda user_id: {"access_token": "dashboard-token", "authorized_repos": ["acme/widgets"]},
    )

    triage = await issue_verifier_service.verify_issue(
        "acme/widgets",
        {
            "title": "feat: Add the /api/widgets endpoint",
            "body": "Please add an endpoint for listing all widgets.",
        },
        user_id="dashboard-user",
    )

    assert triage["classification"] == "ALREADY_IMPLEMENTED"
    assert triage["evidence"][0]["file_path"] == "src/backend/routes/widgets.py"
    assert any("/commits/release%2F2026" in str(req.url) for req in requests)
    assert any("/git/trees/commit-sha-123?recursive=1" in str(req.url) for req in requests)
    assert not any("/contents/" in str(req.url) and "tree-sha-456" in str(req.url) for req in requests)
    assert any("/contents/src/frontend/widgets.ts" in str(req.url) for req in requests)
    assert any("/contents/src/frontend/widgets.js" in str(req.url) for req in requests)
    assert any("/contents/src/frontend/widgets.jsx" in str(req.url) for req in requests)
    assert not any("node_modules" in str(req.url) or "/dist/" in str(req.url) for req in requests)


@pytest.mark.asyncio
async def test_live_repository_tree_grounds_implemented_typescript_symbol(monkeypatch):
    _mock_github_http(monkeypatch, _issue_source_handler)
    monkeypatch.setattr(db, "check_repo_access", lambda user_id, repo: True)
    monkeypatch.setattr(
        db,
        "get_github_account",
        lambda user_id: {"access_token": "dashboard-token", "authorized_repos": ["acme/widgets"]},
    )

    triage = await issue_verifier_service.verify_issue(
        "acme/widgets",
        {
            "title": "feat: Add the WidgetList component",
            "body": "Please add the WidgetList component for browsing available widgets.",
        },
        user_id="dashboard-user",
    )

    assert triage["classification"] == "ALREADY_IMPLEMENTED"
    assert triage["evidence"][0]["file_path"] == "src/frontend/WidgetList.tsx"
    assert triage["evidence"][0]["target"] == "WidgetList"


@pytest.mark.asyncio
async def test_live_repository_uses_complete_tree_for_missing_context(monkeypatch):
    _mock_github_http(monkeypatch, _issue_source_handler)
    monkeypatch.setattr(db, "check_repo_access", lambda user_id, repo: True)
    monkeypatch.setattr(
        db,
        "get_github_account",
        lambda user_id: {"access_token": "dashboard-token", "authorized_repos": ["acme/widgets"]},
    )

    triage = await issue_verifier_service.verify_issue(
        "acme/widgets",
        {
            "title": "bug: Missing LegacyWidgetRepository.py implementation",
            "body": "The missing LegacyWidgetRepository.py prevents widget loading and causes a runtime failure.",
        },
        user_id="dashboard-user",
    )

    assert triage["classification"] == "NON_EXISTENT_CONTEXT"
    assert "src/frontend/WidgetList.tsx" in triage["evidence"][0]["existing_repository_files"]
    assert "docs/reference.md" in triage["evidence"][0]["existing_repository_files"]


@pytest.mark.asyncio
async def test_webhook_issue_triage_uses_installation_credentials(monkeypatch):
    calls = []
    issue_number = 700 + uuid.uuid4().int % 10000

    async def verify_installation(installation_id, repo_full_name, client=None):
        assert repo_full_name == "acme/widgets"
        return installation_id == "42"

    async def installation_request(
        installation_id, method, url, json_body=None, extra_headers=None, client=None, **kwargs
    ):
        calls.append((installation_id, method, url))
        if url.endswith("/issues/" + str(issue_number)) and method == "GET":
            return httpx.Response(
                200,
                json={
                    "number": issue_number,
                    "title": "feat: Add the /api/widgets endpoint",
                    "body": "Please add an endpoint for listing all widgets.",
                    "user": {"login": "contributor"},
                    "state": "open",
                },
            )
        if url.endswith("/repos/acme/widgets") and method == "GET":
            return httpx.Response(200, json={"default_branch": "main"})
        if "/commits/" in url and method == "GET":
            return httpx.Response(200, json={"sha": "commit-sha-123"})
        if "/git/trees/" in url and method == "GET":
            return httpx.Response(200, json=_tree_response())
        if "/contents/" in url and method == "GET":
            return httpx.Response(
                200,
                text='@router.get("/api/widgets")\ndef list_widgets():\n    return []\n',
            )
        if method == "POST":
            return httpx.Response(201, json={"id": 12345})
        if method == "PATCH":
            return httpx.Response(200, json={"state": "closed"})
        return httpx.Response(404)

    monkeypatch.setattr(github_app_auth, "verify_repo_accessible_to_installation", verify_installation)
    monkeypatch.setattr(github_app_auth, "request_with_installation", installation_request)
    monkeypatch.setattr(db, "get_user_id_for_repo", lambda repo: None)
    monkeypatch.setattr(db, "get_issue_sentinel_settings", lambda repo: {"enabled": True, "auto_close": True})

    result = await github_webhook_service.process_event(
        event_type="issues",
        delivery_id=f"deliv-live-issue-{uuid.uuid4()}",
        payload={
            "action": "opened",
            "installation": {"id": 42},
            "repository": {"full_name": "acme/widgets"},
            "issue": {"number": issue_number},
        },
        run_sync=True,
    )

    assert result["status"] == "issue_triaged"
    assert result["result"]["classification"] == "ALREADY_IMPLEMENTED"
    assert calls
    assert all(call[0] == "42" for call in calls)
    assert any("/commits/main" in call[2] for call in calls)
    assert any("/git/trees/commit-sha-123?recursive=1" in call[2] for call in calls)
    assert any("/contents/src/backend/routes/widgets.py" in call[2] for call in calls)


@pytest.mark.asyncio
async def test_live_grounding_rejects_unauthorized_dashboard_repository(monkeypatch):
    def unexpected_request(request):
        pytest.fail(f"Unauthorized request was sent to GitHub: {request.url}")

    _mock_github_http(monkeypatch, unexpected_request)
    monkeypatch.setattr(db, "check_repo_access", lambda user_id, repo: False)
    monkeypatch.setattr(
        db,
        "get_github_account",
        lambda user_id: {"access_token": "unrelated-account-token"},
    )
    monkeypatch.setattr(
        github_service_module.settings,
        "GITHUB_TOKEN",
        "unrelated-global-token",
    )

    with pytest.raises(PermissionError, match="not authorized"):
        await github_service.get_repository_source_files(
            "dashboard-user", "acme/widgets"
        )


@pytest.mark.asyncio
async def test_live_grounding_respects_source_file_count_and_size_limits(monkeypatch):
    content_requests = []

    def handler(request):
        if request.url.path == "/repos/acme/widgets":
            return httpx.Response(200, json={"default_branch": "main"})
        if "/commits/" in request.url.path:
            return httpx.Response(200, json={"sha": "commit-sha-123"})
        if "/git/trees/" in request.url.path:
            tree = [
                {"path": f"src/file-{index:02}.py", "type": "blob", "size": 20}
                for index in range(github_service.MAX_GROUNDING_FILES + 1)
            ]
            tree.append({"path": "src/oversized.py", "type": "blob", "size": github_service.MAX_GROUNDING_FILE_BYTES + 1})
            return httpx.Response(
                200,
                json={"sha": "tree-sha-456", "truncated": False, "tree": tree},
            )
        if "/contents/" in request.url.path:
            content_requests.append(request.url.path)
            return httpx.Response(200, text="def helper():\n    return None\n")
        return httpx.Response(404)

    _mock_github_http(monkeypatch, handler)
    monkeypatch.setattr(db, "check_repo_access", lambda user_id, repo: True)
    monkeypatch.setattr(db, "get_github_account", lambda user_id: {"access_token": "dashboard-token"})

    files, paths = await github_service.get_repository_source_files(
        "dashboard-user", "acme/widgets"
    )

    assert len(content_requests) == github_service.MAX_GROUNDING_FILES
    assert len(files) == github_service.MAX_GROUNDING_FILES
    assert "src/oversized.py" in paths
    assert not any(path.endswith("oversized.py") for path in content_requests)
