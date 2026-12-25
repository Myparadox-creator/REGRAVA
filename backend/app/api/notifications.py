"""
Incoming external Issue & Pull Request notifications for the REGRAVA Dashboard.

Aggregates newly opened issues and pull requests authored by external
contributors (excluding the signed-in owner and bots) using persisted GitHub
webhook events plus single-request GitHub Search / authorized-repo polling.
"""

from __future__ import annotations

import asyncio
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import httpx
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.config import settings
from app.db.session_db import db
from app.services.auth_service import get_current_user
from app.services.github_app_service import github_app_auth
from app.services.github_service import DEMO_ISSUES, DEMO_PULL_REQUESTS, github_service

router = APIRouter(tags=["Notifications"])

# Short 30s TTL cache per (user_id, github_username, repo_filter) to prevent rate-limit bursts
_LIVE_CACHE: Dict[Tuple[str, str, str], Tuple[float, List[Dict[str, Any]], str]] = {}
_CACHE_TTL_SECONDS = 30.0


def clear_notifications_cache() -> None:
    """Clear in-memory GitHub notification poll cache (primarily for tests)."""
    _LIVE_CACHE.clear()


class IncomingNotificationItem(BaseModel):
    notification_key: str
    event_type: str  # "issue" | "pull_request"
    repo_full_name: str
    number: int
    title: str
    author_login: str
    author_avatar_url: str = ""
    html_url: str
    created_at: str
    body_preview: str = ""
    source: str = "github_search"
    dismissed: bool = False


class IncomingNotificationsResponse(BaseModel):
    items: List[IncomingNotificationItem]
    unread_count: int
    github_username: Optional[str] = None
    checked_at: str
    source_status: str = "live"


class DismissNotificationsRequest(BaseModel):
    notification_keys: List[str] = Field(default_factory=list, max_length=100)
    notification_key: Optional[str] = None


def _is_excluded_author(author_login: str, author_type: str, exclude_username: str) -> bool:
    """Exclude self-authored items ('Except me') and automated bot accounts."""
    clean_login = (author_login or "").strip()
    if not clean_login:
        return True
    lower_login = clean_login.lower()
    if (author_type or "").strip().lower() == "bot" or lower_login.endswith("[bot]"):
        return True
    if exclude_username and lower_login == exclude_username.strip().lower():
        return True
    return False


def _repo_from_api_url(repository_url: str) -> str:
    if not repository_url:
        return ""
    parts = [p for p in repository_url.rstrip("/").split("/") if p]
    if len(parts) >= 2:
        return f"{parts[-2]}/{parts[-1]}"
    return ""


def _normalize_github_item(
    item: Dict[str, Any],
    repo_full_name: Optional[str],
    exclude_username: str,
    source: str,
) -> Optional[Dict[str, Any]]:
    user_obj = item.get("user") or {}
    author_login = str(user_obj.get("login") or item.get("author") or "").strip()
    author_type = str(user_obj.get("type") or "")
    if _is_excluded_author(author_login, author_type, exclude_username):
        return None

    resolved_repo = (repo_full_name or _repo_from_api_url(str(item.get("repository_url") or ""))).strip()
    number = item.get("number")
    if not resolved_repo or not number:
        return None

    is_pr = bool(item.get("pull_request"))
    event_type = "pull_request" if is_pr else "issue"
    notification_key = f"{event_type}:{resolved_repo}#{int(number)}"
    default_kind = "pull" if is_pr else "issues"

    return {
        "notification_key": notification_key,
        "event_type": event_type,
        "repo_full_name": resolved_repo,
        "number": int(number),
        "title": str(item.get("title") or f"#{number}"),
        "author_login": author_login,
        "author_avatar_url": str(user_obj.get("avatar_url") or item.get("author_avatar") or ""),
        "html_url": str(item.get("html_url") or f"https://github.com/{resolved_repo}/{default_kind}/{int(number)}"),
        "created_at": str(item.get("created_at") or ""),
        "body_preview": str(item.get("body") or "")[:180],
        "source": source,
    }


async def _resolve_github_token(user_id: str, is_demo: bool, account: Optional[Dict[str, Any]]) -> Optional[str]:
    if is_demo:
        return None
    if account and account.get("access_token"):
        return str(account["access_token"])
    inst_id = (account or {}).get("installation_id")
    if inst_id and inst_id not in ("token-restored", "oauth-app", "pat-token"):
        try:
            tok = await github_app_auth.get_installation_token(str(inst_id))
            if tok:
                return tok
        except Exception:
            pass
    return settings.GITHUB_TOKEN or None


