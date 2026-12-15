"""Тести клієнта: повтори, пагінація. Справжня мережа не використовується."""
from collections.abc import Callable

import httpx
import pytest

from leadgen.client import ProzorroApiError, ProzorroClient


def make_client(
    handler: Callable[[httpx.Request], httpx.Response],
    sleeps: list[float],
    max_retries: int = 5,
) -> ProzorroClient:
    """Клієнт з фальшивим сервером (MockTransport) і 'сном', що лише записує паузи."""
    http = httpx.Client(transport=httpx.MockTransport(handler))
    return ProzorroClient(delay_seconds=0, max_retries=max_retries, http=http, sleep=sleeps.append)


def waits(sleeps: list[float]) -> list[float]:
    """Лише справжні паузи (нульову ввічливу паузу відкидаємо)."""
    return [s for s in sleeps if s > 0]


def test_retries_on_503_then_succeeds() -> None:
    calls = {"n": 0}
    sleeps: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] <= 2:
            return httpx.Response(503)
        return httpx.Response(200, json={"data": {"id": "abc"}})

    client = make_client(handler, sleeps)

    assert client.get_tender("abc") == {"id": "abc"}
    assert calls["n"] == 3
    pauses = waits(sleeps)
    assert len(pauses) == 2
    assert pauses[1] > pauses[0]  # затримка зростає


def test_does_not_retry_on_404() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(404)

    client = make_client(handler, [])

    with pytest.raises(httpx.HTTPStatusError):
        client.get_tender("missing")
    assert calls["n"] == 1


def test_raises_after_retries_exhausted() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(503)

    client = make_client(handler, [], max_retries=2)

    with pytest.raises(ProzorroApiError):
        client.get_tender("abc")
    assert calls["n"] == 3  # перша спроба і 2 повтори


def test_respects_retry_after_header() -> None:
    calls = {"n": 0}
    sleeps: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(429, headers={"Retry-After": "7"})
        return httpx.Response(200, json={"data": {"id": "abc"}})

    client = make_client(handler, sleeps)
    client.get_tender("abc")

    assert waits(sleeps) == [7.0]


def test_feed_pagination_follows_offset_until_empty() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        offset = request.url.params["offset"]
        pages = {
            "start": {"data": [{"id": "1"}, {"id": "2"}], "next_page": {"offset": "A"}},
            "A": {"data": [{"id": "3"}], "next_page": {"offset": "B"}},
            "B": {"data": [], "next_page": {"offset": "B"}},
        }
        return httpx.Response(200, json=pages[offset])

    client = make_client(handler, [])
    pages = list(client.iter_feed_pages("start"))

    assert [p.next_offset for p in pages] == ["A", "B"]
    assert [r["id"] for p in pages for r in p.records] == ["1", "2", "3"]
