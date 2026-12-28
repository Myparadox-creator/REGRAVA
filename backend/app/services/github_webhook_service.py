"""
GitHub Webhook Processing Service for REGRAVA.
Verifies HMAC-SHA256 webhook signatures (`X-Hub-Signature-256`), enforces delivery
idempotency (`X-GitHub-Delivery`), synchronizes GitHub App installations, and
triggers automatic PR reviews when enabled per repository.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import re
from typing import Any, Dict, List, Optional
from fastapi import BackgroundTasks
from app.config import settings
from app.db.session_db import db
from app.services.github_app_service import github_app_auth
from app.services.issue_action_service import issue_action_service
from app.services.regrava_review_service import regrava_review_service
from app.services.github_service import DEMO_ISSUES

logger = logging.getLogger(__name__)


class WebhookSignatureError(Exception):
    """Raised when webhook signature verification fails."""
    pass


class GitHubWebhookService:
    """Handles signed GitHub App webhook events safely and idempotently."""

    SUPPORTED_PR_ACTIONS = {"opened", "synchronize", "reopened", "ready_for_review"}

    def verify_signature(self, payload_body: bytes, signature_header: Optional[str]) -> bool:
        """Verify `X-Hub-Signature-256` against the configured webhook secret."""
        secret = settings.get_github_webhook_secret()
        if not secret:
            raise WebhookSignatureError("GitHub webhook secret is not configured on backend.")
        if not signature_header or not signature_header.startswith("sha256="):
            raise WebhookSignatureError("Missing or malformed X-Hub-Signature-256 header.")

        expected_sig = "sha256=" + hmac.new(
            secret.encode("utf-8"),
            payload_body,
            hashlib.sha256,
        ).hexdigest()

        if not hmac.compare_digest(expected_sig, signature_header):
            raise WebhookSignatureError("Invalid webhook signature.")
        return True

    async def process_event(
        self,
        event_type: str,
        delivery_id: Optional[str],
        payload: Dict[str, Any],
        background_tasks: Optional[BackgroundTasks] = None,
        run_sync: bool = False,
    ) -> Dict[str, Any]:
        """Process a verified GitHub webhook event idempotently."""
        repo_full_name = (payload.get("repository") or {}).get("full_name")

        # 1. Idempotent delivery tracking
        if delivery_id:
            is_new = db.record_webhook_delivery(
                delivery_id=delivery_id,
                event_type=event_type,
                repo_full_name=repo_full_name,
                summary=f"action={payload.get('action')}",
            )
            if not is_new:
                return {
                    "status": "duplicate_ignored",
                    "delivery_id": delivery_id,
                    "event": event_type,
                }

        action = payload.get("action", "")

        # 2. Installation lifecycle events
        if event_type == "installation":
            return self._handle_installation(action, payload)

        if event_type == "installation_repositories":
            return self._handle_installation_repositories(action, payload)

        # 3. Pull Request events
        if event_type == "pull_request":
            return await self._handle_pull_request(
                action=action,
                payload=payload,
                background_tasks=background_tasks,
                run_sync=run_sync,
            )

        # 4. Issue Comment events (e.g. "@regrava review", "@regrava re-run", "/regrava review", "@regrava reopen")
        if event_type == "issue_comment":
            return await self._handle_issue_comment(
                action=action,
                payload=payload,
                background_tasks=background_tasks,
                run_sync=run_sync,
            )

        # 5. Issue Lifecycle events (e.g. issues opened or reopened -> Issue Sentinel Triage)
        if event_type == "issues":
            return await self._handle_issue_lifecycle(
                action=action,
                payload=payload,
                background_tasks=background_tasks,
                run_sync=run_sync,
            )

        return {"status": "ignored", "reason": f"Unhandled event '{event_type}'."}

    def _handle_installation(self, action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        inst = payload.get("installation") or {}
        inst_id = str(inst.get("id", ""))
        if not inst_id:
            return {"status": "ignored", "reason": "Missing installation id"}

        if action == "deleted":
            db.delete_installation(inst_id)
            return {"status": "installation_deleted", "installation_id": inst_id}

        account = inst.get("account") or {}
        repos = [
            r.get("full_name")
            for r in payload.get("repositories", [])
            if r.get("full_name")
        ]
        suspended = action == "suspend" or bool(inst.get("suspended_at"))
        db.upsert_installation(
            installation_id=inst_id,
            account_login=account.get("login"),
            account_type=account.get("type"),
            repositories=repos,
            repository_selection=inst.get("repository_selection", "selected"),
            suspended=suspended,
        )
        return {
            "status": f"installation_{action or 'synced'}",
            "installation_id": inst_id,
            "repositories_count": len(repos),
        }

    def _handle_installation_repositories(self, action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        inst = payload.get("installation") or {}
        inst_id = str(inst.get("id", ""))
        if not inst_id:
            return {"status": "ignored", "reason": "Missing installation id"}

        added = [r.get("full_name") for r in payload.get("repositories_added", []) if r.get("full_name")]
        removed = [r.get("full_name") for r in payload.get("repositories_removed", []) if r.get("full_name")]
        db.update_installation_repos(inst_id, added=added, removed=removed)
        return {
            "status": "installation_repositories_updated",
            "installation_id": inst_id,
            "added": len(added),
            "removed": len(removed),
        }

    async def _handle_pull_request(
        self,
        action: str,
        payload: Dict[str, Any],
        background_tasks: Optional[BackgroundTasks],
        run_sync: bool = False,
    ) -> Dict[str, Any]:
        if action not in self.SUPPORTED_PR_ACTIONS:
            return {"status": "ignored", "reason": f"PR action '{action}' is not subscribed for review."}

        pr_obj = payload.get("pull_request") or {}
        repo_obj = payload.get("repository") or {}
        inst_obj = payload.get("installation") or {}

        repo_full_name = repo_obj.get("full_name")
        pr_number = pr_obj.get("number")
        inst_id = str(inst_obj.get("id", "")) if inst_obj.get("id") else None

        if not repo_full_name or pr_number is None:
            return {"status": "ignored", "reason": "Missing repository or PR number."}

        # Ignore draft PRs until ready_for_review
        if pr_obj.get("draft") and action != "ready_for_review":
            return {"status": "ignored", "reason": "Draft PR skipped until marked ready_for_review."}

        # Verify installation access for this repository
        if inst_id:
            accessible = await github_app_auth.verify_repo_accessible_to_installation(
                inst_id, repo_full_name
            )
            if not accessible:
                return {
                    "status": "rejected",
                    "reason": f"Repository '{repo_full_name}' is not accessible under installation {inst_id}.",
                }
        else:
            cached_inst = db.find_installation_for_repo(repo_full_name)
            if not cached_inst:
                return {
                    "status": "rejected",
                    "reason": f"No active GitHub App installation found for '{repo_full_name}'.",
                }
            inst_id = cached_inst["installation_id"]

        # Record incoming external PRs for live dashboard alerts even when auto-review is OFF
        if action in ("opened", "reopened", "ready_for_review"):
            self._record_incoming_event(
                event_type="pull_request",
                repo_obj=repo_obj,
                item_obj=pr_obj,
                sender_obj=payload.get("sender") or {},
            )

        # Check per-repository automatic review toggle (defaults to OFF!)
        repo_cfg = db.get_repo_settings(repo_full_name)
        if not repo_cfg.get("auto_review_enabled", False):
            return {
                "status": "skipped_auto_review_disabled",
                "repo_full_name": repo_full_name,
                "pr_number": pr_number,
                "message": "Automatic PR review is disabled for this repository.",
            }

        owner, repo = repo_full_name.split("/", 1)
        job = regrava_review_service.authorize_and_create_job(
            user_id=None,
            owner=owner,
            repo=repo,
            pr_number=int(pr_number),
            dry_run=False,
            mode="automatic",
        )

        if run_sync or background_tasks is None:
            await regrava_review_service.execute_review_job(
                job_id=job["job_id"],
                user_id=None,
                owner=owner,
                repo=repo,
                pr_number=int(pr_number),
                installation_id=inst_id,
                force_re_review=False,
                dry_run=False,
                mode="automatic",
                triggered_by=f"webhook:{action}",
            )
        else:
            background_tasks.add_task(
                regrava_review_service.execute_review_job,
                job_id=job["job_id"],
                user_id=None,
                owner=owner,
                repo=repo,
                pr_number=int(pr_number),
                installation_id=inst_id,
                force_re_review=False,
                dry_run=False,
                mode="automatic",
                triggered_by=f"webhook:{action}",
            )

        return {
            "status": "review_triggered",
            "job_id": job["job_id"],
            "repo_full_name": repo_full_name,
            "pr_number": pr_number,
            "action": action,
        }

    async def _handle_issue_comment(
        self,
        action: str,
        payload: Dict[str, Any],
        background_tasks: Optional[BackgroundTasks],
        run_sync: bool = False,
    ) -> Dict[str, Any]:
        if action not in ("created", "edited"):
            return {"status": "ignored", "reason": f"Issue comment action '{action}' is not subscribed."}

        issue = payload.get("issue") or {}
        comment = payload.get("comment") or {}
        body = comment.get("body", "")
        author = (comment.get("user") or {}).get("login", "")

        # Skip comments posted by bots to prevent feedback loops
        if "[bot]" in author.lower() or author.lower() in ("regrava", "regrava-scanner"):
            return {"status": "ignored", "reason": "Comment was posted by a bot."}

        repo_obj = payload.get("repository") or {}
        repo_full_name = repo_obj.get("full_name")

        # Case A: Comment on an issue (NOT a pull request)
        if not issue.get("pull_request"):
            issue_number = issue.get("number")
            if not repo_full_name or not issue_number:
                return {"status": "ignored", "reason": "Missing repository or issue number."}

            if re.search(r"(@regrava|/regrava)\s+reopen\b", body, re.IGNORECASE):
                await issue_action_service.reopen_issue(
                    repo_full_name=repo_full_name,
                    issue_number=int(issue_number),
                    reopened_by=author,
                )
                return {
                    "status": "issue_reopened",
                    "repo_full_name": repo_full_name,
                    "issue_number": issue_number,
                    "reopened_by": author,
                }
            elif re.search(r"(@regrava|/regrava)\s+(?:triage|check|review)\b", body, re.IGNORECASE):
                installation_id = await self._resolve_issue_installation(
                    repo_full_name, payload
                )
                if repo_full_name not in DEMO_ISSUES and not installation_id:
                    return {
                        "status": "rejected",
                        "reason": f"No authorized GitHub App installation for '{repo_full_name}'.",
                    }
                triage_res = await issue_action_service.execute_triage(
                    repo_full_name=repo_full_name,
                    issue_number=int(issue_number),
                    installation_id=installation_id,
                )
                return {
                    "status": "issue_triaged",
                    "repo_full_name": repo_full_name,
                    "issue_number": issue_number,
                    "triage": triage_res,
                }
            return {"status": "ignored", "reason": "Comment on issue did not trigger sentinel triage or reopen."}

        # Case B: Comment on a Pull Request (PR Review trigger)
        # Check for trigger phrase: @regrava, @regrava review, @regrava re-run, /regrava review
        if not re.search(r"(@regrava|/regrava)\b", body, re.IGNORECASE):
            return {"status": "ignored", "reason": "Comment does not mention @regrava."}

        pr_number = issue.get("number")
        if not repo_full_name or not pr_number:
            return {"status": "ignored", "reason": "Missing repository or PR number."}

        owner, repo = repo_full_name.split("/", 1)
        inst_obj = payload.get("installation") or {}
        inst_id = str(inst_obj.get("id", "")) if inst_obj.get("id") else None

        user_id = db.get_user_id_for_repo(repo_full_name)

        job = regrava_review_service.authorize_and_create_job(
            user_id=user_id,
            owner=owner,
            repo=repo,
            pr_number=int(pr_number),
            dry_run=False,
            mode="comment_trigger",
        )

        review_args = dict(
            job_id=job["job_id"],
            user_id=user_id,
            owner=owner,
            repo=repo,
            pr_number=int(pr_number),
            installation_id=inst_id,
            force_re_review=True,
            dry_run=False,
            mode="comment_trigger",
            triggered_by=f"comment:@{author}",
        )

        if run_sync or background_tasks is None:
            await regrava_review_service.execute_review_job(**review_args)
        else:
            background_tasks.add_task(regrava_review_service.execute_review_job, **review_args)

        return {
            "status": "review_triggered",
            "job_id": job["job_id"],
            "repo_full_name": repo_full_name,
            "pr_number": pr_number,
            "trigger": "comment",
            "author": author,
        }

    def _record_incoming_event(
        self,
        event_type: str,
        repo_obj: Dict[str, Any],
        item_obj: Dict[str, Any],
        sender_obj: Dict[str, Any],
    ) -> None:
        """Persist external Issue/PR openings so the REGRAVA dashboard can pop up live alerts."""
        try:
            repo_full_name = str(repo_obj.get("full_name") or "")
            item_number = item_obj.get("number")
            if not repo_full_name or not item_number:
                return

            repo_owner = str(
                (repo_obj.get("owner") or {}).get("login")
                or (repo_full_name.split("/")[0] if "/" in repo_full_name else "")
            )
            author_obj = item_obj.get("user") or sender_obj or {}
            author_login = str(author_obj.get("login") or "").strip()
            author_type = str(author_obj.get("type") or "").lower()

            # Exclude repo owner ("Except me") and bots
            if (
                not author_login
                or author_type == "bot"
                or author_login.lower().endswith("[bot]")
                or (repo_owner and author_login.lower() == repo_owner.lower())
            ):
                return

            default_kind = "pull" if event_type == "pull_request" else "issues"
            db.record_incoming_event(
                {
                    "event_type": event_type,
                    "repo_full_name": repo_full_name,
                    "repo_owner": repo_owner,
                    "item_number": int(item_number),
                    "title": str(item_obj.get("title") or f"#{item_number}"),
                    "author_login": author_login,
                    "author_avatar_url": str(author_obj.get("avatar_url") or ""),
                    "html_url": str(
                        item_obj.get("html_url")
                        or f"https://github.com/{repo_full_name}/{default_kind}/{item_number}"
                    ),
                    "state": str(item_obj.get("state") or "open"),
                    "is_pull_request": event_type == "pull_request",
                    "body_preview": str(item_obj.get("body") or "")[:240],
                    "created_at": str(item_obj.get("created_at") or ""),
                }
            )
        except Exception:
            # Never break primary webhook processing if notification logging fails
            return

    async def _handle_issue_lifecycle(
        self,
        action: str,
        payload: Dict[str, Any],
        background_tasks: Optional[BackgroundTasks],
        run_sync: bool = False,
    ) -> Dict[str, Any]:
        """Automatically triage newly opened or reopened issues."""
        if action not in ("opened", "reopened"):
            return {"status": "ignored", "reason": f"Issue action '{action}' is not handled for triage."}

        repo_obj = payload.get("repository") or {}
        issue_obj = payload.get("issue") or {}
        repo_full_name = repo_obj.get("full_name")
        issue_number = issue_obj.get("number")

        if not repo_full_name or not issue_number:
            return {"status": "ignored", "reason": "Missing repository or issue number."}

        self._record_incoming_event(
            event_type="issue",
            repo_obj=repo_obj,
            item_obj=issue_obj,
            sender_obj=payload.get("sender") or {},
        )

        # Check per-repository sentinel toggle
        cfg = db.get_issue_sentinel_settings(repo_full_name)
        if not cfg.get("enabled", True):
            return {
                "status": "skipped_sentinel_disabled",
                "repo_full_name": repo_full_name,
                "issue_number": issue_number,
                "reason": "Issue Sentinel is disabled for this repository.",
            }

        installation_id = await self._resolve_issue_installation(
            repo_full_name, payload
        )
        if repo_full_name not in DEMO_ISSUES and not installation_id:
            return {
                "status": "rejected",
                "reason": f"No authorized GitHub App installation for '{repo_full_name}'.",
            }

        user_id = db.get_user_id_for_repo(repo_full_name)

        if run_sync or background_tasks is None:
            triage_res = await issue_action_service.execute_triage(
                repo_full_name=repo_full_name,
                issue_number=int(issue_number),
                user_id=user_id,
                installation_id=installation_id,
            )
            return {
                "status": "issue_triaged",
                "repo_full_name": repo_full_name,
                "issue_number": issue_number,
                "action": action,
                "result": triage_res,
            }
        else:
            background_tasks.add_task(
                issue_action_service.execute_triage,
                repo_full_name=repo_full_name,
                issue_number=int(issue_number),
                user_id=user_id,
                installation_id=installation_id,
            )
            return {
                "status": "triage_scheduled",
                "repo_full_name": repo_full_name,
                "issue_number": issue_number,
                "action": action,
            }

    async def _resolve_issue_installation(
        self, repo_full_name: str, payload: Dict[str, Any]
    ) -> Optional[str]:
        """Resolve and verify the installation authorized for a live issue webhook."""
        if repo_full_name in DEMO_ISSUES:
            return None

        installation = payload.get("installation") or {}
        installation_id = str(installation.get("id", "")) if installation.get("id") else None
        if not installation_id:
            cached = db.find_installation_for_repo(repo_full_name)
            installation_id = (cached or {}).get("installation_id")
        if not installation_id:
            return None

        if await github_app_auth.verify_repo_accessible_to_installation(
            str(installation_id), repo_full_name
        ):
            return str(installation_id)
        return None


github_webhook_service = GitHubWebhookService()