async def _fetch_live_github_items(
    user_id: str,
    is_demo: bool,
    my_username: str,
    repo_filter: Optional[str],
    limit: int,
) -> Tuple[List[Dict[str, Any]], str]:
    account = db.get_github_account(user_id) if user_id else None
    token = await _resolve_github_token(user_id, is_demo, account)

    if is_demo or not token:
        if is_demo:
            demo_items: List[Dict[str, Any]] = []
            for repo_name, issues in DEMO_ISSUES.items():
                if repo_filter and repo_name.lower() != repo_filter.lower():
                    continue
                for issue in issues:
                    if str(issue.get("state", "open")).lower() != "open":
                        continue
                    author = str(issue.get("author") or "")
                    if _is_excluded_author(author, "", my_username):
                        continue
                    demo_items.append(
                        {
                            "notification_key": f"issue:{repo_name}#{int(issue['number'])}",
                            "event_type": "issue",
                            "repo_full_name": repo_name,
                            "number": int(issue["number"]),
                            "title": str(issue.get("title") or ""),
                            "author_login": author,
                            "author_avatar_url": str(issue.get("author_avatar") or ""),
                            "html_url": str(issue.get("html_url") or f"https://github.com/{repo_name}/issues/{issue['number']}"),
                            "created_at": str(issue.get("created_at") or ""),
                            "body_preview": str(issue.get("body") or "")[:180],
                            "source": "demo",
                        }
                    )
            for repo_name, prs in DEMO_PULL_REQUESTS.items():
                if repo_filter and repo_name.lower() != repo_filter.lower():
                    continue
                for pr in prs:
                    if str(pr.get("state", "open")).lower() != "open":
                        continue
                    author = str(pr.get("author") or "")
                    if _is_excluded_author(author, "", my_username):
                        continue
                    demo_items.append(
                        {
                            "notification_key": f"pull_request:{repo_name}#{int(pr['number'])}",
                            "event_type": "pull_request",
                            "repo_full_name": repo_name,
                            "number": int(pr["number"]),
                            "title": str(pr.get("title") or ""),
                            "author_login": author,
                            "author_avatar_url": str(pr.get("author_avatar") or ""),
                            "html_url": f"https://github.com/{repo_name}/pull/{pr['number']}",
                            "created_at": str(pr.get("created_at") or ""),
                            "body_preview": str(pr.get("description") or "")[:180],
                            "source": "demo",
                        }
                    )
            return demo_items, "demo"
        return [], "webhook_only"

    cache_key = (user_id, my_username.lower(), (repo_filter or "").lower())
    now = time.monotonic()
    cached = _LIVE_CACHE.get(cache_key)
    if cached and (now - cached[0]) < _CACHE_TTL_SECONDS:
        return list(cached[1]), cached[2]

    authorized_repos = await github_service.list_authorized_repositories(user_id)
    allowed_map = {
        str(r.get("full_name") or "").lower(): str(r.get("full_name") or "")
        for r in authorized_repos
        if r.get("full_name")
    }

    collected: Dict[str, Dict[str, Any]] = {}
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github.v3+json",
    }

    async with httpx.AsyncClient(timeout=10.0) as client:
        tasks = []

        # Single-request global search across all repositories owned by the authenticated GitHub user
        if my_username:
            search_q = f"is:open user:{my_username}"
            if repo_filter and repo_filter.lower() in allowed_map:
                search_q = f"is:open repo:{allowed_map[repo_filter.lower()]}"
            tasks.append(
                (
                    "search",
                    None,
                    client.get(
                        "https://api.github.com/search/issues",
                        headers=headers,
                        params={
                            "q": search_q,
                            "sort": "created",
                            "order": "desc",
                            "per_page": min(max(limit, 15), 30),
                        },
                    ),
                )
            )

        # If a specific authorized repo is selected, query /repos/{owner}/{repo}/issues for zero search-index lag
        if repo_filter and repo_filter.lower() in allowed_map:
            exact_repo = allowed_map[repo_filter.lower()]
            tasks.append(
                (
                    "repo",
                    exact_repo,
                    client.get(
                        f"https://api.github.com/repos/{exact_repo}/issues",
                        headers=headers,
                        params={
                            "state": "open",
                            "sort": "created",
                            "direction": "desc",
                            "per_page": 20,
                        },
                    ),
                )
            )

        if not tasks:
            return [], "no_username"

        responses = await asyncio.gather(*(t[2] for t in tasks), return_exceptions=True)
        source_status = "live"

        for (kind, explicit_repo, _), resp in zip(tasks, responses):
            if isinstance(resp, Exception):
                source_status = "partial"
                continue
            if resp.status_code != 200:
                source_status = "rate_limited" if resp.status_code in (403, 429) else "partial"
                continue

            payload = resp.json()
            raw_items = payload.get("items", []) if kind == "search" else (payload if isinstance(payload, list) else [])
            for raw in raw_items:
                norm = _normalize_github_item(
                    raw,
                    repo_full_name=explicit_repo,
                    exclude_username=my_username,
                    source="github_search" if kind == "search" else "repo_api",
                )
                if not norm:
                    continue
                if allowed_map and norm["repo_full_name"].lower() not in allowed_map:
                    continue
                collected.setdefault(norm["notification_key"], norm)

    items = list(collected.values())
    _LIVE_CACHE[cache_key] = (now, items, source_status)
    return items, source_status


