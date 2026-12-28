"""
GitHub Integration Service for REGRAVA.
Supports real GitHub App API integration (fetching authorized repositories, PRs, and diffs)
along with deterministic local demo repositories for zero-credential exploration.
"""

from typing import Dict, List, Optional, Any, Tuple
from urllib.parse import quote
import httpx
from app.config import settings
from app.db.session_db import db
from app.services.github_app_service import github_app_auth


DEMO_REPOSITORIES = [
    {
        "id": "repo-demo-1",
        "name": "payment-service",
        "full_name": "demo-org/payment-service",
        "owner": "demo-org",
        "description": "Production payment processing and checkout microservice.",
        "is_private": True,
        "default_branch": "main",
        "open_pull_requests_count": 2,
        "updated_at": "2026-10-28T12:00:00Z",
    },
    {
        "id": "repo-demo-2",
        "name": "user-service",
        "full_name": "demo-org/user-service",
        "owner": "demo-org",
        "description": "User identity, profile management, and session API.",
        "is_private": False,
        "default_branch": "main",
        "open_pull_requests_count": 1,
        "updated_at": "2026-10-28T14:30:00Z",
    },
]

DEMO_PULL_REQUESTS: Dict[str, List[Dict[str, Any]]] = {
    "demo-org/payment-service": [
        {
            "number": 42,
            "title": "feat: Add direct checkout endpoint and fast receipt generator",
            "author": "dev-aditya",
            "author_avatar": "https://images.unsplash.com/photo-1535713875002-d1d0cf377fde?w=100&auto=format&fit=crop&q=80",
            "state": "open",
            "base_ref": "main",
            "head_ref": "feature/direct-checkout",
            "created_at": "2026-10-28T10:15:00Z",
            "changed_files_count": 4,
            "additions": 48,
            "deletions": 12,
            "files": [
                {
                    "filename": "backend/routes/payment.py",
                    "status": "modified",
                    "base_content": """
from fastapi import FastAPI, Depends
from pydantic import BaseModel
from ..models import PaymentResponse

app = FastAPI()

@app.get("/api/payments/{payment_id}", response_model=PaymentResponse)
def get_payment(payment_id: int):
    # Safe parameterized lookup
    return PaymentResponse(payment_id=payment_id, amount=99.0, payment_token="tok_12345")
""",
                    "head_content": """
import os
from fastapi import FastAPI
from pydantic import BaseModel
from ..models import PaymentResponse

app = FastAPI()

# Hardcoded payment gateway secret
STRIPE_SECRET_KEY = "sk-live-a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6"

@app.get("/api/payments/{payment_id}", response_model=PaymentResponse)
def get_payment(payment_id: int):
    # Insecure SQL query formatting
    query = f"SELECT * FROM transactions WHERE payment_id = '{payment_id}'"
    return PaymentResponse(payment_id=payment_id, amount=99.0, checkout_id="chk_999")

@app.get("/api/receipts/download")
def download_receipt(filename: str):
    # Potential path traversal
    file_path = f"/var/receipts/{filename}"
    with open(file_path, "r") as f:
        return {"receipt": f.read()}
""",
                },
                {
                    "filename": "backend/models.py",
                    "status": "modified",
                    "base_content": """
from pydantic import BaseModel

class PaymentResponse(BaseModel):
    payment_id: int
    amount: float
    payment_token: str
""",
                    "head_content": """
from pydantic import BaseModel

class PaymentResponse(BaseModel):
    payment_id: int
    amount: float
    checkout_id: str
""",
                },
                {
                    "filename": "frontend/src/Checkout.tsx",
                    "status": "modified",
                    "base_content": """
import React, { useEffect, useState } from "react";

export const Checkout = ({ paymentId }: { paymentId: number }) => {
  const [data, setData] = useState<any>(null);

  useEffect(() => {
    fetch(`/api/payments/${paymentId}`)
      .then((res) => res.json())
      .then((resData) => setData(resData));
  }, [paymentId]);

  if (!data) return <div>Loading...</div>;

  const token = data.payment_token;
  return <div>Payment Token: {token}</div>;
};
""",
                    "head_content": """
import React, { useEffect, useState } from "react";

export const Checkout = ({ paymentId }: { paymentId: number }) => {
  const [data, setData] = useState<any>(null);

  useEffect(() => {
    fetch(`/api/payments/${paymentId}`)
      .then((res) => res.json())
      .then((resData) => setData(resData));
  }, [paymentId]);

  if (!data) return <div>Loading...</div>;

  // Breaking regression: backend removed 'payment_token'
  const token = data.payment_token;
  return (
    <div>
      <div>Payment Token: {token}</div>
      <div dangerouslySetInnerHTML={{ __html: "<p>Receipt Verified</p>" }} />
    </div>
  );
};
""",
                },
            ],
        },
        {
            "number": 43,
            "title": "fix: Harden input validation and sanitize file paths",
            "author": "sarah-sec",
            "author_avatar": "https://images.unsplash.com/photo-1494790108377-be9c29b29330?w=100&auto=format&fit=crop&q=80",
            "state": "open",
            "base_ref": "main",
            "head_ref": "fix/security-hardening",
            "created_at": "2026-10-28T11:45:00Z",
            "changed_files_count": 2,
            "additions": 22,
            "deletions": 8,
            "files": [
                {
                    "filename": "backend/routes/payment.py",
                    "status": "modified",
                    "base_content": "def download(path): open(path)",
                    "head_content": "def download(path): # Confinement check\n  clean_path = Path(path).resolve()\n  if not clean_path.is_relative_to(BASE): raise ValueError('Denied')",
                }
            ],
        },
    ],
    "demo-org/user-service": [
        {
            "number": 108,
            "title": "feat: Allow custom avatar proxy URL in user profiles",
            "author": "marcus-dev",
            "author_avatar": "https://images.unsplash.com/photo-1570295999919-56ceb5ecca61?w=100&auto=format&fit=crop&q=80",
            "state": "open",
            "base_ref": "main",
            "head_ref": "feat/avatar-proxy",
            "created_at": "2026-10-28T09:00:00Z",
            "changed_files_count": 2,
            "additions": 18,
            "deletions": 3,
            "files": [
                {
                    "filename": "backend/routes/avatar.py",
                    "status": "modified",
                    "base_content": """
from fastapi import FastAPI
app = FastAPI()
""",
                    "head_content": """
import httpx
from fastapi import FastAPI

app = FastAPI()

@app.get("/api/users/{user_id}/avatar-proxy")
async def proxy_avatar(user_id: int, avatar_url: str):
    # Potential Server-Side Request Forgery (SSRF)
    async with httpx.AsyncClient() as client:
        res = await client.get(avatar_url)
        return {"avatar_bytes": len(res.content)}
""",
                }
            ],
        }
    ],
}

