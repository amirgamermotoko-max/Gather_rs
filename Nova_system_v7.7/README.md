# Nova v5.7 — Telegram Bot + Mini App

Nova is a separate in-game currency service for the Anime Cards Game Bot V4.2. It contains an Aiogram bot, a FastAPI backend, and a responsive Telegram Mini App (English/Persian, dark/light themes and selectable accent palettes).

> **Deployment note:** The project is prepared for deployment, but it has not been connected to a live Telegram bot or MongoDB Atlas from this build environment. Run the checks in the *Pre-deployment checks* section on the target server before opening it to players. During an in-place upgrade, preserve the existing production `config.py`, virtual environment, systemd units, Nginx configuration and TLS certificates; do not replace them with the examples in this archive.

## Nova v5.7 release notes

This update is based directly on the original v5.5 application and keeps its visual identity and existing bot/API structure. It is a maintenance and UX refinement release, not a replacement Mini App design.

- Fixed the `amount` local-import shadowing in settings updates that could break Nova Club and auction-settings saves.
- Hardened interrupted Slot and Nova Club payment recovery: a confirmed insufficient-balance failure is marked terminal because the stable debit marker was not applied.
- Added exponential retry backoff to pending Mines start/cashout/cancel/loss-cashback recovery and Marketplace listing-creation/purchase recovery. Marketplace purchases now fail before financial effects when the listing/escrow is invalid, and remain pending for reconciliation if any wallet effect has already been recorded. Stable operation IDs and wallet markers remain unchanged.
- Mines start retries now reuse the same idempotency key after transient failures.
- Improved swipe confirmation so only dragging the visible handle can confirm; incomplete drags spring back. RTL, keyboard activation, and optional device haptics are supported.
- Added five selectable accent palettes, kept the language switch label as `EN / فارسی`, refined Persian UI copy, and expanded the mobile bottom navigation to Home, Wallet, Games, Marketplace, Auction and Leaderboard.
- Added wallet summary tiles, richer Marketplace/Auction headers, a larger screen-responsive Harem picker, directional page transitions and restrained card/modal motion. Browser tap flashes are suppressed while keyboard focus remains visible.
- The Mini App remains a single cache-busted JavaScript entry file. It was intentionally not split into ES modules in this maintenance release to avoid introducing module-graph startup failures.

**Compatibility:** no MongoDB collection, field, index, shared user-document ownership, financial units, Nginx, systemd, media path, or `config.py` change is intended. Recovery backoff fields are additive metadata on existing operation/game records; no migration is required. Existing records without retry metadata remain immediately eligible for one recovery pass.

**Verification limitation:** Python syntax and browser/static checks can be run before deployment, but this package has not been connected to the production MongoDB, Telegram WebView, or live payment flows. Run the supplied tests on the server's existing virtual environment and smoke-test the Mini App before exposing it to players.

## 1. Project structure

```text
Nova_System/
├── config.py
├── requirements.txt
├── requirements-dev.txt
├── nova/
│   ├── api/                 # FastAPI endpoints and Telegram initData auth
│   ├── bot/                 # Aiogram commands, inline panels and confirmations
│   ├── core/                # Wallet, ledger, card escrow, marketplace, auction...
│   └── web/                 # Mini App HTML, CSS and JavaScript
├── deploy/
│   ├── nginx/nova.conf
│   └── systemd/
│       ├── nova-api.service
│       └── nova-bot.service
└── tests/
```

## 2. Database design and compatibility with Game Bot V4.2

The Game Bot database is configured as `anime_cards` and is never replaced with a Nova-specific database. Nova uses these existing collections read-only for catalogue information:

- `characters`: `character_id`, `name`, `rarity_id`, `total_gathers`, `thumbnail_path` and other catalogue values.
- `rarities`: rarity display order and `price_brackets` (`gmin`, `gmax`, `pmin`, `pmax`).
- `users`: identity, ban state and player harem.

Nova-only collections are created in the separate database **`Nova_collection`**. They include `wallet_transactions`, `admin_access`, `admin_logs`, `admin_wizards`, `settings`, `treasury`, `marketplace_listings`, `auction_listings`, `airdrops`, `airdrop_claims`, `daily_claims`, `lootbox_free_campaigns`, `lootbox_free_claims`, `mines_games`, `pending_ops`, `idempotency`, `leaderboard_cache`, and `log_outbox`.

