"""Request Art: private media intake and owner-reviewed archive flow."""

from __future__ import annotations

from datetime import timedelta

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

import config
from core.catalog import catalog, events_sorted, rarities_sorted
from core.db import db
from core.formatting import character_sheet, clip, display_name, esc, panel_title, user_link
from core.media import detect_media, detect_thumbnail_file_id, send_file
from core.panels import action, bind, btn, create, drop, edit_bound, markup, renderer
from core.rules import norm_name
from core.timeutils import utcnow
from core.users import ensure_user
from core.wizards import Wizard, enter, finish, media_sink, text_sink
from services.cards import insert_character

router = Router(name="requestart")


async def _owner_link(bot) -> str:
    try:
        owner = await bot.get_chat(int(config.OWNER_ID))
        name = " ".join(
            part for part in (
                getattr(owner, "first_name", None) or "Owner",
                getattr(owner, "last_name", None) or "",
            ) if part
        )
    except Exception:
        name = "the owner"
    return user_link(int(config.OWNER_ID), name)



async def _wait_for(state: FSMContext, chat_id: int, user_id: int, token: str, purpose: str, media: bool) -> None:
    enter(chat_id, user_id)
    await state.set_state(Wizard.media if media else Wizard.text)
    await state.update_data(token=token, purpose=purpose)


async def _finish_request_wizard_if_current(state: FSMContext, message: Message, token: str) -> None:
    """Never clear a newer, unrelated wizard from an old preview button."""
    try:
        current = await state.get_data()
    except Exception:
        return
    if current.get("token") == token and str(current.get("purpose") or "").startswith("request_art_"):
        await finish(state, message)


