"""Розвідка №2: поля тендера, білий список opt_fields, стартовий offset, статуси."""
import json
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import httpx

BASE_URL = "https://public-api.prozorro.gov.ua/api/2.5/tenders"
FIXTURES_DIR = Path("tests/fixtures")
DELAY_SECONDS = 0.5


def try_fetch(label: str, params: dict[str, Any]) -> dict[str, Any] | None:
    """GET до фіду. Якщо сервер відповів помилкою, друкуємо її і повертаємо None."""
    time.sleep(DELAY_SECONDS)
    try:
        response = httpx.get(BASE_URL, params=params, timeout=30.0)
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        print(f"[{label}] HTTP {exc.response.status_code}: {exc.response.text[:200]}")
        return None
    return response.json()


def inspect_saved_detail() -> None:
    """Читає вже збережений тендер з диска, мережа не потрібна."""
    print("\n=== A. Структура збереженого тендера ===")
    raw = json.loads((FIXTURES_DIR / "tender_detail_raw.json").read_text(encoding="utf-8"))
    tender = raw["data"]
    print("title:", tender.get("title"))
    print("procurementMethodType:", tender.get("procurementMethodType"))
    print("status:", tender.get("status"))
    print("value:", tender.get("value"))
    print("tenderPeriod:", tender.get("tenderPeriod"))

    entity = tender.get("procuringEntity", {})
    print("procuringEntity, ключі:", list(entity.keys()))
    print("procuringEntity.name:", entity.get("name"))
    print("procuringEntity.identifier:", entity.get("identifier"))

    items = tender.get("items", [])
    print("кількість items:", len(items))
    if items:
        print("items[0], ключі:", list(items[0].keys()))
        print("items[0].classification:", items[0].get("classification"))


def check_opt_fields() -> None:
    """Перевіряємо, які з запитаних полів фід реально віддає через opt_fields."""
    print("\n=== B. Які поля фід віддає через opt_fields ===")
    wanted = "status,title,value,items,procuringEntity,tenderID,procurementMethodType,tenderPeriod"
    data = try_fetch("opt_fields", {"descending": 1, "limit": 1, "opt_fields": wanted})
    if data and data["data"]:
        print("запитували:", wanted)
        print("прийшло:", list(data["data"][0].keys()))


def check_start_offset() -> None:
    """Перевіряємо, чи можна задати стартовий offset часом, щоб не читати реєстр з 2016 року."""
    print("\n=== C. Чи можна задати стартовий offset часом ===")
    hour_ago = datetime.now(timezone.utc) - timedelta(hours=1)
    variants = {
        "unix-число": str(hour_ago.timestamp()),
        "ISO-рядок": hour_ago.isoformat(),
    }
    for label, offset in variants.items():
        data = try_fetch(label, {"limit": 2, "offset": offset})
        if data and data["data"]:
            print(f"[{label}] offset={offset}")
            print(f"  перший запис: dateModified={data['data'][0]['dateModified']}")
        elif data is not None:
            print(f"[{label}] порожня відповідь")


def check_statuses() -> None:
    """Дивимось, які статуси й типи процедур зустрічаються в останніх 100 записах."""
    print("\n=== D. Статуси й типи процедур в останніх 100 записах ===")
    data = try_fetch(
        "statuses",
        {"descending": 1, "limit": 100, "opt_fields": "status,procurementMethodType"},
    )
    if not data:
        return
    records = data["data"]
    print("status:", Counter(r.get("status") for r in records).most_common())
    print(
        "procurementMethodType:",
        Counter(r.get("procurementMethodType") for r in records).most_common(),
    )


def main() -> None:
    inspect_saved_detail()
    check_opt_fields()
    check_start_offset()
    check_statuses()


if __name__ == "__main__":
    main()
