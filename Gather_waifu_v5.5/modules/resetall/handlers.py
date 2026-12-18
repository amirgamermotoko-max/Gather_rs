"""Two-stage owner-confirmed reset of every player's harem."""

from __future__ import annotations

import asyncio
import logging

from aiogram import Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

import config
from core.audit import audit
from core.db import db
from core.formatting import clip, panel_title
from core.panels import action, bind, btn, create, drop, markup, redraw, redraw_token, renderer
from core.perms import is_owner
from core.wizards import ask_text, finish, text_sink
from core.transfer import exclusive_harem_reset

router = Router(name="resetall")
log = logging.getLogger("bot.resetall")
RESET_PHRASE = "RESET ALL HAREMS"
_reset_lock = asyncio.Lock()


@renderer("resetall")
async def render_resetall(session: dict):
    token, step = session["token"], session["data"].get("step")
    if step == "final_confirm":
        text = (
            f"{panel_title('FINAL GLOBAL RESET WARNING', '🚨')}\n"
            "This will permanently clear every player's harem and favourites, "
            "reset all card gather totals to zero, and set all cached harem values to zero.\n\n"
            "The character archive, card records, media, and catalogue will remain intact.\n\n"
            "There is no automatic undo. Confirm only if this is intentional."
        )
        return clip(text, 1000), markup([[btn(token, "🚨 EXECUTE GLOBAL RESET", "execute"), btn(token, "✖ Cancel", "cancel")]])
    if step == "typing":
        text = (
            f"{panel_title('VERIFICATION REQUIRED', '🔐')}\n"
            "Type the exact phrase below in a separate message to unlock the final confirmation:\n\n"
            f"<code>{RESET_PHRASE}</code>"
        )
        return clip(text, 1000), markup([[btn(token, "✖ Cancel", "cancel")]])
    text = (
        f"{panel_title('GLOBAL HAREM RESET', '⚠️')}\n"
        "Owner-only destructive operation. This does not delete character documents or media; "
        "it clears all player harems and resets total gather counters.\n\n"
        "You will need to type an exact verification phrase and confirm a second time."
    )
    return clip(text, 1000), markup([[btn(token, "Continue to verification", "verify"), btn(token, "✖ Cancel", "cancel")]])


@router.message(Command("resetallharems"))
@router.message(Command("resetallcards"))
async def reset_all_command(message: Message) -> None:
    if not message.from_user or not is_owner(message.from_user.id):
        await message.reply("⛔ <b>Owner only.</b>")
        return
    session = create(actor_id=message.from_user.id, kind="resetall", data={"step": "warning"}, ttl=900)
    text, keyboard = await render_resetall(session)
    sent = await message.reply(text, reply_markup=keyboard)
    bind(session, sent, media=False)


@action("resetall", "verify")
async def begin_verification(callback, session, arg, state: FSMContext) -> None:
    if not is_owner(callback.from_user.id) or session["data"].get("step") != "warning":
        await callback.answer("This confirmation is unavailable.", show_alert=True)
        return
    session["data"]["step"] = "typing"
    await ask_text(
        state,
        callback.message,
        session["token"],
        "resetall_phrase",
        f"🔐 Type exactly: <code>{RESET_PHRASE}</code>\n/cancel aborts the operation.",
    )
    await redraw(callback, session, "Verification phrase requested")


@text_sink("resetall_phrase")
async def reset_all_phrase(message: Message, state: FSMContext, token: str) -> None:
    from core.panels import SESSIONS

    session = SESSIONS.get(token)
    if not session or session.get("kind") != "resetall" or session.get("data", {}).get("step") != "typing":
        await finish(state, message)
        await message.reply("That reset confirmation expired. Start /resetallharems again.")
        return
    if not message.from_user or not is_owner(message.from_user.id):
        await finish(state, message)
        await message.reply("⛔ Owner only.")
        return
    if (message.text or "").strip() != RESET_PHRASE:
        await message.reply(f"❌ The phrase did not match exactly. Nothing was reset. Send <code>{RESET_PHRASE}</code> or /cancel.")
        return
    await finish(state, message)
    session["data"]["step"] = "final_confirm"
    session["data"]["verified_by"] = int(message.from_user.id)
    await redraw_token(message.bot, token)
    await message.reply("✅ Verification accepted. Review the final warning in the reset panel.")


@action("resetall", "cancel")
async def cancel_reset(callback, session, arg, state) -> None:
    if not is_owner(callback.from_user.id):
        await callback.answer("Owner only.", show_alert=True)
        return
    try:
        current = await state.get_data()
        if current.get("token") == session["token"]:
            await finish(state, callback.message)
    except Exception:
        pass
    drop(session["token"])
    try:
        await callback.message.edit_text("✖ <b>Global harem reset cancelled.</b> No data was changed.", reply_markup=None)
    except Exception:
        pass
    await callback.answer("Cancelled")


@action("resetall", "execute")
async def execute_reset(callback, session, arg, state) -> None:
    if not is_owner(callback.from_user.id):
        await callback.answer("Owner only.", show_alert=True)
        return
    if session["data"].get("step") != "final_confirm" or int(session["data"].get("verified_by") or 0) != int(config.OWNER_ID):
        await callback.answer("Complete the typed verification first.", show_alert=True)
        return
    async with _reset_lock:
        if session["data"].get("step") != "final_confirm":
            await callback.answer("This reset is already running or completed.", show_alert=True)
            return
        session["data"]["step"] = "processing"
        try:
            await callback.message.edit_text(f"{panel_title('RESET IN PROGRESS', '⏳')}\nPausing harem changes and clearing player harems…", reply_markup=None)
            async with exclusive_harem_reset():
                users_result = await db.users.update_many(
                    {},
                    {"$set": {
                        "harem": [],
                        "favs": [],
                        "card_count": 0,
                        "unique_count": 0,
                        "value_mid": 0,
                        "value_max": 0,
                    }},
                )
                cards_result = await db.characters.update_many({}, {"$set": {"total_gathers": 0}})
            try:
                await audit(
                    callback.from_user.id,
                    "wipe",
                    f"global harem reset · {users_result.matched_count} users matched · {cards_result.matched_count} cards matched",
                    users_matched=int(users_result.matched_count),
                    cards_matched=int(cards_result.matched_count),
                )
            except Exception:
                # Audit is secondary; a successful destructive reset must not
                # be reported as failed merely because the audit insert failed.
                log.exception("global reset completed but audit insert failed")
        except Exception:
            log.exception("global harem reset failed")
            session["data"]["step"] = "final_confirm"
            # redraw() also answers the callback; avoid answering it twice.
            await redraw(
                callback,
                session,
                "Reset failed. The final confirmation panel remains available; check server logs.",
                alert=True,
            )
            return
        drop(session["token"])
        try:
            await callback.message.edit_text(
                f"{panel_title('GLOBAL RESET COMPLETE', '✅')}\n"
                f"├─ Player records checked: <b>{int(users_result.matched_count):,}</b>\n"
                f"╰─ Card records reset: <b>{int(cards_result.matched_count):,}</b>\n\n"
                "The archive and character records remain intact; all player harems are now empty.",
                reply_markup=None,
            )
        except Exception:
            pass
        await callback.answer("Global reset completed")
