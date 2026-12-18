"""ساخت و نگهداری thumbnail کارت‌ها برای استفادهٔ امن Mini App."""

from __future__ import annotations

import asyncio
import io
import logging
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import config

log = logging.getLogger("bot.thumbnails")

THUMBNAIL_SIZE = (640, 640)
THUMBNAIL_QUALITY = 82
MAX_DOWNLOAD_BYTES = 20 * 1024 * 1024


def storage_root() -> Path:
    return Path(config.MEDIA_STORAGE_DIR).resolve()


def thumbnail_root() -> Path:
    return Path(config.THUMBNAIL_DIR).resolve()


def thumbnail_absolute_path(relative_path: str | None) -> Path | None:
    """Resolve a DB-relative path without allowing paths outside shared storage."""
    if not relative_path:
        return None
    root = storage_root()
    candidate = (root / str(relative_path)).resolve()
    try:
        candidate.relative_to(root)
    except ValueError:
        log.warning("Rejected thumbnail path outside media storage: %r", relative_path)
        return None
    return candidate


def thumbnail_exists(relative_path: str | None) -> bool:
    path = thumbnail_absolute_path(relative_path)
    return bool(path and path.is_file())


def delete_thumbnail(relative_path: str | None) -> None:
    path = thumbnail_absolute_path(relative_path)
    if not path:
        return
    try:
        path.unlink(missing_ok=True)
    except OSError:
        log.exception("Could not delete thumbnail: %s", path)


def _open_image(data: bytes, file_type: str):
    from PIL import Image

    try:
        image = Image.open(io.BytesIO(data))
        image.seek(0)
        image.load()
        return image.copy()
    except Exception:
        if file_type not in {"video", "animation"}:
            raise

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("Media is not a still image and ffmpeg is not installed.")

    # Video/MP4 animation fallback. Telegram-provided media thumbnails are
    # attempted first; this path is used only when no usable thumbnail exists.
    with tempfile.TemporaryDirectory(prefix="nova-thumb-") as temp_dir:
        source = Path(temp_dir) / "source.media"
        frame = Path(temp_dir) / "frame.jpg"
        source.write_bytes(data)
        command = [
            ffmpeg,
            "-hide_banner",
            "-loglevel", "error",
            "-y",
            "-ss", "0.5",
            "-i", str(source),
            "-frames:v", "1",
            "-vf", "scale=640:640:force_original_aspect_ratio=decrease",
            str(frame),
        ]
        result = subprocess.run(command, capture_output=True, timeout=25, check=False)
        if result.returncode != 0 or not frame.is_file():
            raise RuntimeError("ffmpeg could not extract a thumbnail frame.")
        image = Image.open(frame)
        image.load()
        return image.copy()


def _write_webp(data: bytes, file_type: str, destination: Path) -> None:
    from PIL import Image

    image = _open_image(data, file_type)
    image.thumbnail(THUMBNAIL_SIZE, Image.Resampling.LANCZOS)
    if image.mode not in {"RGB", "RGBA"}:
        image = image.convert("RGBA" if "transparency" in image.info else "RGB")

    root = storage_root()
    root.mkdir(parents=True, exist_ok=True, mode=0o755)
    destination.parent.mkdir(parents=True, exist_ok=True, mode=0o755)
    # Marketplace art is intended to be readable by the separate Nova service
    # account, but it is never writable by Nova through the application API.
    os.chmod(root, 0o755)
    os.chmod(destination.parent, 0o755)
    # Write beside the final file and atomically replace it, so readers never
    # see a partially written image while the same card is being updated.
    handle = tempfile.NamedTemporaryFile(
        prefix=f".{destination.stem}-", suffix=".webp",
        dir=destination.parent, delete=False,
    )
    temporary_path = Path(handle.name)
    handle.close()
    try:
        image.save(temporary_path, format="WEBP", quality=THUMBNAIL_QUALITY, method=4)
        os.chmod(temporary_path, 0o644)
        os.replace(temporary_path, destination)
    finally:
        temporary_path.unlink(missing_ok=True)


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
    if len(data) > MAX_DOWNLOAD_BYTES:
        raise RuntimeError("Source media exceeds the 20 MB thumbnail processing limit.")
    return data


async def generate_thumbnail(
    bot,
    *,
    character_id: int,
    file_id: str,
    file_type: str,
    thumbnail_source_file_id: str | None = None,
) -> str | None:
    """Download media with this bot's token and save a stable WebP thumbnail.

    Returns a path relative to MEDIA_STORAGE_DIR, or None on a non-fatal error.
    """
    destination = thumbnail_root() / f"card_{int(character_id)}.webp"
    candidates: list[tuple[str, str]] = []
    if thumbnail_source_file_id:
        candidates.append((thumbnail_source_file_id, "photo"))
    candidates.append((file_id, file_type or "photo"))

    seen: set[str] = set()
    last_error: Exception | None = None
    for source_file_id, source_type in candidates:
        if not source_file_id or source_file_id in seen:
            continue
        seen.add(source_file_id)
        try:
            data = await _download_bytes(bot, source_file_id)
            await asyncio.to_thread(_write_webp, data, source_type, destination)
            return (Path("thumbnails") / destination.name).as_posix()
        except Exception as exc:
            last_error = exc
            log.warning(
                "Thumbnail generation failed for card #%s using %s: %s",
                character_id,
                "Telegram preview" if source_file_id == thumbnail_source_file_id else "original media",
                exc,
            )

    if last_error:
        log.warning("No thumbnail generated for card #%s: %s", character_id, last_error)
    return None