### Minimal writes to the shared `users` collection

For an existing Game Bot player, Nova does not replace the user document. Wallet initialization and balance updates use dotted Nova paths such as:

```text
nova.wallet_address
nova.balance
nova.locked_balance
nova.applied_ops
nova.card_ops
nova.recent_transactions
```

The wallet is created on the first `/start` or Mini App bootstrap. Its address is exactly 32 characters: `nova_` followed by 27 cryptographically random Base58 characters. The initial available and locked balances are `0.00`.

The only Game Bot fields that card escrow changes are:

- `harem`: one `character_id` is removed when the card is listed/auctioned, and restored or transferred when the operation finishes.
- `nova_locked_cards`: the escrow entry for an active Nova listing/auction.

All other Game Bot fields remain untouched. Card names, rarity, gather counts, price brackets and thumbnail paths are resolved from the current Game Bot catalogue when the Mini App displays an item. Nova does not generate or modify thumbnails.

The media directory defaults to `/opt/grok_shared_media` (copied from the Gather configuration). For a catalogue value such as `thumbnails/card_123.webp`, Nova reads the file from that media directory. Set `GAME_MEDIA_STORAGE_DIR` to the exact `MEDIA_STORAGE_DIR` configured in the main Game Bot. The thumbnail endpoint accepts the documented relative path, filename-only legacy values, and absolute paths only when they resolve inside this configured media tree. It intentionally does not fetch arbitrary remote URLs or read files outside the media root.

If a card image returns 404, inspect `journalctl -u nova-api -n 100 --no-pager`: the API logs the character ID, saved thumbnail path, and both configured media roots when resolution fails. Confirm that the saved file exists under `GAME_MEDIA_STORAGE_DIR`, that the `nova` service user has directory traverse and file read permissions, and that `config.GAME_MEDIA_STORAGE_DIR` exactly matches `MEDIA_STORAGE_DIR` in the main Game Bot. The supplied systemd unit has `ProtectHome=true`; a custom media path under `/home` is therefore hidden from the service unless you deliberately change that sandbox setting. Use the configured shared path outside home, such as `/opt/grok_shared_media`.

### MongoDB Free Tier and recovery model

Nova deliberately does **not** depend on multi-document MongoDB transactions. Each cross-document transfer/sale/bid settlement is a recoverable saga:

1. A journal/idempotency record is prepared.
2. Each wallet, Treasury or card effect has its own stable operation marker and is applied idempotently to its document.
3. The operation is marked complete only after all required effects and the listing state are written.
4. The API maintenance worker replays pending work every 15 seconds and on API startup.

Card escrow itself is an atomic update to one player document. The seller's `harem` and `nova_locked_cards` are changed together using a MongoDB update pipeline. Buyer-side delivery is a separate idempotent document update, with the pending sale/auction journal retained for recovery.

This is a **saga**, not an all-or-nothing multi-document transaction. If a process stops between effects, an intermediate state may exist until the recovery worker replays the pending operation. A missing escrow card or inconsistent locked balance is intentionally left pending for investigation instead of being marked as sold or silently discarded.

Unfinished idempotency records do not receive a TTL expiry. Successful/failed idempotency rows and completed pending-operation journals expire after 7 days. Temporary transaction-ledger rows and Telegram log outbox entries expire after 14 days. The player's recent transaction panel keeps only the latest 10 items. The Telegram transaction/admin channels are intended to be the long-term audit archive. Admin activity documents are cleaned after 14 days.

The Telegram outbox uses at-least-once delivery: in the small crash window after Telegram accepts a message but before Nova marks it as sent, a log message can be repeated. Financial operations remain protected by their independent idempotency markers.

Telegram audit messages use Unicode small-cap styling, emoji-labelled details and searchable hashtags (for example `#NOVA_TX`, `#MINES`, `#MINES_ROUND_LOST` and `#U123456`). Mines writes one terminal audit entry per completed round; it does not log a separate start event.

## 3. Features included

### Telegram bot

