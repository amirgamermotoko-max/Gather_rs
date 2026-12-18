"""ورود بات. همه روترها را loader برمی‌دارد."""

from __future__ import annotations

import asyncio
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import config  # noqa: E402


def _setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logging.getLogger("aiogram").setLevel(logging.WARNING)
    logging.getLogger("aiogram.event").setLevel(logging.WARNING)


def _missing_settings() -> list[str]:
    missing = []
    if not config.BOT_TOKEN:
        missing.append("BOT_TOKEN")
    if not config.MONGO_URI:
        missing.append("MONGO_URI")
    if not int(config.OWNER_ID or 0):
        missing.append("OWNER_ID")
    if not int(config.DATABASE_CHANNEL_ID or 0):
        missing.append("DATABASE_CHANNEL_ID")
    return missing


async def _run() -> None:
    from aiogram import Bot, Dispatcher
    from aiogram.client.default import DefaultBotProperties
    from aiogram.enums import ParseMode
    from aiogram.fsm.storage.memory import MemoryStorage
    from aiogram.types import BotCommand

    from core import memory
    from core.catalog import warmup as warmup_catalog
    from core.db import close, connect, ensure_indexes
    from core.memory import warmup as warmup_memory
    from loader import load
    from services.sweeper import expire_due
    from services.group_guard import warmup as warmup_group_guard

    missing = _missing_settings()
    if missing:
        raise SystemExit(
            "config.py is incomplete: " + ", ".join(missing) + ". Fill those and start again."
        )

    await connect()
    await ensure_indexes()
    from services.artists import backfill_artists
    migrated_artists = await backfill_artists()
    logging.getLogger("bot").info("artist registry backfilled: %s", migrated_artists)
    await warmup_memory()
    await warmup_catalog()
    await warmup_group_guard()

    bot = Bot(
        config.BOT_TOKEN,
        default=DefaultBotProperties(
            parse_mode=ParseMode.HTML,
            link_preview_is_disabled=True,
        ),
    )
    me = await bot.get_me()
    if not config.BOT_USERNAME:
        config.BOT_USERNAME = me.username or ""
    logging.getLogger("bot").info("starting @%s", config.BOT_USERNAME)

    await bot.set_my_commands(
        [
            BotCommand(command="start", description="Wake the archive"),
            BotCommand(command="help", description="How claiming works"),
            BotCommand(command="harem", description="Open your harem"),
            BotCommand(command="mystats", description="Profile, rank, rarities"),
            BotCommand(command="gather", description="Claim the live drop"),
            BotCommand(command="find", description="Jump into inline search"),
            BotCommand(command="addartist", description="Register an artist"),
            BotCommand(command="artistlist", description="Browse artists and their cards"),
            BotCommand(command="resetallharems", description="Owner-only global harem reset"),
            BotCommand(command="check", description="Inspect a card"),
            BotCommand(command="fav", description="Pin favourite cards"),
            BotCommand(command="sort", description="Filter and order harem"),
            BotCommand(command="gift", description="Gift one card"),
            BotCommand(command="trade", description="Trade two cards"),
            BotCommand(command="leaderboard", description="Top collections"),
            BotCommand(command="todayleaderboard", description="Today's gathers"),
            BotCommand(command="cancel", description="Abort the current prompt"),
            BotCommand(command="requestart", description="Request a new card artwork"),
            BotCommand(command="migdbhash", description="Migrate legacy media fingerprints (owner)"),
            BotCommand(command="mingroupmembers", description="Set the minimum group size"),
            BotCommand(command="groupinfo", description="Inspect a group"),
            BotCommand(command="forceinvitelink", description="Require invite-link admin rights"),
        ]
    )

    dp = Dispatcher(storage=MemoryStorage())
    loaded = load(dp)
    logging.getLogger("bot").info("routers loaded: %s", loaded)

    async def loop_sweep() -> None:
        await asyncio.sleep(2)
        while True:
            try:
                await expire_due(bot)
                from core.panels import gc

                gc()
                memory.gc_bans()
            except Exception:
                logging.getLogger("bot").exception("sweeper")
            await asyncio.sleep(30)

    task = asyncio.create_task(loop_sweep())
    memory.track(task)
    try:
        await dp.start_polling(
            bot,
            allowed_updates=["message", "callback_query", "inline_query", "my_chat_member", "chat_member"],
        )
    finally:
        task.cancel()
        await bot.session.close()
        await close()


def _check() -> int:
    import unittest

    from aiogram import Dispatcher
    from aiogram.fsm.storage.memory import MemoryStorage

    from loader import load

    dp = Dispatcher(storage=MemoryStorage())
    count = load(dp)
    print(f"routers={count} handlers_ready=1")
    suite = unittest.defaultTestLoader.loadTestsFromName("tests.test_logic")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    _setup_logging()
    if "--check" in sys.argv:
        raise SystemExit(_check())
    try:
        asyncio.run(_run())
    except (KeyboardInterrupt, SystemExit):
        raise
    except Exception:
        logging.getLogger("bot").exception("fatal")
        raise
