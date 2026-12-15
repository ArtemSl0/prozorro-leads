"""Ручна перевірка клієнта на живому API: 3 сторінки по 5 записів і один тендер."""
import logging

from leadgen.client import ProzorroClient, start_offset

logging.basicConfig(level=logging.INFO)


def main() -> None:
    with ProzorroClient() as client:
        first_id = None
        pages = client.iter_feed_pages(start_offset(hours_back=1), limit=5)
        for number, page in enumerate(pages, start=1):
            print(f"сторінка {number}: {len(page.records)} записів, next_offset={page.next_offset}")
            first_id = first_id or page.records[0]["id"]
            if number == 3:
                break

        if first_id:
            tender = client.get_tender(first_id)
            print("тендер:", tender.get("tenderID"), "|", tender.get("title"))


if __name__ == "__main__":
    main()
