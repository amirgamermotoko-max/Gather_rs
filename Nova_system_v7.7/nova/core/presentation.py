from __future__ import annotations

import re

_SMALL_CAPS = str.maketrans({
    **dict(zip("abcdefghijklmnopqrstuvwxyz", "ᴀʙᴄᴅᴇꜰɢʜɪᴊᴋʟᴍɴᴏᴘqʀꜱᴛᴜᴠᴡxʏᴢ")),
    **dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "ᴀʙᴄᴅᴇꜰɢʜɪᴊᴋʟᴍɴᴏᴘqʀꜱᴛᴜᴠᴡxʏᴢ")),
})
_CODE_TAG = re.compile(r"^<\s*(/?)\s*(code|pre)\b", re.IGNORECASE)
_HTML_TOKEN = re.compile(r"(<[^>]*>|&(?:#[0-9]+|#x[0-9a-fA-F]+|[A-Za-z]+);|#[A-Za-z0-9_]+)")


def small_caps_text(value: object) -> str:
    """Convert ordinary Latin text to Unicode small caps where glyphs exist."""
    return str(value if value is not None else "").translate(_SMALL_CAPS)


def small_caps_html(value: object) -> str:
    """Convert HTML message text; preserve markup, entities, hashtags and code literals."""
    text = str(value if value is not None else "")
    parts = _HTML_TOKEN.split(text)
    output: list[str] = []
    in_code = False
    in_escaped_literal = False
    for part in parts:
        if not part:
            continue
        if part.startswith("<") and part.endswith(">"):
            match = _CODE_TAG.match(part)
            if match:
                in_code = not bool(match.group(1))
            output.append(part)
        elif part.startswith("&") and part.endswith(";"):
            entity = part.lower()
            if entity == "&lt;":
                in_escaped_literal = True
            elif entity == "&gt;":
                in_escaped_literal = False
            output.append(part)
        elif part.startswith("#") and re.fullmatch(r"#[A-Za-z0-9_]+", part):
            # Telegram uses these literal ASCII hashtags for channel search.
            output.append(part)
        else:
            output.append(part if (in_code or in_escaped_literal) else small_caps_text(part))
    return "".join(output)
