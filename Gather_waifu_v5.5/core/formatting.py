"""متن‌های بات. HTML، اموجی، و لینک پروفایل."""

from __future__ import annotations

import html

import config
from core.rules import estimated_price_for, level_progress, level_title, price_for, progress_bar
from core.timeutils import ban_remaining_text, fmt_stamp


def esc(value) -> str:
    return html.escape(str(value if value is not None else ""), quote=False)


_SMALL_CAPS = str.maketrans({
    "a": "ᴀ", "b": "ʙ", "c": "ᴄ", "d": "ᴅ", "e": "ᴇ", "f": "ғ",
    "g": "ɢ", "h": "ʜ", "i": "ɪ", "j": "ᴊ", "k": "ᴋ", "l": "ʟ",
    "m": "ᴍ", "n": "ɴ", "o": "ᴏ", "p": "ᴘ", "q": "ǫ", "r": "ʀ",
    "s": "ꜱ", "t": "ᴛ", "u": "ᴜ", "v": "ᴠ", "w": "ᴡ", "x": "x",
    "y": "ʏ", "z": "ᴢ",
})


def smallcaps(value: str) -> str:
    return str(value).lower().translate(_SMALL_CAPS)


def display_name(user: dict | None, fallback: str | None = None) -> str:
    user = user or {}
    saved = user.get("display_name")
    if saved:
        return str(saved)
    parts = [user.get("first_name") or "", user.get("last_name") or ""]
    combined = " ".join(str(part).strip() for part in parts if str(part).strip())
    return combined or fallback or str(user.get("user_id") or "Player")


def panel_title(title: str, icon: str = "✦") -> str:
    return f"╭──「 {icon} {smallcaps(title)} 」"


def panel_footer(note: str = "") -> str:
    return f"╰─ {note}" if note else "╰────────────────────"


def user_link(user_id: int, name: str | None) -> str:
    """Mention-style link for contexts where directly addressing the user is intended."""
    label = esc(name or str(user_id))
    return f'<a href="tg://user?id={int(user_id)}">{label}</a>'


def user_profile_link(user_id: int, name: str | None, username: str | None = None) -> str:
    """Non-mention profile link for public usernames; otherwise plain text.

    Telegram has no ID-only profile URL that is both generally reliable and
    distinct from its mention entity. Avoid tg://user?id links in holder lists
    so checking a card never sends a mention notification to its owners.
    """
    label = esc(name or str(user_id))
    clean_username = str(username or "").strip().lstrip("@")
    if 5 <= len(clean_username) <= 32 and all(
        char.isascii() and (char.isalnum() or char == "_") for char in clean_username
    ):
        return f'<a href="https://t.me/{clean_username}">{label}</a>'
    return label


def badge(doc: dict | None) -> str:
    if not doc:
        return ""
    emoji = doc.get("emoji") or "✨"
    custom = doc.get("custom_emoji_id")
    if custom and str(custom).isdigit():
        return f'<tg-emoji emoji-id="{custom}">{esc(emoji)}</tg-emoji>'
    return esc(emoji)


def rarity_line(doc: dict | None) -> str:
    if not doc:
        return "Unknown"
    return f"{badge(doc)} {esc(doc.get('name') or 'Unknown')}"


def clip(text: str, limit: int = 1000) -> str:
    if len(text) <= limit:
        return text
    cut = text.rfind("\n", 0, limit - 12)
    if cut < 80:
        cut = limit - 12
    return text[:cut].rstrip() + "\n…"


def drop_caption() -> str:
    return (
        panel_title("A NEW CHARACTER", "💫") + "\n"
        "├─ 🎴 A character has appeared and is waiting for you to guess its name.\n\n"
        "╰─ Be the first one to guess: /gather &lt;part of name&gt;"
    )

