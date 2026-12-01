"""Безопасное чтение и запись JSON в UTF-8."""

import json
from pathlib import Path

from .errors import PlacementError


def read_json(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise PlacementError(f"Не удалось прочитать {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise PlacementError(f"Корень JSON должен быть объектом: {path}")
    return value


def write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    try:
        temporary.write_text(
            json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        temporary.replace(path)
    except (OSError, TypeError, ValueError) as exc:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
        raise PlacementError(f"Не удалось записать {path}: {exc}") from exc
