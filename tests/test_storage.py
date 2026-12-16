"""Тести сховища на базі в пам'яті: ні файлів, ні мережі."""
from collections.abc import Callable

from leadgen.models import Lead, Tender
from leadgen.storage import Storage


def make_lead(make_tender: Callable[..., Tender]) -> Lead:
    return Lead(tender=make_tender(), score=5, reasons=("тест",))


def test_offset_is_saved_and_updated() -> None:
    storage = Storage(":memory:")
    assert storage.get_offset() is None

    storage.set_offset("A")
    storage.set_offset("B")

    assert storage.get_offset() == "B"


def test_saving_same_lead_twice_does_not_duplicate(make_tender: Callable[..., Tender]) -> None:
    storage = Storage(":memory:")
    lead = make_lead(make_tender)

    assert storage.save_lead(lead) is True
    assert storage.save_lead(lead) is False
    assert len(storage.pending_leads()) == 1


def test_exported_leads_leave_pending_list(make_tender: Callable[..., Tender]) -> None:
    storage = Storage(":memory:")
    lead = make_lead(make_tender)
    storage.save_lead(lead)

    storage.mark_exported([lead.tender.id])

    assert storage.pending_leads() == []


def test_seen_tracking() -> None:
    storage = Storage(":memory:")
    assert not storage.is_seen("abc")

    storage.mark_seen("abc")

    assert storage.is_seen("abc")
