"""Налаштування проєкту: значення з .env та бізнес-правила пошуку лідів."""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True, slots=True)
class SearchRules:
    """Що вважаємо потенційним лідом. Правила окремо від коду, щоб їх легко міняти."""

    # Усі CPV, які взагалі розглядаємо: 72* (ІТ-послуги) і 48* (програмне забезпечення)
    cpv_prefixes: tuple[str, ...] = ("72", "48")
    # Ядро: 722* це розробка ПЗ, консалтинг, аналіз систем, супровід. Саме це наш профіль
    cpv_core_prefixes: tuple[str, ...] = ("722",)
    # Виключаємо: 724* це інтернет і провайдери, 727* це комп'ютерні мережі та канали зв'язку
    cpv_excluded_prefixes: tuple[str, ...] = ("724", "727")
    keywords: tuple[str, ...] = (
        "автоматизаці",
        "веб-застосунк",
        "веб-сайт",
        "вебсайт",
        "crm",
        "чат-бот",
        "чатбот",
        "інтеграці",
    )
    # Статуси, коли на тендер ще можна подати пропозицію
    open_statuses: frozenset[str] = frozenset({"active", "active.enquiries", "active.tendering"})
    # Прямі закупівлі без конкуренції: виконавця вже обрано, не лід
    excluded_methods: frozenset[str] = frozenset({"reporting", "negotiation", "negotiation.quick"})
    min_amount: float = 100_000.0
    min_score: int = 4


@dataclass(frozen=True, slots=True)
class Settings:
    """Параметри запуску: шляхи, паузи, секрети. Беруться з .env."""

    db_path: Path
    request_delay_seconds: float
    lookback_hours: int
    telegram_bot_token: str | None
    telegram_chat_id: str | None

    @property
    def telegram_enabled(self) -> bool:
        """Telegram вмикається лише якщо задані і токен, і chat id."""
        return bool(self.telegram_bot_token and self.telegram_chat_id)


def load_settings() -> Settings:
    """Читає .env (якщо він є) і збирає Settings. Відсутні значення замінюються типовими."""
    load_dotenv()
    return Settings(
        db_path=Path(os.getenv("DB_PATH", "data/leads.sqlite3")),
        request_delay_seconds=float(os.getenv("REQUEST_DELAY_SECONDS", "0.5")),
        lookback_hours=int(os.getenv("LOOKBACK_HOURS", "24")),
        telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN") or None,
        telegram_chat_id=os.getenv("TELEGRAM_CHAT_ID") or None,
    )
