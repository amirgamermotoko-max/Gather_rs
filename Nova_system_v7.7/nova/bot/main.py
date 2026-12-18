from __future__ import annotations
import asyncio, logging, sys
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand, MenuButtonWebApp, WebAppInfo
import config
from nova.core.db import connect, close
from nova.core.admin import ensure_treasury
from nova.core.presentation import small_caps_text
from nova.bot.handlers import router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("nova.bot")

async def run() -> None:
    if not config.BOT_TOKEN:
        raise SystemExit("NOVA_BOT_TOKEN is empty")
    if not config.OWNER_ID:
        raise SystemExit("NOVA_OWNER_ID is empty")
    if not config.MONGO_URI:
        raise SystemExit("MONGO_URI is empty")
    await connect()
    await ensure_treasury()
    bot = Bot(config.BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML, link_preview_is_disabled=True))
    me = await bot.get_me()
    if not config.BOT_USERNAME:
        config.BOT_USERNAME = me.username or ""
    await bot.set_my_commands([
        BotCommand(command="start", description=small_caps_text("Open your Nova wallet")),
        BotCommand(command="help", description=small_caps_text("Nova commands and help")),
        BotCommand(command="nova", description=small_caps_text("View your own wallet")),
        BotCommand(command="na", description=small_caps_text("Identify a replied Gather drop")),
    ])
    try:
        await bot.set_chat_menu_button(menu_button=MenuButtonWebApp(text=small_caps_text("Open Nova"), web_app=WebAppInfo(url=config.WEBAPP_URL)))
    except Exception:
        log.exception("Could not configure Web App menu button")
    dp = Dispatcher()
    dp.include_router(router)
    log.info("Nova bot @%s is polling", config.BOT_USERNAME)
    try:
        await dp.start_polling(bot, allowed_updates=["message", "callback_query"])
    finally:
        await bot.session.close()
        await close()

if __name__ == "__main__":
    try:
        asyncio.run(run())
    except (KeyboardInterrupt, SystemExit):
        raise
    except Exception:
        log.exception("Fatal Nova bot error")
        raise
