"""ادمین کارت را به هارم اضافه یا از آن کم می‌کند. تکرار آیدی یعنی کپی اضافه."""

from __future__ import annotations

from collections import Counter

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

import config
from core.audit import audit, channel_log
from core.formatting import clip, esc, roster_line, user_link
from core.panels import action, bind, btn, create, drop, markup, renderer
from core.perms import gate, has_perm
from core.rules import parse_id_list
from core.targets import target_from
from core.timeutils import fmt_stamp, utcnow
from core.transfer import give_cards, take_cards
from core.users import ensure_user_id, fetch_characters
from services.cards import decorate

router = Router(name="give")


def _lines(ids: list[int], chars: dict[int, dict]) -> tuple[list[str], list[int]]:
    lines = []
    missing = []
    for character_id in ids:
        raw = chars.get(int(character_id))
        if not raw:
            missing.append(int(character_id))
            continue
        view = decorate(raw)
        lines.append(roster_line(view["character_id"], view["name"], view.get("rarity"), view.get("event")))
    return lines, missing


async def _form(message: Message, command: CommandObject, kind: str) -> None:
    perm = "give" if kind == "give" else "remove"
    if not await gate(message, perm):
        return
    found = await target_from(message, message.bot, command.args)
    if not found:
        await message.reply(f"Reply to someone with /{kind} 12 12 40, or pass their id first.")
        return
    target_id, name, username, rest = found
    if target_id == message.bot.id:
        await message.reply("The bot doesn't keep a harem.")
        return
    ids = parse_id_list(rest, config.MAX_GIVE_BATCH)
    if not ids:
        await message.reply(f"Put character ids after the command. Up to {config.MAX_GIVE_BATCH}, spaces between them.")
        return
    chars = await fetch_characters(ids)
    lines, missing = _lines(ids, chars)
    if missing:
        await message.reply("Unknown ids: " + ", ".join(f"<code>{item}</code>" for item in missing))
        return
    await ensure_user_id(target_id, name, username)
    verb = "Give" if kind == "give" else "Remove"
    text = clip(
        f"✦ <b>{verb}</b> ✦\n\n"
        f"Target  {user_link(target_id, name)}  <code>{target_id}</code>\n"
        f"Cards  <b>{len(ids)}</b>\n\n" + "\n".join(lines),
        3900,
    )
    session = create(
        actor_id=message.from_user.id,
        kind=kind,
        data={
            "target_id": target_id,
            "target_name": name,
            "ids": ids,
            "actor_name": " ".join(part for part in (message.from_user.first_name or "Admin", message.from_user.last_name or "") if part),
        },
    )
    keyboard = markup([[btn(session["token"], "✅ Confirm", "yes"), btn(session["token"], "✖ Cancel", "no")]])
    sent = await message.reply(text, reply_markup=keyboard)
    bind(session, sent, media=False)


@renderer("give")
async def render_give(session: dict):
    return None, None


@renderer("remove")
async def render_remove(session: dict):
    return None, None


@router.message(Command("give"))
async def give_cmd(message: Message, command: CommandObject) -> None:
    await _form(message, command, "give")


@router.message(Command("remove"))
async def remove_cmd(message: Message, command: CommandObject) -> None:
    await _form(message, command, "remove")


async def _cancel(callback, session, word: str) -> None:
    drop(session["token"])
    try:
        await callback.message.edit_text(f"✖ {word} cancelled.", reply_markup=None)
    except Exception:
        pass
    await callback.answer()


@action("give", "no")
async def give_no(callback, session, arg, state) -> None:
    await _cancel(callback, session, "Give")


@action("remove", "no")
async def remove_no(callback, session, arg, state) -> None:
    await _cancel(callback, session, "Remove")


def _log_body(data: dict, title: str, rows: list[str]) -> str:
    return clip(
        f"{title}\n"
        f"Admin  {user_link(data.get('actor_id') or 0, data.get('actor_name'))}\n"
        f"Target  {user_link(data['target_id'], data.get('target_name'))}\n"
        f"🕒 {fmt_stamp(utcnow())}\n\n" + "\n".join(rows),
        3500,
    )


@action("give", "yes")
async def give_yes(callback, session, arg, state) -> None:
    if not has_perm(callback.from_user.id, "give"):
        await callback.answer("Access denied.", show_alert=True)
        return
    data = session["data"]
    data["actor_id"] = callback.from_user.id
    chars = await fetch_characters(data["ids"])
    accepted = [int(item) for item in data["ids"] if int(item) in chars]
    rejected = [int(item) for item in data["ids"] if int(item) not in chars]
    if not accepted:
        await callback.answer("None of those cards still exist.", show_alert=True)
        return
    await give_cards(int(data["target_id"]), accepted)
    counts = Counter(accepted)
    rows = []
    for character_id, copies in counts.items():
        view = decorate(chars[character_id])
        rows.append(f"✅ {roster_line(character_id, view['name'], view.get('rarity'), view.get('event'))} ×{copies}")
    for character_id in rejected:
        rows.append(f"❌ <code>{character_id}</code> no longer exists")
    text = clip("✅ <b>Given.</b>\n\n" + "\n".join(rows), 3900)
    await audit(
        callback.from_user.id,
        "give",
        f"to {data['target_id']}: {accepted}",
        target_id=data["target_id"],
        ids=accepted,
    )
    drop(session["token"])
    try:
        await callback.message.edit_text(text, reply_markup=None)
    except Exception:
        pass
    await callback.answer("Given")
    await channel_log(callback.bot, config.GIVE_LOG_CHANNEL_ID, _log_body(data, "🎁 <b>GIVE</b>", rows))


@action("remove", "yes")
async def remove_yes(callback, session, arg, state) -> None:
    if not has_perm(callback.from_user.id, "remove"):
        await callback.answer("Access denied.", show_alert=True)
        return
    data = session["data"]
    data["actor_id"] = callback.from_user.id
    removed, missing = await take_cards(int(data["target_id"]), [int(item) for item in data["ids"]])
    chars = await fetch_characters(removed + missing)
    rows = []
    for character_id, copies in Counter(removed).items():
        raw = chars.get(character_id)
        if raw:
            view = decorate(raw)
            rows.append(f"✅ removed {roster_line(character_id, view['name'], view.get('rarity'), view.get('event'))} ×{copies}")
        else:
            rows.append(f"✅ removed <code>{character_id}</code> ×{copies}")
    for character_id, copies in Counter(missing).items():
        rows.append(f"❌ <code>{character_id}</code> ×{copies} not in their harem")
    if not rows:
        rows.append("<i>Nothing to remove.</i>")
    text = clip("🗑 <b>Remove finished.</b>\n\n" + "\n".join(rows), 3900)
    await audit(
        callback.from_user.id,
        "remove",
        f"from {data['target_id']}: removed {removed} missing {missing}",
        target_id=data["target_id"],
        removed=removed,
        missing=missing,
    )
    drop(session["token"])
    try:
        await callback.message.edit_text(text, reply_markup=None)
    except Exception:
        pass
    await callback.answer("Done")
    await channel_log(callback.bot, config.GIVE_LOG_CHANNEL_ID, _log_body(data, "🗑 <b>REMOVE</b>", rows))
