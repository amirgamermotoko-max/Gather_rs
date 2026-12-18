"""Generate shared WebP thumbnails for cards that predate Nova thumbnails.

Run from the bot project directory:
    python -m scripts.backfill_thumbnails

The script uses the original Game Bot token and MongoDB connection. It does not
modify card media IDs or archive messages; it only sets thumbnail_path.
"""

from __future__ import annotations

import asyncio
import logging

import config
from core.db import close, connect, db
from core.thumbnails import generate_thumbnail, thumbnail_exists


async def run() -> None:
    if not config.BOT_TOKEN:
        raise SystemExit("BOT_TOKEN is empty in config.py.")

    from aiogram import Bot

    await connect()
    bot = Bot(config.BOT_TOKEN)
    processed = 0
    generated = 0
    failed = 0
    try:
        cursor = db.characters.find(
            {},
            {"character_id": 1, "file_id": 1, "file_type": 1, "thumbnail_path": 1},
        ).sort("character_id", 1)
        async for character in cursor:
            processed += 1
            if thumbnail_exists(character.get("thumbnail_path")):
                continue
            path = await generate_thumbnail(
                bot,
                character_id=int(character["character_id"]),
                file_id=character.get("file_id") or "",
                file_type=character.get("file_type") or "photo",
            )
            if path:
                await db.characters.update_one(
                    {"character_id": character["character_id"]},
                    {"$set": {"thumbnail_path": path}},
                )
                generated += 1
            else:
                failed += 1
            if processed % 25 == 0:
                logging.info(
                    "Progress: scanned=%s generated=%s failed=%s",
                    processed, generated, failed,
                )
    finally:
        await bot.session.close()
        await close()

    logging.info(
        "Backfill complete: scanned=%s generated=%s failed=%s",
        processed, generated, failed,
    )


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    asyncio.run(run())
