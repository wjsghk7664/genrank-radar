# The Last Sip (`마지막 한 모금`) v5 — Health Checkup Water-Cutoff Prescription Clock on GenRank.com API v2

[English](README.md) · [한국어](README.ko.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

- **What It Does**: Turns live **GenRank.com API v2** health-checkup AI recommendations across 16 Korean regions into a bedside **pre-checkup water-cutoff prescription slip**, exposing the exact 4-hour cutoff gap across AI models, flagging missing water/medication instructions, and saving a persistent D-7 to D-Day checkup pass with 1-tap KakaoTalk PNG card and `.ics` calendar alarms.
- **Live Deployment**: https://genrank-radar.onrender.com · **Attribution**: `출처: GenRank.com`
- **Verification**: [Mobile & Desktop Viewport Audit (`docs/device.md`)](docs/device.md) · [Route & SEO Integrity Report (`docs/url-check.json`)](docs/url-check.json)

> **Medical Safety Notice**: Always follow your reserved hospital's official instructions first. Never stop or change prescribed medications on your own.

---

## Quick Start — Run Locally & Verify (Zero External Dependencies)

Requires **Python 3.10+** standard library only (`pip install` not needed):

```bash
export GENRANK_API_KEY="your_genrank_api_v2_key"   # Optional: offline Gangnam demo runs if omitted
python server.py                                    # Starts SSR server at http://127.0.0.1:8787
python -m unittest discover -s tests -v             # Runs all 26 automated regression & security tests
```

---

## GenRank.com API v2 Endpoints Used (Server-Side Only)

All upstream requests execute exclusively on the server (`api/genrank_client.py`) using `Authorization: Bearer <GENRANK_API_KEY>` (never exposed to browser JavaScript or committed in source):

| GenRank.com API v2 Endpoint | Caller | Purpose & Cache Behavior |
|---|---|---|
| `GET /api/v2/runs?language=ko&weeks=4` | `api/genrank_client.py` | Monotonically tracks the latest published weekly measurement (`week_start`) and refreshes caches only after validating schema; preserves prior valid cache on upstream faults. |
| `GET /api/v2/questions/services-health-checkup--{region}/results?language=ko` | `api/genrank_client.py` | Fetches live AI responses (`response_text`, `status`) and recommended checkup centers across 16 Korean regions, driving the cutoff clock, AI red-pen audit, and nationwide omission scoreboard. |

---

## Per-Route Dynamic SEO & Open Graph Implementation

Every indexable route computes its own distinct `<title>`, `<meta name="description">`, `<link rel="canonical">`, JSON-LD (`WebApplication` / `Dataset` / `WebPage`), and unique dynamically rendered PNG Open Graph image via **`build_route_seo_meta()`** in [`api/last_sip_pages.py`](api/last_sip_pages.py) and **`render_glass_og_png()`** in [`api/og_png.py`](api/og_png.py):

| Route | Purpose | SEO / Cache Policy |
|---|---|---|
| `/` | Bedside prescription slip, saved return pass, water-glass clock & AI red-pen audit | Indexable SSR · unique `<title>`/`meta`/OG PNG · `WebApplication` JSON-LD |
| `/nationwide` | 16-region × 6-AI-model omission scoreboard & regional audit table | Indexable SSR · unique `<title>`/`meta`/OG PNG · `Dataset` JSON-LD |
| `/m/{model_slug}` | Dedicated nationwide audit page per AI model across all regions | Indexable SSR · unique `<title>`/`meta`/OG PNG · `WebPage` JSON-LD |
| `/r/{region_slug}` | Regional checkup clock & verified hospital spread across 16 Korean regions | Indexable SSR · unique `<title>`/`meta`/OG PNG · `WebApplication` JSON-LD |
| `/e/{region_slug}/{center_slug}` | Per-hospital official water cutoff, source quote & medication safety page | Indexable SSR · unique `<title>`/`meta`/OG PNG · HTTP `404` on unknown slug |
| `/q/services-health-checkup--{region}` | Question-level AI response audit ledger with per-row clickable `GenRank.com` links | Indexable SSR · unique `<title>`/`meta`/OG PNG · `WebPage` JSON-LD |
| `/evidence/{region_slug}` | Transparent classification criteria, JSON ledger & 1st-party hospital URLs | Indexable SSR · unique `<title>`/`meta`/OG PNG · `Dataset` JSON-LD |
| `/calendar/last-sip.ics` · `/card` | RFC 5545 UTC `Z` multi-stage `.ics` (`?stages=1`) & link-shared family card | `noindex, nofollow` · `private, no-store` · HTTP `404` on expired center |
| `/api/nationwide` · `/api/evidence/{region}` · `/api/health` | Machine-readable JSON audit feeds & health check | Server-side proxy (API key never exposed) |
| `/sitemap.xml` · `/robots.txt` · `/og/glass.png` | Weekly dynamic sitemap & zero-dependency PNG Open Graph generator | `lastmod` synced from live `week_start` |

---

## Editorial Paper Design & Mobile (`320×568`–`1440×900`) Verification

Styled as an authentic **Korean hospital pre-checkup prescription sheet** (`static/styles.css`, archival warm cotton paper `#F6F2EA`, print ink `#181715`, flat mineral teal `#1F6F7E`, vermilion cutoff alert `#B83820`, `2px` sharp print rules — **zero blue gradients, zero glassmorphism boxes, zero uniform KPI bento grids**). Verified in real headless Google Chrome CDP (`Emulation.setDeviceMetricsOverride`) across `320×568`, `360×740`, `390×844`, `430×932`, and `1440×900` (`0 px` horizontal overflow on every viewport, `38/38` interactive tap targets `>= 44 px`, `0` console errors — full table in [`docs/device.md`](docs/device.md)):

| Mobile Prescription Home (`360×740`) | Mobile Tactile Ink Glass (`360×740`) | Mobile Prescription & Actions (`360×740`) |
| :---: | :---: | :---: |
| ![Mobile Home 360x740](docs/screenshots/mobile-360x740-home.png) | ![Mobile Glass 360x740](docs/screenshots/mobile-360x740-glass.png) | ![Mobile Return Pass 360x740](docs/screenshots/mobile-360x740-return-pass.png) |

| Desktop Prescription Workspace (`1440×900`) | Desktop Nationwide Audit (`1440×900`) |
| :---: | :---: |
| ![Desktop Home 1440x900](docs/screenshots/desktop-1440x900-home.png) | ![Desktop Nationwide 1440x900](docs/screenshots/desktop-1440x900-nationwide.png) |

---

## Live 16-Region Empirical Discovery on GenRank.com API v2

Auditing **all 16 Korean regions × 6 AI models (`96` live eligible responses, week `2026-12-27`)** from **GenRank.com API v2** and cross-matching recommended hospitals against **1st-party hospital precaution pages** (`.or.kr`, `.ac.kr`, `.healthcare`, `.org`, `.com`) revealed:

| Live Metric (`2026-12-27`, `16` Korean Regions · `96` Eligible AI Responses) | Count | Share |
|---|---:|---:|
| Responses stating a **specific water-cutoff time** (`water_specific`) | **`1 / 96`** | **`1.0%`** |
| Responses mentioning **prescribed medication warnings** (BP/diabetes/anticoagulants) | **`1 / 96`** | **`1.0%`** |
| Responses with **zero fasting or water preparation mention** (`none`) | **`65 / 96`** | **`67.7%`** |
| **Per-AI-Model Rank-#1 Water Cutoff Spread** (Gangnam `09:00` checkup) | **`4.0 hours`** | `21:00` ↔ `01:00` |
| **Overall Regional Hospital Water Cutoff Spread** (Gangnam `09:00` verified centers) | **`5.0 hours`** | `20:00` ↔ `01:00` |

- **Strict Medical Honesty (`identity_verified` vs. `has_numeric_cutoff`)**: Branch- and region-scoped matching prevents cross-branch misattribution (e.g., Bundang SNUH never matches SNUH Gangnam). Conditional instructions, colonoscopy prep (`prep=colon`), and unverified clinics **never display guessed numeric times**.

---

## Key v5 Features

1. **Zero-Friction First-Screen Prescription Slip & Saved Return Pass (`#saved-pass-bar`)**: Immediately pick hospital, checkup time, and date to read the exact water cutoff, pin it as **My Saved Checkup Pass** (`localStorage` scoped per appointment with D-Day countdown, checklist progress `0/4`–`4/4`, weekly GenRank drift detection, and opt-in browser cutoff reminder `60m`/`15m` prior).
2. **1-Tap Family KakaoTalk Prescription Slip PNG (`#download-card-png-btn`) & Multi-Stage `.ics`**: Generates a crisp `1080×1350` archival-paper hospital fasting ticket PNG directly in the browser (zero server tracking, zero dependencies) for sending to parents/family, alongside RFC 5545 UTC `Z` `<= 75`-octet D-7/D-3/D-1/D-Day `.ics` calendar alarms and `/card` share links.
3. **AI Response Red-Pen Clinical Audit (`#ai-redline-section`)**: Tap any AI model to shift the bedside water glass to that model's Rank-#1 hospital cutoff, inspect cleaned human-readable quotes (markdown artifacts stripped) with red omission flags, and click directly to the exact `GenRank.com` source page beside every data row.
4. **Tactile Ink Water Glass & Instant Hospital Search (`#hospital-search-input`)**: Drag or tilt the flat mineral-teal water glass, tap `한 모금 마셔보기 (-25mL)` with optional Web Audio droplet sound (muted by default, honors `prefers-reduced-motion`), or search any hospital name directly in the regional comparison ledger.
5. **Resilience & Automated Security Verification (`26` Tests)**: Covers strict branch matching, AM/PM `13:30` & colonoscopy safety, HTTP `200`/`400`/`404`/`503`, `429`/`500`/`404`/timeout/empty/bad-JSON/`IncompleteRead` fault injection, concurrent monotonic week cache, CSP headers, unique per-route SEO & OG PNG SHA-256 bytes, and Python 3.10 AST syntax & zero-secret checks.

## License & Attribution

- Data source: **출처: GenRank.com** (https://www.genrank.com/ko-kr/c/services-health-checkup) · MIT License.
