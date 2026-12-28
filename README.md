# Salkka-Malkka (살까 말까) — Pre-Checkout Blind Decision Tool on GenRank.com API v2

[English](README.md) · [한국어](README.ko.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

**Live Deployment**: https://genrank-radar.onrender.com  
**Data Attribution**: `출처: GenRank.com` (official weekly live API v2)

## What It Is

**Salkka-Malkka (`살까 말까 — 결제 직전 블라인드 판독기`)** is built for a concrete everyday moment: **right before clicking Pay at an online store tonight**, when a shopper wonders whether glowing reviews are sponsored hype or backed by consistent evidence.

Instead of a passive ranking table or B2B dashboard, it turns live **GenRank.com API v2** weekly telemetry into three interactive consumer workflows:

1. **Brand-Hidden Blind 2-Choice Challenge (`/`, `/c/{category_key}`)**: Compares two real products with their brand names hidden—showing only cross-AI recommendation spreads with 95% Wilson confidence intervals, 11-week trajectory momentum, and citation ecosystem mix (blogs/communities vs. video reviews vs. shopping malls). Picking a card immediately reveals the hidden brand, any surprising platform skew, and direct shopping/review verification links.
2. **1-Minute Pre-Checkout Verdict & 7-Day Cooling-Off Workflow (`/vs/{category_key}/{slug_a}/{slug_b}`, `/calendar/cooling-off.ics`)**: Combines live GenRank data with the shopper's actual price (KRW), usage horizon (daily cost-per-use), and purchase goal (`value`, `gift`, `longterm`). From the result, the user can immediately:
   - Download a standard RFC 5545 **7-day cooling-off calendar reminder (`.ics`)** synced to next Monday's GenRank weekly release.
   - Save the pair into the local **7-Day Hold Basket**, which automatically compares rank and recommendation deltas when reopened in the next measurement week.
   - Share a dedicated 2-choice friend/partner voting URL via Web Share API (`navigator.share`) or clipboard.
   - Cross-check Naver Shopping lowest prices and YouTube un-sponsored downside reviews in one click.
3. **100% Server-Side Rendered (SSR) Category, Brand & Question Pages (`/c/{key}`, `/e/{key}/{slug}`, `/q/{key}/{question_slug}`)**: Every page renders full live GenRank data in the initial HTML with per-page `<title>`, `<meta name="description">`, pure-stdlib `1200×630` PNG `og:image` (`/og/card.png`), JSON-LD, `/robots.txt`, `/sitemap.xml`, explicit measurement week (`측정 주`), and direct deep links to official `GenRank.com` category (`/ko-kr/c/...`, `/ko-kr/w/.../c/...`), brand (`/ko-kr/e/...`), question (`/ko-kr/q/...`), and source (`/ko-kr/sources`) pages.

## GenRank.com API v2 Endpoints Used

All upstream calls run strictly server-side with `Authorization: Bearer <GENRANK_API_KEY>` (never exposed to client browsers or committed to source):

- `GET /api/v2/runs?language=ko&weeks=4` — Checks the latest completed measurement `week_start`; whenever a new weekly run appears, cached category and question entries are automatically invalidated and refreshed.
- `GET /api/v2/categories?language=ko&limit=200` — Live Korean shopping categories (filtering out empty top-level umbrella nodes).
- `GET /api/v2/categories/{key}/rankings?language=ko&limit=25` — Current & previous weekly brand ranks.
- `GET /api/v2/categories/{key}/matrix?language=ko&limit=20` — Per-AI-model trials & mentions used to compute exact Wilson 95% confidence intervals.
- `GET /api/v2/categories/{key}/history?language=ko&weeks=12&top=20` — Weekly composite score trajectories for noise-floor SNR shock detection.
- `GET /api/v2/categories/{key}/citations?language=ko&limit=25&urls=3` — Cited web domain shares and citation ecosystem classification.
- `GET /api/v2/categories/{key}/questions?language=ko&limit=15` — Real consumer shopping questions linking to `genrank.com/ko-kr/q/{slug}`.
- `GET /api/v2/questions/{slug}/results?language=ko` — Per-question recommended entities on individual `/q/{key}/{slug}` pages.

## Run Locally & Run Tests

Zero third-party Python dependencies (Python 3.10+ standard library only):

```bash
export GENRANK_API_KEY="your_genrank_api_v2_key"
python server.py
# Open http://127.0.0.1:8787
```

Run the full automated test suite (analytics, blind-buy engine, `.ics` calendar, PNG OG generator, week-change cache invalidation, SSR/SEO routes, and secret-leak checks):

```bash
python -m unittest discover -s tests -v
```

## License & Attribution

- Data source: **출처: GenRank.com** (https://www.genrank.com)
- Open-source MIT License.
