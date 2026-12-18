"""ارسال کارت و بایگانی در چنل دیتابیس. خود فایل داخل مونگو ذخیره نمی‌شود."""

from __future__ import annotations

import logging

from aiogram.exceptions import TelegramBadRequest

import config
from core.formatting import archive_caption, esc

log = logging.getLogger("bot.media")


def detect_media(message) -> tuple[str, str] | None:
    if message.photo:
        return "photo", message.photo[-1].file_id
    if message.video:
        return "video", message.video.file_id
    if message.animation:
        return "animation", message.animation.file_id
    return None


def detect_thumbnail_file_id(message) -> str | None:
    """Return Telegram's small preview file_id for video/animation uploads."""
    media = getattr(message, "video", None) or getattr(message, "animation", None)
    thumbnail = getattr(media, "thumbnail", None) or getattr(media, "thumb", None)
    return getattr(thumbnail, "file_id", None) if thumbnail else None


async def send_file(bot, chat_id: int, file_id: str, file_type: str, caption: str, reply_markup=None, reply_to: int | None = None):
    kwargs = {"caption": caption, "reply_markup": reply_markup}
    if reply_to:
        kwargs["reply_to_message_id"] = reply_to
    if file_type == "photo":
        return await bot.send_photo(chat_id, file_id, **kwargs)
    if file_type == "video":
        return await bot.send_video(chat_id, file_id, **kwargs)
    return await bot.send_animation(chat_id, file_id, **kwargs)


async def send_character(bot, chat_id: int, character: dict, caption: str, reply_markup=None, reply_to: int | None = None):
    try:
        return await send_file(
            bot,
            chat_id,
            character["file_id"],
            character.get("file_type") or "photo",
            caption,
            reply_markup=reply_markup,
            reply_to=reply_to,
        )
    except TelegramBadRequest:
        log.warning("file_id failed for #%s, copying from archive", character.get("character_id"))
        if not config.DATABASE_CHANNEL_ID or not character.get("db_message_id"):
            raise
        return await bot.copy_message(
            chat_id,
            config.DATABASE_CHANNEL_ID,
            character["db_message_id"],
            caption=caption,
            reply_markup=reply_markup,
            reply_to_message_id=reply_to,
        )


def _file_from_sent(message) -> tuple[str, str]:
    found = detect_media(message)
    if not found:
        raise RuntimeError("Archive channel did not return media.")
    return found


async def archive_card(bot, *, file_id: str, file_type: str, character_id: int, name: str, collection: str, rarity: dict | None, event: dict | None, uploader_id: int, uploader: str, updated: bool, artist_id: int | None = None, artist_name: str | None = None) -> dict:
    if not config.DATABASE_CHANNEL_ID:
        raise RuntimeError("DATABASE_CHANNEL_ID is empty in config.py.")
    caption = archive_caption(character_id, name, collection, rarity, event, uploader_id, uploader, updated, artist_id, artist_name)
    primary = await send_file(bot, config.DATABASE_CHANNEL_ID, file_id, file_type, caption)
    stored_type, stored_id = _file_from_sent(primary)
    backup_id = None
    if config.DATABASE_BACKUP_CHANNEL_ID:
        try:
            backup = await send_file(bot, config.DATABASE_BACKUP_CHANNEL_ID, stored_id, stored_type, caption)
            backup_id = backup.message_id
        except Exception:
            log.exception("backup archive failed")
    return {
        "file_type": stored_type,
        "file_id": stored_id,
        "db_message_id": primary.message_id,
        "backup_message_id": backup_id,
    }


async def edit_panel_media(bot, session: dict, character: dict, caption: str, keyboard) -> None:
    from aiogram.types import InputMediaAnimation, InputMediaPhoto, InputMediaVideo

    file_id = character["file_id"]
    file_type = character.get("file_type") or "photo"
    caption = (caption or "")[:1024]
    if file_type == "video":
        media = InputMediaVideo(media=file_id, caption=caption, parse_mode="HTML")
    elif file_type == "animation":
        media = InputMediaAnimation(media=file_id, caption=caption, parse_mode="HTML")
    else:
        media = InputMediaPhoto(media=file_id, caption=caption, parse_mode="HTML")
    await bot.edit_message_media(
        media=media,
        chat_id=session["chat_id"],
        message_id=session["message_id"],
        reply_markup=keyboard,
    )


def safe_name(value: str) -> str:
    return esc(value)
