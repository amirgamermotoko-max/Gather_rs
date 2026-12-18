"""Owner-triggered, resumable backfill for legacy card media fingerprints."""

from __future__ import annotations

import logging

from core.db import db
from core.fingerprint import HASH_ALGORITHM, HASH_VERSION, fingerprint_character_media
from core.timeutils import utcnow

log = logging.getLogger("bot.media_hash_migration")


async def migrate_character_media_hashes(bot, progress=None) -> dict[str, int]:
    """Populate only missing/outdated hash fields on existing character documents."""
    cursor = db.characters.find(
        {
            "$or": [
                {"media_hash": {"$exists": False}},
                {"media_hash_version": {"$ne": HASH_VERSION}},
                {"media_hash_algo": {"$ne": HASH_ALGORITHM}},
            ]
        },
        {
            "_id": 1,
            "character_id": 1,
            "file_id": 1,
            "file_type": 1,
            "thumbnail_path": 1,
        },
    ).sort("character_id", 1).batch_size(50)

    scanned = updated = failed = skipped = 0
    async for character in cursor:
        scanned += 1
        try:
            fingerprint = await fingerprint_character_media(bot, character)
        except Exception:
            log.exception("Fingerprint migration failed for card #%s", character.get("character_id"))
            fingerprint = None
        if not fingerprint:
            failed += 1
        else:
            selector = {"_id": character["_id"]}
            if character.get("file_id") is not None:
                selector["file_id"] = character.get("file_id")
            if character.get("file_type") is not None:
                selector["file_type"] = character.get("file_type")
            result = await db.characters.update_one(
                selector,
                {
                    "$set": {
                        "media_hash": fingerprint,
                        "media_hash_algo": HASH_ALGORITHM,
                        "media_hash_version": HASH_VERSION,
                        "media_hash_updated_at": utcnow(),
                    }
                },
            )
            if result.modified_count:
                updated += 1
            else:
                skipped += 1

        if progress and scanned % 25 == 0:
            await progress(scanned, updated, failed, skipped)

    report = {
        "scanned": scanned,
        "updated": updated,
        "failed": failed,
        "skipped": skipped,
    }
    log.info("media hash migration complete: %s", report)
    if progress:
        await progress(scanned, updated, failed, skipped)
    return report