@router.get("/notifications/incoming", response_model=IncomingNotificationsResponse)
async def get_incoming_notifications(
    repo: Optional[str] = Query(default=None, description="Optional owner/repo filter"),
    include_dismissed: bool = Query(default=False),
    limit: int = Query(default=20, ge=1, le=50),
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """
    Return open Issues and Pull Requests opened by external contributors (excluding
    the current GitHub account) across authorized repositories.
    """
    user_id = str(current_user["id"])
    is_demo = bool(current_user.get("is_demo"))
    account = db.get_github_account(user_id)
    my_username = str((account or {}).get("github_username") or "").strip()

    dismissed_keys = db.get_dismissed_notification_keys(user_id)
    merged: Dict[str, Dict[str, Any]] = {}

    # 1. Instant webhook-captured incoming events persisted in SQLite
    webhook_rows = db.list_incoming_events(
        repo_full_name=repo,
        exclude_author=my_username or None,
        limit=limit,
    )
    for row in webhook_rows:
        if _is_excluded_author(row.get("author_login", ""), "", my_username):
            continue
        key = row["event_key"]
        merged[key] = {
            "notification_key": key,
            "event_type": row["event_type"],
            "repo_full_name": row["repo_full_name"],
            "number": int(row["item_number"]),
            "title": row["title"],
            "author_login": row["author_login"],
            "author_avatar_url": row.get("author_avatar_url") or "",
            "html_url": row["html_url"],
            "created_at": row["created_at"],
            "body_preview": row.get("body_preview") or "",
            "source": "webhook",
        }

    # 2. Live GitHub Search + active-repo fallback (or demo data)
    live_items, source_status = await _fetch_live_github_items(
        user_id=user_id,
        is_demo=is_demo,
        my_username=my_username,
        repo_filter=repo,
        limit=limit,
    )
    for item in live_items:
        key = item["notification_key"]
        if key not in merged:
            merged[key] = item

    sorted_items = sorted(
        merged.values(),
        key=lambda x: x.get("created_at") or "",
        reverse=True,
    )

    visible_items: List[IncomingNotificationItem] = []
    unread_count = 0
    for item in sorted_items:
        is_dismissed = item["notification_key"] in dismissed_keys
        if not is_dismissed:
            unread_count += 1
        if include_dismissed or not is_dismissed:
            visible_items.append(
                IncomingNotificationItem(
                    **item,
                    dismissed=is_dismissed,
                )
            )
            if len(visible_items) >= limit:
                break

    return IncomingNotificationsResponse(
        items=visible_items,
        unread_count=unread_count,
        github_username=my_username or None,
        checked_at=datetime.now(timezone.utc).isoformat(),
        source_status=source_status,
    )


@router.post("/notifications/dismiss")
async def dismiss_incoming_notifications(
    payload: DismissNotificationsRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Mark one or more incoming Issue/PR notification keys as dismissed for this user."""
    user_id = str(current_user["id"])
    keys = [k.strip() for k in payload.notification_keys if isinstance(k, str) and k.strip()]
    if payload.notification_key and payload.notification_key.strip():
        keys.append(payload.notification_key.strip())

    unique_keys = list(dict.fromkeys(keys))
    for key in unique_keys:
        db.dismiss_notification(user_id, key)

    return {"ok": True, "dismissed": len(unique_keys)}
