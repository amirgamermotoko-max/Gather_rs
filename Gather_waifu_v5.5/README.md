# Anime Card Bot

بات جمع‌کردن کارت شخصیت‌های انیمه و بازی. دراپ داخل گروه، gather، هارم، ترید، گیفت، و پنل ادمین. دیتابیس MongoDB Atlas است و فایل کارت داخل خود دیتابیس ذخیره نمی‌شود؛ فقط شناسه پیام چنل آرشیو نگه داشته می‌شود.

## قبل از اجرا

در BotFather:

- Privacy را Disable کن، وگرنه شمارش پیام گروه کار نمی‌کند.
- Inline Mode را روشن کن.
- اجازه عضویت در گروه را بده.

بات باید در این‌ها ادمین باشد و بتواند پیام بفرستد:

- چنل آرشیو و چنل بکاپ
- چنل لاگ گیفت، ترید، give و سرعت مشکوک (اگر استفاده می‌کنی)

در گروه لازم نیست ادمین باشد، به شرطی که Privacy خاموش باشد.

## تنظیم

همه مقدارها در [config.py](config.py) هستند. فایل env نداریم. حداقل این‌ها باید پر شوند:

- `BOT_TOKEN`
- `OWNER_ID`
- `MONGO_URI`
- `DATABASE_CHANNEL_ID`

برای فعال‌کردن سیستم Request Art، بات را در گروه خصوصی/عمومی بررسی آرت ادمین کن و `REQUESTED_ARTS_GROUP_ID` را در `config.py` روی آیدی عددی همان گروه تنظیم کن. این مقدار اگر `0` بماند، دستور `/requestart` غیرفعال می‌ماند.

بقیه آیدی چنل‌ها اگر 0 بمانند، آن لاگ خاموش است و بات بالا می‌آید.

## اجرا

```bash
pip install -r requirements.txt
python main.py
```

چک منطق بدون اتصال به تلگرام:

```bash
python main.py --check
```

شمارنده دراپ هر گروه فقط در حافظه است. با ری‌استارت، پیشرفت تا دراپ بعدی از صفر شروع می‌شود. دراپ فعال، هارم، بن و ترید در مونگو می‌مانند.

## قابلیت‌های مدیریتی و Favourite

- `/fav 12` ابتدا پیش‌نمایش رسانه‌ای همان کارت را همراه مشخصات و دکمه‌های تأیید/لغو نشان می‌دهد.
- `/fav 12 48` پیش‌نمایش متنی چند کارت را نشان می‌دهد؛ ترتیب شناسه‌ها حفظ می‌شود.
- `/fav clear` فهرست Favourite را پاک می‌کند.
- `/fullcheck 7` فایل JSON تمام دارندگان کارت شمارهٔ ۷، تعداد نسخه‌های هر نفر و جمع کل نسخه‌ها را صادر می‌کند. این دستور برای مالک همیشه فعال است و ادمین باید دسترسی `Fullcheck` را از پنل دسترسی ادمین‌ها دریافت کرده باشد.

نام نمایشی بازیکن هنگام تعامل او با بات از اطلاعات فعلی تلگرام تازه‌سازی می‌شود. تلگرام رویداد مستقلی برای تغییر نام پروفایل به بات ارسال نمی‌کند؛ بنابراین نام ذخیره‌شده پس از تعامل بعدی بازیکن تازه می‌شود.

## V4 — pricing and holder links

- `Value range` always shows the configured lower and upper NOVA values for the selected rarity tier.
- `Estimated value` interpolates linearly inside a finite gather tier: at the tier's minimum gather count it starts at the configured upper price, and at the maximum count it reaches the configured lower price. For an open-ended `inf` tier, the estimate is the price midpoint because no finite upper gather count exists for interpolation.
- Harem valuation and ranking now use the same per-card estimated value, while the upper aggregate remains based on the configured maximum.
- Holder names use a normal Telegram profile URL when a public username is available. When no public username can be resolved, the name remains plain text rather than using an ID-based mention link, so the holder is not pinged. Telegram Bot API lookup is attempted only as a throttled fallback.
- Newly created pending gift/trade records no longer store the unused `created_at` field. Existing MongoDB records are not migrated or modified; `expires_at` and the existing status timestamps continue to drive pending lifecycle logic.

## V4.2 — shared card thumbnails for Nova

- Each new card upload creates a WebP thumbnail in `shared_media/thumbnails/`.
- Replacing card art through `/update` refreshes that thumbnail. Name, rarity, collection, and event edits keep the existing thumbnail.
- Deleting a card also removes its thumbnail. Thumbnail generation is non-fatal: a Telegram archive upload still succeeds if local thumbnail processing fails.
- MongoDB stores `thumbnail_path` relative to `MEDIA_STORAGE_DIR`, for example `thumbnails/card_123.webp`. The absolute storage location is configured by `MEDIA_STORAGE_DIR` and `THUMBNAIL_DIR` in `config.py`.
- Nova Backend should receive **read-only** filesystem access to this directory and serve thumbnails through its own backend. Do not expose the Game Bot token or grant Nova write/delete permissions.
- Pillow is installed through `requirements.txt`. FFmpeg is optional and is only used as a fallback when a video/MP4 animation has no usable Telegram thumbnail.
- Thumbnail generation for video/animation uploads uses Telegram's attached preview first. Fingerprinting separately tries the archived source stream for cross-bot compatibility, then falls back to the Telegram preview or shared thumbnail. Telegram Bot API downloads are limited to 20 MB; large source videos may therefore use a preview/thumbnail fallback.

