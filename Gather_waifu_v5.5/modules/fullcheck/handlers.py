"""Export every current holder of a card as a JSON document."""

from __future__ import annotations

import json

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import BufferedInputFile, Message

from core.audit import audit
from core.catalog import catalog
from core.db import db
from core.formatting import esc, rarity_line
from core.perms import gate
from core.timeutils import utcnow
from services.cards import decorate

router = Router(name="fullcheck")


@router.message(Command("fullcheck"))
async def fullcheck(message: Message, command: CommandObject) -> None:
    if not await gate(message, "fullcheck"):
        return

    raw_id = (command.args or "").strip()
    if not raw_id.isdigit() or len(raw_id.split()) != 1 or int(raw_id) <= 0:
        await message.reply(
            "╭─「 🧾 ᴄᴀʀᴅ ʜᴏʟᴅᴇʀ ᴇxᴘᴏʀᴛ 」\n"
            "╰─ Usage: /fullcheck 7"
        )
        return

    character_id = int(raw_id)
    raw_character = await db.characters.find_one({"character_id": character_id})
    if not raw_character:
        await message.reply(f"✕ No card with ID <code>{character_id}</code> exists.")
        return

    character = decorate(raw_character)
    pipeline = [
        {"$match": {"harem": character_id}},
        {
            "$project": {
                "_id": 0,
                "user_id": 1,
                "first_name": 1,
                "last_name": 1,
                "display_name": 1,
                "username": 1,
                "copies": {
                    "$size": {
                        "$filter": {
                            "input": {"$ifNull": ["$harem", []]},
                            "as": "card_id",
                            "cond": {"$eq": ["$$card_id", character_id]},
                        }
                    }
                },
            }
        },
        {"$sort": {"copies": -1, "user_id": 1}},
    ]
    holders = await db.users.aggregate(pipeline).to_list(length=None)

    normalized_holders = []
    total_copies = 0
    for holder in holders:
        first_name = holder.get("first_name") or "Player"
        last_name = holder.get("last_name")
        display_name = holder.get("display_name") or " ".join(
            part for part in (first_name, last_name or "") if part
        )
        copies = int(holder.get("copies") or 0)
        total_copies += copies
        normalized_holders.append(
            {
                "user_id": int(holder["user_id"]),
                "display_name": display_name,
                "first_name": first_name,
                "last_name": last_name,
                "username": holder.get("username"),
                "copies": copies,
            }
        )

    collection = catalog.collections.get(character.get("collection_id"))
    rarity = character.get("rarity") or {}
    event = character.get("event") or None
    payload = {
        "schema_version": 1,
        "generated_at": utcnow().isoformat(),
        "card": {
            "character_id": character_id,
            "name": character.get("name"),
            "collection": collection.get("name") if collection else "Unknown",
            "rarity": rarity.get("name") if rarity else None,
            "event": event.get("name") if event else None,
            "total_gathers": int(character.get("total_gathers") or 0),
        },
        "summary": {
            "holder_count": len(normalized_holders),
            "total_copies_in_harems": total_copies,
        },
        "holders": normalized_holders,
    }
    content = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
    filename = f"fullcheck_{character_id}.json"
    caption = (
        "╭─「 🧾 ғᴜʟʟ ᴄʜᴇᴄᴋ 」\n"
        f"├─ 🆔 <b>Card:</b> <code>{character_id}</code> · {esc(character.get('name'))}\n"
        f"├─ ✨ <b>Rarity:</b> {rarity_line(rarity)}\n"
        f"├─ 👥 <b>Holders:</b> {len(normalized_holders):,}\n"
        f"├─ 🎴 <b>Total copies:</b> {total_copies:,}\n"
        "╰─ JSON export attached."
    )
    await message.answer_document(BufferedInputFile(content, filename=filename), caption=caption)
    await audit(
        message.from_user.id,
        "fullcheck",
        f"exported card #{character_id}: {len(normalized_holders)} holders / {total_copies} copies",
        character_id=character_id,
        holder_count=len(normalized_holders),
        total_copies=total_copies,
    )
