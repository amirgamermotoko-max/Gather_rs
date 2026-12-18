"""چیدمان دکمه‌ها و خواندن اموجی عادی یا پرمیوم."""

from __future__ import annotations

from core.rules import interpret_emoji


def columns(buttons: list, size: int) -> list[list]:
    rows: list[list] = []
    row: list = []
    width = max(1, size)
    for button in buttons:
        row.append(button)
        if len(row) == width:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    return rows


def emoji_from_message(message) -> tuple[str, str | None]:
    text = message.text or ""
    for entity in message.entities or []:
        kind = getattr(entity.type, "value", entity.type)
        custom_id = getattr(entity, "custom_emoji_id", None)
        if kind == "custom_emoji" and custom_id:
            fragment = text[entity.offset : entity.offset + entity.length] or "✨"
            return (fragment or "✨")[:16], str(custom_id)
    return interpret_emoji(text, None)