@renderer("requestart")
async def render_request_art(session: dict):
    data = session["data"]
    token = session["token"]
    step = data.get("step")
    if step == "preview":
        text = (
            f"{panel_title('ART REQUEST PREVIEW', '🎨')}\n"
            f"├─ 📛 <b>{esc(data.get('name'))}</b>\n"
            f"├─ 🎬 {esc(data.get('collection_name'))}\n\n"
            "⚠️ <b>Please do not submit inappropriate, explicit, or otherwise unsuitable content.</b>\n"
            "The owner will review this request before it can enter the archive."
        )
        keyboard = markup([[btn(token, "✅ Submit request", "submit"), btn(token, "✖ Cancel", "cancel")]])
        return clip(text, 1000), keyboard

    if step == "candidates":
        matches = data.get("matches") or []
        page = max(0, int(data.get("page") or 0))
        page_size = 8
        pages = max(1, (len(matches) + page_size - 1) // page_size)
        page = min(page, pages - 1)
        chunk = matches[page * page_size : (page + 1) * page_size]
        text = (
            f"{panel_title('CHOOSE CHARACTER', '🔎')}\n"
            f"Found <b>{len(matches)}</b> matching character/collection entries.\n"
            "Choose the correct one. Its collection will be filled automatically."
        )
        rows = [[btn(token, f"{item['name']} · {item['collection_name']}"[:32], "pick", index + page * page_size)] for index, item in enumerate(chunk)]
        nav = []
        if page > 0:
            nav.append(btn(token, "‹ Prev", "prev"))
        if page < pages - 1:
            nav.append(btn(token, "Next ›", "next"))
        if nav:
            rows.append(nav)
        rows.append([btn(token, "✖ Cancel", "cancel")])
        return clip(text + f"\n\n<i>Page {page + 1}/{pages}</i>", 1000), markup(rows)

    if step == "waiting_name":
        text = f"{panel_title('REQUEST ART', '🎨')}\nSend the character's full name or any recognizable part of it."
    else:
        text = (
            f"{panel_title('REQUEST ART', '🎨')}\n\n"
            "Send the image, video, or GIF you want to request.\n"
            "The owner will review it before anything is added to the archive."
        )
    return clip(text, 1000), markup([[btn(token, "✖ Cancel", "cancel")]])


@router.message(Command("requestart"))
async def request_art_command(message: Message, state: FSMContext) -> None:
    if int(config.REQUESTED_ARTS_GROUP_ID or 0) == 0:
        await message.reply("Request Art is not configured yet. The owner must set REQUESTED_ARTS_GROUP_ID in config.py.")
        return
    if await state.get_state():
        await message.reply("You already have an active input prompt. Finish it or send /cancel before starting Request Art.")
        return
    if not message.from_user:
        return
    await ensure_user(message.from_user)
    session = create(
        actor_id=message.from_user.id,
        kind="requestart",
        data={"step": "waiting_media", "file_id": None, "file_type": None},
        media=False,
        ttl=1800,
    )
    text, keyboard = await render_request_art(session)
    sent = await message.reply(text, reply_markup=keyboard)
    bind(session, sent, media=False)
    await _wait_for(state, message.chat.id, message.from_user.id, session["token"], "request_art_media", media=True)


@media_sink("request_art_media")
async def request_art_media(message: Message, state: FSMContext, token: str) -> None:
    from core.panels import SESSIONS

    session = SESSIONS.get(token)
    found = detect_media(message)
    if not session or session.get("kind") != "requestart":
        await finish(state, message)
        await message.reply("That Request Art prompt expired. Start /requestart again.")
        return
    if not found:
        await message.reply("Please send a photo, video, or GIF. Send /cancel to stop.")
        return
    file_type, file_id = found
    session["data"].update({"file_type": file_type, "file_id": file_id, "step": "waiting_name"})
    await _wait_for(state, message.chat.id, message.from_user.id, token, "request_art_name", media=False)
    text, keyboard = await render_request_art(session)
    await edit_bound(message.bot, session, text, keyboard)


async def _matching_character_candidates(name: str) -> list[dict]:
    from modules.upload.handlers import _find_candidates

    matches = await _find_candidates(name)
    unique: dict[tuple[str, int], dict] = {}
    for item in matches:
        key = (str(item.get("name_lower") or norm_name(item.get("name") or "")), int(item.get("collection_id") or 0))
        unique.setdefault(key, item)
    return list(unique.values())[:40]


async def _show_media_preview(bot, session: dict, chat_id: int, reply_to: int | None = None) -> None:
    data = session["data"]
    data["step"] = "preview"
    text, keyboard = await render_request_art(session)
    preview = await send_file(
        bot,
        chat_id,
        data["file_id"],
        data["file_type"],
        text,
        reply_markup=keyboard,
        reply_to=reply_to,
    )
    bind(session, preview, media=True)


async def _select_candidate(session: dict, candidate: dict) -> None:
    session["data"].update({
        "name": candidate["name"],
        "collection_id": int(candidate["collection_id"]),
        "collection_name": candidate["collection_name"],
        "step": "preview",
    })


@text_sink("request_art_name")
async def request_art_name(message: Message, state: FSMContext, token: str) -> None:
    from core.panels import SESSIONS

    session = SESSIONS.get(token)
    if not session or session.get("kind") != "requestart" or session.get("data", {}).get("step") != "waiting_name":
        await finish(state, message)
        await message.reply("That Request Art prompt expired. Start /requestart again.")
        return
    raw_name = (message.text or "").strip()
    if not raw_name or len(raw_name) > 80:
        await message.reply("Send a character name or a recognizable part of it (1–80 characters).")
        return

    matches = await _matching_character_candidates(raw_name)
    if not matches:
        await finish(state, message)
        owner = await _owner_link(message.bot)
        await message.reply(
            f"I couldn't identify <b>{esc(raw_name)}</b> in the catalogue. "
            f"Please ask {owner} to add the character and its collection, then submit your request again."
        )
        await _close_intake_panel(message.bot, session, "Request cancelled: character not found.")
        return

    await finish(state, message)
    if len(matches) == 1:
        await _select_candidate(session, matches[0])
        try:
            await message.bot.delete_message(session["chat_id"], session["message_id"])
        except Exception:
            pass
        await _show_media_preview(message.bot, session, message.chat.id, message.message_id)
        return

    session["data"].update({"step": "candidates", "matches": matches, "page": 0, "search_query": raw_name})
    text, keyboard = await render_request_art(session)
    try:
        await edit_bound(message.bot, session, text, keyboard)
    except Exception:
        await message.reply("I couldn't display the character matches. Please restart /requestart.")
        drop(token)


async def _close_intake_panel(bot, session: dict, text: str) -> None:
    try:
        await edit_bound(bot, session, f"✖ <b>{esc(text)}</b>", None)
    except Exception:
        pass
    drop(session["token"])


@action("requestart", "pick")
async def choose_request_character(callback, session, arg, state) -> None:
    try:
        index = int(arg)
        candidate = session["data"]["matches"][index]
    except (TypeError, ValueError, IndexError, KeyError):
        await callback.answer("That character match is no longer available.", show_alert=True)
        return
    await _select_candidate(session, candidate)
    try:
        await callback.message.delete()
    except Exception:
        pass
    try:
        await _show_media_preview(callback.bot, session, callback.message.chat.id)
    except Exception:
        drop(session["token"])
        await callback.answer("I couldn't show the media preview. Please start again.", show_alert=True)
        return
    await callback.answer("Character selected")


@action("requestart", "prev")
async def request_character_prev(callback, session, arg, state) -> None:
    session["data"]["page"] = max(0, int(session["data"].get("page") or 0) - 1)
    await redraw(callback, session)


@action("requestart", "next")
async def request_character_next(callback, session, arg, state) -> None:
    session["data"]["page"] = int(session["data"].get("page") or 0) + 1
    await redraw(callback, session)


@action("requestart", "cancel")
async def cancel_request_art(callback, session, arg, state) -> None:
    await _finish_request_wizard_if_current(state, callback.message, session["token"])
    drop(session["token"])
    try:
        if session.get("media"):
            await callback.message.edit_caption(caption="✖ <b>Art request cancelled.</b> Nothing was submitted.", reply_markup=None)
        else:
            await callback.message.edit_text("✖ <b>Art request cancelled.</b> Nothing was submitted.", reply_markup=None)
    except Exception:
        pass
    await callback.answer("Cancelled")


def _review_keyboard(token: str, real_artist: bool) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"🎨 Real Artist: {'ON' if real_artist else 'OFF'}", callback_data=f"ra:{token}:realartist")],
        [
            InlineKeyboardButton(text="✅ Approve", callback_data=f"ra:{token}:approve"),
            InlineKeyboardButton(text="✖ Reject", callback_data=f"ra:{token}:reject"),
        ],
    ])


