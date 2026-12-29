# dealdak.in – website + cloud autopilot

DealDak's website and the part of the automation that must never go down.

## How it fits together

```
 Laptop run (Claude, every hour :35)          GitHub (always on, free)
 ───────────────────────────────────          ─────────────────────────────────────────
 finds deals on amazon.in / flipkart          data/deals.json  ← queue of checked deals
 makes link.amazon / fktr.in links    ──push─▶      │
 price check (Keepa / Flipkart badge)               ▼
 X posts (browser)                            Actions "DealDak autopilot" (hourly + on push)
                                                ├─ posts open slot → Telegram channel (Bot API)
                                                ├─ posts open slot → Facebook Page (Graph API, optional)
                                                ├─ alerts + nightly summary → Vidya's Telegram
                                                └─ rebuilds dealdak.in → GitHub Pages (HTTPS)
```

**What keeps working when the laptop is off:** the website, Telegram posting of anything
already queued (night run queues the next morning), the alerts and the nightly summary.
**What still needs the laptop:** finding new deals and making affiliate links (needs the
signed-in browser), and X posts (the X API charges about $0.20 per post with a link).

## Files

| Path | What |
|---|---|
| `data/deals.json` | Deal queue. The finder adds; nothing else edits it. |
| `data/posted.json` | Written by Actions: which slots/items were posted, alerts sent. |
| `scripts/add_deals.py` | Validates new deals and adds them to the queue. |
| `scripts/publish.py` | Slot publisher + alerts (Telegram / Facebook). `--dry-run` to preview. |
| `scripts/build.py` | Builds the site into `_site/`. `--preview` shows queued deals too. |
| `src/` | CSS, favicon, share image, CNAME, robots.txt. |
| `.github/workflows/site.yml` | The autopilot. |
| `FINDER.md` | Instructions for the laptop deal-finder run. |
| `SETUP.md` | One-time setup steps. |

## Rules baked in

- Slots (IST): morning 7:30 (catch-up till 9:30), lunch 12:30 (till 5:30 PM), night 8:30 PM (till 11 PM).
  Each slot posts once; nothing between 11 PM and 7:30 AM.
- Only official short links (`link.amazon`, `amzn.to`, `fktr.in`) are ever posted.
- A price older than 14 hours is not posted.
- Website never shows Amazon rupee prices (Amazon's linking rules) – it shows the verdict and a
  "See today's price" button. Flipkart prices show for 48 h as "price at time of posting".
- Amazon Associates disclosure on every page.

## Test locally

```
python3 scripts/build.py --preview && python3 -m http.server -d _site 8000
DEALDAK_NOW=2026-11-27T12:50 python3 scripts/publish.py --dry-run
```