To generate thumbnails for existing cards, run once from this project directory:

```bash
python -m scripts.backfill_thumbnails
```

The backfill uses the original Game Bot token, processes cards sequentially, and only adds/updates `thumbnail_path`; it does not alter `file_id`, `file_type`, `db_message_id`, archive messages, or harem data.

## V4.5 — inline pages, upload wizard, and group management

- Inline search now returns 30 results per page and continues loading as Telegram requests the next offset.
- Player profile fields (first name, last name, display name, and username) are refreshed during incoming messages, callbacks, and inline queries, as well as user-facing flows that create/update a user record.
- `/upload` accepts the previous complete metadata format (`Name | Collection | Rarity [| Event]`) and a faster name search. Search a full or partial character name, select a matching name/collection when there are multiple candidates, then choose rarity, event (or `None`), and the next/gap card ID. For a new character, send `Full Name | Collection`; a genuinely new collection is created only at final confirmation.
- Harem rows show `ID | rarity | name + event`; copy count is omitted for one copy and shown as `×N` for duplicates.
- `/mingroupmembers <count>` sets a minimum group member count (use `0` to disable it). The bot leaves tracked groups below the limit; drops are held if Telegram cannot verify the configured minimum.
- `/groupinfo <numeric-chat-id>` reports group metadata, the public or cached/private invite link, daily and all-time drop/gather counts, and users with recorded gathers who are still current group members. Telegram Bot API does not expose a complete member list to bots, so the linked list is based on historical gatherers and verification is capped at 500 users per report.
- `/forceinvitelink` enables the requirement that the bot be an administrator with Invite Users permission. Use `/forceinvitelink off` to disable it. When the requirement is active, drops pause and a bilingual English/Persian warning is sent while the permission is missing.
- Ordinary command responses are sent as replies. A successful gather first replies with `💫` and edits that same message into the normal success summary after three seconds.

The new group settings are stored in the existing MongoDB database and do not alter card or player document schemas. The project still requires a real Telegram bot and MongoDB connection for runtime verification; source-level checks are separate from that integration test.


## V5.3 — artist registry, find, request art and gather logs

- Inline card lookup accepts a plain numeric card ID, for example `@bot 21`; a `#` prefix is not required.
- `/find <name>` now resolves approximate character names, provides a name-level picker when multiple names match, lists card variants with pagination, and offers one name-based Inline handoff button.
- `/addartist <user-id> [artist name]` registers an artist separately from the uploader. If the name is omitted, the saved Telegram `first_name` is used. `/artistlist` browses registered artists and their archived card history. `/update <card-id>` can change or clear a card's artist.
- Request Art now accepts a full or partial character name and derives the collection from the selected catalogue match. Owner review includes a `Real Artist` switch; enabling it credits the requester, while leaving it off adds no artist credit. Request Art passes the Telegram media thumbnail file ID through the same thumbnail generator as Upload.
- `/resetallharems` is owner-only and requires a warning confirmation, the exact phrase `RESET ALL HAREMS`, and a second confirmation. It clears player harems/favourites and cached counts, and resets card gather totals; archived card documents and media are preserved.
- Set `ALL_GATHER_LOG_CHANNEL_ID` in `config.py` to receive a log for each successful gather. The group title uses the public or already-cached invite link when available; the logger does not create a new invite link for every gather.

Artist registration uses a dedicated `artists` collection. Character documents store `artist_id` and `artist_name` snapshots so archive captions and artist history remain stable. A one-time startup backfill migrates artist records from cards created by older versions.

## V5.5 — compact media fingerprints

- Character media receives a versioned 64-bit difference hash (`dhash64-v1`) when uploaded through `/upload`, accepted through Request Art, or replaced from `/update`.
- The hash is stored directly on the existing `characters` document as `media_hash`, `media_hash_algo`, `media_hash_version`, and `media_hash_updated_at`. No separate fingerprint collection is created.
- `/migdbhash` is owner-only and resumably backfills cards that predate fingerprints. It updates only those hash fields; it does not modify `current_drops`, card ownership, archive messages, or the media IDs.
- Fingerprints are computed from the archived Telegram source media first so a forwarded copy can produce the same hash; the shared WebP thumbnail is a fallback if the source cannot be decoded. Video/animation source hashing uses FFmpeg when needed, with the Telegram preview and local thumbnail as fallbacks.