def _group_request_caption(doc: dict, requester_name: str) -> str:
    artist_value = "Yes — requester claims original artwork" if doc.get("real_artist") else "No / not confirmed"
    return (
        f"{panel_title('NEW ART REQUEST', '🎨')}\n"
        f"├─ 📛 <b>{esc(doc['name'])}</b>\n"
        f"├─ 🎬 {esc(doc['collection_name'])}\n"
        f"├─ 👤 Requester: {user_link(int(doc['from_id']), requester_name)}\n"
        f"├─ 🆔 User ID: <code>{int(doc['from_id'])}</code>\n"
        f"╰─ 🎨 Real Artist: <b>{artist_value}</b>\n\n"
        "Owner review required. Toggle Real Artist only when the requester created the artwork."
    )


@action("requestart", "submit")
async def submit_request_art(callback, session, arg, state) -> None:
    if callback.from_user.id != int(session["actor_id"]):
        await callback.answer("This request belongs to another user.", show_alert=True)
        return
    group_id = int(config.REQUESTED_ARTS_GROUP_ID or 0)
    if not group_id:
        await callback.answer("Request Art group is not configured.", show_alert=True)
        return
    data = session["data"]
    token = session["token"]
    expires = utcnow() + timedelta(days=14)
    request_doc = {
        "token": token,
        "kind": "request_art",
        "status": "pending",
        "stage": "review",
        "from_id": int(session["actor_id"]),
        "name": data["name"],
        "collection_id": int(data["collection_id"]),
        "collection_name": data["collection_name"],
        "expires_at": expires,
        "created_at": utcnow(),
        "chat_id": group_id,
        "message_id": None,
        "has_media": True,
        "real_artist": False,
    }
    try:
        await db.pendings.insert_one(request_doc)
    except Exception:
        await callback.answer("This request could not be queued. Please try again.", show_alert=True)
        return

    requester = await db.users.find_one({"user_id": int(session["actor_id"])}) or {}
    requester_name = display_name(requester, str(session["actor_id"]))
    caption = _group_request_caption(request_doc, requester_name)
    group_keyboard = _review_keyboard(token, False)
    try:
        sent = await send_file(
            callback.bot,
            group_id,
            data["file_id"],
            data["file_type"],
            clip(caption, 1000),
            reply_markup=group_keyboard,
        )
        await db.pendings.update_one(
            {"token": token, "kind": "request_art"},
            {"$set": {"message_id": int(sent.message_id)}},
        )
    except Exception:
        await db.pendings.delete_one({"token": token, "kind": "request_art"})
        await callback.answer("I couldn't send this request to the review group.", show_alert=True)
        return

    await _finish_request_wizard_if_current(state, callback.message, token)
    drop(token)
    try:
        await callback.message.edit_caption(
            caption="✅ <b>Your art request was sent to the owner for review.</b>",
            reply_markup=None,
        )
    except Exception:
        pass
    await callback.answer("Request submitted")


