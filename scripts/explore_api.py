"""Одноразовий скрипт: дивимось, як насправді виглядає відповідь Prozorro API."""
import json
from pathlib import Path
from typing import Any

import httpx

BASE_URL = "https://public-api.prozorro.gov.ua/api/2.5/tenders"
FIXTURES_DIR = Path("tests/fixtures")


def fetch(url: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    """Надсилає GET-запит і повертає тіло відповіді як словник."""
    response = httpx.get(url, params=params, timeout=30.0)
    response.raise_for_status()  # помилка 4xx/5xx одразу стає винятком
    return response.json()


def save(name: str, payload: dict[str, Any]) -> None:
    """Зберігає відповідь у tests/fixtures, пізніше це стане тестовою фікстурою."""
    FIXTURES_DIR.mkdir(parents=True, exist_ok=True)
    path = FIXTURES_DIR / name
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"збережено -> {path}")


def main() -> None:
    # 1. Сторінка фіду: 5 останніх змінених тендерів
    feed = fetch(BASE_URL, {"descending": 1, "limit": 5})
    print("ключі відповіді:", list(feed.keys()))
    print("перший елемент фіду:", feed["data"][0])
    print("next_page:", feed.get("next_page"))
    save("feed_page_raw.json", feed)

    # 2. Той самий фід, але просимо додаткові поля прямо у фіді
    feed_opt = fetch(
        BASE_URL,
        {"descending": 1, "limit": 5, "opt_fields": "status,title,value"},
    )
    print("перший елемент з opt_fields:", feed_opt["data"][0])

    # 3. Повні дані одного тендера
    tender_id = feed["data"][0]["id"]
    detail = fetch(f"{BASE_URL}/{tender_id}")
    print("ключі тендера:", list(detail["data"].keys()))
    save("tender_detail_raw.json", detail)


if __name__ == "__main__":
    main()
