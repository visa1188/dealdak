"""Build the static dealdak.in site from data/deals.json into ./_site (stdlib only).

Plain HTML + one CSS file, lightweight and fast on any phone.
Shows product images and 'Price at time of post' with timestamp + disclaimer
(plan to switch Amazon prices/images to PA-API once the Associates account qualifies).
"""
import json
import os
import re
import shutil
import sys
from datetime import timedelta
from html import escape as e

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (ARCHIVE_DAYS, CATEGORIES, CHANNELS, FRESH_HOURS, ROOT, SITE_URL, SLOT_ORDER, SLOTS,  # noqa: E402
                    deals, discount, fmt_day, fmt_dt, link_ok, load, now_ist, parse_ts, rupees)

OUT = os.path.join(ROOT, "_site")
VERSION = now_ist().strftime("%Y%m%d%H%M")

# Optional analytics & Search Console verification (paste IDs here or pass via GitHub Actions env)
GA4_ID = os.environ.get("GA4_MEASUREMENT_ID", "G-FRN8Z74734").strip()
GSC_VERIFICATION = os.environ.get("GSC_VERIFICATION", "").strip()

LOGO = """<svg viewBox="-6 -6 152 152" aria-hidden="true" class="{cls}"><g transform="rotate(10 50 85)"><path d="M34 54 V40 a16 16 0 0 1 32 0 V54" fill="none" stroke="#E8650E" stroke-width="6" stroke-linecap="round"/><rect x="16" y="46" width="68" height="74" rx="9" fill="#E8650E"/><circle cx="34" cy="56" r="3.5" fill="#fff"/><circle cx="66" cy="56" r="3.5" fill="#fff"/><g transform="translate(34 60) rotate(-6) scale(0.72) translate(-34 -62)"><path d="M34 62 L48 72 V106 a5 5 0 0 1 -5 5 H25 a5 5 0 0 1 -5 -5 V72 Z" fill="#1B2A5E"/><circle cx="34" cy="72" r="3" fill="#fff"/><text x="34" y="100" text-anchor="middle" font-family="Baloo 2,sans-serif" font-weight="800" font-size="22" fill="#fff">%</text></g><path d="M34 56 L34 67" stroke="#fff" stroke-width="2" stroke-linecap="round"/></g><g transform="rotate(-10 92 92)"><path d="M76 62 V48 a16 16 0 0 1 32 0 V62" fill="none" stroke="#1B2A5E" stroke-width="6" stroke-linecap="round"/><rect x="56" y="56" width="72" height="72" rx="9" fill="#1B2A5E"/><circle cx="76" cy="66" r="3.5" fill="#fff"/><circle cx="108" cy="66" r="3.5" fill="#fff"/><g transform="translate(108 70) rotate(6) scale(0.72) translate(-108 -72)"><path d="M108 72 L122 82 V116 a5 5 0 0 1 -5 5 H99 a5 5 0 0 1 -5 -5 V82 Z" fill="#E8650E"/><circle cx="108" cy="82" r="3" fill="#fff"/><text x="108" y="110" text-anchor="middle" font-family="Baloo 2,sans-serif" font-weight="800" font-size="22" fill="#fff">%</text></g><path d="M108 66 L108 77" stroke="#fff" stroke-width="2" stroke-linecap="round"/></g></svg>"""

WORDMARK = '<span class="wordmark"><span class="d">Deal</span><span class="k">Dak</span></span>'
DISCLOSURE = ("As an Amazon Associate DealDak earns from qualifying purchases. When you buy through our links "
              "we may earn a small commission, at no extra cost to you. #ad")

NAV = [("/", "Deals"), ("/about/", "How<span class=hide-s> we check</span>"), ("/links/", "Join")]


def cat_slug(name):
    return re.sub(r"[^a-z0-9]+", "-", (name or "other").lower()).strip("-")


def analytics_head():
    parts = []
    if GSC_VERIFICATION:
        parts.append(f'<meta name="google-site-verification" content="{e(GSC_VERIFICATION)}">')
    if GA4_ID:
        gid = e(GA4_ID)
        parts.append(
            f'<script async src="https://www.googletagmanager.com/gtag/js?id={gid}"></script>\n'
            f"<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}"
            f"gtag('js',new Date());gtag('config','{gid}');</script>"
        )
    return "\n".join(parts)


