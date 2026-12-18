"""ویزارد متن و مدیا. هر purpose موقع ایمپورت ماژول ثبت می‌شود."""

from __future__ import annotations

from aiogram.fsm.state import State, StatesGroup

from core import memory

TEXT_SINKS = {}
MEDIA_SINKS = {}


class Wizard(StatesGroup):
    text = State()
    media = State()


def text_sink(purpose: str):
    def decorate(fn):
        TEXT_SINKS[purpose] = fn
        return fn

    return decorate


def media_sink(purpose: str):
    def decorate(fn):
        MEDIA_SINKS[purpose] = fn
        return fn

    return decorate


def enter(chat_id: int, user_id: int) -> None:
    memory.wizards.add((int(chat_id), int(user_id)))


def leave(chat_id: int, user_id: int) -> None:
    memory.wizards.discard((int(chat_id), int(user_id)))


def _wizard_user_id(state, message) -> int:
    key = getattr(state, "key", None)
    user_id = getattr(key, "user_id", None)
    return int(user_id if user_id is not None else message.from_user.id)


async def ask_text(state, message, token: str, purpose: str, prompt: str):
    enter(message.chat.id, _wizard_user_id(state, message))
    await state.set_state(Wizard.text)
    await state.update_data(token=token, purpose=purpose)
    await message.reply(prompt + "\n\n<i>/cancel aborts this.</i>")


async def ask_media(state, message, token: str, purpose: str, prompt: str):
    enter(message.chat.id, _wizard_user_id(state, message))
    await state.set_state(Wizard.media)
    await state.update_data(token=token, purpose=purpose)
    await message.reply(prompt + "\n\n<i>/cancel aborts this.</i>")


async def finish(state, message) -> None:
    if message.chat:
        leave(message.chat.id, _wizard_user_id(state, message))
    await state.clear()
