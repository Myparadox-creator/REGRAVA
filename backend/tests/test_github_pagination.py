import asyncio
from app.services.github_pagination import fetch_paginated_items, parse_next_link, usable_token


class Resp:
    def __init__(self, data, link=None, status=200):
        self._data = data
        self.status_code = status
        self.headers = {"Link": link} if link else {}
    def json(self):
        return self._data


class Client:
    def __init__(self, pages):
        self.pages = pages
        self.calls = []
    async def get(self, url, headers=None, params=None):
        self.calls.append((url, params))
        return self.pages[url]


def test_parse_next_link():
    header = "<https://api.github.com/x?page=2>; rel=\"next\", <https://api.github.com/x?page=5>; rel=\"last\""
    assert parse_next_link(header) == "https://api.github.com/x?page=2"
    assert parse_next_link("") is None


def test_usable_token_rejects_demo():
    assert usable_token("ghp_real")
    assert not usable_token("demo-token")
    assert not usable_token("")
    assert not usable_token(None)


def test_fetch_paginated_items_follows_next_and_caps_pages():
    pages = {"u1": Resp([1], "<u2>; rel=\"next\""), "u2": Resp([2], "<u3>; rel=\"next\""), "u3": Resp([3])}
    client = Client(pages)
    items, resp = asyncio.run(fetch_paginated_items(client, "u1", params={"per_page": 1}))
    assert items == [1, 2, 3]
    assert client.calls[0][1] == {"per_page": 1}
    assert client.calls[1][1] is None
    capped_pages = {
        f"u{i}": Resp([i], f"<u{i + 1}>; rel=\"next\"" if i < 10 else None)
        for i in range(11)
    }
    capped, _ = asyncio.run(fetch_paginated_items(Client(capped_pages), "u0"))
    assert capped == list(range(10))


def test_fetch_paginated_items_item_key_and_error():
    pages = {"u1": Resp({"repositories": [{"id": 1}]}, "<u2>; rel=\"next\""), "u2": Resp({"message": "bad"}, status=403)}
    items, resp = asyncio.run(fetch_paginated_items(Client(pages), "u1", item_key="repositories"))
    assert items == [{"id": 1}]
    assert resp.status_code == 403
