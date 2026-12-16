"""Ручний прогін правил на живих даних: допомагає підібрати слова, вагу та поріг."""
import argparse
import logging

import httpx

from leadgen.client import ProzorroApiError, ProzorroClient, start_offset
from leadgen.config import SearchRules
from leadgen.filters import is_open_candidate, is_relevant
from leadgen.models import Lead, Tender
from leadgen.scoring import score_tender

logging.basicConfig(level=logging.WARNING)


def main() -> None:
    parser = argparse.ArgumentParser(description="Прогін правил пошуку лідів на живому API")
    parser.add_argument("--hours", type=int, default=3, help="скільки годин фіду переглянути")
    parser.add_argument("--max-pages", type=int, default=30, help="ліміт сторінок фіду по 100")
    parser.add_argument("--max-details", type=int, default=150, help="ліміт запитів деталей")
    args = parser.parse_args()
    rules = SearchRules()

    scanned = 0
    candidates: dict[str, str] = {}  # id -> dateModified; словник прибирає повтори одного тендера
    with ProzorroClient() as client:
        pages = client.iter_feed_pages(start_offset(args.hours), limit=100)
        for number, page in enumerate(pages, start=1):
            scanned += len(page.records)
            for record in page.records:
                if is_open_candidate(record, rules):
                    candidates[record["id"]] = record["dateModified"]
            if number >= args.max_pages:
                print(f"УВАГА: зупинились на ліміті {args.max_pages} сторінок, фід не дочитано")
                break

        leads: list[Lead] = []
        fetched = 0
        for tender_id in list(candidates)[: args.max_details]:
            try:
                tender = Tender.from_api(client.get_tender(tender_id))
            except (httpx.HTTPError, ProzorroApiError) as exc:
                print(f"пропускаю {tender_id}: {exc}")
                continue
            fetched += 1
            if is_relevant(tender, rules):
                leads.append(score_tender(tender, rules))

    print(f"\nпереглянуто записів фіду: {scanned}")
    print(f"відкритих унікальних тендерів: {len(candidates)}")
    print(f"запитано деталей: {fetched}")
    print(f"пройшли фільтр: {len(leads)}\n")

    for lead in sorted(leads, key=lambda item: item.score, reverse=True):
        mark = "*" if lead.score >= rules.min_score else " "
        tender = lead.tender
        print(f"[{mark}] оцінка {lead.score} | {tender.title}")
        print(f"      замовник: {tender.buyer_name} | сума: {tender.amount} {tender.currency}")
        print(f"      причини: {'; '.join(lead.reasons)}")
        print(f"      {tender.url}\n")


if __name__ == "__main__":
    main()
