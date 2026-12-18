"""Compact, read-only consumer for Gather's dHash64 character fingerprints."""

from __future__ import annotations

import asyncio
import io
import logging
import shutil
import subprocess
import tempfile
from pathlib import Path


log = logging.getLogger("nova.media_fingerprint")

HASH_ALGORITHM = "dhash64-v1"
HASH_VERSION = 1
MAX_MEDIA_BYTES = 20 * 1024 * 1024
MAX_HAMMING_DISTANCE = 6


def dhash64(data: bytes, media_type: str = "photo") -> str:
    """Must remain algorithm-compatible with Gather's core.fingerprint.dhash64."""
    if not data:
        raise ValueError("Cannot fingerprint empty media.")
    if len(data) > MAX_MEDIA_BYTES:
        raise ValueError("Media exceeds the 20 MB fingerprint processing limit.")

    from PIL import Image, ImageOps

    try:
        image = Image.open(io.BytesIO(data))
        image.seek(0)
        image.load()
    except Exception:
        if media_type not in {"video", "animation"}:
            raise
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            raise RuntimeError("ffmpeg is required to fingerprint this video media.")
        with tempfile.TemporaryDirectory(prefix="nova-hash-") as temp_dir:
            source = Path(temp_dir) / "source.media"
            frame = Path(temp_dir) / "frame.jpg"
            source.write_bytes(data)
            result = subprocess.run(
                [
                    ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
                    "-ss", "0.5", "-i", str(source), "-frames:v", "1",
                    "-vf", "scale=640:640:force_original_aspect_ratio=decrease",
                    str(frame),
                ],
                capture_output=True,
                timeout=25,
                check=False,
            )
            if result.returncode != 0 or not frame.is_file():
                raise RuntimeError("ffmpeg could not extract a fingerprint frame.")
            image = Image.open(frame)
            image.load()

    image = ImageOps.exif_transpose(image)
    image.thumbnail((640, 640), Image.Resampling.LANCZOS)
    sample = image.convert("L").resize((9, 8), Image.Resampling.LANCZOS)
    pixels = list(sample.tobytes())
    value = 0
    bit = 0
    for y in range(8):
        row = y * 9
        for x in range(8):
            if pixels[row + x] > pixels[row + x + 1]:
                value |= 1 << bit
            bit += 1
    return f"{value:016x}"


async def _download_bytes(bot, file_id: str) -> bytes:
    downloaded = await bot.download(file_id)
    if downloaded is None:
        raise RuntimeError("Telegram returned an empty media download.")
    if isinstance(downloaded, bytes):
        data = downloaded
    elif hasattr(downloaded, "getvalue"):
        data = downloaded.getvalue()
    elif hasattr(downloaded, "read"):
        downloaded.seek(0)
        data = downloaded.read()
    else:
        raise RuntimeError("Unsupported Telegram download result.")
    if not data:
        raise RuntimeError("Downloaded media is empty.")
    if len(data) > MAX_MEDIA_BYTES:
        raise RuntimeError("Media exceeds the 20 MB fingerprint processing limit.")
    return data


def _media_sources(message) -> list[tuple[str, str]]:
    """Return preview-first download candidates, then the original media."""
    candidates: list[tuple[str, str]] = []
    photo = getattr(message, "photo", None)
    if photo:
        candidates.append((photo[-1].file_id, "photo"))
        return candidates

    video = getattr(message, "video", None)
    animation = getattr(message, "animation", None)
    document = getattr(message, "document", None)
    media = video or animation
    if media:
        # Prefer the actual media stream: Gather hashes the archived source too.
        # Telegram's preview is a fallback for short/unsupported streams.
        candidates.append((media.file_id, "video" if video else "animation"))
        thumbnail = getattr(media, "thumbnail", None) or getattr(media, "thumb", None)
        if thumbnail and getattr(thumbnail, "file_id", None):
            candidates.append((thumbnail.file_id, "photo"))
        return candidates

    if document:
        mime_type = str(getattr(document, "mime_type", "") or "").lower()
        if mime_type.startswith("image/"):
            candidates.append((document.file_id, "photo"))
        elif mime_type.startswith("video/"):
            candidates.append((document.file_id, "video"))
    return candidates


async def fingerprint_message_media(bot, message) -> str | None:
    for file_id, media_type in _media_sources(message):
        try:
            data = await _download_bytes(bot, file_id)
            return await asyncio.to_thread(dhash64, data, media_type)
        except Exception as exc:
            log.warning("Could not fingerprint incoming %s: %s", media_type, exc)
    return None


async def find_character_matches(fingerprint: str, *, limit: int = 4) -> list[dict]:
    """Find exact or close dHash matches without modifying the shared Gather DB."""
    if not isinstance(fingerprint, str) or len(fingerprint) != 16:
        return []
    try:
        target = int(fingerprint, 16)
    except ValueError:
        return []

    from nova.core.db import characters

    projection = {
        "character_id": 1,
        "name": 1,
        "collection_id": 1,
        "media_hash": 1,
    }
    exact = await characters().find(
        {"media_hash": fingerprint.lower(), "media_hash_algo": HASH_ALGORITHM}, projection
    ).sort("character_id", 1).limit(limit).to_list(length=limit)
    if exact:
        return [{"character": doc, "distance": 0} for doc in exact]

    best: list[dict] = []
    cursor = characters().find(
        {"media_hash_algo": HASH_ALGORITHM, "media_hash": {"$type": "string"}}, projection
    ).batch_size(1000)
    async for doc in cursor:
        stored = doc.get("media_hash")
        if not isinstance(stored, str) or len(stored) != 16:
            continue
        try:
            distance = (target ^ int(stored, 16)).bit_count()
        except ValueError:
            continue
        if distance > MAX_HAMMING_DISTANCE:
            continue
        best.append({"character": doc, "distance": distance})
        best.sort(key=lambda item: (item["distance"], int(item["character"].get("character_id") or 0)))
        if len(best) > limit:
            best.pop()
    return best