def page(path, title, desc, body, current="/", noindex=False, og_image=None, json_ld=None):
    nav = "".join(f'<a href="{h}"{" aria-current=page" if h == current else ""}'
                  f'{" class=hide-m" if h == "/deals/" else ""}>{t}</a>' for h, t in NAV)
    robots = '<meta name="robots" content="noindex">' if noindex else ""
    img = og_image or f"{SITE_URL}/og.png"
    ld_html = ""
    if json_ld:
        ld_html = f'<script type="application/ld+json">{json.dumps(json_ld, ensure_ascii=False)}</script>'
    cat_footer = "".join(
        f'<a href="/category/{cat_slug(c)}/">{e(c)}</a>' for c in CATEGORIES
    )
    html = f"""<!doctype html>
<html lang="en-IN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{SITE_URL}{path}">
<meta property="og:site_name" content="DealDak">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{SITE_URL}{path}">
<meta property="og:type" content="website">
<meta property="og:image" content="{e(img)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:site" content="@dealdak">
<meta name="twitter:title" content="{e(title)}">
<meta name="twitter:description" content="{e(desc)}">
<meta name="twitter:image" content="{e(img)}">
<meta name="theme-color" content="#1B2A5E">
{robots}
{analytics_head()}
{ld_html}
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Baloo+2:wght@700;800&family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/site.css?v={VERSION}">
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="top"><div class="wrap">
<a class="brand" href="/" aria-label="DealDak home">{LOGO.format(cls="")}{WORDMARK}</a>
<nav class="main" aria-label="Main">{nav}</nav>
</div></header>
<div class="stripe" aria-hidden="true"></div>
<main id="main">
{body}
</main>
<footer><div class="wrap">
<nav aria-label="Categories" class="cat-links">{cat_footer}</nav>
<nav aria-label="Footer" style="margin-top:14px"><a href="/about/">About &amp; disclosure</a><a href="/deals/">All deals</a><a href="/links/">All channels</a></nav>
<p>{e(DISCLOSURE)}</p>
<p>Prices and availability are accurate as of the date/time indicated and are subject to change. Always check the live price on Amazon before buying. DealDak is not affiliated with Amazon.</p>
<p>© {now_ist().year} DealDak · dealdak.in · <a href="mailto:dealdak.in@gmail.com">dealdak.in@gmail.com</a></p>
</div></footer>
</body>
</html>
"""
    dest = os.path.join(OUT, path.strip("/"), "index.html") if path.endswith("/") else os.path.join(OUT, path.strip("/"))
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, "w", encoding="utf-8") as f:
        f.write(html)


def price_html(d, now, old=False):
    checked = parse_ts(d["checked_at"])
    fresh_price = (now - checked) <= timedelta(hours=FRESH_HOURS)
    if not d.get("price") or not fresh_price or old:
        return ""
    off = discount(d)
    return (f'<div class="price"><b>₹{rupees(d["price"])}</b>'
            + (f'<s>MRP ₹{rupees(d["mrp"])}</s><span class="off">{off}% off</span>' if off else "")
            + "</div>")


