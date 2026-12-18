"""Card upload wizard with catalogue matching and a glass-button selection flow."""

from __future__ import annotations

import difflib
import re
import time

from aiogram import Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from pymongo.errors import DuplicateKeyError

import config
from core.audit import audit
from core.catalog import by_name, catalog, events_sorted, rarities_sorted, similar_name
from core.db import db
from core.formatting import character_sheet, clip, esc
from core.media import detect_media, detect_thumbnail_file_id, send_file
from core.panels import action, bind, btn, create, drop, markup, redraw, renderer
from core.perms import gate, has_perm, owner_gate
from core.rules import name_parts, norm_name, parse_upload_meta
from core.ui import columns
from core.wizards import Wizard, ask_media, ask_text, finish, media_sink, text_sink
from services.cards import insert_character, preview_next_id
from services.catalog_ops import CatalogError, clean_name, create_collection

router = Router(name="upload")
_PAGE_SIZE = 8


@router.message(Command("migdbhash"))
async def migrate_database_media_hashes(message: Message) -> None:
    """Owner-only, resumable backfill of media fingerprints on old characters."""
    if not await owner_gate(message):
        return
    from services.media_hash import migrate_character_media_hashes

    status = await message.reply(
        "🧬 <b>Media fingerprint migration started.</b>\n"
        "Only missing/outdated hash fields in the <code>characters</code> collection are updated."
    )

    last_progress = None

    async def progress(scanned: int, updated: int, failed: int, skipped: int) -> None:
        nonlocal last_progress
        snapshot = (scanned, updated, failed, skipped)
        if snapshot == last_progress:
            return
        last_progress = snapshot
        try:
            await status.edit_text(
                "🧬 <b>Media fingerprint migration</b>\n\n"
                f"Scanned: <b>{scanned:,}</b>\n"
                f"Updated: <b>{updated:,}</b>\n"
                f"Failed: <b>{failed:,}</b>\n"
                f"Skipped (changed during migration): <b>{skipped:,}</b>"
            )
        except Exception:
            # A Telegram progress edit failure must not cancel the DB migration.
            pass

    try:
        report = await migrate_character_media_hashes(message.bot, progress=progress)
    except Exception as exc:
        await status.edit_text(
            "❌ <b>Media fingerprint migration stopped.</b>\n"
            f"<code>{esc(str(exc)[:700])}</code>\n"
            "You can run <code>/migdbhash</code> again; completed cards are left intact."
        )
        return

    await status.edit_text(
        "✅ <b>Media fingerprint migration complete.</b>\n\n"
        f"Scanned: <b>{report['scanned']:,}</b>\n"
        f"Updated: <b>{report['updated']:,}</b>\n"
        f"Failed: <b>{report['failed']:,}</b>\n"
        f"Skipped: <b>{report['skipped']:,}</b>\n\n"
        "Failed cards can be retried by running <code>/migdbhash</code> again."
    )


def _sheet(data: dict, character_id: int) -> str:
    collection = catalog.collections.get(data.get("collection_id"))
    rarity = catalog.rarities.get(data.get("rarity_id"))
    event = catalog.events.get(data.get("event_id")) if data.get("event_id") else None
    fake = {"character_id": character_id, "name": data["name"]}
    collection_name = collection["name"] if collection else (data.get("new_collection_name") or "Unknown")
    return character_sheet(
        fake,
        collection_name,
        rarity,
        event,
    )


def _candidate_text(candidate: dict) -> str:
    return f"{candidate['name']} · {candidate['collection_name']}"


