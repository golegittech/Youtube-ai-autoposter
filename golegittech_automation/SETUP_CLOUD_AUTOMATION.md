# GolegitTech 3x/Day Cloud Automation Setup (Laptop-Off)

This setup runs **3 times daily** on GitHub Actions (free tier) and posts to **Instagram (`golegittech`)** and **YouTube (`Go Legit Tech`)** even when your laptop is off.

## The 3 Daily Shows
1. **09:00 WAT (`0 8 * * *` UTC) — `AI & Data Radar`** (`opportunities`): Open jobs, gigs, fellowships, research opportunities, and student/AI scholarships (e.g., Google AI Pro for students).
2. **15:00 WAT (`0 14 * * *` UTC) — `2-Year AI & Data Academy`** (`academy`): Day 1/730 through Day 730/730 structured Data Science & AI teaching plan.
3. **21:00 WAT (`0 20 * * *` UTC) — `Trendy AI`** (`trendy_ai`): Daily episode on trending AI topics, how to benefit, and where to find full details.

---

## Step 1: Push to a GitHub Repository
Create a **private** (or public) GitHub repository and push this folder + `.github/workflows/daily_3x_post.yml`.
*(Private repos get 2,000 free GitHub Actions minutes/month; 3 renders/day uses ~75–120 min/month.)*

## Step 2: Add GitHub Repository Secrets
In your GitHub repo: **Settings → Secrets and variables → Actions → New repository secret**:

### Required for YouTube (`Go Legit Tech`)
1. `YOUTUBE_CLIENT_ID` — OAuth 2.0 Desktop Client ID from Google Cloud Console (enable **YouTube Data API v3**).
2. `YOUTUBE_CLIENT_SECRET` — OAuth 2.0 Client Secret.
3. `YOUTUBE_REFRESH_TOKEN` — Refresh token authorized with scope `https://www.googleapis.com/auth/youtube.upload` for your **Go Legit Tech** channel.

### Required for Instagram (`golegittech`)
4. `IG_USER_ID` — Your Instagram Professional Account ID (`golegittech`, linked to your Meta App).
5. `IG_ACCESS_TOKEN` — Long-lived Page/IG User Access Token with `instagram_basic`, `instagram_content_publish`, and `pages_read_engagement`.

### Optional (Recommended for Fresh Daily AI Scripts)
6. `GEMINI_API_KEY` — Free-tier Google AI Studio API key so `generate_episode.py` writes fresh daily scripts from live RSS/AI feeds. (If omitted, built-in templates + live RSS headlines still run automatically.)

## Step 3: Test With 1 Click
Go to **Actions → GolegitTech 3x Daily IG + YouTube Automation → Run workflow**:
- Run first with `dry_run: true` to verify rendering.
- Then run with `dry_run: false` to publish a live test episode to YouTube & Instagram!
