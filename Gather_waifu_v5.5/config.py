"""
تنظیمات اصلی بات.

هر مقداری که باید خودت وارد کنی همین‌جاست. فایل .env نداریم؛
این فایل خصوصی می‌ماند و مستقیم در کد استفاده می‌شود.

بعد از پر کردن، بات را با `python main.py` از داخل همین پوشه اجرا کن.
در BotFather حتمی است که Privacy را Disable کنی، وگرنه شمارش پیام گروه‌ها کار نمی‌کند.
"""

from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent

# --- اتصال ---
# توکن را از BotFather بگیر.
BOT_TOKEN = ""

# آیدی عددی مالک. فقط همین شخص حذف‌های خطرناک، ریستارت و مدیریت ادمین را دارد.
OWNER_ID = 8777425793

# یوزرنیم بات بدون @. اگر خالی بماند، موقع اجرا از تلگرام خوانده می‌شود.
BOT_USERNAME = "Gather_Waifu_bot"

# --- مونگو ---
# نمونه: mongodb+srv://USER:PASSWORD@cluster.mongodb.net/?retryWrites=true&w=majority
MONGO_URI = ""
MONGO_DB_NAME = "anime_cards"

# --- گروه‌ها و چنل‌ها ---
# گروه اصلی بات (برای دکمه استارت). آیدی عددی.
MAIN_GROUP_ID = -1004452246171
# لینک دعوت یا لینک عمومی گروه اصلی. مثال: https://t.me/your_group
MAIN_GROUP_LINK = "https://t.me/Character_Gather_group"
# لینک چنل آپدیت‌ها.
UPDATES_CHANNEL_LINK = "https://t.me/Character_Gather_News"

# چنل آرشیو کارت‌ها. بات باید ادمین باشد و بتواند پیام بفرستد.
# عکس/ویدیو اینجا ذخیره می‌شود و فقط شناسه پیام در دیتابیس می‌ماند.
DATABASE_CHANNEL_ID = -1003569986041
# چنل بکاپ. همان آرشیو اینجا هم کپی می‌شود. اگر 0 باشد بکاپ خاموش است.
DATABASE_BACKUP_CHANNEL_ID = -1004440731916

# لاگ سرعت‌های مشکوک gather (زیر آستانه). 0 = خاموش.
GATHER_SPEED_CHANNEL_ID = -1004313734574
# لاگ تمام Gather های موفق. 0 = خاموش.
ALL_GATHER_LOG_CHANNEL_ID = -1004434859850
# لاگ گیفت‌ها. 0 = خاموش.
GIFTS_LOG_CHANNEL_ID = -1004272926425
# لاگ تریدها. 0 = خاموش.
TRADES_LOG_CHANNEL_ID = -1004422346236
# لاگ give / remove ادمین‌ها. 0 = خاموش.
GIVE_LOG_CHANNEL_ID = -1003932423583

# گروه بررسی درخواست‌های آرت کاربران (گروه، نه کانال). 0 = غیرفعال.
REQUESTED_ARTS_GROUP_ID = -1004405756618

# --- فایل‌های مدیای مشترک ---
# Nova Backend روی همین سرور از این مسیر فقط خواندنی استفاده خواهد کرد.
# مسیر ذخیره‌شده در MongoDB نسبت به MEDIA_STORAGE_DIR است.
MEDIA_STORAGE_DIR = Path("/opt/grok_shared_media")
THUMBNAIL_DIR = MEDIA_STORAGE_DIR / "thumbnails"

# --- قوانین بازی ---
# هر چند پیام شمارش‌شونده یک دراپ. هر گروه می‌تواند با /changerative عدد خودش را داشته باشد.
DEFAULT_RATIVE = 100

# دراپ فعال تا این مدت قابل gather است (ثانیه). پیش‌فرض ۱۰ دقیقه.
DROP_EXPIRE_SECONDS = 10 * 60

# سقف gather روزانه هر بازیکن. ریست تنبل، ساعت ۰۰:۰۰ UTC.
GATHER_DAILY_LIMIT = 30

# اگر یک نفر این تعداد پیام شمارش‌شونده پشت‌سرهم بفرستد و بین‌شان پیام کس دیگری نیاید،
# ۱۰ دقیقه بن زمانی می‌خورد. روی مالک و ادمین اثر ندارد، ولی پیامشان شمرده می‌شود.
ANTISPAM_STREAK = 6
ANTISPAM_BAN_MINUTES = 10
# لایه دوم آنتی‌اسپم: Flood مستقل از رگهٔ پیام‌های پشت‌سرهم.
ANTISPAM_BURST_MESSAGES = 12
ANTISPAM_BURST_WINDOW_SECONDS = 10
ANTISPAM_DUPLICATE_MESSAGES = 5
ANTISPAM_DUPLICATE_WINDOW_SECONDS = 20

# gather سریع‌تر از این (ثانیه) به چنل سرعت گزارش می‌شود.
SUSPICIOUS_GATHER_SPEED = 4.0

# انقضای ترید و گیفتِ باز (ثانیه).
TRADE_EXPIRE_SECONDS = 10 * 60
GIFT_EXPIRE_SECONDS = 10 * 60

# حداکثر کارت محبوب.
MAX_FAVS = 4

# حداکثر آیدی در یک دستور give/remove.
MAX_GIVE_BATCH = 30

# چند سرعت gather آخر برای هر کاربر نگه داشته شود.
GATHER_SPEED_HISTORY = 20

# چند گروه در /spamgroups.
SPAM_GROUP_LIMIT = 20

# صفحهٔ پیش‌فرض لیست‌های شیشه‌ای.
LIST_PAGE_SIZE = 10
HAREM_CAPTION_BUDGET = 860