async def _find_candidates(query: str, *, strict_fuzzy: bool = False) -> list[dict]:
    """Find exact/substring matches first, then use a bounded fuzzy fallback.

    strict_fuzzy is reserved for /find: typo matches must be close to the
    requested character name, while upload and Request Art keep their legacy
    matching behavior.
    """
    folded = norm_name(query)
    if not folded:
        return []
    tokens = [token for token in name_parts(folded) if len(token) >= 2]
    clauses = [{"name_lower": {"$regex": re.escape(folded), "$options": "i"}}]
    clauses.extend(
        {"name_lower": {"$regex": re.escape(token), "$options": "i"}}
        for token in tokens
        if token != folded
    )
    projection = {"character_id": 1, "name": 1, "name_lower": 1, "collection_id": 1}
    docs = await db.characters.find({"$or": clauses}, projection).sort("character_id", 1).limit(250).to_list(250)

    if not docs:
        # A typo-tolerant fallback. The archive normally remains small enough
        # for this bounded scan; it is never used when an indexed match exists.
        docs = await db.characters.find({}, projection).sort("character_id", 1).limit(5000).to_list(5000)

    ranked: dict[tuple[str, int], tuple[float, dict]] = {}
    for doc in docs:
        name = str(doc.get("name") or "").strip()
        name_folded = norm_name(doc.get("name_lower") or name)
        if not name or doc.get("collection_id") is None:
            continue
        if name_folded == folded:
            score = 1.0
        elif folded in name_folded:
            score = 0.96 - min(0.15, (len(name_folded) - len(folded)) / max(1, len(name_folded)) * 0.15)
        elif tokens and all(token in name_folded for token in tokens):
            score = 0.90
        elif strict_fuzzy:
            # For a one-word query, compare it with each complete name part
            # (so "Subaro" can match "Subaru", but not an unrelated name).
            # For multi-word queries, compare the full phrase instead of
            # accepting a high score from just one unrelated word pair.
            name_tokens = name_parts(name_folded)
            if len(tokens) == 1:
                score = max(
                    (difflib.SequenceMatcher(None, folded, part).ratio() for part in name_tokens),
                    default=difflib.SequenceMatcher(None, folded, name_folded).ratio(),
                )
            else:
                score = difflib.SequenceMatcher(None, folded, name_folded).ratio()
            if score < 0.80:
                continue
        else:
            score = max(
                difflib.SequenceMatcher(None, folded, name_folded).ratio(),
                *(difflib.SequenceMatcher(None, token, part).ratio() for token in tokens for part in name_parts(name_folded)),
            ) if tokens else difflib.SequenceMatcher(None, folded, name_folded).ratio()
        if score < 0.48:
            continue
        collection = catalog.collections.get(int(doc["collection_id"]))
        if not collection:
            continue
        key = (name_folded, int(doc["collection_id"]))
        candidate = {
            "character_id": int(doc["character_id"]),
            "name": name,
            "name_lower": name_folded,
            "collection_id": int(doc["collection_id"]),
            "collection_name": collection["name"],
            "score": round(score, 4),
        }
        current = ranked.get(key)
        if current is None or score > current[0]:
            ranked[key] = (score, candidate)

    result = [item[1] for item in ranked.values()]
    result.sort(key=lambda item: (-item["score"], item["name_lower"], item["collection_name"].lower()))
    return result[:80]


async def _open_panel(message: Message, data: dict, step: str, token: str | None = None) -> dict | None:
    gaps, next_id = await preview_next_id() if step == "confirm" else ([], 0)
    data["step"] = step
    data["page"] = 0
    data["page_key"] = "page"
    if step == "confirm":
        data["gaps"] = gaps
        data["next_id"] = next_id

    # Returning from a glass panel to text input must reuse the very same
    # media message; only the initial upload creates a new panel message.
    if token and token != "upload":
        from core.panels import SESSIONS, edit_bound

        session = SESSIONS.get(token)
        if not session or session.get("kind") != "upload":
            await message.reply("That upload panel expired. Start /upload again.")
            return
        previous_data = session["data"]
        session["data"] = data
        session["expires"] = time.time() + 1800
        text, keyboard = await render_upload(session)
        try:
            await edit_bound(message.bot, session, text, keyboard)
        except Exception:
            session["data"] = previous_data
            await message.reply("I couldn't refresh the upload panel. Please retry from the panel or restart /upload.")
            return None
        return session

    session = create(
        actor_id=message.from_user.id,
        kind="upload",
        media=True,
        data=data,
    )
    text, keyboard = await render_upload(session)
    sent = await send_file(
        message.bot,
        message.chat.id,
        data["file_id"],
        data["file_type"],
        text,
        reply_markup=keyboard,
        reply_to=message.message_id,
    )
    bind(session, sent, media=True)
    return session


def _match_existing_collection(name: str) -> tuple[str, dict | None]:
    cleaned = clean_name(name, 60)
    exact = by_name(catalog.collections, cleaned)
    if exact:
        return cleaned, exact
    similar = similar_name(cleaned, catalog.collections)
    if similar:
        for doc in catalog.collections.values():
            if doc.get("name") == similar:
                return cleaned, doc
    return cleaned, None


