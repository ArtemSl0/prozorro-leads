"""Тест головного циклу process_feed на фальшивому клієнті: без мережі."""
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from leadgen.client import FeedPage
from leadgen.config import SearchRules, Settings
from leadgen.main import process_feed
from leadgen.storage import Storage

FIXTURES_DIR = Path(__file__).parent / "fixtures"
SETTINGS = Settings(
    db_path=Path(":memory:"),
    request_delay_seconds=0,
    lookback_hours=1,
    telegram_bot_token=None,
    telegram_chat_id=None,
)


class FakeClient:
    """Підміняє ProzorroClient: віддає заготовлені сторінки й тендери та рахує запити деталей."""

    def __init__(self, pages: list[FeedPage], tenders: dict[str, dict[str, Any]]) -> None:
        self._pages = pages
        self._tenders = tenders
        self.detail_calls: list[str] = []

    def iter_feed_pages(self, offset: str) -> Iterator[FeedPage]:
        yield from self._pages

    def get_tender(self, tender_id: str) -> dict[str, Any]:
        self.detail_calls.append(tender_id)
        return self._tenders[tender_id]


def it_tender() -> dict[str, Any]:
    """Тендер із фікстури, перетворений на ІТ-закупівлю з далеким дедлайном."""
    raw = json.loads((FIXTURES_DIR / "tender_detail_raw.json").read_text(encoding="utf-8"))
    data = raw["data"]
    data["items"][0]["classification"]["id"] = "72212000-4"
    data["tenderPeriod"]["endDate"] = "2099-01-01T00:00:00+02:00"
    return data


def make_client() -> FakeClient:
    tender = it_tender()
    page = FeedPage(
        records=(
            {"id": tender["id"], "status": "active.tendering", "procurementMethodType": "priceQuotation",
             "dateModified": "2026-12-15T12:00:00+02:00"},
            {"id": "closed", "status": "complete", "procurementMethodType": "priceQuotation",
             "dateModified": "2026-12-15T12:00:00+02:00"},
        ),
        next_offset="NEXT",
    )
    return FakeClient([page], {tender["id"]: tender})


def test_process_feed_saves_lead_and_bookmark() -> None:
    storage = Storage(":memory:")
    client = make_client()

    new_leads = process_feed(client, storage, SearchRules(), SETTINGS)  # type: ignore[arg-type]

    assert new_leads == 1
    assert len(storage.pending_leads()) == 1
    assert storage.get_offset() == "NEXT"
    assert client.detail_calls == [it_tender()["id"]]


def test_second_run_does_not_duplicate_or_refetch() -> None:
    storage = Storage(":memory:")
    process_feed(make_client(), storage, SearchRules(), SETTINGS)
    second_client = make_client()

    new_leads = process_feed(second_client, storage, SearchRules(), SETTINGS)

    assert new_leads == 0
    assert second_client.detail_calls == []
    assert len(storage.pending_leads()) == 1
