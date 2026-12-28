"""
Unit tests for include_router(...) prefixes across files.
"""

import asyncio
import time
from pathlib import Path

import pytest

import app.services.pr_analysis_service as pr_module
import app.services.regrava_review_service as review_module
from app.analyzer.contract_extractor import ContractExtractor
from app.services.pr_analysis_service import PRAnalysisService
from app.services.regrava_review_service import RegravaReviewService

USERS = """
from fastapi import APIRouter
router = APIRouter(prefix="/users")

@router.get("/{user_id}")
def get_user(user_id: int): pass
"""


def _extract(files, **kwargs):
    snapshot = ContractExtractor().extract_from_files(files, **kwargs)
    return [route.path for route in snapshot.routes], snapshot.warnings


def _main(code):
    return "from fastapi import APIRouter, FastAPI\napp = FastAPI()\n" + code


@pytest.mark.parametrize(
    "mount",
    [
        "from app.users import router as users_router\napp.include_router(users_router, prefix='/api')",
        "from app.users import router\napp.include_router(router=router, prefix='/api')",
        "from app import users\napp.include_router(users.router, prefix='/api')",
        "import app.users as u\napp.include_router(u.router, prefix='/api')",
        "import app.users\nserver = FastAPI()\nserver.include_router(app.users.router, prefix='/api')",
        "from .users import router\napp.include_router(router, prefix='/api')",
        "from . import users\napp.include_router(users.router, prefix='/api')",
        "from app.users import router\nalias = router\napp.include_router(alias, prefix='/api')",
    ],
)
def test_mount_prefix_is_added_to_an_imported_router(mount):
    files = {"backend/app/main.py": _main(mount), "backend/app/users.py": USERS}
    assert _extract(files) == (["/api/users/{user_id}"], [])


def test_nested_routers_join_all_prefixes():
    files = {
        "app/users.py": USERS,
        "app/v1/__init__.py": (
            "from fastapi import APIRouter\nfrom ..users import router as users\n"
            "v1 = APIRouter(prefix='/v1')\nv1.include_router(users, prefix='/team')"
        ),
        "app/main.py": _main("from app.v1 import v1\napp.include_router(v1, prefix='/api')"),
    }
    assert _extract(files) == (["/api/v1/team/users/{user_id}"], [])


def test_router_that_a_package_passes_on_is_found():
    files = {
        "app/api/users.py": USERS,
        "app/api/__init__.py": "from .users import router as users",
        "app/main.py": _main("from app.api import users\napp.include_router(users, prefix='/api')"),
    }
    assert _extract(files) == (["/api/users/{user_id}"], [])


def test_double_slashes_are_removed():
    files = {
        "app/items.py": (
            "router = APIRouter(prefix='/')\n"
            "@router.get('/items/')\ndef items(): pass\n"
            "@router.get('/files/{path:path}')\ndef files(path): pass"
        ),
        "app/main.py": _main("from app.items import router\napp.include_router(router, prefix='/api/')"),
    }
    assert _extract(files)[0] == ["/api/items/", "/api/files/{path:path}"]


def test_empty_route_path_gets_the_mount_prefix():
    code = _main(
        "router = APIRouter()\n@router.get('')\ndef root(): pass\n"
        "app.include_router(router, prefix='/items')"
    )
    assert _extract({"main.py": code})[0] == ["/items"]
    # Without a mount there is no path to list
    assert _extract({"main.py": code.rpartition("\n")[0]})[0] == []


def test_router_mounted_twice_gives_one_route_per_mount():
    files = {
        "app/users.py": USERS,
        "app/main.py": _main(
            "from app.users import router\n"
            "app.include_router(router, prefix='/v1')\n"
            "app.include_router(router, prefix='/v2')\n"
            "app.include_router(router, prefix='/v2')"
        ),
    }
    assert _extract(files)[0] == ["/v1/users/{user_id}", "/v2/users/{user_id}"]


@pytest.mark.parametrize("routers", ["ROUTERS", "[users.router, health]"])
def test_mounts_in_a_loop_over_a_list(routers):
    files = {
        "app/users.py": USERS,
        "app/health.py": "router = APIRouter()\n@router.get('/health')\ndef health(): pass",
        "app/main.py": _main(
            "from app import users\nfrom app.health import router as health\n"
            "ROUTERS = [users.router, health]\n"
            f"for r in {routers}:\n"
            "    app.include_router(r, prefix='/api')\n"
            "    app.include_router(r)"
        ),
    }
    assert _extract(files)[0] == [
        "/api/users/{user_id}", "/users/{user_id}", "/api/health", "/health",
    ]


