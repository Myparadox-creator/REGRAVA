"""Shared GitHub REST pagination and token helpers (issue #27)."""
import re

MAX_PAGES = 10
_DEMO_TOKENS = {"demo", "demo-token", "placeholder", "test-token"}


def usable_token(token):
    if not token or not isinstance(token, str):
        return False
    value = token.strip()
    return bool(value) and value.lower() not in _DEMO_TOKENS and not value.lower().startswith("demo-")


def parse_next_link(header):
    if not header:
        return None
    for part in header.split(","):
        match = re.search(r"<([^>]+)>\s*;\s*rel=\"next\"", part)
        if match:
            return match.group(1)
    return None


async def fetch_paginated_items(client, url, headers=None, params=None, max_pages=MAX_PAGES, item_key=None):
    items = []
    next_url = url
    first = True
    last_response = None
    for _ in range(min(MAX_PAGES, max(1, int(max_pages or 1)))):
        if not next_url:
            break
        kwargs = {}
        if headers is not None:
            kwargs["headers"] = headers
        if first and params is not None:
            kwargs["params"] = params
        last_response = await client.get(next_url, **kwargs)
        first = False
        if getattr(last_response, "status_code", None) != 200:
            break
        data = last_response.json()
        page = data.get(item_key, []) if item_key and isinstance(data, dict) else data
        if isinstance(page, list):
            items.extend(page)
        response_headers = getattr(last_response, "headers", {}) or {}
        next_url = parse_next_link(response_headers.get("Link") or response_headers.get("link"))
    return items, last_response
