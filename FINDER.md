# Deal-finder run – new flow (replaces browser posting to Telegram / Facebook)

The hourly scheduled task keeps its slot times, catch-up rule, deal rules, event calendar,
price checks and link making exactly as in the launch plan. What changes is the **end** of each run.

1. **Is the slot done?** Read `data/posted.json` in the repo (key `YYYY-MM-DD-<slot>`), not
   Telegram Saved Messages. Also skip if `data/deals.json` already has items for this slot
   with `checked_at` within the last hour.
2. **Find + check deals (Amazon.in ONLY)** — skip Flipkart / EarnKaro completely (EarnKaro links do not open reliably in apps / fail to track orders). Use `https://www.amazon.in/dp/<ASIN>?tag=dealdak-21` (or official `amzn.to` short links if SiteStripe is signed in). Check price history (Keepa / pricehistoryapp.com) and Amazon ratings.
3. **Write them to a JSON list** (fields: name, spec, store, category, link, price, mrp,
   verdict, image, tags, kind = deal | pick | reminder, event if any, date, slot, checked_at).
   - Always include the product's main high-res Amazon image URL (`image`, e.g. `https://m.media-amazon.com/images/I/...`) and product-specific/seasonal `tags` so Facebook posts each product individually with its image and custom hashtags (Telegram stays a single slot roundup).
   - Current slot: the normal 3–6 items.
   - **Pre-queue the next slot (so posts still go out when the laptop is off):**
     - **Morning run (7:20 AM):** queue 3–5 checked deals for today's **lunch** slot (5 h old — well within the 14 h limit), since the laptop is usually off on weekday afternoons.
     - **Lunch run (12:20 PM, mainly weekends):** if lunch already has fresh deals, top up or queue 3–5 deals for tonight's **night** slot.
     - **Night run (8:20 PM):** queue 3–5 checked deals for tomorrow's **morning** slot (11 h old — inside the 14 h limit).
   - Events: night-before item gets `"event": "Kal hai …"`, morning item `"event": "Aaj … hai!"`.
   - **Seasonal focus (through 10 Jan 2027):** Include a different 2027 daily planner, diary, or desk calendar deal in each day's/slot's picks (under `Healthy Mind` or `Everyday Essentials`), rotating products so we don't repeat the same one.
4. `python3 scripts/add_deals.py new.json`, then commit `data/deals.json` and push to `main`.
   The push starts the autopilot, which posts to Telegram (and Facebook once its token is set)
   within ~2 minutes and updates dealdak.in.
5. **X:** still post one X post per item from the built-in browser (X API costs money).
   **Facebook:** keep posting from the browser *only until* `FB_PAGE_TOKEN` is set in GitHub.
6. Night report for Vidya stays the same (WhatsApp roundup, Instagram Story cards).

Never post to Telegram from the browser any more – the bot does it, and posting twice would
duplicate the channel post.

## Amazon Associates Tracking IDs (per channel)
- Website (`dealdak.in` / default): `dealdak-21`
- Telegram (`@dealdak_in`): `dealdak-tg-21`
- Facebook (`facebook.com/dealdak`): `dealdak-fb-21`
- X (`x.com/dealdak`): `dealdak-x-21`
- Instagram (`instagram.com/dealdak`): `dealdak-ig-21`
- WhatsApp Channel: `dealdak-wa-21`
- YouTube (`@dealdak`): `dealdak-yt-21`

## Homepage Categories (use these in `category`)
- `Healthy Body` (fitness, nutrition, wellness, personal care)
- `Healthy Mind` (books, focus, meditation, sleep, learning)
- `Tech & Audio` (earbuds, headphones, speakers, TV & streaming, gadgets)
- `Mobiles & Accessories` (phones, chargers, power banks, cases)
- `Home & Kitchen` (appliances, kitchenware, home essentials)
- `Everyday Essentials` (daily-use picks, office, travel, lifestyle)

## Relevant Hashtags (include in X, Facebook, Instagram, and Telegram posts)
- Always include `#DealDak`, `#IndiaDeals`, `#ad`, and the store tag (`#AmazonDeals` / `#FlipkartDeals`).
- Add 1–2 relevant category tags (`#HealthyBody`, `#HealthyMind`, `#TechDeals`, `#AudioDeals`, `#MobileDeals`, `#HomeDeals`, `#DailyDeals`) plus broad, high-traction evergreen seasonal/festival tags — **always use `#HappyNewYear` (NOT `#NewYear2027`), `#HappyDiwali` (NOT `#Diwali2027`), `#RepublicDay`, `#Holi`, `#IndependenceDay`** — keep total to 5–7 clean tags. You can pass an optional `"tags": ["#HappyNewYear"]` array on any deal in `deals.json` so `publish.py` includes them in Telegram and Facebook posts.
