"""Спільні заготовки для тестів."""
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from typing import Any

import pytest

from leadgen.models import Tender

NOW = datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc)


@pytest.fixture
def now() -> datetime:
    """Зафіксований 'зараз', щоб тести не залежали від реального часу."""
    return NOW


@pytest.fixture
def make_tender() -> Callable[..., Tender]:
    """Фабрика тендерів: беремо розумні типові значення й змінюємо лише потрібне в тесті."""

    def factory(**overrides: Any) -> Tender:
        values: dict[str, Any] = {
            "id": "t1",
            "tender_id": "UA-2026-12-15-000001-a",
            "title": "Тендер",
            "description": "",
            "status": "active.tendering",
            "procurement_method": "aboveThreshold",
            "amount": 500_000.0,
            "currency": "UAH",
            "buyer_name": "Тестовий замовник",
            "buyer_edrpou": "12345678",
            "cpv_codes": (),
            "item_descriptions": (),
            "tender_end": NOW + timedelta(days=5),
            "date_modified": NOW,
        }
        values.update(overrides)
        return Tender(**values)

    return factory
