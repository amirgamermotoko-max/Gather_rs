"""Compact perceptual media fingerprints shared with the Nova consumer bot."""

from __future__ import annotations

import asyncio
import io
import logging
import shutil
import subprocess
import tempfile
from pathlib import Path

from core.thumbnails import thumbnail_absolute_path

log = logging.getLogger("bot.fingerprint")

HASH_ALGORITHM = "dhash64-v1"
HASH_VERSION = 1
MAX_MEDIA_BYTES = 20 * 1024 * 1024


def _decode_image(data: bytes, media_type: str):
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
        with tempfile.TemporaryDirectory(prefix="gather-hash-") as temp_dir:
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
    return ImageOps.exif_transpose(image)


def dhash64(data: bytes, media_type: str = "photo") -> str:
    """Return a 16-hex-character, 64-bit difference hash."""
    if not data:
        raise ValueError("Cannot fingerprint empty media.")
    if len(data) > MAX_MEDIA_BYTES:
        raise ValueError("Media exceeds the 20 MB fingerprint processing limit.")

    from PIL import Image

    image = _decode_image(data, media_type)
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


def dhash64_from_path(path: str | Path) -> str:
    source = Path(path)
    data = source.read_bytes()
    return dhash64(data, "photo")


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


async def fingerprint_telegram_media(
    bot,
    *,
    file_id: str,
    file_type: str,
    thumbnail_source_file_id: str | None = None,
) -> str | None:
    """Fingerprint the highest-quality available preview, then fall back to source media."""
    candidates: list[tuple[str, str]] = []
    if file_id:
        candidates.append((file_id, file_type or "photo"))
    if thumbnail_source_file_id and file_type in {"video", "animation"}:
        candidates.append((thumbnail_source_file_id, "photo"))

    seen: set[str] = set()
    for candidate_id, candidate_type in candidates:
        if not candidate_id or candidate_id in seen:
            continue
        seen.add(candidate_id)
        try:
            data = await _download_bytes(bot, candidate_id)
            return await asyncio.to_thread(dhash64, data, candidate_type)
        except Exception as exc:
            log.warning("Fingerprint source failed (%s): %s", candidate_type, exc)
    return None


async def fingerprint_character_media(bot, character: dict) -> str | None:
    """Prefer the archived Telegram source; use the shared thumbnail as fallback."""
    fingerprint = await fingerprint_telegram_media(
        bot,
        file_id=str(character.get("file_id") or ""),
        file_type=str(character.get("file_type") or "photo"),
    )
    if fingerprint:
        return fingerprint

    thumbnail = thumbnail_absolute_path(character.get("thumbnail_path"))
    if thumbnail and thumbnail.is_file():
        try:
            return await asyncio.to_thread(dhash64_from_path, thumbnail)
        except Exception as exc:
            log.warning("Thumbnail fingerprint failed for card #%s: %s", character.get("character_id"), exc)
    return None
