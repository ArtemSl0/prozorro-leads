"""Прибирає контактні дані з фікстур перед комітом (не зберігаємо персональні дані)."""
import json
from pathlib import Path
from typing import Any

FIXTURES_DIR = Path("tests/fixtures")


def strip_key(node: Any, key: str) -> Any:
    """Рекурсивно видаляє ключ з усіх вкладених словників і списків."""
    if isinstance(node, dict):
        return {k: strip_key(v, key) for k, v in node.items() if k != key}
    if isinstance(node, list):
        return [strip_key(item, key) for item in node]
    return node


def main() -> None:
    for path in sorted(FIXTURES_DIR.glob("*.json")):
        original = path.read_text(encoding="utf-8")
        cleaned = strip_key(json.loads(original), "contactPoint")
        path.write_text(json.dumps(cleaned, ensure_ascii=False, indent=2), encoding="utf-8")
        status = "був і видалений" if "contactPoint" in original else "не знайдено"
        print(f"{path.name}: contactPoint {status}")


if __name__ == "__main__":
    main()