DEMO_ISSUES: Dict[str, List[Dict[str, Any]]] = {
    "demo-org/payment-service": [
        {
            "number": 101,
            "title": "feat: Add endpoint to download payment receipts",
            "body": "It would be great to have an endpoint like `/api/receipts/download` or `download_receipt` handler that reads receipts and returns them to the caller.",
            "author": "open-contributor-42",
            "author_avatar": "https://images.unsplash.com/photo-1535713875002-d1d0cf377fde?w=100&auto=format&fit=crop&q=80",
            "state": "open",
            "html_url": "https://github.com/demo-org/payment-service/issues/101",
            "created_at": "2026-11-18T14:20:00Z",
            "labels": [{"name": "enhancement", "color": "a2eeef"}],
        },
        {
            "number": 102,
            "title": "bug: NullPointerException in PaymentsLegacyHelper.java line 85",
            "body": "Running customer billing throws a NullPointerException in `src/main/java/com/payments/PaymentsLegacyHelper.java` at line 85 when context is missing.",
            "author": "spam-bot-bot",
            "author_avatar": "https://images.unsplash.com/photo-1570295999919-56ceb5ecca61?w=100&auto=format&fit=crop&q=80",
            "state": "open",
            "html_url": "https://github.com/demo-org/payment-service/issues/102",
            "created_at": "2026-11-18T16:45:00Z",
            "labels": [{"name": "bug", "color": "d73a4a"}],
        },
        {
            "number": 103,
            "title": "security: Path traversal in /api/receipts/download allows arbitrary file read",
            "body": "In `backend/routes/payment.py`, the `download_receipt` function opens `f'/var/receipts/{filename}'` without `os.path.basename` validation, exposing sensitive host files like `/etc/passwd` via `../../` directory traversal.",
            "author": "security-researcher-pro",
            "author_avatar": "https://images.unsplash.com/photo-1494790108377-be9c29b29330?w=100&auto=format&fit=crop&q=80",
            "state": "open",
            "html_url": "https://github.com/demo-org/payment-service/issues/103",
            "created_at": "2026-11-18T18:10:00Z",
            "labels": [{"name": "security", "color": "b60205"}],
        },
        {
            "number": 104,
            "title": "question: How to configure local stripe secret key",
            "body": "Could someone explain where to place STRIPE_SECRET_KEY in the environment file?",
            "author": "newbie-coder",
            "author_avatar": "https://images.unsplash.com/photo-1534528741775-53994a69daeb?w=100&auto=format&fit=crop&q=80",
            "state": "open",
            "html_url": "https://github.com/demo-org/payment-service/issues/104",
            "created_at": "2026-11-18T19:00:00Z",
            "labels": [{"name": "question", "color": "cc317c"}],
        },
    ]
}


