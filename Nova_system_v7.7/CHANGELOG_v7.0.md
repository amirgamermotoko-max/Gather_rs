# Nova System v7.0 — Changelog & Upgrade Notes

## 1. Critical Bugfixes
- **Control Panel Slot & LootBox Save Fix (`nova/core/settings.py`)**:
  Added a resilient `_REQUIRED_DEFAULT_SETTINGS` fallback covering `slot_enabled`, `slot_min_bet`, `slot_max_bet`, `slot_score_ranges`, `lootboxes`, `plinko_*`, `mines_*`, `nova_club_*`, `nova_price_min_usd`, and `nova_price_max_usd` so `PATCH /api/owner/settings` never rejects keys with `Unknown settings: ...` even if an existing deployment had an older `config.py`.
- **Transfer Recipient Avatar Reliability (`nova/core/security.py`, `nova/api/telegram_media.py`, `nova/web/static/nova.js`)**:
  Transfer quotes now issue short-lived HMAC-signed `/api/telegram-avatar/{uid}?exp=...&sig=...` tokens so recipient avatars render reliably without Telegram `initData` headers on `<img>` tags, with clean monogram SVG and negative-cache cooldown fallbacks.
- **Plinko Visual Bugfix (`nova/web/static/nova.css`, `nova/web/static/nova.js`)**:
  Removed SVG `transform: scale(...)` on `.plinko-peg.peg-hit` that caused pins to jump outward in WebViews, replacing it with a crisp radial stroke-glow pulse, and fixed `[object Object]` trail coordinate formatting in `animatePlinko`.

## 2. Visual, 3D & Theme Upgrades
- **Interactive 3D Space Engine (`nova/web/static/nova-3d.js`)**:
  Added foreground nebula clouds, orbiting spark octahedrons, raycasted tap/click shockwave torus ripples, velocity-damped touch swipes, and `setPaused(paused)` resource management.
- **Redesigned 5 Palettes & Frosted Wallet Card (`nova/web/static/nova.css`)**:
  Harmonized all 5 themes (`violet`, `ocean`, `emerald`, `rose`, `amber`) in dark and light modes and upgraded `.wallet-card` to a translucent frosted glass surface that lets the live 3D cosmos shine behind it.
- **Compact 7-Tab Bottom Bar (`nova/web/index.html`, `nova/web/static/nova.css`)**:
  Added the **Explore** tab alongside Home, Wallet, Games, Marketplace, Auction, and Leaderboard in a responsive compact layout.

## 3. Flagship Feature: Explore In Nova (`nova/web/static/nova-explore-3d.js`, `nova/core/nova_price.py`, `nova/api/routes/explore.py`)
- **360° GLSL Shader Cosmos + God Rays**:
  Fixed observer camera with smooth 360° drag look-around, procedural deep-space nebula dome, multi-depth twinkling starfield, screen-space volumetric crepuscular God Rays from an off-axis blazing star, and directional edge compass arrows.
- **On-Demand Browser Cache API & Shader Pre-Compilation**:
  Downloads `nova-explore-3d.js` only when entering Explore, stores it in the browser Cache API (`nova-explore-v7.0`) for instant subsequent launches, and shows download + shader compilation progress bars.
- **Three Interactive Celestial Hubs**:
  1. **Nova Planet**: Floating cosmic particle view with live economy metrics, circulating/locked supply bars, and Top 10 Wealth/Transfers/Cards pioneers.
  2. **Nova Universe (`NOVA/USD`)**: Persistent 24h simulated exchange price (`1,440` 1-minute ticks in `nova_price_history`) bounded by owner-configurable 4-decimal USD min/max controls (`11 / EXPLORE UNIVERSE`), interactive crosshair scrubbing, range toggles (`1H/4H/12H/1D`), and pinch/wheel zoom.
  3. **Market (Black Hole)**: Server-proxied Binance USD spot feed with a 60-second RAM TTL cache and zero database writes, spotlight cards (`BTC`, `ETH`, `SOL`, `TON`), live search, and interactive coin kline charts.