def gather_success(
    user_id: int,
    first_name: str,
    name: str,
    anime: str,
    rarity: str,
    left: int,
    limit: int,
    speed: float,
    character_id: int | None = None,
) -> str:
    code = f" · <code>{int(character_id)}</code>" if character_id is not None else ""
    return (
        panel_title("NEW CARD CLAIMED", "🎉") + "\n"
        f"├─ 👤 {user_link(user_id, first_name)} claimed a new card.\n"
        f"├─ 📛 <b>{smallcaps('Name')}:</b> {esc(name)}{code}\n"
        f"├─ 🎬 <b>{smallcaps('Collection')}:</b> {esc(anime)}\n"
        f"├─ ✨ <b>{smallcaps('Rarity')}:</b> {rarity}\n"
        f"├─ 🔁 <b>{smallcaps('Daily left')}:</b> {left}/{limit}\n"
        f"├─ ⚡ <b>{smallcaps('Speed')}:</b> {speed:.1f}s\n"
        f"╰─ Added to your harem · /harem"
    )

def gather_lost(user_id: int, name: str) -> str:
    return (
        panel_title("DROP ALREADY CLAIMED", "⌁") + "\n"
        f"├─ This card was claimed by {user_link(user_id, name)}.\n"
        "╰─ Stay sharp for the next appearance. ⚡"
    )

def gather_expired() -> str:
    return (
        panel_title("DROP EXPIRED", "⌛") + "\n"
        "├─ The 10-minute claim window has closed.\n"
        "╰─ Watch for the next character."
    )

def gather_wrong() -> str:
    return (
        panel_title("NAME DOES NOT MATCH", "✕") + "\n"
        "├─ Enter one complete part of the character's name.\n"
        "╰─ Example: <code>Yor</code> or <code>Forger</code>, not a fragment."
    )

def gather_limit(limit: int) -> str:
    return (
        panel_title("DAILY LIMIT REACHED", "🌙") + "\n"
        f"├─ <b>{limit}/{limit}</b> gathers used today.\n"
        "╰─ The counter resets at <b>00:00 UTC</b>."
    )

def gather_banned(remaining: str) -> str:
    if remaining == "permanent":
        length = "This ban does not expire."
    else:
        length = f"Time left: <b>{esc(remaining)}</b>."
    return f"{panel_title('GATHERING PAUSED', '⛔')}\n╰─ {length}"

def character_sheet(ch: dict, collection: str, rarity: dict | None, event: dict | None) -> str:
    lines = [
        panel_title("CARD DETAILS", "🎴"),
        f"├─ 🆔 <b>ID:</b> <code>{ch['character_id']}</code>",
        f"├─ 📛 <b>{smallcaps('Name')}:</b> {esc(ch['name'])}",
        f"├─ 🎬 <b>{smallcaps('Collection')}:</b> {esc(collection)}",
        f"├─ ✨ <b>{smallcaps('Rarity')}:</b> {rarity_line(rarity)}",
    ]
    if event:
        lines.append(f"├─ 🎭 <b>{smallcaps('Event')}:</b> {badge(event)} {esc(event['name'])}")
    else:
        lines.append(f"├─ 🎭 <b>{smallcaps('Event')}:</b> <i>None</i>")
    lines.append(panel_footer())
    return "\n".join(lines)

def roster_line(character_id: int, name: str, rarity: dict | None, event: dict | None = None) -> str:
    event_bit = f" {badge(event)}" if event else ""
    rare = badge(rarity) if rarity else "✨"
    return f"├─ <code>{character_id}</code>  {esc(name)}  ·  {rare}{event_bit}"

def price_line(rarity: dict | None, gathers: int) -> str:
    currency = smallcaps("NOVA")
    if not rarity:
        return (
            f"├─ 💰 <b>{smallcaps('Value range')}:</b> <i>unpriced</i>\n"
            f"├─ 💰 <b>{smallcaps('Estimated value')}:</b> <i>unpriced</i>"
        )
    low, high = price_for(rarity.get("price_brackets"), gathers)
    estimate = estimated_price_for(rarity.get("price_brackets"), gathers)
    if estimate is None or (low == 0 and high == 0):
        return (
            f"├─ 💰 <b>{smallcaps('Value range')}:</b> <i>unpriced</i>\n"
            f"├─ 💰 <b>{smallcaps('Estimated value')}:</b> <i>unpriced</i>"
        )
    return (
        f"├─ 💰 <b>{smallcaps('Value range')}:</b> ~{low:,}–{high:,} {currency}\n"
        f"├─ 💰 <b>{smallcaps('Estimated value')}:</b> ~{estimate:,} {currency}"
    )