def card(d, now, old=False):
    store = d.get("store", "")
    is_amazon = store.lower().startswith("amazon")
    checked = parse_ts(d["checked_at"])
    kind = d.get("kind", "deal")
    kind_pill = {"pick": "🎁 Occasion pick", "reminder": "🔁 Still on"}.get(kind, "")
    meta = [f'<span class="pill {e(store.lower())}">{e(store)}</span>']
    if d.get("category"):
        meta.append(f'<span class="pill cat">{e(d["category"])}</span>')
    if kind_pill:
        meta.append(f'<span class="pill kind">{kind_pill}</span>')
    if d.get("event"):
        meta.append(f'<span class="pill kind">🎉 {e(d["event"])}</span>')
    p_html = price_html(d, now, old=old)
    rel = 'rel="sponsored nofollow noopener" target="_blank"'
    thumb = ""
    if d.get("image"):
        thumb = (f'<a class="thumb" href="{e(d["link"])}" {rel}>'
                 f'<img src="{e(d["image"])}" alt="{e(d["name"])}" loading="lazy" decoding="async"></a>')
    label = (f"Check live price on {store}" if is_amazon else f"Buy on {store}") if not old else "Check if it's still on"
    cat_attr = e((d.get("category") or "Other").strip())
    detail_url = f"/deal/{e(d['id'])}/"
    checked_note = (f"Price at time of post ({fmt_dt(checked)}) · may change"
                    if p_html else f"Checked {fmt_dt(checked)}")
    return f"""<article class="card{' old' if old else ''}" data-cat="{cat_attr}">
{thumb}
<div class="meta">{''.join(meta)}</div>
<h3><a href="{detail_url}">{e(d['name'])}</a></h3>
{f'<p class="spec">{e(d["spec"])}</p>' if d.get('spec') else ''}
{p_html}
<p class="verdict">{e(d.get('verdict', ''))}</p>
<p class="checked">{checked_note}</p>
<a class="btn {'orange' if not old else ''}" href="{e(d['link'])}" {rel}>{label} →</a>
</article>"""


def live_items(now, preview):
    out = []
    for d in deals():
        if not (link_ok(d.get("link")) or preview):
            continue
        from common import slot_start
        if slot_start(d["date"], d["slot"]) > now and not preview:
            continue
        out.append(d)
    return out


def item_list_ld(items, list_name):
    return {
        "@context": "https://schema.org",
        "@type": "ItemList",
        "name": list_name,
        "itemListElement": [
            {
                "@type": "ListItem",
                "position": i + 1,
                "url": f"{SITE_URL}/deal/{d['id']}/",
                "name": d["name"],
            }
            for i, d in enumerate(items[:20])
        ],
    }


