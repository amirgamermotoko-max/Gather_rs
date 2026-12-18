"""Central configuration for Nova bot + Mini App backend.

All deployment values live here (no .env loading). Fill the credentials before
starting the services. The supplied Nova v4 archive did not contain the old
runtime .env file, so secret values are intentionally left blank rather than
being guessed.
"""
from __future__ import annotations
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent

# Telegram
BOT_TOKEN = ""  # Paste the Nova bot token here.
BOT_USERNAME = ""  # Without @; can remain blank for auto-discovery.
OWNER_ID = 8777425793
WEBAPP_URL = "https://nova.example.com"
WEBAPP_SHORT_NAME = "Send"
MAIN_BOT_URL = "https://t.me/Gather_Waifu_bot"
MAIN_GROUP_URL = "https://t.me/Character_Gather_group"
UPDATES_CHANNEL_URL = "https://t.me/Character_Gather_News"

# MongoDB Atlas. Keep Nova's own database separate from Gather's shared DB.
MONGO_URI = ""  # Paste MongoDB connection URI here.
GAME_DB_NAME = "anime_cards"
NOVA_DB_NAME = "Nova_collection"

# Shared media path copied from Gather's config.py; Nova reads it only.
GAME_MEDIA_STORAGE_DIR = Path("/opt/grok_shared_media").resolve()
NOVA_THUMBNAIL_DIR = (GAME_MEDIA_STORAGE_DIR / "thumbnails").resolve()

# Telegram log channels (numeric IDs; 0 disables logging to that channel).
NOVA_TRANSACTION_LOG_CHANNEL_ID = 0
NOVA_ADMIN_LOG_CHANNEL_ID = 0

# API / security
API_HOST = "127.0.0.1"
API_PORT = 8088
API_BASE_URL = "https://nova.example.com"
TELEGRAM_INITDATA_MAX_AGE_SECONDS = 86400
ALLOWED_ORIGINS = ["https://nova.example.com"]

# Housekeeping and limits
MARKETPLACE_TTL_HOURS = 72
AUCTION_TTL_HOURS = 24
ADMIN_LOG_RETENTION_DAYS = 14
RECENT_TRANSACTION_LIMIT = 10
APPLIED_OPERATION_MARKER_LIMIT = 10000
SWEEPER_INTERVAL_SECONDS = 15
LIST_PAGE_SIZE = 20
MAX_LISTING_PRICE = "99999999999999999999999999999999.99"
MAX_TRANSFER_AMOUNT = 1_000_000_000_000
MAX_AIRDROP_USES = 100_000

# Bootstrap defaults. Owner can edit these in the Mini App Control Panel.
DEFAULT_SETTINGS = {
    "transfer_fee_percent": 0.0,
    "transfer_fee_cap": 5000.00,
    "min_transfer": 1.00,
    "marketplace_fee_percent": 2.0,
    "marketplace_fee_cap": 5000.00,
    "daily_claims": 5,
    "daily_reward_min": 1.00,
    "daily_reward_max": 10.00,
    "auction_fee_percent": 3.0,
    "auction_fee_cap": 5000.00,
    "auction_extension_minutes": 10,
    "auction_bid_steps": [
        {"min": 0.00, "max": 500.00, "step": 20.00},
        {"min": 500.00, "max": 2500.00, "step": 50.00},
        {"min": 2500.00, "max": 10000.00, "step": 100.00},
        {"min": 10000.00, "max": None, "step": 250.00},
    ],
    # Legacy single LootBox remains supported for old saved settings.
    "lootbox_enabled": False,
    "lootbox_price": 50.00,
    "lootbox_prizes": [],
    # New named LootBox catalogue: id/name/price/enabled/theme_color/prizes.
    "lootboxes": [],
    # Nova Club
    "nova_club_price_per_day": 100.00,
    "nova_club_plans": [{"days": 30, "price": "3000.00"}],
    "nova_club_net_fee_percent": 3.0,
    "club_login_rewards": [{"type": "nova", "amount": "10.00"} for _ in range(30)],
    "cashback_enabled": True,
    "cashback_percent": 10.0,
    "cashback_min_withdraw": 100.00,
    # Home Rarity Art Showcase (None auto-selects highest rarity; configurable in Control Panel)
    "home_showcase_rarity_id": None,
    # Mines
    "mines_min_bet": 1.00,
    "mines_max_bet": 100000.00,
    "mines_house_edge_percent": 6.00,
    "mines_dynamic_edge_max_percent": 18.00,
    "mines_custom_min_bombs": 5,
    "mines_custom_max_bombs": 24,
    # Plinko
    "plinko_enabled": True,
    "plinko_min_bet": 1.00,
    "plinko_max_bet": 100000.00,
    "plinko_house_edge_percent": 3.00,
    "plinko_low_multipliers": [0.75, 0.80, 0.85, 0.90, 0.95, 1.00, 1.08, 1.00, 0.95, 0.90, 0.85, 0.80, 0.75],
    "plinko_medium_multipliers": [0.20, 0.35, 0.55, 0.85, 1.25, 1.85, 2.60, 1.85, 1.25, 0.85, 0.55, 0.35, 0.20],
    "plinko_high_multipliers": [0.00, 0.10, 0.25, 0.50, 1.00, 2.20, 5.00, 2.20, 1.00, 0.50, 0.25, 0.10, 0.00],
    # Slot: scores 1–64 using base-4 symbol mapping (BAR=0, 🍇=1, 🍋=2, 7️⃣=3; 64 = 777 jackpot).
    "slot_enabled": True,
    "slot_min_bet": 1.00,
    "slot_max_bet": 10000.00,
    "slot_score_ranges": [
        {"min_score": 1, "max_score": 23, "multiplier": 0.00},
        {"min_score": 24, "max_score": 43, "multiplier": 0.50},
        {"min_score": 44, "max_score": 55, "multiplier": 1.25},
        {"min_score": 56, "max_score": 61, "multiplier": 2.00},
        {"min_score": 62, "max_score": 63, "multiplier": 4.00},
        {"min_score": 64, "max_score": 64, "multiplier": 10.00},
    ],
    # Empty rarity lists mean every rarity remains available (backwards compatible).
    "marketplace_allowed_rarities": [],
    "auction_allowed_rarities": [],
    # Explore In Nova — simulated NOVA / USD exchange range (4 decimals)
    "nova_price_min_usd": 0.0100,
    "nova_price_max_usd": 0.1500,
}