- `/start`: wallet registration, short introduction, Mini App, group, updates channel, main game bot and pay-this-wallet buttons.
- `/help`: player commands plus a permission-aware admin command guide.
- `/nova`: show only the caller's available NOVA balance and wallet address, in groups or private chat. Its single inline button opens the clicker's Mini App directly on a transfer form with that wallet prefilled.
- `/na`: reply to a Gather drop message in its source group to identify the card and return copy buttons for partial/full `/gather` commands. Forwarded supported origin messages to the Nova bot's private chat for lookup.
- `/naddadmin <user_id>`: owner-only permission wizard (`ngive`, `nburn`, `ninfo`). It can also be used as a reply.
- `/nremoveadmin <user_id>`: owner-only confirmation wizard; reply mode is supported.
- `/nadminlist`: owner-only admin list and per-admin permission editor.
- `/nadmininfo <user_id>`: owner-only category view of retained Nova admin activities.
- `/ninfo <user_id|wallet_address>`: requires the `ninfo` permission (or owner). It shows the player's wallet/profile and offers a confirmation panel to rotate the wallet address and set available/locked/Cashback balances to zero.
- `/burnallusers`: owner-only, permanently one-time operation protected by a button confirmation, exact typed phrase, and final confirmation. It affects Nova balances only; player cards and Gather data remain intact.
- `/ngive <amount>` and `/nburn <amount>`: configurable Nova admin permissions; accept a reply or `<user_id> <amount>`. A confirmation preview is shown before applying the operation.

Nova admin permissions are independent from the main Game Bot's admin roles. The owner is always authorized. Non-owner Nova admins can receive `ngive`, `nburn`, and `ninfo` permissions; each permission is independently controlled by the owner.

### Mini App

- Wallet address, available balance, locked balance and the last 10 transaction entries.
- Transfer quote/review/confirmation, recipient wallet resolution, optional comment, fee calculation and self-transfer/available-balance validation.
- Marketplace browse/search/rarity/sort, lazy pages of 20 cards, live Game Bot card metadata and thumbnails, create/cancel own listings, and 72-hour expiry.
- Auction browse/search/rarity/sort, create/cancel auctions, bid increments by configured price bands, locked bids, outbid refunds and anti-sniping extension. Auctions last 24 hours before any anti-snipe extension.
- Daily Reward, configurable number of claims; the 24-hour cooldown starts immediately after the final allowed claim, with uniformly random rewards to the cent.
- Airdrop redemption (one redemption per account and code) with usage caps.
- Wealth, daily transfer volume and Game Bot card-count leaderboards with 10-minute caching.
- Owner-only Control Panel organized as visual category cards that open focused modal panels for transfers, Marketplace/auction rarity allow-lists, Daily Reward, Airdrops, Nova Club, named LootBoxes, Mini Games (Mines, Plinko and Slot), Treasury, and user lookup/balance adjustments. Important wallet changes are validated and settled by owner-only API routes. Rarity allow-lists are enforced by the backend as well as hidden from filters and the card picker.
- Nova Club subscription plans have owner-configurable durations and NOVA prices, with a configurable purchase net fee. Membership can also be granted to a selected user by the owner. The 30-day login calendar (NOVA, random rarity card, or LootBox rewards) and separate Casino Cashback wallet remain configurable. Login days advance in order; unclaimed days do not get skipped, and the cycle restarts after day 30.
- Casino Cashback credits a configurable percentage of net losses from Mines, Plinko and Slot for active Club members. A configurable minimum applies to withdrawals into the main Nova wallet.
- Multiple named LootBoxes with individual prices, prize pools, theme colors, and hidden odds. Owner can grant a free opening to a specific user or create a box-specific free-opening campaign for all users.
- Slot is a server-authoritative single-player game using a cryptographic 65-value outcome (scores 0–64). Score 64 is the dedicated 777 jackpot; owners configure contiguous score ranges and multipliers capped at 10×. The player UI uses animated fruit/BAR/777 reels that start only after a successful server response. Mines safe/bomb/cash-out sounds and Plinko peg/result sounds are also included.
- Active LootBox with weighted prize draws. Each prize can bundle multiple NOVA amounts and/or random character cards from configured rarities. Owners can set the opening price and launch a global campaign that grants every player one free opening. The player-facing prize list is compact and omits percentage odds; the opening and reward reveal use dedicated animations.
- The owner panel includes a user lookup by Telegram ID or Nova wallet, account age and activity summaries, recent transaction slider, and audited balance-delta adjustments. Overview metrics include available and locked wallet totals and active marketplace/auction counts.
- Mini Games hub with Single Player and Two Player sections. Mines is playable in three modes: 3×3 with one bomb, 4×4 with five bombs, and configurable 5×5 Custom. Cashout multipliers use the combinations formula and configured house edge. A player may cancel and receive the stake back only before selecting the first tile; the server atomically rejects cancellation after a reveal. A finished round reveals every bomb and safe tile, while hidden positions remain server-side during active play.
- Plinko is a single-player 12-row / 13-bucket game with low, medium and high risk profiles. Its path and result are generated on the server, the client animates that exact path, and all three configurable payout tables are normalized to the configured theoretical house edge. Wager settlement is idempotent and pending drops are replayed by the API recovery worker. The Two Player section remains a structured placeholder for a future multiplayer title.

