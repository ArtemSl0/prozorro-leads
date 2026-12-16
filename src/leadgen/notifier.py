"""Дайджест для людини: CSV-файл (Telegram додамо окремим кроком, якщо вистачить часу)."""
from __future__ import annotations

import csv
import sqlite3
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

COLUMNS = (
    "score",
    "title",
    "buyer_name",
    "buyer_edrpou",
    "amount",
    "currency",
    "tender_end",
    "reasons",
    "url",
)


def _clean(value: object) -> object:
    """Для текстів прибирає переноси рядків і зайві пробіли, щоб запис був в одному рядку."""
    if isinstance(value, str):
        return " ".join(value.split())  # split() без аргументів ріже по будь-яких пробілах і переносах
    return value


def write_csv(rows: Sequence[sqlite3.Row], directory: Path, now: datetime | None = None) -> Path:
    """Пише лідів у CSV. Час у назві файлу, щоб другий запуск за день не затирав перший."""
    directory.mkdir(parents=True, exist_ok=True)
    stamp = (now or datetime.now()).strftime("%Y-%m-%d_%H%M")
    path = directory / f"digest_{stamp}.csv"

    with path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file)
        writer.writerow(COLUMNS)
        for row in rows:
            writer.writerow([_clean(row[column]) for column in COLUMNS])
    return path
