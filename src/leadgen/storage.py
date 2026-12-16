"""Сховище на SQLite: пам'ятає закладку у фіді, переглянуті тендери й ліди."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from leadgen.models import Lead

SCHEMA = """
CREATE TABLE IF NOT EXISTS state (      -- закладка (offset) та інші налаштування
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS seen (       -- тендери, деталі яких ми вже дивились
    id TEXT PRIMARY KEY
);
CREATE TABLE IF NOT EXISTS leads (      -- знайдені ліди
    id           TEXT PRIMARY KEY,
    tender_id    TEXT NOT NULL,
    title        TEXT NOT NULL,
    buyer_name   TEXT NOT NULL,
    buyer_edrpou TEXT NOT NULL,
    amount       REAL,
    currency     TEXT NOT NULL,
    score        INTEGER NOT NULL,
    reasons      TEXT NOT NULL,
    url          TEXT NOT NULL,
    tender_end   TEXT,
    found_at     TEXT NOT NULL,
    exported_at  TEXT                   -- порожнє, поки лід не потрапив у дайджест
);
"""


class Storage:
    """Обгортка над SQLite-файлом. Усі запити до бази живуть лише тут."""

    def __init__(self, path: Path | str) -> None:
        if str(path) != ":memory:":  # ":memory:" це база в оперативній пам'яті (для тестів)
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(path))
        self._conn.row_factory = sqlite3.Row  # рядки доступні за назвою колонки
        self._conn.executescript(SCHEMA)

    def close(self) -> None:
        self._conn.close()

    # --- закладка у фіді ---
    def get_offset(self) -> str | None:
        row = self._conn.execute("SELECT value FROM state WHERE key = 'offset'").fetchone()
        return row["value"] if row else None

    def set_offset(self, offset: str) -> None:
        with self._conn:  # блок with сам робить commit (або rollback при помилці)
            self._conn.execute(
                "INSERT INTO state (key, value) VALUES ('offset', ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (offset,),
            )

    # --- переглянуті тендери ---
    def is_seen(self, tender_id: str) -> bool:
        row = self._conn.execute("SELECT 1 FROM seen WHERE id = ?", (tender_id,)).fetchone()
        return row is not None

    def mark_seen(self, tender_id: str) -> None:
        with self._conn:
            self._conn.execute("INSERT OR IGNORE INTO seen (id) VALUES (?)", (tender_id,))

    # --- ліди ---
    def save_lead(self, lead: Lead) -> bool:
        """Зберігає лід. Повертає True, якщо він новий, і False, якщо такий уже був."""
        tender = lead.tender
        with self._conn:
            cursor = self._conn.execute(
                "INSERT OR IGNORE INTO leads (id, tender_id, title, buyer_name, buyer_edrpou, "
                "amount, currency, score, reasons, url, tender_end, found_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    tender.id,
                    tender.tender_id,
                    tender.title,
                    tender.buyer_name,
                    tender.buyer_edrpou,
                    tender.amount,
                    tender.currency,
                    lead.score,
                    "; ".join(lead.reasons),
                    tender.url,
                    tender.tender_end.isoformat() if tender.tender_end else None,
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
        return cursor.rowcount == 1  # 1 означає, що рядок вставлено, 0 означає, що вже існував

    def pending_leads(self) -> list[sqlite3.Row]:
        """Ліди, які ще не потрапили в дайджест, найкращі зверху."""
        return self._conn.execute(
            "SELECT * FROM leads WHERE exported_at IS NULL ORDER BY score DESC, amount DESC"
        ).fetchall()

    def mark_exported(self, ids: list[str]) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._conn:
            self._conn.executemany(
                "UPDATE leads SET exported_at = ? WHERE id = ?", [(now, i) for i in ids]
            )