def short_card(ch: dict, collection: str, rarity: dict | None, event: dict | None) -> str:
    body = character_sheet(ch, collection, rarity, event)
    return clip(body + "\n\n╰─ <i>Open holders to see the value and top collectors.</i>", 900)

def welcome_text() -> str:
    return (
        panel_title("WELCOME, COLLECTOR", "✦") + "\n"
        "├─ Every few messages, a character appears in the group.\n"
        "╰─ Call one complete part of its name to claim it.\n\n"
        "╭─「 ✧ ᴄᴏʟʟᴇᴄᴛɪᴏɴ 」\n"
        "├─ 🎴 /harem — your cards\n"
        "├─ 📊 /mystats — profile, level and rank\n"
        "├─ ♡ /fav — pin up to 4 showcase cards\n"
        "├─ 🎯 /gather — claim the live drop\n"
        "├─ 🔎 /find · /check — search cards\n"
        "├─ 🎁 /gift · /trade — move cards\n"
        "├─ 🎨 /requestart — request new card artwork\n"
        "╰─ 🏆 /leaderboard — top collectors\n\n"
        "<i>Commands, bots and banned members do not feed the drop counter. Daily gathers reset at 00:00 UTC.</i>"
    )


def help_text() -> str:
    return (
        panel_title("FIELD GUIDE", "📚") + "\n\n"
        "╭─「 🎯 ᴄʟᴀɪᴍɪɴɢ 」\n"
        "├─ Reply with /gather Name after a drop. A complete name part is enough.\n"
        "╰─ First valid claim wins · drops expire after 10 minutes.\n\n"
        "╭─「 🎴 ʏᴏᴜʀ ᴄᴏʟʟᴇᴄᴛɪᴏɴ 」\n"
        "├─ /harem opens your cards; /sort changes the view.\n"
        "╰─ /fav 12 previews one card; multiple IDs preview as a list.\n\n"
        "╭─「 🎁 ᴛʀᴀɴsғᴇʀs 」\n"
        "├─ Reply /gift id to send one copy.\n"
        "╰─ Reply /trade offer want to exchange cards.\n\n"
        "╭─「 🎨 ʀᴇǫᴜᴇsᴛ ᴀʀᴛ 」\n"
        "╰─ /requestart submits artwork for owner review.\n\n"
        "╭─「 ⚖️ ʟɪᴍɪᴛs 」\n"
        "├─ Daily gathers are capped. Six consecutive countable messages trigger a 10-minute pause.\n"
        "╰─ Admins are exempt from the anti-spam pause. /mystats shows your progress."
    )


def empty_harem_text() -> str:
    return (
        panel_title("A NEW COLLECTION STARTS HERE", "📖") + "\n"
        "├─ Drops appear in groups, not in this chat.\n"
        "╰─ When a character appears, use /gather with a complete name part."
    )


def filter_empty_text() -> str:
    return (
        panel_title("NO MATCHES FOUND", "🌫") + "\n"
        "├─ Your harem is safe; the current filter is hiding these cards.\n"
        "╰─ Reset the filter or choose another one with /sort."
    )


