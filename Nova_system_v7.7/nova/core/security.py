from __future__ import annotations
import hashlib, hmac, json, time
from urllib.parse import parse_qsl
from fastapi import Header, HTTPException
import config
from nova.core.db import users
from nova.core.time import ensure_utc, utcnow

def validate_init_data(init_data: str, bot_token: str | None = None) -> dict:
    token = bot_token or config.BOT_TOKEN
    if not token or not init_data:
        raise ValueError("Telegram session data is missing")
    try:
        parsed_pairs = parse_qsl(init_data, keep_blank_values=True, strict_parsing=True, max_num_fields=100)
        if len({key for key, _ in parsed_pairs}) != len(parsed_pairs):
            raise ValueError("Telegram session contains duplicate fields")
        pairs = dict(parsed_pairs)
        supplied_hash = pairs.pop("hash", None)
        if not supplied_hash:
            raise ValueError("Missing hash")
        data_check = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
        secret_key = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
        expected = hmac.new(secret_key, data_check.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, supplied_hash):
            raise ValueError("Invalid Telegram signature")
        auth_date = int(pairs.get("auth_date", "0"))
        age = int(time.time()) - auth_date
        if auth_date <= 0 or age < -60 or age > config.TELEGRAM_INITDATA_MAX_AGE_SECONDS:
            raise ValueError("Telegram session expired; reopen the Mini App")
        user_data = json.loads(pairs.get("user", "{}"))
        if not user_data.get("id"):
            raise ValueError("Telegram user is missing")
        return {"user": user_data, "auth_date": auth_date, "query_id": pairs.get("query_id"), "start_param": pairs.get("start_param")}
    except (ValueError, TypeError, json.JSONDecodeError) as exc:
        raise ValueError(str(exc)) from exc

async def current_user(x_telegram_init_data: str | None = Header(default=None)) -> dict:
    if not x_telegram_init_data:
        raise HTTPException(status_code=401, detail="Open Nova from Telegram to continue")
    try:
        auth = validate_init_data(x_telegram_init_data)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    user = dict(auth["user"])
    user["_start_param"] = auth.get("start_param")
    return user

_RUNTIME_FALLBACK_KEY = hashlib.sha256(f"{time.time()}:{config.OWNER_ID}".encode()).digest()


def _media_signing_key() -> bytes:
    base = (config.BOT_TOKEN or "").strip()
    if base:
        return hashlib.sha256(f"nova-media:{base}".encode()).digest()
    return _RUNTIME_FALLBACK_KEY


def sign_avatar_url(user_id: int, ttl_seconds: int = 3600) -> str:
    uid = int(user_id)
    exp = int(time.time()) + max(60, int(ttl_seconds))
    msg = f"avatar:{uid}:{exp}".encode()
    sig = hmac.new(_media_signing_key(), msg, hashlib.sha256).hexdigest()[:32]
    return f"/api/telegram-avatar/{uid}?exp={exp}&sig={sig}"


def verify_avatar_token(user_id: int, exp: int | None, sig: str | None) -> bool:
    if not sig or exp is None:
        return False
    try:
        exp_int = int(exp)
        if exp_int < int(time.time()):
            return False
        msg = f"avatar:{int(user_id)}:{exp_int}".encode()
        expected = hmac.new(_media_signing_key(), msg, hashlib.sha256).hexdigest()[:32]
        return hmac.compare_digest(expected, str(sig))
    except (TypeError, ValueError):
        return False


async def optional_user(x_telegram_init_data: str | None = Header(default=None)) -> dict | None:
    if not x_telegram_init_data:
        return None
    try:
        auth = validate_init_data(x_telegram_init_data)
        return dict(auth["user"])
    except ValueError:
        return None


async def require_active(user_id: int) -> dict:
    user = await users().find_one({"user_id": int(user_id)}, {"ban": 1, "first_name": 1, "display_name": 1, "username": 1})
    if not user:
        raise HTTPException(status_code=404, detail="Player profile not found. Start the Game Bot first.")
    ban = user.get("ban")
    if ban:
        if ban.get("permanent"):
            raise HTTPException(status_code=403, detail="This account is restricted from Nova actions.")
        until = ensure_utc(ban.get("until"))
        if until and until > utcnow():
            raise HTTPException(status_code=403, detail="This account is temporarily restricted from Nova actions.")
    return user
