"""Моделі даних: Tender (тендер з API) і Lead (тендер з оцінкою)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any


def _parse_datetime(raw: str | None) -> datetime | None:
    """Перетворює рядок ISO 8601 з часовим поясом на datetime. Порожнє значення дає None."""
    return datetime.fromisoformat(raw) if raw else None


@dataclass(frozen=True, slots=True)
class Tender:
    id: str
    tender_id: str
    title: str
    description: str
    status: str
    procurement_method: str
    amount: float | None
    currency: str
    buyer_name: str
    buyer_edrpou: str
    cpv_codes: tuple[str, ...]
    item_descriptions: tuple[str, ...]
    tender_end: datetime | None
    date_modified: datetime

    @property
    def url(self) -> str:
        return f"https://prozorro.gov.ua/uk/tender/{self.tender_id}"

    @property
    def search_text(self) -> str:
        """Весь текст тендера в нижньому регістрі, для пошуку ключових слів."""
        parts = (self.title, self.description, *self.item_descriptions)
        return " ".join(parts).lower()

    @property
    def focus_text(self) -> str:
        """Назва й позиції (без довгого опису, де часто шаблонні фрази), нижній регістр."""
        return " ".join((self.title, *self.item_descriptions)).lower()

    @classmethod
    def from_api(cls, data: dict[str, Any]) -> Tender:
        value = data.get("value") or {}
        entity = data.get("procuringEntity") or {}
        identifier = entity.get("identifier") or {}
        period = data.get("tenderPeriod") or {}
        items = data.get("items") or []

        return cls(
            id=data["id"],
            tender_id=data.get("tenderID", ""),
            title=data.get("title", ""),
            description=data.get("description", ""),
            status=data.get("status", ""),
            procurement_method=data.get("procurementMethodType", ""),
            amount=value.get("amount"),
            currency=value.get("currency", "UAH"),
            buyer_name=entity.get("name", ""),
            buyer_edrpou=identifier.get("id", ""),
            cpv_codes=tuple(
                dict.fromkeys(
                    item["classification"]["id"]
                    for item in items
                    if item.get("classification", {}).get("id")
                )
            ),
            item_descriptions=tuple(item.get("description", "") for item in items),
            tender_end=_parse_datetime(period.get("endDate")),
            date_modified=datetime.fromisoformat(data["dateModified"]),
        )


@dataclass(frozen=True, slots=True)
class Lead:
    """Тендер, який пройшов фільтри, разом з оцінкою і поясненням оцінки."""

    tender: Tender
    score: int
    reasons: tuple[str, ...]