The Marketplace fee is deducted from the seller's proceeds. Auction fees are deducted from the seller's proceeds. Transfer fees are charged to the sender. All collected fees and `nburn` amounts are credited to Nova Treasury. Treasury is a separate Nova database document and is not included in player leaderboards. Owner Treasury burn permanently removes the chosen amount from Treasury's available balance and increments the recorded burned total.

Daily Reward uses a uniform random amount in one-cent increments, not a weighted drop table. Its per-user state is keyed by MongoDB `_id`; the API startup migration removes the obsolete unique `user_id` index that previously treated every missing field as the same unique value. The configured claim counter resets 24 hours after the player uses the final claim in the quota. If an Airdrop's use limit is left blank, it uses a system ceiling of 100,000 claims to keep per-code idempotency markers bounded and below MongoDB's document-size limit.

## 4. Configuration

All deployment settings are defined directly in `config.py`; the project does not load `.env` files or use `python-dotenv`. Edit these values before starting services:

| `config.py` field | Purpose |
|---|---|
| `BOT_TOKEN` | BotFather token for the Nova bot |
| `BOT_USERNAME` | Nova username without `@`; blank enables auto-discovery on startup |
| `OWNER_ID` | Numeric Telegram user ID of the project owner |
| `WEBAPP_URL` / `API_BASE_URL` | Public HTTPS Mini App URL |
| `WEBAPP_SHORT_NAME` | BotFather Mini App short name used by payment links |
| `MONGO_URI` | MongoDB Atlas connection URI |
| `GAME_DB_NAME` | Existing Gather/Game Bot database; default `anime_cards` |
| `NOVA_DB_NAME` | Nova-only database; default `Nova_collection` |
| `GAME_MEDIA_STORAGE_DIR` | Shared media path; default `/opt/grok_shared_media` |
| `NOVA_TRANSACTION_LOG_CHANNEL_ID` | Numeric Nova transaction-log channel ID; `0` disables logging |
| `NOVA_ADMIN_LOG_CHANNEL_ID` | Numeric Nova admin-log channel ID; `0` disables logging |
| `ALLOWED_ORIGINS` | List of trusted Mini App origins |

The provided Nova archive did not include a populated runtime token or MongoDB URI. `BOT_TOKEN` and `MONGO_URI` are therefore intentionally empty in this build; paste the current deployment values into `config.py`. No credential is derived from the Gather archive. `OWNER_ID`, the shared database name, media root and Gather bot/group/channel links were taken from the supplied Gather configuration.

Make sure the Atlas database user has `readWrite` access to both `anime_cards` and `Nova_collection` (or equivalent least-privilege roles, including index creation). Add the deployment server's outbound IP to Atlas Network Access. Keep `config.py` private and restrict its file permissions because it contains secrets.

Both Telegram log channels must be accessible to the Nova bot, and the bot must be allowed to send messages there. If either channel ID remains `0`, those logs are disabled.

### LootBox configuration

Open the owner Control Panel and expand **LootBox**. Add prize entries, assign each a chance, and add one or more reward items to each prize. Reward items can be either a NOVA amount or a card reward selected by rarity and quantity. The sum of all prize chances must equal exactly `100.00%`; the API validates rarity IDs, available catalogue counts, amounts and quantities before saving. Set the opening price and enable LootBox only after the prize table is valid. A free-open campaign gives every player one opening; the next opening consumes a free campaign claim before charging the configured price.

