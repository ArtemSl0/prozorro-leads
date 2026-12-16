"""Тести скорингу."""
from collections.abc import Callable
from datetime import datetime

from leadgen.config import SearchRules
from leadgen.models import Tender
from leadgen.scoring import score_tender

RULES = SearchRules()


def test_cpv_alone_reaches_threshold(make_tender: Callable[..., Tender], now: datetime) -> None:
    lead = score_tender(make_tender(cpv_codes=("72212000-4",)), RULES, now)
    assert lead.score >= RULES.min_score


def test_keyword_in_title_not_double_counted(make_tender: Callable[..., Tender], now: datetime) -> None:
    lead = score_tender(
        make_tender(
            title="Автоматизація",
            description="автоматизація процесів",
            amount=None,  # без суми, щоб бонус за бюджет не заважав
            tender_end=None,  # без дедлайну, щоб не було бонусу за час
        ),
        RULES,
        now,
    )
    assert lead.score == 2  # лише за назву, повтор в описі не додає балів


def test_more_evidence_gives_higher_score(make_tender: Callable[..., Tender], now: datetime) -> None:
    weak = score_tender(make_tender(cpv_codes=("72212000-4",)), RULES, now)
    strong = score_tender(
        make_tender(cpv_codes=("72212000-4",), title="Автоматизація обліку", amount=2_000_000.0),
        RULES,
        now,
    )
    assert strong.score > weak.score


def test_reasons_explain_the_score(make_tender: Callable[..., Tender], now: datetime) -> None:
    lead = score_tender(make_tender(cpv_codes=("72212000-4",), title="CRM для відділу"), RULES, now)
    assert any("CPV" in reason for reason in lead.reasons)
    assert any("crm" in reason for reason in lead.reasons)


def test_core_cpv_scores_higher_than_adjacent(make_tender: Callable[..., Tender], now: datetime) -> None:
    core = score_tender(make_tender(cpv_codes=("72212000-4",)), RULES, now)
    adjacent = score_tender(make_tender(cpv_codes=("48514000-4",)), RULES, now)
    assert core.score > adjacent.score
