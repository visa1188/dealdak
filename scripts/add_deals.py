"""Add checked deals to the queue (data/deals.json). Used by the deal-finder run.

  python scripts/add_deals.py new.json
new.json = a list of deals: {name, store, link, price, mrp?, spec?, category?, verdict, kind?, event?,
                             checked_at?, date?, slot?}
* Missing date/slot -> the next slot that hasn't been posted yet (today or tomorrow morning).
* Missing checked_at -> now.
* Rejects bad links, missing fields, duplicates; drops queue entries older than 35 days.
Then commit + push data/deals.json; GitHub Actions posts it at the slot and updates dealdak.in.
"""
import json
import re
import sys
import os
from datetime import timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import SLOT_ORDER, SLOTS, link_ok, load, now_ist, parse_ts, save, slot_last  # noqa: E402

REQUIRED = ("name", "store", "link", "verdict")


def next_slot(now, posted):
    for day_off in (0, 1):
        day = (now + timedelta(days=day_off)).date().isoformat()
        for s in SLOT_ORDER:
            if f"{day}-{s}" in posted["slots"]:
                continue
            if slot_last(day, s) > now + timedelta(minutes=20):
                return day, s
    return (now + timedelta(days=1)).date().isoformat(), "morning"


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:50]


def main(path):
    now = now_ist()
    new = json.load(open(path, encoding="utf-8"))
    if isinstance(new, dict):
        new = new.get("deals", [])
    db = load("deals.json", {"deals": []})
    posted = load("posted.json", {"slots": {}, "items": {}, "alerts": {}})
    ids = {d["id"] for d in db["deals"]}
    added, errors = [], []
    for d in new:
        miss = [k for k in REQUIRED if not d.get(k)]
        if miss:
            errors.append(f"{d.get('name', '?')}: missing {miss}")
            continue
        if not link_ok(d["link"]):
            errors.append(f"{d['name']}: link not allowed ({d['link']})")
            continue
        if not d.get("slot") or not d.get("date"):
            d["date"], d["slot"] = next_slot(now, posted)
        if d["slot"] not in SLOTS:
            errors.append(f"{d['name']}: bad slot {d['slot']}")
            continue
        d.setdefault("checked_at", now.isoformat(timespec="minutes"))
        d.setdefault("kind", "deal")
        d["id"] = d.get("id") or f"{d['date']}-{d['slot']}-{slug(d['name'])}"
        if d["id"] in ids:
            errors.append(f"{d['name']}: already queued ({d['id']})")
            continue
        for k in ("price", "mrp"):
            if isinstance(d.get(k), str):
                d[k] = int(re.sub(r"[^\d]", "", d[k]) or 0) or None
        ids.add(d["id"])
        db["deals"].append(d)
        added.append(f"{d['date']} {d['slot']}: {d['name']}")
    cutoff = now - timedelta(days=35)
    db["deals"] = [d for d in db["deals"] if parse_ts(d["checked_at"]) >= cutoff]
    save("deals.json", db)
    print("added:", *added, sep="\n  ") if added else print("added nothing")
    if errors:
        print("problems:", *errors, sep="\n  ")
    return 1 if errors and not added else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