def _owner_keyboard(token: str, rows: list[list[InlineKeyboardButton]]) -> InlineKeyboardMarkup:
    rows.append([InlineKeyboardButton(text="✖ Cancel request", callback_data=f"ra:{token}:cancel")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _page_buttons(token: str, prefix: str, items: list[dict], page: int, page_size: int, id_key: str, label) -> tuple[list[list[InlineKeyboardButton]], int]:
    pages = max(1, (len(items) + page_size - 1) // page_size)
    page = min(max(0, page), pages - 1)
    chunk = items[page * page_size : (page + 1) * page_size]
    buttons = [InlineKeyboardButton(text=label(item)[:32], callback_data=f"ra:{token}:{prefix}:{int(item[id_key])}") for item in chunk]
    rows = [buttons[index : index + 2] for index in range(0, len(buttons), 2)]
    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton(text="‹ Prev", callback_data=f"ra:{token}:{prefix}page:{page - 1}"))
    if page < pages - 1:
        nav.append(InlineKeyboardButton(text="Next ›", callback_data=f"ra:{token}:{prefix}page:{page + 1}"))
    if nav:
        rows.append(nav)
    return rows, page


async def _show_rarities(callback, doc: dict, page: int = 0) -> None:
    token = doc["token"]
    rarities = rarities_sorted()
    rows, page = _page_buttons(token, "r", rarities, page, 8, "rarity_id", lambda item: f"{item.get('emoji') or '✨'} {item['name']}")
    caption = (
        f"{panel_title('REQUEST APPROVED', '✅')}\n"
        f"├─ 📛 <b>{esc(doc['name'])}</b>\n"
        f"├─ 🎬 {esc(doc['collection_name'])}\n\n"
        "Choose a rarity for this card."
    )
    rows.append([InlineKeyboardButton(text="‹ Back to request", callback_data=f"ra:{token}:backreview")])
    await db.pendings.update_one({"token": token}, {"$set": {"stage": "rarity", "rarity_page": page}})
    await callback.message.edit_caption(caption=clip(caption, 1000), reply_markup=_owner_keyboard(token, rows))


async def _show_events(callback, doc: dict, page: int = 0) -> None:
    token = doc["token"]
    events = events_sorted()
    rows, page = _page_buttons(token, "e", events, page, 8, "event_id", lambda item: f"{item.get('emoji') or '🎭'} {item['name']}")
    rows.append([InlineKeyboardButton(text="None", callback_data=f"ra:{token}:none")])
    rows.append([InlineKeyboardButton(text="‹ Back to rarity", callback_data=f"ra:{token}:backrarity")])
    caption = (
        f"{panel_title('CHOOSE EVENT', '🎭')}\n"
        f"├─ 📛 <b>{esc(doc['name'])}</b>\n"
        f"├─ ✨ {esc(catalog.rarities.get(int(doc['rarity_id']), {}).get('name') or 'Unknown')}\n\n"
        "Choose an event, or None."
    )
    await db.pendings.update_one({"token": token}, {"$set": {"stage": "event", "event_page": page}})
    await callback.message.edit_caption(caption=clip(caption, 1000), reply_markup=_owner_keyboard(token, rows))


async def _show_final(callback, doc: dict) -> None:
    token = doc["token"]
    rarity = catalog.rarities.get(int(doc.get("rarity_id") or 0))
    event = catalog.events.get(int(doc["event_id"])) if doc.get("event_id") else None
    caption = (
        f"{panel_title('FINAL ART REVIEW', '🗂️')}\n"
        f"├─ 📛 <b>{esc(doc['name'])}</b>\n"
        f"├─ 🎬 {esc(doc['collection_name'])}\n"
        f"├─ ✨ {esc((rarity or {}).get('name') or 'Unknown')}\n"
        f"├─ 🎭 {esc((event or {}).get('name') or 'None')}\n"
        f"├─ 🎨 Real Artist: <b>{'Yes' if doc.get('real_artist') else 'No'}</b>\n\n"
        "Save this art to the main database archive?"
    )
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📥 Add to archive", callback_data=f"ra:{token}:done")],
        [
            InlineKeyboardButton(text="‹ Back to event", callback_data=f"ra:{token}:backevent"),
            InlineKeyboardButton(text="✖ Cancel", callback_data=f"ra:{token}:cancel"),
        ],
    ])
    await db.pendings.update_one({"token": token}, {"$set": {"stage": "final"}})
    await callback.message.edit_caption(caption=clip(caption, 1000), reply_markup=keyboard)