def build(preview=False):
    now = now_ist()
    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    shutil.copy(os.path.join(ROOT, "src", "site.css"), OUT)
    for f in ("favicon.svg", "og.png", "CNAME", "robots.txt"):
        src = os.path.join(ROOT, "src", f)
        if os.path.exists(src):
            shutil.copy(src, OUT)

    items = live_items(now, preview)
    items.sort(key=lambda d: (parse_ts(d["checked_at"]), d["date"], SLOT_ORDER.index(d["slot"]), d["id"]), reverse=True)
    recent = [d for d in items if now - parse_ts(d["checked_at"]) <= timedelta(days=ARCHIVE_DAYS)]
    sitemap_urls = ["/", "/deals/", "/about/", "/links/"]

    # ---- home ----
    cat_counts = {}
    for d in recent:
        c = (d.get("category") or "").strip()
        if c:
            cat_counts[c] = cat_counts.get(c, 0) + 1
    cat_list = list(CATEGORIES)
    for c in cat_counts:
        if c not in cat_list:
            cat_list.append(c)

    cat_buttons = [f'<button type="button" class="cat-btn" data-filter="all" aria-pressed="true">All<span class="cnt">({len(recent)})</span></button>']
    for c in cat_list:
        cnt = cat_counts.get(c, 0)
        badge = f'<span class="cnt">({cnt})</span>' if cnt else ""
        cat_buttons.append(f'<button type="button" class="cat-btn" data-filter="{e(c)}" aria-pressed="false">{e(c)}{badge}</button>')
    cat_bar = f'<div class="cats" role="group" aria-label="Filter deals by category">{"".join(cat_buttons)}</div>'

    if recent:
        deals_html = (
            '<div class="grid" id="deals-grid">'
            + "".join(card(d, now, old=False) for d in recent)
            + '</div>'
            + '<div class="empty" id="cat-empty" hidden>No deals in this category yet — check back soon or tap <b>All</b> to see every deal.</div>'
        )
    else:
        deals_html = (
            '<div class="empty"><b>Fresh genuine deals land here every day.</b><br>'
            f'Get them the moment they drop on <a href="{CHANNELS["telegram"][1]}">Telegram</a>.</div>'
        )

    filter_js = """<script>
(function(){
  var btns = document.querySelectorAll('.cat-btn');
  var cards = document.querySelectorAll('#deals-grid .card');
  var empty = document.getElementById('cat-empty');
  if (!btns.length) return;
  btns.forEach(function(b){
    b.addEventListener('click', function(){
      var f = b.getAttribute('data-filter');
      btns.forEach(function(x){ x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); });
      var shown = 0;
      cards.forEach(function(c){
        var match = (f === 'all' || c.getAttribute('data-cat') === f);
        c.hidden = !match;
        if (match) shown++;
      });
      if (empty) empty.hidden = shown > 0;
    });
  });
})();
</script>"""

    home = f"""
<div class="wrap">
<section class="hero">
<h1>Aaj ke <em>deals</em> ki dak aa gayi!</h1>
<p>Handpicked Amazon India price drops, checked against ratings and real value. No fake discounts – honest verdicts every day.</p>
<div class="cta">
<a class="btn primary" href="{CHANNELS['telegram'][1]}">📲 Join on Telegram</a>
<a class="btn" href="{CHANNELS['facebook'][1]}">Follow on Facebook</a>
</div>
</section>
<section id="deals" aria-labelledby="h-deals">
<h2 id="h-deals">Latest <span class="hl">deals</span></h2>
<p class="sub">Verified Amazon.in price drops, newest first. Filter by category or tap any deal for details.</p>
{cat_bar}
{deals_html}
</section>
<section aria-labelledby="h-how">
<h2 id="h-how">How we check every <span class="hl">deal</span></h2>
<p class="sub">The DealDak difference: honest verdicts, not hype.</p>
<div class="steps">
<div class="step"><h3>We watch prices</h3><p>Amazon.in deal pages and bestsellers are scanned daily, plus seasonal picks for festivals and New Year.</p></div>
<div class="step"><h3>We check the quality</h3><p>Trusted brands, strong buyer ratings, and genuine discounts — not inflated fake MRPs.</p></div>
<div class="step"><h3>We tell it straight</h3><p>Clear rupee prices at time of posting and straight-up verdicts so you never waste time.</p></div>
</div>
</section>
{join_block()}
</div>
{filter_js}"""
    home_ld = [
        {
            "@context": "https://schema.org",
            "@type": "WebSite",
            "name": "DealDak",
            "url": SITE_URL,
            "description": "Daily verified Amazon India deals and price drops across tech, home, fitness, books, and everyday essentials.",
        },
        item_list_ld(recent, "Latest Amazon India Deals on DealDak"),
    ]
    page("/", "DealDak – Best Amazon India Deals Today, Verified Daily",
         "Aaj ke deals ki dak! Daily verified Amazon.in price drops in India across Tech, Home & Kitchen, Fitness, Books, and Everyday Essentials.",
         home, "/", json_ld=home_ld)

    # ---- category pages (SEO) ----
    for c in cat_list:
        slug = cat_slug(c)
        c_path = f"/category/{slug}/"
        sitemap_urls.append(c_path)
        c_items = [d for d in recent if (d.get("category") or "").strip() == c]
        c_cards = "".join(card(d, now, old=False) for d in c_items)
        nav_pills = "".join(
            f'<a href="/category/{cat_slug(x)}/"'
            + (' style="background:var(--navy);color:#fff"' if x == c else "")
            + f'>{e(x)}</a>'
            for x in cat_list
        )
        c_body = f"""<div class="wrap"><section>
<p class="crumb"><a href="/">Home</a> › {e(c)}</p>
<h2>Best Amazon India <span class="hl">{e(c)}</span> Deals</h2>
<p class="sub">Handpicked {e(c)} deals on Amazon.in, verified daily. Prices shown are at time of post and may change.</p>
<div class="cat-links" style="margin-bottom:18px">{nav_pills}</div>
{('<div class="grid">' + c_cards + '</div>') if c_cards else '<div class="empty">Fresh ' + e(c) + ' deals land here soon — check <a href="/">all latest deals</a>.</div>'}
</section>{join_block()}</div>"""
        page(c_path,
             f"Best Amazon India {c} Deals Today – DealDak",
             f"Verified {c} deals and discounts on Amazon.in today. Honest verdicts and checked prices on DealDak.",
             c_body, c_path, json_ld=item_list_ld(c_items, f"DealDak {c} Deals"))

    # ---- individual deal pages (SEO) ----
    for d in recent:
        d_path = f"/deal/{d['id']}/"
        sitemap_urls.append(d_path)
        checked = parse_ts(d["checked_at"])
        p_html = price_html(d, now, old=False)
        rel = 'rel="sponsored nofollow noopener" target="_blank"'
        cat = (d.get("category") or "Deals").strip()
        c_slug = cat_slug(cat)
        thumb = (f'<a class="thumb" href="{e(d["link"])}" {rel}>'
                 f'<img src="{e(d["image"])}" alt="{e(d["name"])}" loading="eager"></a>') if d.get("image") else ""
        related = [x for x in recent if x["id"] != d["id"] and (x.get("category") or "").strip() == cat][:3]
        if len(related) < 3:
            related += [x for x in recent if x["id"] != d["id"] and x not in related][:3 - len(related)]
        rel_html = ""
        if related:
            rel_html = (f'<section><h2>More <span class="hl">deals</span> you may like</h2>'
                        f'<div class="grid">{"".join(card(x, now, old=False) for x in related)}</div></section>')
        d_body = f"""<div class="wrap"><section>
<p class="crumb"><a href="/">Home</a> › <a href="/category/{c_slug}/">{e(cat)}</a> › {e(d['name'])}</p>
<div class="deal-detail">
{thumb}
<div>
<div class="meta">
<span class="pill {e(d.get('store','').lower())}">{e(d.get('store','Amazon'))}</span>
<span class="pill cat">{e(cat)}</span>
{f'<span class="pill kind">🎉 {e(d["event"])}</span>' if d.get("event") else ''}
</div>
<h1>{e(d['name'])}</h1>
{f'<p class="spec">{e(d["spec"])}</p>' if d.get('spec') else ''}
{p_html}
<p class="verdict">{e(d.get('verdict', ''))}</p>
<p class="checked">Price at time of post ({fmt_dt(checked)} IST) · Prices and availability can change anytime.</p>
<a class="btn orange" href="{e(d['link'])}" {rel}>Check live price on {e(d.get('store','Amazon'))} →</a>
</div>
</div>
</section>{rel_html}{join_block()}</div>"""
        prod_ld = {
            "@context": "https://schema.org",
            "@type": "Product",
            "name": d["name"],
            "description": d.get("verdict") or d.get("spec") or d["name"],
            "category": cat,
            "offers": {
                "@type": "Offer",
                "url": d["link"],
                "priceCurrency": "INR",
                "availability": "https://schema.org/InStock",
            },
        }
        if d.get("image"):
            prod_ld["image"] = d["image"]
        if d.get("price"):
            prod_ld["offers"]["price"] = d["price"]
        off = discount(d)
        desc_price = f"₹{rupees(d['price'])} ({off}% off) — " if d.get("price") and off else ""
        page(d_path,
             f"{d['name']} – Amazon India Deal | DealDak",
             f"{desc_price}{d.get('verdict', 'Verified Amazon.in deal on DealDak.')}",
             d_body, "/", og_image=d.get("image"), json_ld=prod_ld)

    # ---- deals (kept for backward compatibility) ----
    all_cards = "".join(card(d, now, old=False) for d in recent)
    page("/deals/", "All Amazon India Deals – DealDak", "Recent verified Amazon.in deals DealDak posted in the last 30 days.",
         f"""<div class="wrap"><section><h2>All <span class="hl">deals</span></h2>
<p class="sub">Deals from the last {ARCHIVE_DAYS} days, newest first. Prices shown are at time of post – check Amazon before you buy.</p>
{('<div class="grid">' + all_cards + '</div>') if all_cards else '<div class="empty">Fresh genuine deals land here every day.</div>'}
</section></div>""", "/deals/")

    # ---- links (link-in-bio) ----
    order = ["telegram", "whatsapp", "instagram", "youtube", "x", "facebook"]
    lis = [f'<li><a class="hot" href="/">🔥 Today\'s deals on dealdak.in</a></li>']
    for i, k in enumerate(order):
        name, url = CHANNELS[k]
        lis.append(f'<li><a{" class=main" if i == 0 else ""} href="{url}">{e(name)}</a></li>')
    page("/links/", "DealDak – All Channels (Telegram, X, Facebook, Instagram)",
         "Follow DealDak on Telegram, WhatsApp, Instagram, YouTube, X and Facebook for daily verified Amazon India deals.",
         f"""<div class="links">{LOGO.format(cls="logo")}{WORDMARK}
<p>Deals ki dak, ab har jagah! 📮</p><ul>{''.join(lis)}</ul>
<p style="font-size:13px;color:#5f5a55">{e(DISCLOSURE)}</p></div>""", "/links/")

    # ---- about ----
    page("/about/", "About DealDak – How We Check Deals & Affiliate Disclosure",
         "How DealDak picks verified Amazon India deals, and how we earn from affiliate links.",
         f"""<div class="wrap"><section class="prose">
<h2>About <span class="hl">DealDak</span></h2>
<p>DealDak ("deal ki dak" – your daily deal post 📮) is an Indian deals channel. Every day we share genuine price drops from Amazon.in on Telegram, WhatsApp, Instagram, X, Facebook and here.</p>
<h2>How we pick deals</h2>
<ul>
<li>We focus on trusted brands with strong buyer ratings and genuine discounts off MRP.</li>
<li>Festival and seasonal picks (like New Year planners and gifting) are clearly highlighted.</li>
<li>If a deal is only okay, we say so honestly in the verdict.</li>
</ul>
<h2>Prices</h2>
<p>Prices change quickly on Amazon. Every deal shows the price at the time of posting along with the timestamp – always verify the final live price on Amazon before buying.</p>
<h2>Affiliate disclosure</h2>
<p>{e(DISCLOSURE)} It never changes which deals we pick – we only earn when a deal is good enough for you to buy.</p>
<h2>Contact</h2>
<p><a href="mailto:dealdak.in@gmail.com">dealdak.in@gmail.com</a></p>
</section></div>""", "/about/")

    # ---- status (for Vidya; not indexed) ----
    posted = load("posted.json", {"slots": {}})
    rows = []
    for k in sorted(posted.get("slots", {}), reverse=True)[:21]:
        r = posted["slots"][k]
        rows.append(f"<tr><td>{e(k)}</td><td>{r['count']}</td><td>{e(r['at'][11:16])}</td>"
                    f"<td>{e(', '.join(f'{p}: {v}' for p, v in r.get('results', {}).items()))}</td></tr>")
    last = max((parse_ts(d["checked_at"]) for d in deals()), default=None)
    page("/status/", "DealDak status", "Posting status", f"""<div class="wrap"><section>
<h2>Status</h2><p class="sub">Site built {fmt_dt(now)} IST · last deal check by the finder: {fmt_dt(last) if last else 'never'}</p>
<table><tr><th>Slot</th><th>Items</th><th>Posted (IST)</th><th>Channels</th></tr>{''.join(rows) or '<tr><td colspan=4>No posts yet</td></tr>'}</table>
</section></div>""", "/status/", noindex=True)

    # ---- 404 ----
    page("/404.html", "Page not found – DealDak", "Page not found",
         '<div class="wrap"><section class="hero"><h1>This <em>dak</em> got lost 📮</h1>'
         '<p>The page you wanted isn\'t here. Today\'s deals are on the home page.</p>'
         '<a class="btn primary" href="/">Go to today\'s deals</a></section></div>', "", noindex=True)

    # ---- sitemap ----
    with open(os.path.join(OUT, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                + "".join(f"<url><loc>{SITE_URL}{u}</loc><lastmod>{now.date().isoformat()}</lastmod></url>" for u in sitemap_urls)
                + "</urlset>\n")
    print(f"built {OUT}: {len(recent)} deals, {len(sitemap_urls)} sitemap URLs")


def join_block():
    chips = "".join(f'<a{" class=tg" if k == "telegram" else ""} href="{u}">{e(n)}</a>'
                    for k, (n, u) in CHANNELS.items() if k != "whatsapp")
    return f"""<section aria-labelledby="h-join"><div class="join">
<h2 id="h-join">Deals ki dak, ab har jagah!</h2>
<p class="sub">Turn on notifications on Telegram so loot deals never get missed.</p>
<div class="chips">{chips}</div></div></section>"""


if __name__ == "__main__":
    build(preview="--preview" in sys.argv)
