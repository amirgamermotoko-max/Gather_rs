"""جابه‌جایی کارت. حذف یک نسخه، بدون دست زدن به کپی‌های دیگر."""

from __future__ import annotations

import logging
from collections import Counter
from contextlib import asynccontextmanager

from pymongo.errors import OperationFailure

from core import memory
from core.db import db
from core.users import refresh_user_stats

log = logging.getLogger("bot.transfer")


class TransferError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@asynccontextmanager
async def hold_users(*user_ids: int, expected_generation: int | None = None):
    generation = memory.harem_reset_generation if expected_generation is None else int(expected_generation)
    async with memory.harem_reset_condition:
        while memory.harem_reset_active:
            await memory.harem_reset_condition.wait()
        if generation != memory.harem_reset_generation:
            raise TransferError("reset_in_progress")
        memory.active_harem_writers += 1

    locks = [memory.user_lock(int(uid)) for uid in sorted({int(uid) for uid in user_ids})]
    acquired = []
    try:
        for lock in locks:
            await lock.acquire()
            acquired.append(lock)
        yield
    finally:
        for lock in reversed(acquired):
            lock.release()
        async with memory.harem_reset_condition:
            memory.active_harem_writers = max(0, memory.active_harem_writers - 1)
            if memory.active_harem_writers == 0:
                memory.harem_reset_condition.notify_all()


@asynccontextmanager
async def exclusive_harem_reset():
    """Pause new harem writes and wait for in-flight transfers to finish."""
    async with memory.harem_reset_condition:
        if memory.harem_reset_active:
            raise TransferError("reset_in_progress")
        memory.harem_reset_active = True
        memory.harem_reset_generation += 1
    try:
        async with memory.harem_reset_condition:
            while memory.active_harem_writers:
                await memory.harem_reset_condition.wait()
        yield
    finally:
        async with memory.harem_reset_condition:
            memory.harem_reset_active = False
            memory.harem_reset_condition.notify_all()


async def harem_remove_one(user_id: int, character_id: int, session=None) -> bool:
    for _ in range(5):
        doc = await db.users.find_one({"user_id": int(user_id)}, {"harem": 1, "favs": 1}, session=session)
        if not doc:
            return False
        harem = list(doc.get("harem") or [])
        if character_id not in harem:
            return False
        harem.remove(character_id)
        result = await db.users.update_one(
            {"user_id": int(user_id), "harem": doc.get("harem") or []},
            {"$set": {"harem": harem}},
            session=session,
        )
        if result.modified_count != 1:
            continue
        if character_id not in harem:
            await db.users.update_one(
                {"user_id": int(user_id)},
                {"$pull": {"favs": character_id}},
                session=session,
            )
        return True
    return False


async def harem_add(user_id: int, character_ids: list[int], session=None) -> None:
    if not character_ids:
        return
    result = await db.users.update_one(
        {"user_id": int(user_id)},
        {"$push": {"harem": {"$each": [int(item) for item in character_ids]}}},
        session=session,
    )
    if result.matched_count != 1:
        raise TransferError("nouser")


async def shift_total(character_id: int, delta: int, session=None) -> None:
    if delta == 0:
        return
    if delta > 0:
        await db.characters.update_one(
            {"character_id": int(character_id)},
            {"$inc": {"total_gathers": delta}},
            session=session,
        )
        return
    await db.characters.update_one(
        {"character_id": int(character_id)},
        [{"$set": {"total_gathers": {"$max": [0, {"$subtract": ["$total_gathers", abs(delta)]}]}}}],
        session=session,
    )


async def give_cards(
    user_id: int,
    character_ids: list[int],
    *,
    expected_generation: int | None = None,
) -> None:
    async with hold_users(user_id, expected_generation=expected_generation):
        await harem_add(user_id, character_ids)
        for character_id, copies in Counter(character_ids).items():
            await shift_total(character_id, copies)
    await refresh_user_stats(user_id)


async def take_cards(user_id: int, character_ids: list[int]) -> tuple[list[int], list[int]]:
    removed: list[int] = []
    missing: list[int] = []
    async with hold_users(user_id):
        for character_id in character_ids:
            if await harem_remove_one(user_id, int(character_id)):
                removed.append(int(character_id))
                await shift_total(int(character_id), -1)
            else:
                missing.append(int(character_id))
    await refresh_user_stats(user_id)
    return removed, missing


async def move_one(src: int, dst: int, character_id: int) -> bool:
    async with hold_users(src, dst):

        async def work(session):
            if not await harem_remove_one(src, character_id, session):
                raise TransferError("missing")
            await harem_add(dst, [character_id], session)

        try:
            await _txn(work)
        except TransferError:
            return False
    await refresh_user_stats(src)
    await refresh_user_stats(dst)
    return True


async def exchange(a: int, a_gives: int, b: int, b_gives: int) -> str:
    async with hold_users(a, b):

        async def work(session):
            if not await harem_remove_one(a, a_gives, session):
                raise TransferError("offer")
            if not await harem_remove_one(b, b_gives, session):
                raise TransferError("want")
            await harem_add(a, [b_gives], session)
            await harem_add(b, [a_gives], session)

        try:
            await _txn(work)
        except TransferError as exc:
            return exc.code
    await refresh_user_stats(a)
    await refresh_user_stats(b)
    return "ok"


def _txn_unsupported(exc: OperationFailure) -> bool:
    return exc.code in {20, 263} or "Transaction numbers" in str(exc)


async def _txn(work) -> None:
    try:
        session = await db.client.start_session()
    except OperationFailure as exc:
        if _txn_unsupported(exc):
            log.warning("transactions unavailable, using locked fallback")
            await work(None)
            return
        raise
    try:
        async with session:
            async with session.start_transaction():
                await work(session)
    except OperationFailure as exc:
        if _txn_unsupported(exc):
            log.warning("transactions unavailable, using locked fallback")
            await work(None)
            return
        raise


async def transfer_harem(src: int, dst: int) -> int:
    async with hold_users(src, dst):
        source = await db.users.find_one({"user_id": int(src)}, {"harem": 1})
        cards = list((source or {}).get("harem") or [])
        await db.users.update_one({"user_id": int(src)}, {"$set": {"harem": [], "favs": []}})
        if cards:
            await harem_add(dst, cards)
    await refresh_user_stats(src)
    await refresh_user_stats(dst)
    return len(cards)


async def wipe_harem(user_id: int) -> tuple[int, int]:
    async with hold_users(user_id):
        user = await db.users.find_one({"user_id": int(user_id)}, {"harem": 1})
        harem = list((user or {}).get("harem") or [])
        counts = Counter(harem)
        await db.users.update_one({"user_id": int(user_id)}, {"$set": {"harem": [], "favs": []}})
        for character_id, copies in counts.items():
            await shift_total(character_id, -copies)
    await refresh_user_stats(user_id)
    return len(harem), len(counts)
