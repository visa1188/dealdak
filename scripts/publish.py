"""DealDak slot publisher – runs in GitHub Actions every hour (no laptop needed).

For the slot whose window is open now (morning / lunch / night, with catch-up),
it posts the queued deals once to:
  * the Telegram channel, via the Telegram Bot API            (TELEGRAM_BOT_TOKEN, TELEGRAM_CHANNEL)
  * the Facebook Page, via the Graph API          (optional:   FB_PAGE_ID, FB_PAGE_TOKEN)
and sends health alerts / the nightly summary to Vidya's own Telegram chat
(TELEGRAM_ADMIN_CHAT). Posting state lives in data/posted.json, so a slot is
never posted twice even if the job runs late or twice.

Usage:
  python scripts/publish.py            # normal run
  python scripts/publish.py --dry-run  # print what would be sent, change nothing
  python scripts/publish.py --chat-ids # list chats that messaged the bot (to find TELEGRAM_ADMIN_CHAT)
"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (CHANNELS, MAX_PRICE_AGE_H, SITE_URL, SLOT_ORDER, SLOTS, current_slot,  # noqa: E402
                    deals, discount, fmt_dt, fmt_time, link_for_channel, link_ok, load, now_ist, parse_ts, rupees, save)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DRY = "--dry-run" in sys.argv
TG_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TG_CHANNEL = os.environ.get("TELEGRAM_CHANNEL", "@dealdak_in")
TG_ADMIN = os.environ.get("TELEGRAM_ADMIN_CHAT", "")
FB_PAGE = os.environ.get("FB_PAGE_ID", "")
FB_TOKEN = os.environ.get("FB_PAGE_TOKEN", "")
MAX_PER_SLOT = 8
NUM = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣"]


# ---------- HTTP ----------
def http_post(url, fields):
    data = urllib.parse.urlencode(fields).encode()
    req = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        raise RuntimeError(f"HTTP {e.code}: {body[:300]}") from None


def tg_send(chat, text):
    if DRY:
        print(f"--- [telegram → {chat}] ---\n{text}\n")
        return {"ok": True, "result": {"message_id": 0}, "dry": True}
    if not TG_TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN secret is not set")
    r = http_post(f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage", {
        "chat_id": chat, "text": text, "parse_mode": "HTML", "disable_web_page_preview": "true"})
    if not r.get("ok"):
        raise RuntimeError(f"Telegram error: {r}")
    return r


def fb_post(text, link=SITE_URL, image=None):
    if DRY or not (FB_PAGE and FB_TOKEN):
        extra = f" [image={image}]" if image else f" [link={link}]"
        print(f"--- [facebook page]{extra} ---\n{text}\n")
        return {"id": "dry"}
    if image:
        return http_post(f"https://graph.facebook.com/v21.0/{FB_PAGE}/photos",
                         {"url": image, "caption": text, "access_token": FB_TOKEN})
    fields = {"message": text, "access_token": FB_TOKEN}
    if link:
        fields["link"] = link
    return http_post(f"https://graph.facebook.com/v21.0/{FB_PAGE}/feed", fields)


def alert(text):
    if TG_ADMIN:
        try:
            tg_send(TG_ADMIN, "🤖 <b>DealDak bot</b>\n" + text)
        except Exception as e:  # never let an alert failure break the run
            print("alert failed:", e)
    else:
        print("[alert – TELEGRAM_ADMIN_CHAT not set]", text)


# ---------- message text ----------
def esc(s):
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def headline(items, slot):
    kinds = {d.get("kind", "deal") for d in items}
    evs = {d.get("event") for d in items}
    ev = evs.pop() if len(evs) == 1 else None
    if ev:
        return f"🎉 {esc(ev)}"
    if kinds == {"reminder"}:
        return "🔁 In case you missed it"
    return f"📮 Aaj ki Deal ki Dak – {SLOTS[slot]['emoji']} {SLOTS[slot]['label']}"


def item_lines(i, d, html=True, channel=None):
    b = (lambda s: f"<b>{esc(s)}</b>") if html else (lambda s: s)
    e = esc if html else (lambda s: s or "")
    title = d["name"] + (f" ({d['spec']})" if d.get("spec") else "")
    tag = {"reminder": "🔁 ", "pick": "🎁 "}.get(d.get("kind"), "")
    price = f"₹{rupees(d['price'])}" if d.get("price") else ""
    off = discount(d)
    mrp = f" (MRP ₹{rupees(d['mrp'])}, {off}% off)" if off else ""
    lines = [f"{NUM[i]} {tag}{b(title)} – {d['store']}"]
    if price:
        lines.append(f"💰 {b(price)}{e(mrp)}")
    if d.get("verdict"):
        lines.append(f"👉 {e(d['verdict'])}")
    url = link_for_channel(d["link"], channel) if channel else d["link"]
    lines.append(f"🛒 {url}")
    return "\n".join(lines)


CAT_TAGS = {
    "healthy body": ["#HealthyBody", "#WellnessDeals"],
    "healthy mind": ["#HealthyMind", "#SelfGrowth"],
    "tech & audio": ["#TechDeals", "#AudioDeals"],
    "audio": ["#AudioDeals", "#TechDeals"],
    "mobiles & accessories": ["#MobileDeals", "#TechDeals"],
    "mobiles": ["#MobileDeals"],
    "home & kitchen": ["#HomeDeals", "#KitchenDeals"],
    "everyday essentials": ["#DailyDeals"],
    "tv & streaming": ["#TechDeals"],
}


def hashtags(items):
    tags = ["#DealDak", "#IndiaDeals"]
    now = now_ist()
    if (now.month == 12 and now.day == 31) or (now.month == 1 and now.day <= 2):
        tags.append("#HappyNewYear")
    stores = {d.get("store", "").lower() for d in items}
    if any(s.startswith("amazon") for s in stores):
        tags.append("#AmazonDeals")
    if any(s.startswith("flipkart") for s in stores):
        tags.append("#FlipkartDeals")
    for d in items:
        for raw in d.get("tags") or []:
            t = raw.strip()
            if t and not t.startswith("#"):
                t = "#" + t
            if t.lower().startswith("#newyear20"):
                t = "#HappyNewYear"
            if t and t not in tags:
                tags.append(t)
    for d in items:
        cat = (d.get("category") or "").strip().lower()
        for t in CAT_TAGS.get(cat, []):
            if t not in tags:
                tags.append(t)
    return " ".join(tags[:7])


def fb_item_post(d):
    title = d["name"] + (f" ({d['spec']})" if d.get("spec") else "")
    tag = {"reminder": "🔁 ", "pick": "🎁 "}.get(d.get("kind"), "")
    price = f"₹{rupees(d['price'])}" if d.get("price") else ""
    off = discount(d)
    mrp = f" (MRP ₹{rupees(d['mrp'])}, {off}% off)" if off else ""
    url = link_for_channel(d["link"], "facebook")
    tags = hashtags([d])
    lines = []
    if d.get("event"):
        lines.append(f"🎉 {d['event']}")
    lines.append(f"📮 {tag}{title} – {d['store']}")
    if price:
        lines.append(f"💰 {price}{mrp}")
    if d.get("verdict"):
        lines.append(f"👉 {d['verdict']}")
    lines.append(f"🛒 {url}")
    lines.append("")
    lines.append(f"Prices at time of posting (checked {fmt_dt(parse_ts(d['checked_at']))}) – they can change.")
    lines.append("#ad Affiliate links: we may earn a small commission.")
    lines.append(f"🌐 More deals: {SITE_URL} · 📲 Telegram: {CHANNELS['telegram'][1]}")
    lines.append(tags)
    return "\n".join(lines)


def roundup(items, slot, checked, html=True, channel=None):
    head = headline(items, slot)
    if not html:
        head = head.replace("<b>", "").replace("</b>", "")
    body = "\n\n".join(item_lines(i, d, html, channel=channel) for i, d in enumerate(items))
    tags = hashtags(items)
    foot = (f"Prices at time of posting (checked {fmt_dt(checked)}) – they can change.\n"
            f"#ad Affiliate links: we may earn a small commission.\n"
            f"🌐 All deals: {SITE_URL}\n"
            f"{tags}")
    if not html:
        foot += f"\n📲 Telegram: {CHANNELS['telegram'][1]}"
    return f"{'<b>' + head + '</b>' if html else head}\n\n{body}\n\n{foot}"


# ---------- main logic ----------
def due_items(slot, today, now, posted):
    out, skipped = [], []
    for d in deals():
        if d.get("date") != today or d.get("slot") != slot:
            continue
        if d["id"] in posted["items"]:
            continue
        if not link_ok(d.get("link")):
            skipped.append((d, "link is not an approved short link"))
            continue
        age_h = (now - parse_ts(d["checked_at"])).total_seconds() / 3600
        if age_h > MAX_PRICE_AGE_H:
            skipped.append((d, f"price check is {age_h:.0f} h old"))
            continue
        out.append(d)
    return out[:MAX_PER_SLOT], skipped


def nightly_summary(now, posted, today):
    key = f"summary-{today}"
    if key in posted["alerts"] or now.hour < 22 or now.hour >= 23:
        return
    lines = []
    for s in SLOT_ORDER:
        rec = posted["slots"].get(f"{today}-{s}")
        lines.append(f"{SLOTS[s]['emoji']} {SLOTS[s]['label']}: " +
                     (f"posted {rec['count']} at {rec['at'][11:16]}" if rec else "❌ not posted"))
    last_add = max((parse_ts(d["checked_at"]) for d in deals()), default=None)
    tomorrow_q = [d for d in deals() if d.get("date") > today]
    lines.append(f"Last deal check from the finder: {fmt_dt(last_add) if last_add else 'never'}")
    lines.append(f"Queued for later days: {len(tomorrow_q)}")
    if last_add and (now - last_add).total_seconds() > 24 * 3600:
        lines.append("⚠️ The finder hasn't added deals for 24 h – is the laptop on and the Claude app open?")
    alert("🌙 <b>Daily summary</b> " + today + "\n" + "\n".join(lines))
    posted["alerts"][key] = now.isoformat()


def run():
    now = now_ist()
    today = now.date().isoformat()
    posted = load("posted.json", {"slots": {}, "items": {}, "alerts": {}})
    slot = current_slot(now)
    changed = False
    if slot:
        sk = f"{today}-{slot}"
        if sk in posted["slots"]:
            print(f"{sk} already posted – nothing to do.")
        else:
            items, skipped = due_items(slot, today, now, posted)
            for d, why in skipped:
                print(f"skip {d['id']}: {why}")
            if items:
                checked = min(parse_ts(d["checked_at"]) for d in items)
                results = {}
                if TG_TOKEN or DRY:
                    try:
                        tg_send(TG_CHANNEL, roundup(items, slot, checked, html=True, channel="telegram"))
                        results["telegram"] = "ok"
                    except Exception as e:
                        results["telegram"] = f"failed: {e}"
                        if f"tgfail-{sk}" not in posted["alerts"]:
                            alert(f"❗ Telegram post failed for {sk} – will retry every hour: {esc(str(e))[:200]}")
                            posted["alerts"][f"tgfail-{sk}"] = now.isoformat()
                            changed = True
                if (FB_PAGE and FB_TOKEN) or DRY:
                    fb_ok, fb_errs = 0, []
                    for idx, d in enumerate(items):
                        try:
                            img = d.get("image") or None
                            url = link_for_channel(d["link"], "facebook")
                            fb_post(fb_item_post(d), link=(None if img else url), image=img)
                            fb_ok += 1
                            if not DRY and idx + 1 < len(items):
                                time.sleep(2)
                        except Exception as e:
                            fb_errs.append(f"{d['name']}: {e}")
                    if fb_ok == len(items):
                        results["facebook"] = "ok"
                    elif fb_ok > 0:
                        results["facebook"] = f"partial ({fb_ok}/{len(items)})"
                        alert(f"⚠️ Facebook partial failure for {sk} ({fb_ok}/{len(items)} posted): {esc('; '.join(fb_errs))[:200]}")
                    else:
                        results["facebook"] = f"failed: {'; '.join(fb_errs)}"
                        alert(f"⚠️ Facebook post failed for {sk}: {esc('; '.join(fb_errs))[:200]}")
                if any(v == "ok" or str(v).startswith("partial") for v in results.values()):
                    posted["slots"][sk] = {"at": now.isoformat(), "count": len(items), "results": results,
                                           "minutes_late": int((now - datetime_due(today, slot)).total_seconds() // 60)}
                    for d in items:
                        posted["items"][d["id"]] = now.isoformat()
                    changed = True
                    print(f"posted {sk}: {len(items)} items {results}")
                elif not results:
                    print(f"no publishing channel configured for {sk} (set TELEGRAM_BOT_TOKEN or FB_PAGE_ID/FB_PAGE_TOKEN).")
            else:
                # Tell Vidya once per slot that the queue is empty, ~1 h after it was due.
                akey = f"empty-{sk}"
                late = (now - datetime_due(today, slot)).total_seconds() > 50 * 60
                if late and akey not in posted["alerts"]:
                    why = "; ".join(f"{d['name']}: {w}" for d, w in skipped) or "no deals queued"
                    alert(f"⏰ {SLOTS[slot]['label']} slot has nothing to post yet ({esc(why)}).\n"
                          f"The finder may not have run – laptop off or signed out? "
                          f"I'll keep checking until {fmt_time(SLOTS[slot]['last'])}.")
                    posted["alerts"][akey] = now.isoformat()
                    changed = True
    before = len(posted["alerts"])
    nightly_summary(now, posted, today)
    changed = changed or len(posted["alerts"]) != before
    if changed and not DRY:
        prune(posted, now)
        save("posted.json", posted)
    return 0


def datetime_due(today, slot):
    from common import slot_start
    return slot_start(today, slot)


def prune(posted, now):
    cutoff = (now.date().toordinal() - 60)
    for k in ("slots", "items", "alerts"):
        posted[k] = {key: v for key, v in posted[k].items()
                     if parse_ts(v["at"] if isinstance(v, dict) else v).date().toordinal() >= cutoff}


def chat_ids():
    r = json.loads(urllib.request.urlopen(f"https://api.telegram.org/bot{TG_TOKEN}/getUpdates").read())
    for u in r.get("result", []):
        m = u.get("message") or u.get("channel_post") or {}
        c = m.get("chat", {})
        print(c.get("id"), c.get("type"), c.get("username") or c.get("title") or c.get("first_name"))


if __name__ == "__main__":
    if "--chat-ids" in sys.argv:
        chat_ids()
    else:
        sys.exit(run())
