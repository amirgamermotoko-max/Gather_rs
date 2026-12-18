# Nova v6.3 — Change log

## Release scope

Nova v6.3 upgrades the visual identity with genuine custom **Three.js 3D models** modeled after the official Nova emblem (`nova-emblem.jpg`), scroll-reactive cosmic scenes tuned for smooth mobile Android & iOS WebView performance, a **Neon Animated Particle Wallet Balance Chart**, and fixes two critical production **Control Panel `400 Bad Request`** bugs on Slot and LootBox updates plus `/favicon.ico` 404 responses.

## 3D Visuals, Backgrounds & Chart Upgrades

- **Custom 3D Nova Emblem Engine (`nova/web/static/nova-3d.js`)**:
  - Self-contained Three.js ESM module + bundled vendor files (`nova/web/static/vendor/three/`) with zero external CDN or importmap dependencies for reliable Android Chrome WebView & iOS WKWebView execution.
  - Procedural multi-part **3D Nova Coin** matching the Nova brand emblem: stepped beveled lathe rim, brushed radial machined faces, front/back extruded beveled lightning-bolt **N**, glowing 4-point extruded cosmic star cutout with additive halo sprites, three angled swirling energy/plasma orbital rings, a cratered cosmic planetoid moon, instanced orbiting mini Nova coins, and a multi-depth parallax starfield.
  - Smooth GPU-friendly `RoomEnvironment` PMREM lighting, automatic software-WebGL (`SwiftShader`/`llvmpipe`) downscaling + clean 2D starfield fallback on unsupported WebViews, tab-visibility auto-pause, `webglcontextlost` recovery, and mobile DPR capping (`<= 1.5`).
  - Page-aware camera/model choreography, scroll reactivity, live theme palette tinting, and subtle celebratory kinetic pulses on Slot wins/jackpots, Daily claims, AirDrops, and LootBox reveals.
- **Boot Medallion & Hero Glass Shimmer (`nova/web/index.html`, `nova/web/static/nova.css`)**:
  - Embedded `nova-emblem.jpg` directly inside the animated Vault Boot Medallion and added a subtle holographic prism sweep across the Home hero balance vault.
- **Neon Animated & Particle Wallet Balance Chart (`nova/web/static/nova.js`, `nova/web/static/nova.css`)**:
  - Layered an animated canvas particle & traveling neon beacon (`#walletChartFx`) over the SVG balance curve with gentle bounded vertical breathing motion clamped strictly inside safe chart coordinates, automatically pausing when hidden or off the Wallet view.

## Control Panel & Backend Fixes

- **Fixed Slot & LootBox `PATCH /api/owner/settings` `400 Bad Request` Bug (`nova/core/settings.py`)**:
  - Removed the unguarded global `if merged.get("lootbox_enabled") and not merged.get("lootbox_prizes")` cross-check that rejected *unrelated* settings updates (such as Slot settings and LootBoxes catalogue) whenever an existing MongoDB document still had legacy `lootbox_enabled: True` with empty `lootbox_prizes`. Legacy prize checks now apply strictly when editing legacy `lootbox_enabled` / `lootbox_prizes`, and saving `"lootboxes"` automatically retires stale `lootbox_enabled`.
  - Normalized IEEE-754 binary float noise (e.g. `1.2500000000000002`, `66.66000000000001`) via `_decimal_max_2dp` while preserving strict 2-decimal validation.
  - Auto-normalized malformed legacy `<64..64` Slot bands (`_normalize_legacy_slot_ranges`).
- **Control Panel Frontend Validation & Safeguards (`nova/web/static/nova.js`)**:
  - Locked Slot jackpot band `64–64` (readonly bounds, visual `JACKPOT 777` tag, protected against deletion/merging).
  - Hardened the Visual LootBox Builder (`syncLootboxBuilderFromDom`, `readLootboxCatalogue`, `lb-remove-reward`) so card rewards default to the first valid rarity (`rarity_id >= 1`) instead of `0`, prizes always retain at least one reward row, duplicate box/prize IDs or non-100% prize weights report clear inline errors, and Swipe Confirm modals surface validation errors clearly inside `.modal-error-banner`.
- **Favicon Endpoint (`nova/api/main.py`)**:
  - Added `GET /favicon.ico` serving `nova/web/static/nova-emblem.jpg` (with inline SVG fallback) so browsers and WebViews never log 404 favicon errors.

## Deployment & Migration Notes

- No database schema migration is required from v5.7 or v6.0.
- Keep your existing `config.py` (`BOT_TOKEN`, `MONGO_URI`) and `deploy/` directory untouched when extracting `Nova_system_v6.3.zip` over `/opt/nova/Nova_System`.
- Regression coverage added in `tests/test_v6_features.py` (`test_control_panel_slot_and_lootbox_save_with_legacy_lootbox_enabled`).