def profile_text(
    user: dict,
    rarity_rows: list[str],
    rank: int,
) -> str:
    gathers = int(user.get("catch_count") or 0)
    level, into, need = level_progress(gathers)
    title = level_title(level)
    cards = int(user.get("card_count") or 0)
    unique = int(user.get("unique_count") or 0)
    mid = int(user.get("value_mid") or 0)
    high = int(user.get("value_max") or 0)
    rank_bit = "unranked" if cards <= 0 or rank <= 0 else f"#{rank}"
    ban = ban_remaining_text(user.get("ban"))
    limit = int(config.GATHER_DAILY_LIMIT)
    used = int(user.get("daily_gathers") or 0)
    left = max(0, limit - used)
    today = int(user.get("today_gathers") or 0)
    lines = [
        panel_title("COLLECTOR PROFILE", "🎗️"),
        f"├─ 👤 <b>{smallcaps('Player')}:</b> {user_link(user['user_id'], display_name(user))}",
        f"├─ 🆔 <b>User ID:</b> <code>{user['user_id']}</code>",
        f"├─ 🏅 <b>{smallcaps('Level')}:</b> {level} · {esc(title)}",
        f"├─ 📈 <b>{smallcaps('Progress')}:</b> {progress_bar(into, need)}  <i>{into}/{need}</i>",
        f"├─ 🎴 <b>{smallcaps('Cards')}:</b> {cards:,}  <i>({unique:,} unique)</i>",
        f"├─ 💰 <b>{smallcaps('Harem value')}:</b> ~{mid:,}–{high:,} {smallcaps('NOVA')}",
        f"├─ 🏆 <b>{smallcaps('Global rank')}:</b> {rank_bit}",
        f"├─ 🎯 <b>{smallcaps('Gathers')}:</b> {gathers:,}  ·  <b>Today:</b> {today:,}",
        f"├─ 🎨 <b>Successful art requests:</b> {int(user.get('successful_art_requests') or 0):,}",
        f"├─ 🔁 <b>{smallcaps('Daily left')}:</b> {left}/{limit}",
    ]
    if ban:
        lines.append(f"├─ ⛔ <b>{smallcaps('Ban')}:</b> {esc(ban)}" if ban != "permanent" else f"├─ ⛔ <b>{smallcaps('Ban')}:</b> permanent")
    if rarity_rows:
        lines.extend(["", "╭─「 ✧ ʀᴀʀɪᴛʏ ᴄᴏʟʟᴇᴄᴛɪᴏɴ 」", *rarity_rows])
    lines.append("╰─ <i>Use /harem to open your full collection.</i>")
    return "\n".join(lines)

def trade_text(a_id, a_name, b_id, b_name, offer, want) -> str:
    return (
        panel_title("TRADE PROPOSAL", "🤝") + "\n\n"
        f"╭─「 📤 ᴏғғᴇʀ 」\n"
        f"├─ {user_link(a_id, a_name)} → {user_link(b_id, b_name)}\n"
        f"├─ 🎴 {esc(offer['name'])} · {rarity_line(offer.get('rarity'))}\n"
        f"╰─ <code>{offer['character_id']}</code>\n\n"
        f"╭─「 📥 ʀᴇǫᴜᴇsᴛ 」\n"
        f"├─ {user_link(b_id, b_name)} → {user_link(a_id, a_name)}\n"
        f"├─ 🎴 {esc(want['name'])} · {rarity_line(want.get('rarity'))}\n"
        f"╰─ <code>{want['character_id']}</code>\n\n"
        "╰─ ⏳ <i>Waiting for the other collector · expires in 10 minutes.</i>"
    )


def gift_caption(giver_id, giver, target_id, target, ch, collection, rarity, event) -> str:
    sheet = character_sheet(ch, collection, rarity, event)
    return clip(
        panel_title("GIFT PROPOSAL", "🎁") + "\n"
        f"├─ 📤 From: {user_link(giver_id, giver)}\n"
        f"├─ 📥 To: {user_link(target_id, target)}\n\n"
        f"{sheet}\n\n"
        "╰─ <i>Confirm to move one copy · expires in 10 minutes.</i>",
        1000,
    )


def archive_caption(ch_id, name, collection, rarity, event, uploader_id, uploader, updated: bool, artist_id: int | None = None, artist_name: str | None = None) -> str:
    verb = "UPDATED CARD" if updated else "CARD ARCHIVE"
    event_line = f"{badge(event)} {esc(event['name'])}" if event else "<i>None</i>"
    if artist_id is None or not artist_name:
        artist_line = "<i>None</i>"
    elif int(artist_id) == int(config.OWNER_ID):
        artist_line = user_link(int(artist_id), artist_name)
    else:
        artist_line = esc(artist_name)
    return (
        f"{panel_title(verb, '🗂️')}\n"
        f"├─ 🆔 <code>#{ch_id}</code>\n"
        f"├─ 📛 {esc(name)}\n"
        f"├─ 🎬 {esc(collection)}\n"
        f"├─ ✨ {rarity_line(rarity)}\n"
        f"├─ 🎭 {event_line}\n"
        f"├─ 🎨 Artist: {artist_line}\n"
        f"├─ ⬆ Uploader: {user_link(uploader_id, uploader)}\n"
        f"╰─ 🕒 {fmt_stamp(__import__('core.timeutils', fromlist=['utcnow']).utcnow())}"
    )