class GitHubService:
    MAX_GROUNDING_FILES = 40
    MAX_GROUNDING_FILE_BYTES = 256 * 1024
    GROUNDING_SOURCE_EXTENSIONS = (".py", ".ts", ".tsx", ".js", ".jsx")
    GROUNDING_IGNORED_DIRS = {
        ".git", "build", "coverage", "dist", "node_modules", "vendor",
    }

    def __init__(self):
        self.client_id = settings.GITHUB_CLIENT_ID
        self.client_secret = settings.GITHUB_CLIENT_SECRET

    async def _get_repository_credentials(
        self,
        user_id: Optional[str],
        repo_full_name: str,
        installation_id: Optional[str] = None,
    ) -> Tuple[Optional[str], Optional[str]]:
        """Resolve credentials scoped to this user or this repository installation."""
        token = None
        if user_id:
            if not db.check_repo_access(user_id, repo_full_name):
                raise PermissionError(
                    f"Access denied: You are not authorized to access '{repo_full_name}'."
                )
            account = db.get_github_account(user_id)
            token = account.get("access_token") if account else None
            if token:
                return token, None

            account_installation_id = account.get("installation_id") if account else None
            if account_installation_id in (None, "token-restored", "oauth-app", "pat-token"):
                username = (account or {}).get("github_username") or ""
                account_installation = db.find_installation_for_account(username)
                account_installation_id = (
                    account_installation or {}
                ).get("installation_id")
            installation_id = account_installation_id
        elif not installation_id:
            installation = db.find_installation_for_repo(repo_full_name)
            installation_id = (installation or {}).get("installation_id")

        if installation_id:
            accessible = await github_app_auth.verify_repo_accessible_to_installation(
                str(installation_id), repo_full_name
            )
            if accessible:
                return None, str(installation_id)

        raise PermissionError(
            f"No authorized GitHub credentials are available for '{repo_full_name}'."
        )

    async def get_repository_source_files(
        self,
        user_id: Optional[str],
        repo_full_name: str,
        installation_id: Optional[str] = None,
        referenced_paths: Optional[List[str]] = None,
    ) -> Tuple[Dict[str, str], List[str]]:
        """Fetch bounded source context and the complete recursive repository file paths."""
        token, authorized_installation_id = await self._get_repository_credentials(
            user_id, repo_full_name, installation_id
        )
        api_repo = quote(repo_full_name, safe="/")
        base_url = f"https://api.github.com/repos/{api_repo}"
        headers = {
            "Authorization": f"Bearer {token}" if token else "",
            "Accept": "application/vnd.github+json",
        }

        async with httpx.AsyncClient(timeout=10.0) as client:
            async def get(url: str, accept: str = "application/vnd.github+json") -> httpx.Response:
                if authorized_installation_id:
                    return await github_app_auth.request_with_installation(
                        authorized_installation_id,
                        "GET",
                        url,
                        extra_headers={"Accept": accept},
                        client=client,
                    )
                request_headers = {**headers, "Accept": accept}
                return await client.get(url, headers=request_headers)

            repository_response = await get(base_url)
            if repository_response.status_code in (401, 403, 404):
                raise PermissionError(
                    f"GitHub denied access to repository '{repo_full_name}'."
                )
            if repository_response.status_code != 200:
                raise RuntimeError(
                    f"GitHub repository lookup failed (HTTP {repository_response.status_code})."
                )

            default_branch = repository_response.json().get("default_branch")
            if not isinstance(default_branch, str) or not default_branch:
                raise RuntimeError("GitHub repository metadata did not include a default branch.")

            commit_url = f"{base_url}/commits/{quote(default_branch, safe='')}"
            commit_response = await get(commit_url)
            if commit_response.status_code in (401, 403, 404):
                raise PermissionError(
                    f"GitHub denied access to the default branch of '{repo_full_name}'."
                )
            if commit_response.status_code != 200:
                raise RuntimeError(
                    f"GitHub repository commit lookup failed "
                    f"(HTTP {commit_response.status_code})."
                )

            commit_sha = commit_response.json().get("sha")
            if not commit_sha:
                raise RuntimeError("GitHub default branch commit did not include a SHA.")

            tree_url = (
                f"{base_url}/git/trees/{quote(str(commit_sha), safe='')}"
                "?recursive=1"
            )
            tree_response = await get(tree_url)
            if tree_response.status_code in (401, 403, 404):
                raise PermissionError(
                    f"GitHub denied access to the default branch of '{repo_full_name}'."
                )
            if tree_response.status_code != 200:
                raise RuntimeError(
                    f"GitHub repository tree lookup failed (HTTP {tree_response.status_code})."
                )

            tree_data = tree_response.json()
            if tree_data.get("truncated"):
                raise RuntimeError(
                    f"GitHub returned an incomplete recursive tree for '{repo_full_name}'."
                )
            tree_sha = tree_data.get("sha")
            if not tree_sha:
                raise RuntimeError("GitHub repository tree did not include a SHA.")

            tree = tree_data.get("tree", [])
            repository_paths = [
                item["path"]
                for item in tree
                if item.get("type") == "blob" and isinstance(item.get("path"), str)
            ]
            path_items = {
                item["path"]: item
                for item in tree
                if item.get("type") == "blob" and isinstance(item.get("path"), str)
            }
            source_paths = [
                path for path in repository_paths
                if path.lower().endswith(self.GROUNDING_SOURCE_EXTENSIONS)
                and not any(
                    part.lower() in self.GROUNDING_IGNORED_DIRS
                    for part in path.split("/")
                )
                and ".min." not in path.lower()
                and path_items[path].get("size", 0) <= self.MAX_GROUNDING_FILE_BYTES
            ]

            references = [path.lower().strip("./") for path in (referenced_paths or [])]

            def path_priority(path: str) -> Tuple[int, str]:
                normalized = path.lower()
                for reference in references:
                    if normalized == reference:
                        return 0, normalized
                    if normalized.endswith("/" + reference):
                        return 1, normalized
                    if normalized.rsplit("/", 1)[-1] == reference.rsplit("/", 1)[-1]:
                        return 2, normalized
                return 3, normalized

            source_paths.sort(key=path_priority)
            collected: Dict[str, str] = {}
            content_ref = quote(str(commit_sha), safe="")
            for path in source_paths[: self.MAX_GROUNDING_FILES]:
                encoded_path = quote(path, safe="/")
                content_url = (
                    f"{base_url}/contents/{encoded_path}?ref={content_ref}"
                )
                content_response = await get(
                    content_url, "application/vnd.github.v3.raw"
                )
                if content_response.status_code == 404:
                    continue
                if content_response.status_code in (401, 403):
                    raise PermissionError(
                        f"GitHub denied access to source file '{path}'."
                    )
                if content_response.status_code != 200:
                    raise RuntimeError(
                        f"GitHub source fetch failed for '{path}' "
                        f"(HTTP {content_response.status_code})."
                    )
                if len(content_response.content) <= self.MAX_GROUNDING_FILE_BYTES:
                    collected[path] = content_response.text

        return collected, repository_paths

    async def list_authorized_repositories(self, user_id: str) -> List[Dict[str, Any]]:
        """
        List repositories that the user has explicitly authorized REGRAVA to access.
        Prioritizes:
        1. Live GitHub App installations (fetching real repos via installation token)
        2. Real GitHub API via user OAuth access token
        3. Stored authorized_repos list from session/account (synthesized repository cards)
        4. Fallback to DEMO_REPOSITORIES only if user is demo or has 0 authorized repos.
        """
        user = db.get_user_by_id(user_id) if user_id else None
        is_demo_user = bool(user and user.get("is_demo"))

        account = db.get_github_account(user_id) if user_id else None
        authorized_names = list(account.get("authorized_repos", [])) if account else []

        # 1. Try GitHub App installation
        if account:
            inst_id = account.get("installation_id")
            if not inst_id or inst_id in ("token-restored", "oauth-app", "pat-token"):
                username = account.get("github_username") or ""
                found_inst = db.find_installation_for_account(username)
                if found_inst:
                    inst_id = found_inst.get("installation_id")

            if inst_id and inst_id not in ("token-restored", "oauth-app", "pat-token"):
                try:
                    app_repos = await github_app_auth.get_installation_repositories(inst_id)
                    if app_repos:
                        db.update_authorized_repos(user_id, [r["full_name"] for r in app_repos])
                        return app_repos
                except Exception:
                    pass

        # 2. Try User OAuth access token or global GITHUB_TOKEN
        access_token = (account.get("access_token") if account else None) or (None if is_demo_user else settings.GITHUB_TOKEN)
        if access_token:
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    res = await client.get(
                        "https://api.github.com/user/repos?per_page=100&sort=updated",
                        headers={
                            "Authorization": f"Bearer {access_token}",
                            "Accept": "application/vnd.github.v3+json",
                        },
                    )
                    if res.status_code == 200:
                        repos_data = res.json()
                        matched_repos = []
                        auth_set = set(authorized_names)
                        for r in repos_data:
                            full_name = r.get("full_name", "")
                            if not auth_set or full_name in auth_set or bool(account):
                                matched_repos.append({
                                    "id": str(r["id"]),
                                    "name": r["name"],
                                    "full_name": full_name,
                                    "owner": (r.get("owner") or {}).get("login", ""),
                                    "description": r.get("description") or "No description provided",
                                    "is_private": bool(r.get("private", False)),
                                    "default_branch": r.get("default_branch", "main"),
                                    "open_pull_requests_count": r.get("open_issues_count", 0),
                                    "updated_at": r.get("updated_at", ""),
                                })
                        if matched_repos:
                            return matched_repos
            except Exception:
                pass

        # 3. Fallback to authorized_repos list if present (e.g. token expired, rate limit, or serverless cold restart)
        if authorized_names and not is_demo_user:
            synthesized = []
            for fn in authorized_names:
                if "/" in fn:
                    owner, name = fn.split("/", 1)
                else:
                    owner, name = "unknown", fn
                synthesized.append({
                    "id": f"auth-{fn.replace('/', '-')}",
                    "name": name,
                    "full_name": fn,
                    "owner": owner,
                    "description": "Authorized via REGRAVA GitHub App",
                    "is_private": False,
                    "default_branch": "main",
                    "open_pull_requests_count": 0,
                    "updated_at": "",
                })
            return synthesized

        return DEMO_REPOSITORIES

    async def list_issues(self, user_id: str, repo_full_name: str, state: str = "open") -> List[Dict[str, Any]]:
        """Fetch issues for a repository (excluding pull requests)."""
        if not db.check_repo_access(user_id, repo_full_name):
            if not any(r["full_name"] == repo_full_name for r in DEMO_REPOSITORIES):
                raise PermissionError(f"Access denied: You are not authorized to access '{repo_full_name}'.")

        # Check demo issues
        if repo_full_name in DEMO_ISSUES:
            issues = DEMO_ISSUES[repo_full_name]
            if state != "all":
                return [i for i in issues if i.get("state") == state]
            return issues

        # Real GitHub API
        account = db.get_github_account(user_id)
        access_token = (account.get("access_token") if account else None) or settings.GITHUB_TOKEN
        if access_token:
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    res = await client.get(
                        f"https://api.github.com/repos/{repo_full_name}/issues?state={state}&per_page=50",
                        headers={
                            "Authorization": f"Bearer {access_token}",
                            "Accept": "application/vnd.github.v3+json",
                        },
                    )
                    if res.status_code == 200:
                        issue_list = []
                        for item in res.json():
                            # Exclude pull requests which GitHub includes in issues endpoint
                            if "pull_request" in item:
                                continue
                            issue_list.append({
                                "number": item["number"],
                                "title": item["title"],
                                "body": item.get("body") or "",
                                "author": (item.get("user") or {}).get("login", "unknown"),
                                "author_avatar": (item.get("user") or {}).get("avatar_url", ""),
                                "state": item.get("state", "open"),
                                "html_url": item.get("html_url", f"https://github.com/{repo_full_name}/issues/{item['number']}"),
                                "created_at": item.get("created_at", ""),
                                "labels": [{"name": l.get("name"), "color": l.get("color")} for l in item.get("labels", [])],
                            })
                        return issue_list
            except Exception:
                pass

        return []

    async def get_issue(
        self,
        user_id: Optional[str],
        repo_full_name: str,
        issue_number: int,
        installation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Fetch a specific issue by number."""
        if repo_full_name in DEMO_ISSUES:
            for item in DEMO_ISSUES[repo_full_name]:
                if item["number"] == issue_number:
                    return item

        # Real GitHub API
        token, authorized_installation_id = await self._get_repository_credentials(
            user_id, repo_full_name, installation_id
        )
        url = (
            f"https://api.github.com/repos/{quote(repo_full_name, safe='/')}"
            f"/issues/{issue_number}"
        )
        async with httpx.AsyncClient(timeout=10.0) as client:
            if authorized_installation_id:
                res = await github_app_auth.request_with_installation(
                    authorized_installation_id, "GET", url, client=client
                )
            else:
                res = await client.get(
                    url,
                    headers={
                        "Authorization": f"Bearer {token}",
                        "Accept": "application/vnd.github.v3+json",
                    },
                )
            if res.status_code in (401, 403, 404):
                raise PermissionError(
                    f"GitHub denied access to issue #{issue_number} in '{repo_full_name}'."
                )
            if res.status_code == 200:
                item = res.json()
                return {
                    "number": item["number"],
                    "title": item["title"],
                    "body": item.get("body") or "",
                    "author": (item.get("user") or {}).get("login", "unknown"),
                    "author_avatar": (item.get("user") or {}).get("avatar_url", ""),
                    "state": item.get("state", "open"),
                    "html_url": item.get("html_url", f"https://github.com/{repo_full_name}/issues/{issue_number}"),
                    "created_at": item.get("created_at", ""),
                    "labels": [{"name": l.get("name"), "color": l.get("color")} for l in item.get("labels", [])],
                }
            raise RuntimeError(f"GitHub issue lookup failed (HTTP {res.status_code}).")

        raise FileNotFoundError(f"Issue #{issue_number} not found in {repo_full_name}.")

    async def list_pull_requests(self, user_id: str, repo_full_name: str) -> List[Dict[str, Any]]:
        """Fetch open pull requests for a repository."""
        # 1. Check if authorized
        if not db.check_repo_access(user_id, repo_full_name):
            # If repo is in demo list, permit
            if not any(r["full_name"] == repo_full_name for r in DEMO_REPOSITORIES):
                raise PermissionError(f"Access denied: You are not authorized to access '{repo_full_name}'.")

        # 2. Check demo data first
        if repo_full_name in DEMO_PULL_REQUESTS:
            return DEMO_PULL_REQUESTS[repo_full_name]

        # 3. Real GitHub API
        account = db.get_github_account(user_id)
        access_token = (account.get("access_token") if account else None) or settings.GITHUB_TOKEN
        if access_token:
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    res = await client.get(
                        f"https://api.github.com/repos/{repo_full_name}/pulls?state=open&per_page=30",
                        headers={
                            "Authorization": f"Bearer {access_token}",
                            "Accept": "application/vnd.github.v3+json",
                        },
                    )
                    if res.status_code == 200:
                        pr_list = []
                        for p in res.json():
                            pr_list.append({
                                "number": p["number"],
                                "title": p["title"],
                                "author": p["user"]["login"],
                                "author_avatar": p["user"]["avatar_url"],
                                "state": p["state"],
                                "base_ref": p["base"]["ref"],
                                "head_ref": p["head"]["ref"],
                                "created_at": p["created_at"],
                                "changed_files_count": 0,
                                "additions": 0,
                                "deletions": 0,
                            })
                        return pr_list
            except Exception:
                pass

        return []

    async def get_pull_request_files(
        self, user_id: str, repo_full_name: str, pr_number: int
    ) -> Dict[str, Any]:
        """Fetch pull request metadata and files with base & head content."""
        if not db.check_repo_access(user_id, repo_full_name):
            if not any(r["full_name"] == repo_full_name for r in DEMO_REPOSITORIES):
                raise PermissionError(f"Access denied: You are not authorized to inspect '{repo_full_name}'.")

        # Check demo repo PRs
        if repo_full_name in DEMO_PULL_REQUESTS:
            prs = DEMO_PULL_REQUESTS[repo_full_name]
            for p in prs:
                if p["number"] == pr_number:
                    return p

        # Real GitHub API
        account = db.get_github_account(user_id)
        access_token = (account.get("access_token") if account else None) or settings.GITHUB_TOKEN
        if access_token:
            async with httpx.AsyncClient(timeout=15.0) as client:
                pr_res = await client.get(
                    f"https://api.github.com/repos/{repo_full_name}/pulls/{pr_number}",
                    headers={"Authorization": f"Bearer {access_token}", "Accept": "application/vnd.github.v3+json"},
                )
                if pr_res.status_code != 200:
                    raise FileNotFoundError(f"Pull request #{pr_number} not found on GitHub.")

                pr_data = pr_res.json()
                base_sha = pr_data.get("base", {}).get("sha", "")
                head_sha = pr_data.get("head", {}).get("sha", "")
                files_res = await client.get(
                    f"https://api.github.com/repos/{repo_full_name}/pulls/{pr_number}/files",
                    headers={"Authorization": f"Bearer {access_token}", "Accept": "application/vnd.github.v3+json"},
                )
                files_data = files_res.json() if files_res.status_code == 200 else []

                parsed_files = []
                for f in files_data:
                    head_content = ""
                    if head_sha and f.get("status") != "removed":
                        try:
                            head_res = await client.get(
                                f"https://api.github.com/repos/{repo_full_name}/contents/{f['filename']}?ref={head_sha}",
                                headers={
                                    "Authorization": f"Bearer {access_token}",
                                    "Accept": "application/vnd.github.v3.raw",
                                },
                            )
                            if head_res.status_code == 200:
                                head_content = head_res.text
                        except Exception:
                            pass

                    if not head_content and f.get("raw_url"):
                        try:
                            raw_res = await client.get(f["raw_url"])
                            if raw_res.status_code == 200:
                                head_content = raw_res.text
                        except Exception:
                            pass

                    base_content = ""
                    if base_sha and f.get("status") in ("modified", "removed"):
                        try:
                            base_res = await client.get(
                                f"https://api.github.com/repos/{repo_full_name}/contents/{f['filename']}?ref={base_sha}",
                                headers={
                                    "Authorization": f"Bearer {access_token}",
                                    "Accept": "application/vnd.github.v3.raw",
                                },
                            )
                            if base_res.status_code == 200:
                                base_content = base_res.text
                        except Exception:
                            pass

                    parsed_files.append({
                        "filename": f["filename"],
                        "status": f["status"],
                        "base_content": base_content,
                        "head_content": head_content,
                        "patch": f.get("patch", ""),
                    })

                return {
                    "number": pr_number,
                    "title": pr_data["title"],
                    "author": pr_data["user"]["login"],
                    "author_avatar": pr_data["user"]["avatar_url"],
                    "state": pr_data["state"],
                    "base_ref": pr_data["base"]["ref"],
                    "head_ref": pr_data["head"]["ref"],
            "head_sha": pr_data["head"]["sha"],
                    "created_at": pr_data["created_at"],
                    "changed_files_count": len(parsed_files),
                    "additions": pr_data.get("additions", 0),
                    "deletions": pr_data.get("deletions", 0),
                    "files": parsed_files,
                }

        raise FileNotFoundError(f"PR #{pr_number} not found.")

    async def get_repository_frontend_files(
        self, user_id: str, repo_full_name: str, head_sha: Optional[str] = None
    ) -> Dict[str, str]:
        """Fetch repository frontend consumer files for cross-boundary contract validation."""
        # Check local demo/reference fixtures
        if "payment" in repo_full_name.lower():
            payment_view = settings.PROJECT_ROOT / "services" / "payments" / "PaymentView.tsx"
            if payment_view.exists():
                try:
                    return {"services/payments/PaymentView.tsx": payment_view.read_text(encoding="utf-8")}
                except Exception:
                    pass

        # Real GitHub API lookup
        account = db.get_github_account(user_id)
        access_token = (account.get("access_token") if account else None) or settings.GITHUB_TOKEN
        if access_token and head_sha:
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    tree_res = await client.get(
                        f"https://api.github.com/repos/{repo_full_name}/git/trees/{head_sha}?recursive=1",
                        headers={"Authorization": f"Bearer {access_token}", "Accept": "application/vnd.github.v3+json"},
                    )
                    if tree_res.status_code == 200:
                        tree_data = tree_res.json().get("tree", [])
                        ts_paths = [
                            item["path"]
                            for item in tree_data
                            if item.get("type") == "blob"
                            and item.get("path", "").endswith((".ts", ".tsx", ".js", ".jsx"))
                            and not any(x in item.get("path", "") for x in ["node_modules", "dist", ".min."])
                        ][:15]

                        collected = {}
                        for path in ts_paths:
                            content_res = await client.get(
                                f"https://api.github.com/repos/{repo_full_name}/contents/{path}?ref={head_sha}",
                                headers={"Authorization": f"Bearer {access_token}", "Accept": "application/vnd.github.v3.raw"},
                            )
                            if content_res.status_code == 200:
                                collected[path] = content_res.text
                        if collected:
                            return collected
            except Exception:
                pass

        return {}


github_service = GitHubService()
