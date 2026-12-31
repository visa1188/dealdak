"""Shared helpers for the DealDak site builder and publisher (stdlib only)."""
import json
import os
import re
from datetime import datetime, timedelta, time, timezone
try:
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
    try:
        IST = ZoneInfo("Asia/Kolkata")
    except ZoneInfoNotFoundError:
        IST = timezone(timedelta(hours=5, minutes=30))
except ImportError:
    IST = timezone(timedelta(hours=5, minutes=30))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")

SITE_URL = "https://dealdak.in"
CHANNELS = {
    "telegram": ("Telegram", "https://t.me/dealdak_in"),
    "whatsapp": ("WhatsApp Channel", "https://whatsapp.com/channel/0029VbEEdOcISTkIrGW37w1Z"),
    "instagram": ("Instagram", "https://www.instagram.com/dealdak"),
    "x": ("X", "https://x.com/dealdak"),
    "facebook": ("Facebook", "https://www.facebook.com/dealdak"),
    "youtube": ("YouTube", "https://www.youtube.com/@dealdak"),
}

# Slot windows (IST). A slot is "due" from `due` and may be published (catch-up)
# until `last`. Matches the rules agreed for DealDak on 27 Nov 2026.
SLOTS = {
    "morning": {"label": "Morning", "emoji": "🌅", "due": time(7, 30), "last": time(9, 30)},
    "lunch": {"label": "Lunch", "emoji": "🍱", "due": time(12, 30), "last": time(17, 30)},
    "night": {"label": "Night", "emoji": "🌙", "due": time(20, 30), "last": time(23, 0)},
}
SLOT_ORDER = ["morning", "lunch", "night"]

# How long a verified price is trusted before it is too stale to post.
MAX_PRICE_AGE_H = 14
# How long a deal stays in "Today's deals" on the site before moving to the archive.
FRESH_HOURS = 48
# Archive length on the site.
ARCHIVE_DAYS = 30

# Featured homepage categories (deals can also use custom categories)
CATEGORIES = [
    "Healthy Body",
    "Healthy Mind",
    "Tech & Audio",
    "Mobiles & Accessories",
    "Home & Kitchen",
    "Everyday Essentials",
]

# Amazon Associates tracking IDs per channel
TRACKING_IDS = {
    "site": "dealdak-21",
    "telegram": "dealdak-tg-21",
    "facebook": "dealdak-fb-21",
    "x": "dealdak-x-21",
    "instagram": "dealdak-ig-21",
    "whatsapp": "dealdak-wa-21",
    "youtube": "dealdak-yt-21",
}

ALLOWED_LINK = re.compile(
    r"^https://(link\.amazon/|amzn\.to/|fktr\.in/|(www\.)?amazon\.in/.*[?&]tag=dealdak(?:-(?:yt|wa|ig|tg|x|fb))?-21(&|$)|ekaro\.in/|earnkaro\.com/)"
)


def link_for_channel(link, channel):
    """If link is a direct amazon.in URL with a DealDak tag, swap to the channel's tracking ID."""
    tag = TRACKING_IDS.get(channel)
    if not tag or not link:
        return link
    return re.sub(r"([?&]tag=)dealdak(?:-(?:yt|wa|ig|tg|x|fb))?-21\b", rf"\g<1>{tag}", link)


def now_ist():
    fake = os.environ.get("DEALDAK_NOW")  # for testing, e.g. 2026-11-27T12:50
    if fake:
        return datetime.fromisoformat(fake).replace(tzinfo=IST)
    return datetime.now(IST)


def parse_ts(s):
    d = datetime.fromisoformat(s)
    return d if d.tzinfo else d.replace(tzinfo=IST)


def load(name, default):
    p = os.path.join(DATA, name)
    if not os.path.exists(p):
        return default
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def save(name, obj):
    p = os.path.join(DATA, name)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, p)


def deals():
    return load("deals.json", {"deals": []}).get("deals", [])


def link_ok(link):
    return bool(link) and "REPLACE" not in link and bool(ALLOWED_LINK.match(link))


def rupees(n):
    """Indian digit grouping: 123456 -> 1,23,456."""
    if n is None:
        return ""
    s = str(int(round(float(n))))
    if len(s) <= 3:
        return s
    head, tail = s[:-3], s[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    if head:
        parts.insert(0, head)
    return ",".join(parts + [tail])


def discount(d):
    try:
        if d.get("mrp") and d.get("price") and d["mrp"] > d["price"]:
            return round(100 * (d["mrp"] - d["price"]) / d["mrp"])
    except (TypeError, ValueError):
        pass
    return None


def slot_start(date_str, slot):
    day = datetime.fromisoformat(date_str).date()
    return datetime.combine(day, SLOTS[slot]["due"], IST)


def slot_last(date_str, slot):
    day = datetime.fromisoformat(date_str).date()
    return datetime.combine(day, SLOTS[slot]["last"], IST)


def current_slot(now):
    """Return the slot id whose publishing window contains `now`, else None."""
    for s in SLOT_ORDER:
        if SLOTS[s]["due"] <= now.time() <= SLOTS[s]["last"]:
            return s
    return None


def fmt_time(t):
    h = t.hour % 12 or 12
    ampm = "AM" if t.hour < 12 else "PM"
    return f"{h}:{t.minute:02d} {ampm}"


def fmt_day(d):
    dt = d.astimezone(IST)
    return f"{dt.strftime('%a')} {dt.day} {dt.strftime('%b')}"


def fmt_dt(d):
    dt = d.astimezone(IST)
    return f"{dt.day} {dt.strftime('%b')}, {fmt_time(dt.time())}"
