"""Тести фільтрів."""
import json
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path

from leadgen.config import SearchRules
from leadgen.filters import find_keywords, is_open_candidate, is_relevant, matching_cpv
from leadgen.models import Tender

RULES = SearchRules()
FIXTURES_DIR = Path(__file__).parent / "fixtures"


def test_open_candidate_accepts_competitive_open_tender() -> None:
    record = {"status": "active.tendering", "procurementMethodType": "aboveThreshold"}
    assert is_open_candidate(record, RULES)


def test_open_candidate_rejects_completed_and_direct_purchases() -> None:
    assert not is_open_candidate({"status": "complete", "procurementMethodType": "priceQuotation"}, RULES)
    assert not is_open_candidate({"status": "active", "procurementMethodType": "reporting"}, RULES)


def test_matching_cpv_by_prefix(make_tender: Callable[..., Tender]) -> None:
    tender = make_tender(cpv_codes=("72212000-4", "09310000-5", "48000000-8"))
    assert matching_cpv(tender, RULES) == ("72212000-4", "48000000-8")


def test_keywords_match_ukrainian_word_forms() -> None:
    # Одна основа ловить різні відмінки
    assert find_keywords("розробка системи автоматизації документообігу", RULES) == ("автоматизаці",)
    assert find_keywords("послуги з автоматизацію обліку", RULES) == ("автоматизаці",)


def test_relevant_by_cpv(make_tender: Callable[..., Tender], now: datetime) -> None:
    assert is_relevant(make_tender(cpv_codes=("72212000-4",)), RULES, now)


def test_relevant_by_keyword(make_tender: Callable[..., Tender], now: datetime) -> None:
    assert is_relevant(make_tender(title="Впровадження CRM-системи"), RULES, now)


def test_not_relevant_without_any_match(make_tender: Callable[..., Tender], now: datetime) -> None:
    assert not is_relevant(make_tender(title="Закупівля паперу"), RULES, now)


def test_not_relevant_when_budget_too_small(make_tender: Callable[..., Tender], now: datetime) -> None:
    assert not is_relevant(make_tender(cpv_codes=("72212000-4",), amount=10_000.0), RULES, now)


def test_not_relevant_when_deadline_passed(make_tender: Callable[..., Tender], now: datetime) -> None:
    expired = make_tender(cpv_codes=("72212000-4",), tender_end=now - timedelta(hours=1))
    assert not is_relevant(expired, RULES, now)


def test_not_relevant_when_status_closed(make_tender: Callable[..., Tender], now: datetime) -> None:
    assert not is_relevant(make_tender(cpv_codes=("72212000-4",), status="complete"), RULES, now)


def test_real_fixture_electricity_is_not_a_lead(now: datetime) -> None:
    raw = json.loads((FIXTURES_DIR / "tender_detail_raw.json").read_text(encoding="utf-8"))
    tender = Tender.from_api(raw["data"])
    assert not is_relevant(tender, RULES, now)


def test_internet_provider_cpv_is_excluded(make_tender: Callable[..., Tender], now: datetime) -> None:
    assert not is_relevant(make_tender(cpv_codes=("72410000-7",)), RULES, now)


def test_keyword_only_in_description_is_ignored(
    make_tender: Callable[..., Tender], now: datetime
) -> None:
    tender = make_tender(title="Електрична енергія", description="інформація на веб-сайті")
    assert not is_relevant(tender, RULES, now)