def test_routes_of_this_backend_are_found_below_api():
    root = Path(__file__).resolve().parents[1]
    files = {
        path.relative_to(root).as_posix(): path.read_text(encoding="utf-8")
        for path in (root / "app").rglob("*.py")
    }
    paths, _ = _extract(files)
    assert {"/api/health", "/health", "/"} <= set(paths)


def test_a_reused_name_mounts_the_router_it_holds_at_that_line():
    code = _main(
        "r = APIRouter(prefix='/a')\n@r.get('/x')\ndef a(): pass\n"
        "app.include_router(r, prefix='/api')\n"
        "r = APIRouter(prefix='/b')\n@r.get('/x')\ndef b(): pass"
    )
    assert _extract({"main.py": code})[0] == ["/api/a/x", "/b/x"]


def test_same_module_name_in_two_services_uses_the_nearest_one():
    mount = "from app.users import router\napp.include_router(router, prefix='/{}')"
    files = {
        "one/app/users.py": USERS,
        "one/app/main.py": _main(mount.format("one")),
        "two/app/users.py": USERS,
        "two/app/main.py": _main(mount.format("two")),
        "three/main.py": _main(mount.format("three")),
    }
    assert _extract(files)[0] == ["/one/users/{user_id}", "/two/users/{user_id}"]


@pytest.mark.parametrize(
    "mount",
    [
        "",
        "from other.package import router\napp.include_router(router, prefix='/api')",
        "app.include_router(make_router(), prefix='/api')",
        "app.include_router()",
        "for r in load_routers():\n    app.include_router(r, prefix='/api')",
    ],
)
def test_paths_stay_the_same_without_a_known_mount(mount):
    files = {"app/users.py": USERS, "app/main.py": _main(mount)}
    assert _extract(files) == (["/users/{user_id}"], [])


def test_mount_prefix_that_is_not_a_plain_string_gives_a_warning():
    files = {
        "app/users.py": USERS,
        "app/main.py": _main(
            "from app.users import router\napp.include_router(router, prefix=settings.API)"
        ),
    }
    paths, warnings = _extract(files)
    assert paths == ["/users/{user_id}"]
    assert len(warnings) == 1
    assert "app/main.py:4" in warnings[0]
    assert "'router'" in warnings[0]


def test_routers_that_include_each_other_end():
    code = _main(
        "a = APIRouter(prefix='/a')\nb = APIRouter(prefix='/b')\n"
        "@a.get('/x')\ndef x(): pass\n@b.get('/y')\ndef y(): pass\n"
        "a.include_router(b)\nb.include_router(a)\n"
    )
    assert _extract({"main.py": code})[0] == ["/a/x", "/b/y"]
    code += "app.include_router(a, prefix='/api')"
    assert _extract({"main.py": code})[0] == ["/api/a/x", "/api/a/b/y"]


def test_imports_that_go_in_circles_end():
    files = {
        "app/a.py": "from app.b import router",
        "app/b.py": "from app.a import router",
        "app/c.py": "from app import c\nc = c.c",
        "app/main.py": _main(
            "from app.a import router\nfrom app.c import c\n"
            "app.include_router(router)\napp.include_router(c)"
        ),
    }
    assert _extract(files) == ([], [])


def test_very_many_mounts_end_with_a_warning():
    # Each router includes the next one twice, so the last one would have 2 ** 40 paths
    lines = [f"r{i} = APIRouter()" for i in range(41)]
    for i in range(40):
        lines += [f"r{i}.include_router(r{i + 1}, prefix='/{side}')" for side in "ab"]
    lines += ["@r40.get('/x')\ndef x(): pass"]
    lines += ["many = [" + "r0, " * 5000 + "]", "for r in many:\n    app.include_router(r)"]

    start = time.perf_counter()
    paths, warnings = _extract({"main.py": _main("\n".join(lines))})
    assert time.perf_counter() - start < 5
    assert paths == ["/x"]
    assert len(warnings) == 2


# A pull request that adds the file with the mounts. Only the changed files are known.
CHANGED = {
    "app/users.py": (USERS, USERS + "\n@router.get('/')\ndef list_users(): pass\n"),
    "app/main.py": (
        None,
        _main("from app.users import router\napp.include_router(router, prefix='/api')"),
    ),
}


