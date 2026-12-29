# One-time setup (about 30 minutes, all free)

You do the sign-ins and secrets; Claude does the code and pushes.

## 1. GitHub (hosts the site + runs the autopilot)
1. Sign up at github.com with **dealdak.in@gmail.com** (username e.g. `dealdak`). Turn on 2FA.
2. Create a **public** repository named **dealdak-site** (public is needed for free GitHub Pages;
   nothing secret lives in it – tokens go into Secrets).
3. Connect GitHub to Claude when asked, so Claude can push the files.
4. Repo **Settings → Pages → Build and deployment → Source: GitHub Actions.**

## 2. Domain dealdak.in → GitHub Pages
At your domain registrar's DNS page, delete any parking/forwarding records for `@` and `www`, then add:

| Type | Host | Value |
|---|---|---|
| A | @ | 185.199.108.153 |
| A | @ | 185.199.109.153 |
| A | @ | 185.199.110.153 |
| A | @ | 185.199.111.153 |
| CNAME | www | `<your-github-username>.github.io` |

Then repo **Settings → Pages → Custom domain: `dealdak.in` → Save**. When the check passes
(minutes to a few hours), tick **Enforce HTTPS**.

## 3. Telegram bot (posts to the channel without the laptop)
1. In Telegram, open **@BotFather** → `/newbot` → name **DealDak Bot**, username e.g. **dealdak_in_bot**.
   Copy the token it gives you (keep it private).
2. Channel **DealDak → Manage → Administrators → Add admin → dealdak_in_bot**, allow **Post messages** only.
3. From your personal Telegram, open the bot and send **hi** (so it can send you alerts).
4. GitHub repo **Settings → Secrets and variables → Actions → New repository secret**:
   - `TELEGRAM_BOT_TOKEN` = the token
   - `TELEGRAM_ADMIN_CHAT` = your chat id. To find it, open
     `https://api.telegram.org/bot<TOKEN>/getUpdates` in a browser after sending "hi"
     and copy the number after `"chat":{"id":`.

## 4. Test
Repo **Actions → DealDak autopilot → Run workflow → tick Dry run**. Check the log shows the
post text and the site deploys. Then visit https://dealdak.in.

## 5. Later (optional): Facebook Page via API
Create a Meta developer app (developers.facebook.com, type Business), get a **long-lived Page
access token** for the DealDak Page with `pages_manage_posts`, then add secrets `FB_PAGE_ID`
and `FB_PAGE_TOKEN`. Until then the laptop run keeps posting to Facebook from the browser.

## 6. After setup
- Add **https://dealdak.in** to Amazon Associates (Account settings → Edit your website list).
- Use **https://dealdak.in/links/** as the link page in bios.
- Optional uptime watch: a free UptimeRobot monitor on https://dealdak.in emailing dealdak.in@gmail.com.
- Status page for you: https://dealdak.in/status/