Example prize pool stored by the API (the Control Panel provides the corresponding form controls):

```json
[
  {"name":"Common drop","chance":70.00,"rewards":[{"type":"cards","rarity_id":1,"quantity":1}]},
  {"name":"Mixed jackpot","chance":20.00,"rewards":[{"type":"cards","rarity_id":3,"quantity":2},{"type":"cards","rarity_id":4,"quantity":1}]},
  {"name":"NOVA cache","chance":10.00,"rewards":[{"type":"nova","amount":"100.00"}]}
]
```

### Nova Club, Casino Cashback and named LootBoxes

The Nova Club is paid from the player's available NOVA balance. The owner Control Panel defines one or more duration/price plans and the purchase net-fee percentage, plus a 30-entry Login Reward calendar, Cashback percentage and minimum withdrawal. Owners may grant a chosen account a membership duration. The login progression is sequential: the next reward is available after the next calendar-day boundary, and a missed day remains pending rather than being skipped.

Casino Cashback is credited only when the player has an active Nova Club membership. Mines losses use the full lost stake; Plinko and Slot use the net amount lost after payout. The cashback percentage and minimum withdrawal are controlled separately from the games' bet limits. A successful withdrawal moves the current Cashback balance into the ordinary Nova wallet.

Named LootBoxes are configured as a JSON catalogue in the owner Control Panel. Each entry has a unique `id`, `name`, `price`, `enabled`, a six-digit `theme_color`, and its own `prizes` list. Each prize contains a `name`, `chance`, and `rewards`. The chances within each enabled box must total exactly 100%. A user-specific free opening is stored in that player's Nova inventory; an `all` grant creates a box-specific campaign that each player can claim once.

Example named-box configuration:

```json
[
  {"id":"rare","name":"Rare Box","price":"50.00","enabled":true,"theme_color":"#38a8ff","prizes":[{"name":"Rare card","chance":70,"rewards":[{"type":"cards","rarity_id":2,"quantity":1}]},{"name":"NOVA cache","chance":30,"rewards":[{"type":"nova","amount":"25.00"}]}]},
  {"id":"epic","name":"Epic Box","price":"150.00","enabled":false,"theme_color":"#a15cff","prizes":[{"name":"Epic card","chance":100,"rewards":[{"type":"cards","rarity_id":4,"quantity":1}]}]}
]
```

### Slot configuration and score table

Slot uses one cryptographically random integer from 0 through 64, then looks up the payout multiplier from contiguous score ranges saved by the owner. Ranges must cover all 65 values exactly, with no gaps or overlaps; the dedicated score 64 is the 777 jackpot and multipliers are limited to 0–10×. The owner controls the minimum and maximum stake and can tune the ranges in the Control Panel. The score table and odds are not shown to players.

### Mines configuration and odds

Open the owner Control Panel and open the **Mini Games** category to set the minimum/maximum stake, house edge (0–50%, up to two decimal places), and Custom mode bomb-count bounds. Custom mode uses 25 cells and permits at most 24 bombs so at least one safe cell remains. The fixed modes are 9 cells/1 bomb and 16 cells/5 bombs.

After `k` safe picks on an `N`-cell board with `m` bombs, the cashout multiplier is:

```text
(C(N, k) / C(N - m, k)) × (1 - house_edge)
```

The same formula applies from `k = 0` (a displayed baseline of `1 - house_edge`); cashout remains disabled until the first safe pick. The multiplier is rounded to four decimals and cashout is rounded to two NOVA decimals. Bomb placement and reward selection use the server-side cryptographic random generator; hidden bomb positions are never sent to the browser while a game is active. Starting games, free-open reservations, wallet changes and cashouts use stable operation markers and are replayed by the API maintenance worker after interruptions.

### Plinko configuration and payout model

Open the owner Control Panel and open the **Mini Games** category. Plinko can be enabled or disabled independently of Mines. Owners can change the minimum/maximum stake, house edge (0–50%, up to two decimal places), and the low/medium/high base multiplier arrays. Each array must contain exactly 13 non-negative, symmetric values (left to right); the backend scales the relative table so its binomially weighted expected return equals `1 - house_edge`. The 12-row board has 13 buckets, reached with probabilities `C(12, k) / 2^12`. The displayed multiplier is rounded to four decimals and the NOVA payout is rounded to cents. A server-generated path determines both the bucket and the animation, so the browser never chooses or changes the result. Pending drops use idempotent wallet markers and are recovered after interruption.


