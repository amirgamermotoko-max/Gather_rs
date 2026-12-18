# Nova v6.0 — Change log

## Release scope

Nova v6.0 is a major visual, gameplay, and Control Panel upgrade built directly on the Nova v5.7 Python/FastAPI/Aiogram + Telegram Mini App architecture while keeping sensitive configuration credentials (`BOT_TOKEN`, `MONGO_URI`) blank in `config.py`.

## Visual & Mini App upgrades

- **Cosmic 3D Parallax & Boot Experience**: Upgraded the Mini App loading screen with a high-craft progress bar and luminous orbital vault styling. Added an interactive, lightweight, scroll-reactive cosmic starfield canvas background (`cosmic-bg` + `nebula-bloom`) paired with reduced-motion and FPS-optimized rendering.
- **Home Hero & Live Rarity Art Showcase**: Redesigned the Home wallet card sizing and balance visual hierarchy, and added a live periodic collectible Rarity Art Showcase (`GET /api/showcase-cards`) powered by stored card thumbnails (`GAME_MEDIA_STORAGE_DIR` / `NOVA_THUMBNAIL_DIR`) with interactive tilt, card switching, and live market-intel inspection modals.
- **Redesigned Palette System**: Refreshed all five accent palettes (`Nova Violet`, `Deep Ocean`, `Emerald`, `Rose Quartz`, `Amber Glow`) and upgraded the Palette Picker modal with live color-swatch previews per theme.
- **Wallet Balance-Curve Chart**: Added a smooth interactive SVG cubic-bezier balance curve inside the Wallet page reconstructed from the user's current balance and recent transaction ledger (no extra DB storage required).
- **Games Hub Split & Arcade Upgrades**: Split the Games hub into `Single Player` (`Mines`, `Slot`, `Plinko`) and `2 Player` (`Coming Soon`).
- **Marketplace & Auction Card Intelligence**: Added live card market intelligence (`GET /api/cards/{character_id}/market-stats` plus enriched detail payloads) showing lowest marketplace price, marketplace average price, lowest active auction price, and active counts inside card detail, list, and showcase modals.
- **Leaderboard & AirDrops**: Expanded the Top Wallets leaderboard to the top 20 players (`LEADERBOARD_LIMIT = 20`) and added a direct `Check for new gift codes` link button (`UPDATES_CHANNEL_URL`) inside AirDrops alongside the code redemption box.

## Gameplay, Math & Security Fixes

- **Mines Dynamic House Edge & Initial State**:
  - Updated Mines pricing to scale progressively from `mines_house_edge_percent` (`6.00%` base) toward `mines_dynamic_edge_max_percent` (`18.00%`) as safe tiles and multipliers increase (`calculate_dynamic_edge` / `calculate_multiplier` in `nova/core/mines_math.py`).
  - `_public_game` now reports `multiplier: null` and `cashout_amount: null` while zero safe tiles have been revealed, matching the UI rules (`GET /api/mines/rules` includes `base_house_edge_percent` and `max_house_edge_percent`).
  - Unified Mines round wallet history entries into a single concise `mines_round` transaction summary.
- **Slot Machine (`1–64`) Alignment**:
  - Aligned Slot Machine scoring strictly to Telegram dice `🎲` values `1..64` using base-4 symbol decoding (`BAR`, `🍇`, `🍋`, `7️⃣`; score `64` = `7️⃣ 7️⃣ 7️⃣` jackpot), normalized legacy `0..63` score ranges automatically in `nova/core/settings.py`, and recorded single unified `slot_round` entries in recent transactions.
- **Plinko Wallet Summary**:
  - Recorded single unified `plinko_round` entries in recent transactions per completed Plinko drop.
- **LootBox Preset & Legacy Fallback Guard**:
  - Added visual `preset` theme support (`epic`, `legendary`, `ultimate`, `classic`, `custom`) across settings validation, LootBox API responses, and interactive opening animations, and ensured the legacy single-box fallback is never emitted when configured `lootboxes` already exist.

## Owner Control Panel (`OWNER_ID = 8777425793`)

- Added live **Home Showcase Rarity** selection (`home_showcase_rarity_id`, `Auto` selects highest available rarity).
- Added Mines `mines_dynamic_edge_max_percent` (`6.00%–35.00%`) control and updated Slot ranges editor to `1..64`.
- Replaced raw JSON LootBox editing with a full **Visual LootBox Studio** (create/edit/toggle/delete boxes, preset selector for `Epic`, `Legendary`, `Ultimate`, and `Custom`, prize pool editor with live 100.00% weight indicator, NOVA & Card reward rows).

## Validation notes

- Verified Python bytecode compilation (`python3 -m compileall -q config.py nova tests`), JavaScript syntax (`node --check nova/web/static/nova.js`), DOM ID / `data-action` parity between `nova/web/index.html` and `nova/web/static/nova.js`, and 68 unit + mocked async integration tests (`tests/test_mines_math.py`, `tests/test_mines_public_board.py`, `tests/test_v6_features.py`, `tests/test_money.py`, `tests/test_plinko_math.py`, `tests/test_media_paths.py`, `tests/test_wallet_address.py`, `tests/test_logging_format.py`, `tests/test_presentation.py`, `tests/test_plinko_settings.py`, plus async `card_market_stats`, `lootbox_info`, `showcase_cards`, and `card_market_statistics` checks).
- Live MongoDB, Telegram Bot polling, and real Telegram WebView sessions remain external deployment checks after pasting `BOT_TOKEN` and `MONGO_URI` into `config.py`.
