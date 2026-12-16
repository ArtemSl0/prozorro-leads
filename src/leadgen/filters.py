"""Фільтри: відсікаємо те, що точно не лід, і знаходимо збіги за CPV та ключовими словами."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from leadgen.config import SearchRules
from leadgen.models import Tender


def is_open_candidate(record: dict[str, Any], rules: SearchRules) -> bool:
    """Швидкий відбір за записом фіду, ще ДО запиту деталей.

    Лише відкриті процедури з конкуренцією: на прямі закупівлі подати пропозицію не можна.
    """
    return (
        record.get("status") in rules.open_statuses
        and record.get("procurementMethodType") not in rules.excluded_methods
    )


def matching_cpv(tender: Tender, rules: SearchRules) -> tuple[str, ...]:
    """CPV-коди з потрібних груп (72*, 48*), крім виключених (інтернет, мережі)."""
    return tuple(
        code
        for code in tender.cpv_codes
        if code.startswith(rules.cpv_prefixes) and not code.startswith(rules.cpv_excluded_prefixes)
    )


def core_cpv(codes: tuple[str, ...], rules: SearchRules) -> tuple[str, ...]:
    """Підмножина кодів, що належать до ядра: розробка та супровід ПЗ."""
    return tuple(code for code in codes if code.startswith(rules.cpv_core_prefixes))


def find_keywords(text: str, rules: SearchRules) -> tuple[str, ...]:
    """Ключові основи, що трапляються в тексті. Текст має бути вже в нижньому регістрі."""
    return tuple(keyword for keyword in rules.keywords if keyword in text)


def amount_ok(tender: Tender, rules: SearchRules) -> bool:
    """Бюджет не менший за мінімум. Якщо суми немає, тендер не відкидаємо (не знаємо)."""
    return tender.amount is None or tender.amount >= rules.min_amount


def is_relevant(tender: Tender, rules: SearchRules, now: datetime | None = None) -> bool:
    """Чи варто тендер оцінювати: відкритий, не прострочений, достатній бюджет і є збіг."""
    now = now or datetime.now(timezone.utc)

    # Статус із деталей перевіряємо ще раз: між фідом і запитом деталей він міг змінитись
    if tender.status not in rules.open_statuses:
        return False
    if tender.procurement_method in rules.excluded_methods:
        return False
    if tender.tender_end is not None and tender.tender_end <= now:
        return False
    if not amount_ok(tender, rules):
        return False

    return bool(matching_cpv(tender, rules)) or bool(find_keywords(tender.focus_text, rules))