async def _new_collection_or_existing(name: str) -> dict:
    cleaned, existing = _match_existing_collection(name)
    if existing:
        return existing
    try:
        return await create_collection(cleaned)
    except CatalogError:
        # A concurrent upload may have created the matching collection while
        # this wizard was waiting; resolve it once more before reporting error.
        _cleaned, existing = _match_existing_collection(cleaned)
        if existing:
            return existing
        raise


@renderer("upload")
async def render_upload(session: dict):
    data = session["data"]
    token = session["token"]
    step = data.get("step") or "confirm"

    if step == "candidates":
        matches = data.get("matches") or []
        chunk_start = int(data.get("page") or 0) * _PAGE_SIZE
        chunk = matches[chunk_start : chunk_start + _PAGE_SIZE]
        pages = max(1, (len(matches) + _PAGE_SIZE - 1) // _PAGE_SIZE)
        lines = [
            "✦ <b>Choose the matching character</b> ✦",
            f"Found <b>{len(matches)}</b> possible matches for <code>{esc(data.get('search_query'))}</code>.",
            "Choose the correct name and collection:",
            "",
        ]
        buttons = []
        for candidate in chunk:
            lines.append(f"├─ <b>{esc(candidate['name'])}</b> · {esc(candidate['collection_name'])}")
            buttons.append(btn(token, _candidate_text(candidate)[:32], "pick", candidate["character_id"]))
        rows = columns(buttons, 1)
        nav = []
        if data.get("page", 0) > 0:
            nav.append(btn(token, "‹ Prev", "pv"))
        if data.get("page", 0) < pages - 1:
            nav.append(btn(token, "Next ›", "nx"))
        if nav:
            rows.append(nav)
        rows.append([btn(token, "‹ Back", "back"), btn(token, "✖ Close", "no")])
        lines.append(f"\n<i>Page {int(data.get('page') or 0) + 1}/{pages}</i>")
        return clip("\n".join(lines), 1000), markup(rows)

    if step == "rarity":
        rarities = rarities_sorted()
        page = max(0, int(data.get("page") or 0))
        start = page * _PAGE_SIZE
        chunk = rarities[start : start + _PAGE_SIZE]
        pages = max(1, (len(rarities) + _PAGE_SIZE - 1) // _PAGE_SIZE)
        collection = catalog.collections.get(data.get("collection_id"))
        collection_label = collection.get("name") if collection else data.get("new_collection_name") or "Unknown collection"
        text = (
            "✦ <b>Choose rarity</b> ✦\n\n"
            f"<b>{esc(data.get('name') or 'New character')}</b> · "
            f"{esc(collection_label)}\n\n"
            "Select a rarity from the existing catalogue."
        )
        buttons = [btn(token, f"{item.get('emoji') or '✨'} {item['name']}"[:30], "rare", item["rarity_id"]) for item in chunk]
        rows = columns(buttons, 2)
        nav = []
        if page > 0:
            nav.append(btn(token, "‹ Prev", "pv"))
        if page < pages - 1:
            nav.append(btn(token, "Next ›", "nx"))
        if nav:
            rows.append(nav)
        rows.append([btn(token, "‹ Back", "back"), btn(token, "✖ Close", "no")])
        return clip(text + f"\n\n<i>Page {page + 1}/{pages}</i>", 1000), markup(rows)

    if step == "artist_input":
        text = (
            "✦ <b>Artist information</b> ✦\n\n"
            f"<b>{esc(data.get('name') or 'New character')}</b>\n"
            "Send a registered artist's numeric Telegram user ID, or send <b>none</b> if no artist should be listed.\n\n"
            "Register artists first with /addartist. The uploader and the artist are recorded separately."
        )
        return clip(text, 1000), markup([[btn(token, "‹ Back", "back"), btn(token, "✖ Close", "no")]])

    if step == "event":
        events = events_sorted()
        page = max(0, int(data.get("page") or 0))
        start = page * _PAGE_SIZE
        chunk = events[start : start + _PAGE_SIZE]
        pages = max(1, (len(events) + _PAGE_SIZE - 1) // _PAGE_SIZE)
        rarity = catalog.rarities.get(data.get("rarity_id"))
        collection = catalog.collections.get(data.get("collection_id"))
        collection_label = collection["name"] if collection else data.get("new_collection_name") or "Unknown"
        text = (
            "✦ <b>Choose event</b> ✦\n\n"
            f"<b>{esc(data.get('name') or 'New character')}</b>\n"
            f"{esc(collection_label)} · "
            f"{esc(rarity['name'] if rarity else 'Unknown rarity')}\n\n"
            "Choose an event, or select None."
        )
        buttons = [btn(token, f"{item.get('emoji') or '🎭'} {item['name']}"[:30], "event", item["event_id"]) for item in chunk]
        rows = columns(buttons, 2)
        rows.append([btn(token, "None", "eventnone")])
        nav = []
        if page > 0:
            nav.append(btn(token, "‹ Prev", "pv"))
        if page < pages - 1:
            nav.append(btn(token, "Next ›", "nx"))
        if nav:
            rows.append(nav)
        rows.append([btn(token, "‹ Back", "back"), btn(token, "✖ Close", "no")])
        return clip(text + f"\n\n<i>Page {page + 1}/{pages}</i>", 1000), markup(rows)

    text = (
        "✦ <b>Confirm upload</b> ✦\n\n"
        f"{_sheet(data, data['next_id'])}\n\n"
        "Next id continues the sequence. A gap id reuses a hole left by a deleted card."
    )
    rows = [[btn(token, f"➕ Next {data['next_id']}", "next")]]
    gap_buttons = [btn(token, f"Gap {gap}", "id", gap) for gap in data.get("gaps") or []]
    rows.extend(columns(gap_buttons, 3))
    rows.append([btn(token, "‹ Back", "back"), btn(token, "✖ Close", "no")])
    return clip(text, 1000), markup(rows)


async def _wait_for_artist(message: Message, state: FSMContext, token: str) -> None:
    from core import memory
    from core.panels import SESSIONS
    from core.wizards import Wizard, enter

    session = SESSIONS.get(token)
    if not session or session.get("kind") != "upload":
        return
    enter(message.chat.id, message.from_user.id)
    await state.set_state(Wizard.text)
    await state.update_data(token=token, purpose="upload_artist")


async def _artist_profile(bot, artist_id: int) -> str | None:
    """Resolve only registered artists; uploader and artist identities stay separate."""
    from services.artists import artist_name

    return await artist_name(int(artist_id))


@text_sink("upload_artist")
async def upload_artist(message: Message, state: FSMContext, token: str) -> None:
    from core.panels import SESSIONS, edit_bound

    session = SESSIONS.get(token)
    if not session or session.get("kind") != "upload" or session.get("data", {}).get("step") != "artist_input":
        await finish(state, message)
        await message.reply("That upload panel expired. Start /upload again.")
        return
    raw = (message.text or "").strip()
    artist_id = None
    artist_name = None
    if raw.casefold() not in {"none", "no", "skip", "-"}:
        if not raw.isdigit() or int(raw) <= 0:
            await message.reply("Send a positive numeric Telegram user ID, or send <b>none</b>.")
            return
        artist_id = int(raw)
        artist_name = await _artist_profile(message.bot, artist_id)
        if not artist_name:
            await message.reply("That user is not registered as an artist. Use /addartist first, or send <b>none</b>.")
            return

    await finish(state, message)
    data = session["data"]
    data["artist_id"] = artist_id
    data["artist_name"] = artist_name
    data["step"] = "confirm"
    data["page"] = 0
    gaps, next_id = await preview_next_id()
    data["gaps"] = gaps
    data["next_id"] = next_id
    text, keyboard = await render_upload(session)
    try:
        await edit_bound(message.bot, session, text, keyboard)
    except Exception:
        await message.reply("Artist details were received, but the upload panel could not be refreshed. Restart /upload.")


@router.message(Command("upload"))
async def upload_cmd(message: Message, state: FSMContext) -> None:
    if not await gate(message, "upload"):
        return
    if not config.DATABASE_CHANNEL_ID:
        await message.reply("DATABASE_CHANNEL_ID is empty in config.py.")
        return
    if not catalog.rarities:
        await message.reply("Add at least one rarity before uploading the first card.")
        return
    await ask_media(
        state,
        message,
        "upload",
        "upload_file",
        "✦ <b>Upload</b>\n\nSend the card as a photo, video, or GIF.",
    )


@media_sink("upload_file")
async def upload_file(message: Message, state: FSMContext, token: str) -> None:
    found = detect_media(message)
    if not found:
        await message.reply("I need a photo, video, or GIF. /cancel stops this.")
        return
    file_type, file_id = found
    await state.set_state(Wizard.text)
    await state.update_data(
        file_type=file_type,
        file_id=file_id,
        thumbnail_source_file_id=detect_thumbnail_file_id(message),
        purpose="upload_name",
        token=token,
    )
    await message.reply(
        "Send the full card line, or just its name / part of its name.\n\n"
        "<code>Name | Collection | Rarity</code>\n"
        "<code>Name | Collection | Rarity | Event</code>\n"
        "Or search with <code>Hatsune</code> / <code>Miku</code>.\n"
        "For a new character, send <code>Full Name | Collection</code>."
    )


@text_sink("upload_name")
async def upload_name(message: Message, state: FSMContext, token: str) -> None:
    state_data = await state.get_data()
    media_data = {
        "file_id": state_data["file_id"],
        "file_type": state_data["file_type"],
        "thumbnail_source_file_id": state_data.get("thumbnail_source_file_id"),
    }
    raw = (message.text or "").strip()

    # Keep the legacy complete metadata syntax supported.
    parsed = parse_upload_meta(raw)
    if parsed:
        name, collection_name, rarity_name, event_name = parsed
        collection = by_name(catalog.collections, collection_name)
        rarity = by_name(catalog.rarities, rarity_name)
        event = by_name(catalog.events, event_name) if event_name else None
        problems = []
        if not collection:
            problems.append(f"Collection <b>{esc(collection_name)}</b> doesn't exist.")
        if not rarity:
            problems.append(f"Rarity <b>{esc(rarity_name)}</b> doesn't exist.")
        if event_name and not event:
            problems.append(f"Event <b>{esc(event_name)}</b> doesn't exist. Leave it off, or add it first.")
        if problems:
            await message.reply("\n".join(problems))
            return
        await finish(state, message)
        session = await _open_panel(
            message,
            {
                **media_data,
                "name": name,
                "collection_id": collection["collection_id"],
                "rarity_id": rarity["rarity_id"],
                "event_id": event["event_id"] if event else None,
                "matches": [],
                "selection_origin": "legacy",
            },
            "artist_input",
            token=token,
        )
        if session:
            await _wait_for_artist(message, state, session["token"])
        return

    pieces = [part.strip() for part in raw.split("|")]
    if len(pieces) == 2 and all(pieces):
        try:
            name = clean_name(pieces[0], 80)
            cleaned_collection, collection = _match_existing_collection(pieces[1])
        except CatalogError as exc:
            await message.reply(esc(exc.message))
            return
        await finish(state, message)
        await _open_panel(
            message,
            {
                **media_data,
                "name": name,
                "collection_id": collection["collection_id"] if collection else None,
                "new_collection_name": None if collection else cleaned_collection,
                "rarity_id": None,
                "event_id": None,
                "matches": [],
                "selection_origin": "new",
            },
            "rarity",
            token=token,
        )
        return

    if "|" in raw:
        await message.reply(
            "Use <code>Name | Collection</code> for a new character, or "
            "<code>Name | Collection | Rarity [| Event]</code> for a complete entry."
        )
        return

    matches = await _find_candidates(raw)
    if not matches:
        await message.reply(
            "No existing character matched that name, so I couldn't identify its collection.\n"
            "Send the full name and collection like this:\n"
            "<code>Hatsune Miku | Vocaloid</code>\n"
            "A new collection is created only when no matching collection already exists."
        )
        return

    await finish(state, message)
    if len(matches) == 1:
        selected = matches[0]
        await _open_panel(
            message,
            {
                **media_data,
                "name": selected["name"],
                "collection_id": selected["collection_id"],
                "rarity_id": None,
                "event_id": None,
                "matches": matches,
                "search_query": raw,
                "selection_origin": "candidate",
            },
            "rarity",
            token=token,
        )
        return

    await _open_panel(
        message,
        {
            **media_data,
            "name": "",
            "collection_id": None,
            "rarity_id": None,
            "event_id": None,
            "matches": matches,
            "search_query": raw,
            "selection_origin": "candidate",
        },
        "candidates",
        token=token,
    )


@text_sink("upload_new_meta")
async def upload_new_meta(message: Message, state: FSMContext, token: str) -> None:
    from core.panels import SESSIONS, edit_bound

    session = SESSIONS.get(token)
    if not session or session.get("kind") != "upload":
        await finish(state, message)
        await message.reply("That upload panel expired. Start /upload again.")
        return
    parts = [part.strip() for part in (message.text or "").split("|")]
    if len(parts) != 2 or not all(parts):
        await message.reply("Send exactly <code>Full Name | Collection</code>.")
        return
    try:
        name = clean_name(parts[0], 80)
        cleaned_collection, collection = _match_existing_collection(parts[1])
    except CatalogError as exc:
        await message.reply(esc(exc.message))
        return
    await finish(state, message)
    data = session["data"]
    data.update({
        "name": name,
        "collection_id": collection["collection_id"] if collection else None,
        "new_collection_name": None if collection else cleaned_collection,
        "rarity_id": None,
        "event_id": None,
        "step": "rarity",
        "page": 0,
        "selection_origin": "new",
    })
    text, keyboard = await render_upload(session)
    try:
        await edit_bound(message.bot, session, text, keyboard)
    except Exception:
        await message.reply("The details were saved, but the upload panel could not be refreshed. Please restart /upload.")


async def _commit(callback, session, character_id: int | None) -> None:
    if not has_perm(callback.from_user.id, "upload"):
        await callback.answer("Access denied.", show_alert=True)
        return
    data = session["data"]
    if data.get("step") != "confirm":
        await callback.answer("This upload step has expired. Reopen the upload panel.", show_alert=True)
        return
    if character_id is not None and await db.characters.find_one({"character_id": int(character_id)}, {"_id": 1}):
        gaps, next_id = await preview_next_id()
        data["gaps"] = gaps
        data["next_id"] = next_id
        await redraw(callback, session, "That id was just taken.", alert=True)
        return
    rarity = catalog.rarities.get(data.get("rarity_id"))
    if not rarity:
        await callback.answer("That rarity disappeared. Go back and choose another.", show_alert=True)
        return
    event_id = data.get("event_id")
    event = catalog.events.get(event_id) if event_id else None
    if event_id and not event:
        await callback.answer("That event disappeared. Go back and choose another.", show_alert=True)
        return

    collection = catalog.collections.get(data.get("collection_id"))
    if not collection and data.get("new_collection_name"):
        try:
            collection = await _new_collection_or_existing(data["new_collection_name"])
            data["collection_id"] = collection["collection_id"]
            data["new_collection_name"] = None
        except CatalogError as exc:
            await callback.answer(exc.message, show_alert=True)
            return
    if not collection:
        await callback.answer("That collection disappeared. Go back and choose another.", show_alert=True)
        return
    try:
        doc = await insert_character(
            callback.bot,
            character_id=character_id,
            file_id=data["file_id"],
            file_type=data["file_type"],
            name=data["name"],
            collection=collection,
            rarity=rarity,
            event=event,
            uploader_id=callback.from_user.id,
            uploader=" ".join(part for part in (callback.from_user.first_name or "Admin", callback.from_user.last_name or "") if part),
            thumbnail_source_file_id=data.get("thumbnail_source_file_id"),
            artist_id=data.get("artist_id"),
            artist_name=data.get("artist_name"),
        )
    except DuplicateKeyError:
        await callback.answer("That id was just taken.", show_alert=True)
        return
    except Exception as exc:
        await callback.answer("Upload failed.", show_alert=True)
        await callback.message.answer(f"❌ Archive failed.\n<code>{esc(exc)}</code>")
        return
    drop(session["token"])
    await audit(
        callback.from_user.id,
        "upload",
        f"#{doc['character_id']} {doc['name']}",
        character_id=doc["character_id"],
        name=doc["name"],
        collection_id=doc["collection_id"],
        rarity_id=doc["rarity_id"],
        event_id=doc.get("event_id"),
    )
    try:
        await callback.message.edit_caption(
            caption=(f"✅ <b>Card archived.</b>\n{_sheet(data, doc['character_id'])}")[:1024],
            reply_markup=None,
        )
    except Exception:
        pass
    await callback.answer("Uploaded")


@action("upload", "pick")
async def choose_candidate(callback, session, arg, state) -> None:
    if not has_perm(callback.from_user.id, "upload"):
        await callback.answer("Access denied.", show_alert=True)
        return
    try:
        candidate_id = int(arg)
    except (TypeError, ValueError):
        await callback.answer("Invalid character selection.", show_alert=True)
        return
    selected = next((item for item in session["data"].get("matches") or [] if int(item["character_id"]) == candidate_id), None)
    if not selected:
        await callback.answer("That match is no longer available.", show_alert=True)
        return
    session["data"].update(
        {
            "name": selected["name"],
            "collection_id": selected["collection_id"],
            "rarity_id": None,
            "event_id": None,
            "step": "rarity",
            "page": 0,
            "selection_origin": "candidate",
        }
    )
    await redraw(callback, session)


@action("upload", "rare")
async def choose_rarity(callback, session, arg, state) -> None:
    if not has_perm(callback.from_user.id, "upload"):
        await callback.answer("Access denied.", show_alert=True)
        return
    try:
        rarity_id = int(arg)
    except (TypeError, ValueError):
        await callback.answer("Invalid rarity.", show_alert=True)
        return
    if rarity_id not in catalog.rarities:
        await callback.answer("That rarity no longer exists.", show_alert=True)
        return
    session["data"]["rarity_id"] = rarity_id
    session["data"]["step"] = "event"
    session["data"]["page"] = 0
    await redraw(callback, session)


@action("upload", "event")
async def choose_event(callback, session, arg, state) -> None:
    if not has_perm(callback.from_user.id, "upload"):
        await callback.answer("Access denied.", show_alert=True)
        return
    try:
        event_id = int(arg)
    except (TypeError, ValueError):
        await callback.answer("Invalid event.", show_alert=True)
        return
    if event_id not in catalog.events:
        await callback.answer("That event no longer exists.", show_alert=True)
        return
    await _show_artist_input(callback, session, state, event_id)


@action("upload", "eventnone")
async def choose_no_event(callback, session, arg, state) -> None:
    await _show_artist_input(callback, session, state, None)


async def _show_artist_input(callback, session, state, event_id: int | None) -> None:
    if not has_perm(callback.from_user.id, "upload"):
        await callback.answer("Access denied.", show_alert=True)
        return
    data = session["data"]
    from core.wizards import Wizard, enter

    data["event_id"] = event_id
    data["step"] = "artist_input"
    data["page"] = 0
    enter(callback.message.chat.id, callback.from_user.id)
    await state.set_state(Wizard.text)
    await state.update_data(token=session["token"], purpose="upload_artist")
    await redraw(callback, session, "Now send a registered artist's user ID, or none.")


@action("upload", "back")
async def go_back(callback, session, arg, state) -> None:
    data = session["data"]
    step = data.get("step")
    if step == "artist_input":
        await finish(state, callback.message)
        data["step"] = "event"
        data["page"] = 0
        await redraw(callback, session)
        return
    if step == "candidates":
        await ask_text(
            state,
            callback.message,
            session["token"],
            "upload_name",
            "↩️ Send another character name / fragment, or enter <code>Name | Collection | Rarity</code>.",
        )
        from core.panels import edit_bound

        await edit_bound(
            callback.bot,
            session,
            "↩️ <b>Waiting for another character name.</b>\nSend a full or partial name in the chat.",
            None,
        )
        await state.update_data(
            file_id=data["file_id"],
            file_type=data["file_type"],
            thumbnail_source_file_id=data.get("thumbnail_source_file_id"),
        )
        await callback.answer()
        return
    if step == "rarity":
        if data.get("selection_origin") == "new":
            await ask_text(
                state,
                callback.message,
                session["token"],
                "upload_new_meta",
                "↩️ Update the new character details. Send <code>Full Name | Collection</code>.",
            )
            from core.panels import edit_bound

            await edit_bound(
                callback.bot,
                session,
                "↩️ <b>Waiting for character details.</b>\nSend <code>Full Name | Collection</code> in the chat.",
                None,
            )
            await callback.answer()
            return
        data["step"] = "candidates"
        data["page"] = 0
    elif step == "event":
        data["step"] = "rarity"
        data["page"] = 0
    elif step == "confirm":
        data["step"] = "event"
        data["page"] = 0
    else:
        await callback.answer()
        return
    await redraw(callback, session)


@action("upload", "next")
async def choose_next(callback, session, arg, state) -> None:
    await _commit(callback, session, None)


@action("upload", "id")
async def choose_gap(callback, session, arg, state) -> None:
    if not arg or not str(arg).isdigit():
        await callback.answer()
        return
    await _commit(callback, session, int(arg))


@action("upload", "no")
async def cancel_upload(callback, session, arg, state) -> None:
    await finish(state, callback.message)
    drop(session["token"])
    try:
        await callback.message.edit_caption(caption="✖ <b>Upload cancelled.</b> Nothing was archived.", reply_markup=None)
    except Exception:
        pass
    await callback.answer("Cancelled")
