"""Точка входу: читає фід, відбирає й оцінює тендери, зберігає ліди, робить дайджест."""
from __future__ import annotations

import logging

import httpx

from leadgen.client import ProzorroApiError, ProzorroClient, start_offset
from leadgen.config import SearchRules, Settings, load_settings
from leadgen.filters import is_open_candidate, is_relevant
from leadgen.models import Tender
from leadgen.notifier import write_csv
from leadgen.scoring import score_tender
from leadgen.storage import Storage

logger = logging.getLogger(__name__)


def process_feed(
    client: ProzorroClient, storage: Storage, rules: SearchRules, settings: Settings
) -> int:
    """Проходить по новій частині фіду й зберігає ліди. Повертає кількість нових лідів."""
    offset = storage.get_offset() or start_offset(settings.lookback_hours)
    new_leads = 0

    for page in client.iter_feed_pages(offset):
        for record in page.records:
            tender_id = record["id"]
            if not is_open_candidate(record, rules) or storage.is_seen(tender_id):
                continue

            try:
                tender = Tender.from_api(client.get_tender(tender_id))
            except (httpx.HTTPError, ProzorroApiError, KeyError, ValueError) as exc:
                logger.warning("пропускаю тендер %s: %s", tender_id, exc)
                continue

            storage.mark_seen(tender_id)
            if not is_relevant(tender, rules):
                continue

            lead = score_tender(tender, rules)
            if lead.score >= rules.min_score and storage.save_lead(lead):
                new_leads += 1
                logger.info("новий лід (%d): %s", lead.score, tender.title[:80])

        storage.set_offset(page.next_offset)

    return new_leads


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    settings = load_settings()
    rules = SearchRules()
    storage = Storage(settings.db_path)
    try:
        with ProzorroClient(delay_seconds=settings.request_delay_seconds) as client:
            new_leads = process_feed(client, storage, rules, settings)
        logger.info("нових лідів за цей запуск: %d", new_leads)

        pending = storage.pending_leads()
        if not pending:
            logger.info("немає нових лідів для дайджесту")
            return

        path = write_csv(pending, settings.db_path.parent)
        storage.mark_exported([row["id"] for row in pending])
        logger.info("дайджест: %d лідів -> %s", len(pending), path)
    finally:
        storage.close()


if __name__ == "__main__":
    main()
