"""Resolve Game Bot thumbnail paths without allowing filesystem traversal."""
from __future__ import annotations

from pathlib import Path, PurePosixPath
import os
from urllib.parse import unquote

ALLOWED_THUMBNAIL_SUFFIXES = {".webp", ".jpg", ".jpeg", ".png", ".gif", ".avif", ".jfif"}


def resolve_thumbnail_path(stored_path, media_storage_dir, thumbnail_dir) -> Path | None:
    """Resolve a catalog thumbnail stored as a relative or in-root absolute path.

    Supported persisted formats:
      - ``thumbnails/card.webp`` (documented Game Bot format)
      - ``card.webp`` (filename-only legacy format)
      - an absolute path that resolves inside the configured media folder
      - paths prefixed by another directory, provided a ``thumbnails`` segment
        exists in the path (for example ``shared_media/thumbnails/card.webp``)

    The resolved file must remain below the configured thumbnail or media root,
    including after symlink resolution. No external or URL-backed path is read.
    """
    if stored_path is None:
        return None

    if isinstance(stored_path, dict):
        stored_path = next((stored_path.get(key) for key in ("path", "file_path", "thumbnail_path", "filename") if stored_path.get(key)), None)
        if stored_path is None:
            return None
    raw = unquote(str(stored_path)).strip().replace("\\", "/")
    if not raw or raw.lower().startswith(("http://", "https://", "data:")):
        return None
    if raw.lower().startswith("file://"):
        raw = raw[7:]

    media_root = Path(media_storage_dir).resolve()
    thumb_root = Path(thumbnail_dir).resolve()
    raw_path = Path(raw)
    candidates: list[tuple[Path, Path]] = []

    parts = tuple(part for part in PurePosixPath(raw).parts if part not in ("", ".", "/"))
    if not parts or ".." in parts:
        return None

    # If the DB path contains a thumbnails segment, treat the segment and
    # everything after it as relative to the configured media directory. This
    # also supports URL-style paths such as "/thumbnails/card.webp".
    thumbnail_positions = [i for i, part in enumerate(parts) if part.lower() == "thumbnails"]
    if thumbnail_positions:
        suffix_parts = parts[thumbnail_positions[-1] + 1:]
        if suffix_parts:
            candidates.append((thumb_root.joinpath(*suffix_parts), thumb_root))

    if raw_path.is_absolute():
        candidates.append((raw_path, thumb_root))
        # Some Game Bot versions persist an absolute thumbnail directly under
        # MEDIA_STORAGE_DIR rather than MEDIA_STORAGE_DIR/thumbnails.
        candidates.append((raw_path, media_root))
    elif not thumbnail_positions:
        if len(parts) == 1:
            candidates.append((thumb_root / parts[0], thumb_root))
            candidates.append((media_root / parts[0], media_root))
        else:
            # Legacy nested paths may be stored relative to either the media
            # root or thumbnail root. Both candidates stay inside their base.
            candidates.append((media_root.joinpath(*parts), media_root))
            candidates.append((thumb_root.joinpath(*parts), thumb_root))

    for candidate, allowed_root in candidates:
        try:
            resolved = candidate.resolve(strict=True)
        except (OSError, RuntimeError):
            continue
        if allowed_root not in resolved.parents:
            continue
        if resolved.suffix.lower() not in ALLOWED_THUMBNAIL_SUFFIXES:
            continue
        if resolved.is_file() and os.access(resolved, os.R_OK):
            return resolved
    return None