## 5. Local setup and pre-deployment checks

Python 3.11 or newer is recommended. Install dependencies in a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
```

Run syntax and frontend checks:

```bash
python -m compileall -q config.py nova
node --check nova/web/static/nova.js
pytest -q
```

The unit tests cover currency precision/fees (including the configured listing-price ceiling), Mines combination multipliers/payout rounding and terminal-board disclosure, Plinko RTP normalization and payout rounding, safe Marketplace array slicing at first/last card positions, fixed wallet-address format and Telegram `initData` signature/timestamp validation. They do not replace live integration tests against a staging MongoDB database and a Telegram test bot.

## 6. Deploy to Linux with systemd + Nginx

The service templates assume the project is located at `/opt/nova/Nova_System`. Adjust paths, user and group to match your server.

### 6.1 Copy project and create service account

```bash
sudo useradd --system --create-home --home-dir /opt/nova --shell /usr/sbin/nologin nova
sudo mkdir -p /opt/nova
sudo chown -R nova:nova /opt/nova
sudo mkdir -p /opt/nova/Nova_System
# Copy the extracted Nova_System project into /opt/nova/Nova_System
sudo chown -R nova:nova /opt/nova/Nova_System
sudo chmod 600 /opt/nova/Nova_System/config.py
# Edit /opt/nova/Nova_System/config.py and fill BOT_TOKEN, MONGO_URI and URLs.
```

Create the virtual environment as the service user:

```bash
sudo -u nova python3 -m venv /opt/nova/Nova_System/.venv
sudo -u nova /opt/nova/Nova_System/.venv/bin/pip install --upgrade pip
sudo -u nova /opt/nova/Nova_System/.venv/bin/pip install -r /opt/nova/Nova_System/requirements.txt
```

The `nova` service user must be able to **read** `GAME_MEDIA_STORAGE_DIR/thumbnails`. Grant read/traverse access through a shared group or ACL; Nova does not need write permission to the Game Bot media directory. For example, add the Nova user to the main bot's media-read group and grant group read/execute access on the directory tree.

### 6.2 Install systemd services

```bash
sudo cp deploy/systemd/nova-api.service /etc/systemd/system/
sudo cp deploy/systemd/nova-bot.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now nova-api.service nova-bot.service
sudo systemctl status nova-api.service nova-bot.service
```

The API must run with **one Uvicorn worker** because it owns the periodic maintenance loop. Do not start multiple bot polling instances with the same token. If you operate multiple API instances for availability, move the maintenance loop to a single dedicated worker before doing so.

Logs:

```bash
sudo journalctl -u nova-api -f
sudo journalctl -u nova-bot -f
```

### 6.3 Configure Nginx and HTTPS

Copy `deploy/nginx/nova.conf` into `/etc/nginx/sites-available/nova`, update `server_name` and certificate paths, then enable it:

```bash
sudo ln -s /etc/nginx/sites-available/nova /etc/nginx/sites-enabled/nova
sudo nginx -t
sudo systemctl reload nginx
```

Obtain a valid TLS certificate (for example with Certbot) before setting the domain in BotFather. The Mini App must be served over HTTPS. Nginx proxies to FastAPI on `127.0.0.1:8088`; the FastAPI app serves both `/api/...` and the Mini App static files.

### 6.4 Telegram setup

1. Create the Nova bot with BotFather and fill `BOT_TOKEN` in `config.py`.
2. Configure the Mini App in BotFather with the public HTTPS URL. Set the short name to the value in `NOVA_WEBAPP_SHORT_NAME` (default `Send`).
3. Configure your group, updates channel and main Game Bot URLs in `config.py`.
4. Add the Nova bot to the transaction/admin log channels with permission to send messages; set their numeric IDs in `config.py`.
5. Restart both services after configuration changes:

```bash
sudo systemctl restart nova-api nova-bot
```

## 7. Operational defaults

Initial settings (editable by the owner in the Control Panel):

| Setting | Default |
|---|---:|
| Transfer fee / cap | 0% / 5,000 NOVA |
| Minimum transfer | 1.00 NOVA |
| Marketplace fee / cap | 2% / 5,000 NOVA |
| Daily claims per 24-hour window | 5 |
| Daily reward range | 1.00–10.00 NOVA |
| Auction fee / cap | 3% / 5,000 NOVA |
| Anti-snipe extension | 10 minutes |
| Auction bid increments | 20 / 50 / 100 / 250 NOVA across the configured price bands |

Marketplace listings expire after 72 hours; auctions begin with a 24-hour duration. Expiry is handled by the 15-second maintenance scheduler and manual Control Panel cleanup. There is no TTL index on active listings or auctions, because TTL deletion would not return escrowed cards or unlock bidder funds.

Balances and fees use `Decimal128` in MongoDB and two-decimal arithmetic in Nova. The available balance does not include funds locked by an active auction bid; the wallet panel displays the locked amount separately.

## 8. Important deployment cautions

- Start with a separate staging Atlas database/cluster and a test Telegram bot. Test transfer, marketplace purchase, bid/outbid, bid self-raise, cancel/expiry, server restart during settlement, airdrop limit and ban behaviour before moving production traffic.
- Back up the Game Bot database before first deployment. Nova creates indexes in the shared database and writes only the described Nova wallet paths plus the two escrow-related card fields when a card is listed/auctioned.
- Do not run more than one maintenance scheduler for the same Nova database. The shipped API service is configured for one worker.
- The Nova `ban` check reads the existing Game Bot `users.ban` field; Nova does not create an independent ban list. Active listings and bids are not deleted just because a user is temporarily/permanently banned.
- If the server restarts during a payment/card exchange, do not manually delete `pending_ops`, `settling` listings, or `nova_locked_cards`. Let recovery run first; inspect unresolved journal records before manual correction.
- The long-term audit channel is important: configure both log channels before allowing financial activity. The database intentionally retains only short transaction ledgers and recent wallet activity.

## V5.5 — Mini App, games and owner tooling improvements

- Shared animated Swipe-to-confirm interaction is used for final confirmation modals, with a visible progress trail, glow and reset on incomplete/failed attempts.
- Mines can be cancelled with a full stake refund only before the first tile is selected. The server uses a conditional state transition to arbitrate cancellation against a tile reveal; active boards keep their original hidden layout, and tiles remain disabled until the start response is fully applied.
- Slot now has fruit/BAR reels and a dedicated 777 result at score 64. The server generates scores 0–64, applies the configured payout table, and the client starts the reel animation only after a successful response.
- Nova Club supports configured duration/price plans and a configurable purchase net fee. The server recalculates both price and fee and uses an idempotent wallet operation; the Mini App shows a purchase review before final swipe confirmation.
- Owner Control Panel categories open focused modal panels. Key settings such as auction bid bands, Slot payout bands, Plinko multiplier tables and Club plans use structured editors instead of raw JSON. The named LootBox prize catalogue remains JSON because its nested reward structure is more complex.
- Owner overview adds available/locked supply and active marketplace/auction/request counts. Owner user lookup supports Telegram ID or Nova wallet; balance changes are signed deltas, checked against the resulting non-negative balance and recorded in idempotent operation/audit logs.
- `/burnallusers` phrase capture accepts ordinary private text while explicitly skipping other messages when the wizard is not active. `ngive`/`nburn` acknowledge the callback immediately and retain a same-token retry on uncertain settlement outcomes. The sample Slot payout profile has a 10× dedicated score-64 jackpot and configurable bands up to 10×.

## V5.2 — Gather media fingerprint matching

- The Nova bot can identify a card from a reply to its Gather image/media, a forwarded media message, or a media message captioned `/na`.
- Nova computes the same compact `dhash64-v1` fingerprint as the main Gather bot and reads `media_hash` fields from the existing shared `characters` collection. Nova does not write fingerprint data to the shared database.
- Approximate matches use a bounded 64-bit Hamming-distance threshold; close ties are returned as candidates instead of being guessed. Exact duplicates are also treated as ambiguous.
- The main Gather bot must first populate legacy cards by running its owner-only `/migdbhash` command. New and updated cards are fingerprinted automatically by Gather after this version is deployed.
- Pillow is included for image decoding. Video matching prefers Telegram's attached thumbnail; FFmpeg is a fallback for videos without one.
