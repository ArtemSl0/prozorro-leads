"""HTTP-клієнт для Prozorro API: пагінація за offset та повтори з експоненційною затримкою."""
from __future__ import annotations

import logging
import random
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from types import TracebackType
from typing import Any

import httpx

BASE_URL = "https://public-api.prozorro.gov.ua/api/2.5/tenders"
RETRY_STATUS_CODES = frozenset({429, 500, 502, 503, 504})
FEED_FIELDS = "status,procurementMethodType"
MAX_BACKOFF_SECONDS = 60.0

logger = logging.getLogger(__name__)


class ProzorroApiError(Exception):
    """API не відповів успішно навіть після всіх повторів."""


@dataclass(frozen=True, slots=True)
class FeedPage:
    """Одна сторінка фіду: записи (id, dateModified, status...) і закладка на наступну."""

    records: tuple[dict[str, Any], ...]
    next_offset: str


def start_offset(hours_back: int, now: datetime | None = None) -> str:
    """Стартова закладка 'N годин тому' у форматі unix-часу (так працює offset фіду)."""
    moment = (now or datetime.now(timezone.utc)) - timedelta(hours=hours_back)
    return str(moment.timestamp())


class ProzorroClient:
    """Клієнт до публічного API. Усі запити йдуть через _get_json (пауза + повтори)."""

    def __init__(
        self,
        delay_seconds: float = 0.5,
        max_retries: int = 5,
        backoff_base: float = 1.0,
        http: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._delay = delay_seconds
        self._max_retries = max_retries
        self._backoff_base = backoff_base
        # http і sleep можна підмінити: так тести не ходять у мережу і не чекають
        self._http = http or httpx.Client(timeout=30.0)
        self._sleep = sleep

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> ProzorroClient:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()

    def _backoff(self, attempt: int) -> float:
        """Затримка перед повтором: base * 2^спроба + випадкова добавка, але не більше стелі."""
        jitter = random.uniform(0, 1)
        return min(MAX_BACKOFF_SECONDS, self._backoff_base * 2**attempt + jitter)

    @staticmethod
    def _retry_after(response: httpx.Response) -> float | None:
        """Якщо сервер сам сказав, скільки чекати (заголовок Retry-After у секундах), слухаємось."""
        raw = response.headers.get("Retry-After")
        try:
            return min(MAX_BACKOFF_SECONDS, float(raw)) if raw else None
        except ValueError:
            return None

    def _get_json(self, url: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        """GET з паузою перед запитом і повторами на тимчасових помилках."""
        last_error = ""
        for attempt in range(self._max_retries + 1):
            self._sleep(self._delay)
            wait: float
            try:
                response = self._http.get(url, params=params)
            except httpx.TransportError as exc:  # таймаут, обрив з'єднання, DNS
                last_error = f"мережева помилка: {exc!r}"
                wait = self._backoff(attempt)
            else:
                if response.status_code not in RETRY_STATUS_CODES:
                    # 2xx повертаємо; 4xx (наприклад 404) не повторюємо: це помилка запиту, а не збій
                    response.raise_for_status()
                    return response.json()
                last_error = f"HTTP {response.status_code}"
                wait = self._retry_after(response) or self._backoff(attempt)

            if attempt < self._max_retries:
                logger.warning(
                    "%s (спроба %d з %d), чекаю %.1f с",
                    last_error, attempt + 1, self._max_retries + 1, wait,
                )
                self._sleep(wait)

        raise ProzorroApiError(f"{url}: {last_error}, вичерпано {self._max_retries + 1} спроб")

    def iter_feed_pages(self, offset: str, limit: int = 100) -> Iterator[FeedPage]:
        """Віддає сторінки фіду по черзі, поки не дійде до кінця (порожня сторінка)."""
        while True:
            payload = self._get_json(
                BASE_URL,
                {"offset": offset, "limit": limit, "opt_fields": FEED_FIELDS},
            )
            records = tuple(payload.get("data", []))
            if not records:
                return
            offset = payload["next_page"]["offset"]
            yield FeedPage(records=records, next_offset=offset)

    def get_tender(self, tender_id: str) -> dict[str, Any]:
        return self._get_json(f"{BASE_URL}/{tender_id}")["data"]