@pytest.mark.parametrize(
    "other_side, prefix",
    [
        (None, "/api"),
        ([], "/api"),  # Both files are new
        (["app/main.py"], "/api"),  # Only the route file is new
        (["app/users.py"], ""),  # Only the mount file is new, so it would hide the old paths
        (["app\\users.py"], ""),
        (["app/users.py", "app/main.py"], "/api"),
    ],
)
def test_mount_file_on_one_side_is_left_out_only_for_route_files_on_both(other_side, prefix):
    head = {path: contents[1] for path, contents in CHANGED.items()}
    expected = [f"{prefix}/users/{{user_id}}", f"{prefix}/users/"]
    assert _extract(head, other_side=other_side)[0] == expected


def test_new_mount_file_gives_the_prefix_to_new_route_files_only():
    head = {
        "app/users.py": USERS,
        "app/items.py": USERS.replace("user", "item"),
        "app/main.py": _main(
            "from app import items, users\n"
            "for r in (users.router, items.router):\n"
            "    app.include_router(r, prefix='/api')"
        ),
    }
    paths, _ = _extract(head, other_side=["app/users.py"])
    assert paths == ["/users/{user_id}", "/api/items/{item_id}"]


def _changed_files(changed):
    return [
        {"filename": path, "base_content": base or "", "head_content": head or ""}
        for path, (base, head) in changed.items()
    ]


CHANGED_PREFIX = {
    "app/users.py": CHANGED["app/users.py"],
    "app/main.py": (
        CHANGED["app/main.py"][1],
        CHANGED["app/main.py"][1].replace("/api", "/api/v2"),
    ),
}
# The other way round: the file with the mounts is deleted
DELETED_MOUNTS = {path: (head, base) for path, (base, head) in CHANGED.items()}
DELETED_MOUNTS["app/users.py"] = (USERS, USERS)
REMOVED_ROUTES = [
    (CHANGED, []),
    (DELETED_MOUNTS, []),
    (CHANGED_PREFIX, ["/api/users/{user_id}"]),
]


@pytest.mark.parametrize("changed, removed", REMOVED_ROUTES)
def test_pr_analysis_compares_mounts_that_are_known_on_both_sides(monkeypatch, changed, removed):
    async def fake_get_pr_files(user_id, repo_name, pr_number):
        return {"base_ref": "main", "head_ref": "feature", "files": _changed_files(changed)}

    async def fake_frontend_files(user_id, repo_full_name, head_sha):
        return {}

    monkeypatch.setattr(pr_module.github_service, "get_pull_request_files", fake_get_pr_files)
    monkeypatch.setattr(pr_module.github_service, "get_repository_frontend_files", fake_frontend_files)
    monkeypatch.setattr(pr_module.db, "save_pr_analysis", lambda **kwargs: None)

    result = asyncio.run(PRAnalysisService().analyze_pull_request("u1", "owner/repo", 32))
    assert result["summary"]["contract_diff"]["routes_removed"] == removed
    assert result["metrics"]["breaking_contract_changes"] == len(removed)


@pytest.mark.parametrize("changed, removed", REMOVED_ROUTES)
def test_review_job_compares_mounts_that_are_known_on_both_sides(monkeypatch, changed, removed):
    saved = {}

    async def fake_fetch_pr_context(**kwargs):
        return {
            "title": "Mounts", "author": "tester", "base_ref": "main", "head_ref": "feature",
            "head_sha": "abc", "files": _changed_files(changed), "context_files": {},
        }

    monkeypatch.setattr(review_module.pr_diff_service, "fetch_pr_context", fake_fetch_pr_context)
    monkeypatch.setattr(review_module.db, "get_review_job", lambda job_id: {"steps": []})
    monkeypatch.setattr(review_module.db, "update_review_job", lambda job_id, **kwargs: kwargs)
    monkeypatch.setattr(review_module.db, "save_pr_analysis", lambda **kwargs: saved.update(kwargs))
    monkeypatch.setattr(review_module.db, "get_repo_settings", lambda repo: {})
    monkeypatch.setattr(
        review_module.review_deduplication_service,
        "check_duplicate_review",
        lambda **kwargs: {"is_duplicate": True, "existing_review": {"id": "rev-1"}},
    )

    asyncio.run(RegravaReviewService().execute_review_job("job-1", "u1", "owner", "repo", 32, dry_run=True))
    assert saved["metrics"]["breaking_contract_changes"] == len(removed)
