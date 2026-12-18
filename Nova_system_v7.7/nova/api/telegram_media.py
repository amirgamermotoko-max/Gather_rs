from __future__ import annotations
import html
import time
import httpx
from fastapi.responses import Response
import config
from nova.core.db import users

_cache: dict[int, tuple[float, bytes, str]] = {}
_miss_cache: dict[int, float] = {}


def _monogram_svg_response(label: str) -> Response:
    letter = html.escape((label or "N").strip()[:1].upper() or "N")
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">'
        '<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0%" stop-color="#8b7dff"/><stop offset="100%" stop-color="#3fd8e8"/>'
        '</linearGradient></defs>'
        '<rect width="120" height="120" rx="30" fill="url(#g)"/>'
        f'<text x="60" y="75" text-anchor="middle" font-family="system-ui,Arial,sans-serif" font-size="50" font-weight="800" fill="#ffffff">{letter}</text>'
        '</svg>'
    )
    return Response(content=svg, media_type="image/svg+xml", headers={"Cache-Control": "public, max-age=300"})


async def avatar_response(user_id: int) -> Response:
    uid = int(user_id)
    now = time.time()
    cached = _cache.get(uid)
    if cached and cached[0] > now:
        return Response(content=cached[1], media_type=cached[2], headers={"Cache-Control": "public, max-age=3600"})

    user_doc = await users().find_one(
        {"user_id": uid},
        {"display_name": 1, "first_name": 1, "username": 1, "nova.photo_url": 1},
    ) or {}
    label = user_doc.get("display_name") or user_doc.get("first_name") or user_doc.get("username") or "N"

    # Skip hammering Telegram Bot API during brief negative-cache cooldown
    if _miss_cache.get(uid, 0) <= now:
        async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
            if config.BOT_TOKEN:
                try:
                    photos = await client.get(
                        f"https://api.telegram.org/bot{config.BOT_TOKEN}/getUserProfilePhotos",
                        params={"user_id": uid, "limit": 1},
                    )
                    data = photos.json()
                    photo_sets = (data.get("result") or {}).get("photos") or []
                    if data.get("ok") and photo_sets:
                        # Prefer medium/last photo size for quick mobile rendering
                        sizes = photo_sets[0]
                        photo = sizes[-1] if len(sizes) <= 2 else sizes[min(len(sizes) - 1, 1)]
                        file_result = await client.get(
                            f"https://api.telegram.org/bot{config.BOT_TOKEN}/getFile",
                            params={"file_id": photo["file_id"]},
                        )
                        file_data = file_result.json()
                        file_path = (file_data.get("result") or {}).get("file_path")
                        if file_data.get("ok") and file_path:
                            image_response = await client.get(f"https://api.telegram.org/file/bot{config.BOT_TOKEN}/{file_path}")
                            if image_response.status_code == 200 and image_response.content:
                                content_type = image_response.headers.get("content-type", "image/jpeg")
                                _cache[uid] = (now + 3600, image_response.content, content_type)
                                return Response(
                                    content=image_response.content,
                                    media_type=content_type,
                                    headers={"Cache-Control": "public, max-age=3600"},
                                )
                except Exception:
                    pass

            # Fallback to stored Telegram Mini App photo_url (if player logged into Nova previously)
            stored_url = ((user_doc.get("nova") or {}).get("photo_url"))
            if isinstance(stored_url, str) and stored_url.startswith("https://"):
                try:
                    resp = await client.get(stored_url)
                    if resp.status_code == 200 and resp.content:
                        content_type = resp.headers.get("content-type", "image/jpeg")
                        _cache[uid] = (now + 1800, resp.content, content_type)
                        return Response(
                            content=resp.content,
                            media_type=content_type,
                            headers={"Cache-Control": "public, max-age=1800"},
                        )
                except Exception:
                    pass

        _miss_cache[uid] = now + 180

    # Clean 200 SVG monogram so avatars never break in WebViews
    return _monogram_svg_response(label)