async def _notify_requester(bot, user_id: int, text: str) -> None:
    try:
        await bot.send_message(int(user_id), text)
    except Exception:
        pass


@router.callback_query(F.data.startswith("ra:"))
async def owner_request_action(callback) -> None:
    if int(callback.from_user.id) != int(config.OWNER_ID):
        await callback.answer("Only the owner can review art requests.", show_alert=True)
        return
    parts = (callback.data or "").split(":")
    if len(parts) < 3:
        await callback.answer()
        return
    token, action_name = parts[1], parts[2]
    group_id = int(config.REQUESTED_ARTS_GROUP_ID or 0)
    if not callback.message or callback.message.chat.id != group_id:
        await callback.answer("This review button is not from the configured Requested Arts group.", show_alert=True)
        return
    doc = await db.pendings.find_one({"token": token, "kind": "request_art", "status": "pending"})
    if not doc:
        await callback.answer("This art request has expired or was already closed.", show_alert=True)
        return
    if doc.get("message_id") and int(doc["message_id"]) != int(callback.message.message_id):
        await callback.answer("This button does not belong to the stored request message.", show_alert=True)
        return
    stage = doc.get("stage") or "review"

    if action_name == "realartist":
        if stage != "review":
            await callback.answer("Real Artist can only be changed during initial review.", show_alert=True)
            return
        new_value = not bool(doc.get("real_artist"))
        updated = await db.pendings.update_one(
            {"token": token, "kind": "request_art", "status": "pending", "stage": "review"},
            {"$set": {"real_artist": new_value}},
        )
        if not updated.modified_count:
            await callback.answer("This request was already updated.", show_alert=True)
            return
        requester = await db.users.find_one({"user_id": int(doc["from_id"])}) or {}
        doc["real_artist"] = new_value
        await callback.message.edit_caption(
            caption=clip(_group_request_caption(doc, display_name(requester, str(doc["from_id"]))), 1000),
            reply_markup=_review_keyboard(token, new_value),
        )
        await callback.answer("Real Artist enabled" if new_value else "Real Artist disabled")
        return

    if action_name == "reject":
        if stage != "review":
            await callback.answer("This request is already being reviewed.", show_alert=True)
            return
        removed = await db.pendings.delete_one(
            {"token": token, "kind": "request_art", "status": "pending", "stage": "review"}
        )
        if not removed.deleted_count:
            await callback.answer("This request was already updated.", show_alert=True)
            return
        await callback.message.edit_caption(caption="✖ <b>Art request rejected.</b>", reply_markup=None)
        await _notify_requester(callback.bot, int(doc["from_id"]), f"Your art request for <b>{esc(doc['name'])}</b> was not accepted.")
        await callback.answer("Request rejected")
        return

    if action_name == "approve":
        if stage != "review":
            await callback.answer("This request has already been approved.", show_alert=True)
            return
        if not catalog.rarities:
            await callback.answer("No rarities are configured. Add one before approving requests.", show_alert=True)
            return
        await _show_rarities(callback, doc)
        await callback.answer("Choose a rarity")
        return

    if action_name == "backreview":
        if stage != "rarity":
            await callback.answer("This request cannot return to the initial review step.", show_alert=True)
            return
        await db.pendings.update_one(
            {"token": token, "kind": "request_art", "status": "pending", "stage": "rarity"},
            {"$set": {"stage": "review"}, "$unset": {"rarity_id": "", "event_id": ""}},
        )
        requester = await db.users.find_one({"user_id": int(doc["from_id"])}) or {}
        caption = _group_request_caption(doc, display_name(requester, str(doc["from_id"])))
        await callback.message.edit_caption(
            caption=clip(caption, 1000),
            reply_markup=_review_keyboard(token, bool(doc.get("real_artist"))),
        )
        await callback.answer("Back to request review")
        return

    if action_name == "backrarity":
        if stage != "event":
            await callback.answer("This request is not at the event step.", show_alert=True)
            return
        await _show_rarities(callback, doc, int(doc.get("rarity_page") or 0))
        await callback.answer("Back to rarity")
        return

    if action_name == "backevent":
        if stage != "final":
            await callback.answer("This request is not at the final step.", show_alert=True)
            return
        await _show_events(callback, doc, int(doc.get("event_page") or 0))
        await callback.answer("Back to event")
        return

    if action_name == "cancel":
        if stage == "archiving":
            await callback.answer("The card is already being archived; please don't close this request.", show_alert=True)
            return
        removed = await db.pendings.delete_one(
            {"token": token, "kind": "request_art", "status": "pending", "stage": stage}
        )
        if not removed.deleted_count:
            await callback.answer("This request was already updated.", show_alert=True)
            return
        await callback.message.edit_caption(caption="✖ <b>Art request closed by the owner.</b>", reply_markup=None)
        await _notify_requester(callback.bot, int(doc["from_id"]), f"Your art request for <b>{esc(doc['name'])}</b> was closed by the owner.")
        await callback.answer("Request closed")
        return

    if action_name in {"r", "rpage"}:
        if stage != "rarity":
            await callback.answer("Choose rarity from the current review step.", show_alert=True)
            return
        if action_name == "rpage":
            try:
                page = int(parts[3])
            except (IndexError, ValueError):
                page = 0
            await _show_rarities(callback, doc, page)
        else:
            try:
                rarity_id = int(parts[3])
            except (IndexError, ValueError):
                await callback.answer("Invalid rarity.", show_alert=True)
                return
            if rarity_id not in catalog.rarities:
                await callback.answer("That rarity no longer exists.", show_alert=True)
                return
            await db.pendings.update_one({"token": token}, {"$set": {"rarity_id": rarity_id}})
            doc["rarity_id"] = rarity_id
            await _show_events(callback, doc)
        await callback.answer()
        return

    if action_name in {"e", "epage", "none"}:
        if stage != "event":
            await callback.answer("Choose an event from the current review step.", show_alert=True)
            return
        if action_name == "epage":
            try:
                page = int(parts[3])
            except (IndexError, ValueError):
                page = 0
            await _show_events(callback, doc, page)
        else:
            if action_name == "none":
                event_id = None
            else:
                try:
                    event_id = int(parts[3])
                except (IndexError, ValueError):
                    await callback.answer("Invalid event.", show_alert=True)
                    return
                if event_id not in catalog.events:
                    await callback.answer("That event no longer exists.", show_alert=True)
                    return
            await db.pendings.update_one({"token": token}, {"$set": {"event_id": event_id}})
            doc["event_id"] = event_id
            await _show_final(callback, doc)
        await callback.answer()
        return

    if action_name == "done":
        if stage != "final":
            await callback.answer("This request is not ready for archiving.", show_alert=True)
            return
        claimed = await db.pendings.update_one(
            {"token": token, "kind": "request_art", "status": "pending", "stage": "final"},
            {"$set": {"stage": "archiving", "archiving_at": utcnow()}},
        )
        if not claimed.modified_count:
            await callback.answer("This request is already being archived.", show_alert=True)
            return
        found = detect_media(callback.message)
        if not found:
            await db.pendings.update_one({"token": token}, {"$set": {"stage": "final"}})
            await callback.answer("The original media could not be read from this group message.", show_alert=True)
            return
        file_type, file_id = found
        collection = catalog.collections.get(int(doc["collection_id"]))
        rarity = catalog.rarities.get(int(doc.get("rarity_id") or 0))
        event = catalog.events.get(int(doc["event_id"])) if doc.get("event_id") else None
        if not collection or not rarity:
            await db.pendings.update_one({"token": token}, {"$set": {"stage": "final"}})
            await callback.answer("The collection or rarity is no longer available.", show_alert=True)
            return
        try:
            requester_doc = await db.users.find_one(
                {"user_id": int(doc["from_id"])},
                {"user_id": 1, "first_name": 1, "last_name": 1, "display_name": 1},
            ) or {}
            requester_display = display_name(requester_doc, str(doc["from_id"]))
            artist_id = None
            artist_display = None
            if doc.get("real_artist"):
                from services.artists import get_artist, register_artist

                registered = await get_artist(int(doc["from_id"]))
                if registered:
                    artist_display = str(registered.get("name") or requester_display)
                else:
                    registered = await register_artist(
                        int(doc["from_id"]), requester_display, int(config.OWNER_ID)
                    )
                    artist_display = str(registered.get("name") or requester_display)
                artist_id = int(doc["from_id"])
            archived = await insert_character(
                callback.bot,
                character_id=None,
                file_id=file_id,
                file_type=file_type,
                name=doc["name"],
                collection=collection,
                rarity=rarity,
                event=event,
                uploader_id=int(doc["from_id"]),
                uploader=requester_display,
                thumbnail_source_file_id=detect_thumbnail_file_id(callback.message),
                artist_id=artist_id,
                artist_name=artist_display,
            )
        except Exception:
            await db.pendings.update_one({"token": token}, {"$set": {"stage": "final"}})
            await callback.answer("Archive failed. The request remains here so you can retry.", show_alert=True)
            return
        await db.users.update_one(
            {"user_id": int(doc["from_id"])},
            {"$inc": {"successful_art_requests": 1}},
        )
        await db.pendings.delete_one({"token": token, "kind": "request_art"})
        sheet = character_sheet(
            {"character_id": archived["character_id"], "name": archived["name"]},
            collection["name"],
            rarity,
            event,
        )
        await callback.message.edit_caption(caption=clip(f"✅ <b>Art accepted and added to the archive.</b>\n{sheet}", 1000), reply_markup=None)
        await _notify_requester(
            callback.bot,
            int(doc["from_id"]),
            f"🎉 Your art request for <b>{esc(doc['name'])}</b> was accepted and added as card <b>{archived['character_id']}</b>.",
        )
        await callback.answer("Added to archive")
        return

    await callback.answer("Unknown request action.", show_alert=True)
