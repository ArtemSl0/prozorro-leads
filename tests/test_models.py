"""Тести парсингу тендера на збереженій фікстурі."""
import json
from pathlib import Path
from typing import Any

from leadgen.models import Tender

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def load_detail() -> dict[str, Any]:
    raw = json.loads((FIXTURES_DIR / "tender_detail_raw.json").read_text(encoding="utf-8"))
    return raw["data"]


def test_from_api_parses_basic_fields() -> None:
    tender = Tender.from_api(load_detail())

    assert tender.status == "active.tendering"
    assert tender.amount == 673750.0
    assert tender.buyer_edrpou == "43934956"
    assert tender.cpv_codes == ("09310000-5",)
    assert tender.url.startswith("https://prozorro.gov.ua/uk/tender/")


def test_from_api_handles_missing_optional_fields() -> None:
    minimal = {"id": "abc", "dateModified": "2026-12-15T16:06:03+02:00"}

    tender = Tender.from_api(minimal)

    assert tender.amount is None
    assert tender.cpv_codes == ()
    assert tender.tender_end is None
