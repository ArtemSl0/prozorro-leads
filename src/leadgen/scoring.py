"""Оцінка тендера простими прозорими правилами: кожен бал можна пояснити менеджеру."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from leadgen.config import SearchRules
from leadgen.filters import core_cpv, find_keywords, matching_cpv
from leadgen.models import Lead, Tender

CORE_CPV_POINTS = 3  # розробка, консалтинг, супровід ПЗ (722*)
OTHER_CPV_POINTS = 1  # суміжні коди: ліцензії, обробка даних тощо
TITLE_KEYWORD_POINTS = 2  # за кожне ключове слово в назві
TITLE_KEYWORD_MAX = 4
BODY_KEYWORD_POINTS = 1  # за кожне слово лише в описі чи позиціях
BODY_KEYWORD_MAX = 2
BIG_BUDGET_MULTIPLIER = 5  # бюджет у 5+ разів більший за мінімум дає бонус
BIG_BUDGET_POINTS = 1
MIN_DAYS_LEFT = 2  # стільки днів до кінця прийому пропозицій, щоб встигнути підготуватись
TIME_POINTS = 1


def score_tender(tender: Tender, rules: SearchRules, now: datetime | None = None) -> Lead:
    """Рахує оцінку й одночасно записує, за що нараховано бали (reasons)."""
    now = now or datetime.now(timezone.utc)
    score = 0
    reasons: list[str] = []

    cpv = matching_cpv(tender, rules)
    core = core_cpv(cpv, rules)
    if core:
        score += CORE_CPV_POINTS
        reasons.append(f"CPV (розробка/супровід ПЗ): {', '.join(core)}")
    elif cpv:
        score += OTHER_CPV_POINTS
        reasons.append(f"CPV (суміжний): {', '.join(cpv)}")

    in_title = find_keywords(tender.title.lower(), rules)
    # Слова, що вже зараховані за назву, вдруге не рахуємо
    in_body = tuple(
        keyword for keyword in find_keywords(tender.search_text, rules) if keyword not in in_title
    )
    if in_title:
        score += min(TITLE_KEYWORD_MAX, TITLE_KEYWORD_POINTS * len(in_title))
        reasons.append(f"у назві: {', '.join(in_title)}")
    if in_body:
        score += min(BODY_KEYWORD_MAX, BODY_KEYWORD_POINTS * len(in_body))
        reasons.append(f"в описі: {', '.join(in_body)}")

    if tender.amount is not None and tender.amount >= rules.min_amount * BIG_BUDGET_MULTIPLIER:
        score += BIG_BUDGET_POINTS
        reasons.append(f"великий бюджет: {tender.amount:,.0f} {tender.currency}")

    if tender.tender_end is not None and tender.tender_end - now >= timedelta(days=MIN_DAYS_LEFT):
        score += TIME_POINTS
        reasons.append("є час підготувати пропозицію")

    return Lead(tender=tender, score=score, reasons=tuple(reasons))
