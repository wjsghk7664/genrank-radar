# The Last Sip (`마지막 한 모금`) — AI-Split Health Checkup Water-Cutoff Clock on GenRank.com API v2

[English](README.md) · [한국어](README.ko.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

- **Live Deployment**: https://genrank-radar.onrender.com
- **Data Attribution**: `출처: GenRank.com` (official weekly live API v2)
- **Verification Proofs**: [Mobile & Desktop Viewport Audit (`docs/device.md`)](docs/device.md) · [Route & SEO Integrity Report (`docs/url-check.json`)](docs/url-check.json)

> **Medical Safety Notice**: Always follow your reserved hospital's official instructions first. Never stop or change prescribed medications on your own.

---

## Mobile (`360×740`) & Desktop (`1440×900`) Live Captures

Verified directly against live production (`https://genrank-radar.onrender.com`, `16` Korean regions, `96` eligible AI responses, `192` unique center pages, `248` sitemap URLs) with real headless Google Chrome across `320×568`–`1440×900` (`0 px` horizontal overflow, `54/54` interactive tap targets `>= 44 px`, `0` console errors, `83/83` audited live routes returning HTTP `200` with unique `<title>`, `<meta description>`, JSON-LD, and actual OG PNG SHA-256 bytes — full measurements in [`docs/device.md`](docs/device.md) and [`docs/url-check.json`](docs/url-check.json)):

| Mobile Hero (`360×740`, Live) | Mobile Tactile Water Glass (`360×740`, Live) | Mobile 4-Stage Pass (`360×740`, Live) |
| :---: | :---: | :---: |
| ![Mobile Home 360x740](docs/screenshots/mobile-360x740-home.png) | ![Mobile Glass 360x740](docs/screenshots/mobile-360x740-glass.png) | ![Mobile Return Pass 360x740](docs/screenshots/mobile-360x740-return-pass.png) |

| Desktop Nightstand Workspace (`1440×900`, Live) | Desktop Nationwide 16-Region Audit (`1440×900`, Live) |
| :---: | :---: |
| ![Desktop Home 1440x900](docs/screenshots/desktop-1440x900-home.png) | ![Desktop Nationwide 1440x900](docs/screenshots/desktop-1440x900-nationwide.png) |

---

## Why It Exists — Live 16-Region Empirical Discovery on GenRank.com API v2

**The Last Sip (`마지막 한 모금`)** is built for a specific, anxious moment: **8 PM the night before a scheduled health checkup**, when a patient (or adult child helping their parents) asks *"Until what exact hour can I still take a sip of water before tomorrow's checkup?"*

Auditing **all 16 Korean regions × 6 AI models (`96` live eligible responses, week `2026-12-27`)** from **GenRank.com API v2** (`services-health-checkup--{region}`) and cross-matching recommended hospitals against **first-party official hospital precaution pages** (`.or.kr`, `.ac.kr`, `.healthcare`, `.org`, `.com`) uncovered two concrete gaps that directly change real preparation behavior:

| Live Metric (`2026-12-27`, `16` Korean Regions · `96` Eligible AI Responses) | Count | Share |
|---|---:|---:|
| Responses stating a **specific water-cutoff time** (`water_specific`) | **`1 / 96`** | **`1.0%`** |
| Responses mentioning **prescribed medication warnings** (BP/diabetes/anticoagulants) | **`1 / 96`** | **`1.0%`** |
| Responses with **zero fasting or water preparation mention** (`none`) | **`65 / 96`** | **`67.7%`** |
| **Per-AI-Model Rank-#1 Water Cutoff Spread** (Gangnam `09:00` checkup, switching AI models alone) | **`4.0 hours`** | `21:00` ↔ `01:00` |
| **Overall Regional Hospital Water Cutoff Spread** (Gangnam `09:00` recommended centers) | **`5.0 hours`** | `20:00` ↔ `01:00` |

- **Switching Which AI You Asked Shifts Tonight's Water Cutoff by 4 Hours (and 5 Hours Across Recommended Centers)**: In live Gangnam `2026-12-27` measurements for the exact same `09:00 AM` exam, `GPT-6 Luna` and `Google AI Overviews` rank **SNUH Gangnam Center (`01:00`, 8h prior)** #1, `Naver AI Briefing` ranks **Samsung Medical Center (`23:00`, `min(24:00, exam-10h)`)** #1, and `Claude Haiku 5.5` ranks **Gangnam Severance (`21:00`)** #1 — a **4.0-hour swing** purely across Rank-#1 AI picks (while `Gemini 3.5 Flash-Lite` and `Naver AI Tab` rank unverified local clinics #1 and honestly display official-guide verification without promoting Rank #2; across all verified Gangnam recommended centers including `KMI 20:00`, the spread reaches **5.0 hours**).
- **Per-AI-Model Complete Omission Breakdown (`none` across 16 regions, `2026-12-27`)**: `GPT-6 Luna` `14/16`, `Claude Haiku 5.5` `13/16`, `Gemini 3.5 Flash-Lite` `13/16`, `Naver AI Briefing` `9/16`, `Naver AI Tab` `9/16`, `Google AI Overviews` `7/16`.
- **Strict Medical Honesty (`identity_verified` vs. `has_numeric_cutoff`)**: Branch- and region-scoped matching (`allowed_regions` + `exclude_keywords`) prevents cross-branch misattribution (e.g., Bundang SNUH is never matched to SNUH Gangnam). Conditional instructions (e.g., *"until bedtime"*, or afternoon exams without an explicit official PM cutoff) and unverified centers **never display guessed numeric times** — they link directly to official hospital instructions instead.

---

## Key Features

1. **AI-Model Water Split & Live Response X-Ray (`/` · `/r/{region}` · `/m/{model_slug}`)**: Tap the AI you asked yesterday (`GPT-6 Luna`, `Claude Haiku 5.5`, `Gemini 3.5 Flash-Lite`, `Google AI Overviews`, `Naver AI Briefing`, `Naver AI Tab`). The water level inside the nightstand glass physically rises or plunges to that AI's #1 hospital cutoff, while the **Response X-Ray** exposes the exact missing flags (`water cutoff omitted`, `medication warning omitted`) beside the verbatim GenRank excerpt.
2. **Tactile Nightstand Water Glass (Tilt, Sip, Scrub & Opt-In Droplet Audio)**:
   - **Natural Gravity Liquid Physics**: Water rests at the bottom of the glass on a unified bottom-up time axis (`18:00` → exam time) with a living curved SVG meniscus (`#glass-wave-path`) and an amber cutoff threshold line aligned 1:1 with drag coordinates.
   - **Interactive `25 mL` Sip Simulator**: Tap `한 모금 마셔보기 (-25mL)` to physically drink down the remaining allowance sip by sip with subtle ripple and optional zero-asset Web Audio API droplet feedback (muted by default).
   - **Phone Tilt & Pointer Slosh**: Opt-in `DeviceOrientationEvent` tilt on phones (or horizontal pointer drag on desktop) sloshes the water surface realistically; vertical drag / accessible range slider scrubs from `18:00` through cutoff to exam time with haptic vibration (`navigator.vibrate`) at the cutoff boundary. Fully respects `prefers-reduced-motion`.
3. **Nationwide 16-Region × 6-AI-Model Audit & Tufte Hairline Matrix (`/nationwide` · `/api/nationwide` · `/m/{model_slug}` · `/q/{slug}` · `/evidence/{region}`)**: Concurrently aggregates all 16 regions from live GenRank API v2, counting only explicit `status == "ok"` responses with non-empty text across 4 buckets (`water_specific`, `fasting_specific`, `generic`, `none`), displaying every matched evidence sentence on both desktop and mobile (`<details class="mobile-excerpt">`) with direct links to `GenRank.com`.
4. **D-7 → D-3 → D-1 → D-Day 4-Stage Return Pass & Multi-Stage `.ics` (`/calendar/last-sip.ics?stages=1` · `/card`)**: Gives patients a concrete reason to return across the full prep week — **D-7** physician check for blood thinners, **D-3** low-residue colonoscopy diet switch, **D-1** last-sip countdown, and **D-Day** morning BP/diabetes medication boundary — with weekly GenRank data drift detection (`savedWeekStart`), appointment-scoped local checklists, RFC 5545 UTC `Z` `<=75`-octet UTF-8 `.ics` calendars, and `noindex` / `private, no-store` family share cards (returning HTTP `404` if a shared hospital is missing rather than silently swapping another hospital).
5. **Resilience, Security & Complete SEO Architecture**: Monotonic serialized week-change cache with schema validation before cache replacement, atomic temp-file writes, strict CSP header, explicit fault banners & HTTP status codes (`200`, `400`, `404`, `503`), and 100% unique `<title>`, `<meta name="description">`, canonical URL, JSON-LD, and dynamically rendered `/og/glass.png` bytes across all active indexable routes (verified in [`docs/url-check.json`](docs/url-check.json)).

---

## Route & API Map

| Route | Purpose | SEO / Cache Policy |
|---|---|---|
| `/` | Nightstand glass clock, AI-model split, X-Ray, nationwide Tufte summary & 4-stage pass | Indexable SSR · unique OG PNG · JSON-LD `WebApplication` |
| `/nationwide` | Full 16-region × 6-AI-model omission scoreboard & regional audit table | Indexable SSR · unique OG PNG · JSON-LD `Dataset` |
| `/m/{model_slug}` | Dedicated nationwide audit page per AI model across all regions | Indexable SSR · unique OG PNG · JSON-LD `WebPage` |
| `/r/{region_slug}` | Regional checkup clock & verified hospital spread across 16 Korean regions | Indexable SSR · unique OG PNG · JSON-LD `WebApplication` |
| `/e/{region_slug}/{center_slug}` | Per-hospital official water cutoff, source quote & medication safety page | Indexable SSR · unique OG PNG · `404` on unknown slug |
| `/q/services-health-checkup--{region}` | Question-level AI response audit ledger linked to GenRank.com | Indexable SSR · unique OG PNG · JSON-LD `Dataset` |
| `/evidence/{region_slug}` | Transparent classification criteria, JSON ledger & 1st-party hospital URLs | Indexable SSR · reproducible audit rules |
| `/calendar/last-sip.ics` | RFC 5545 UTC `Z` calendar (`?stages=1` adds D-7 & D-3 prep reminders) | `private, no-store` · `404` on missing center |
| `/card` | Link-accessible parent/family shareable timetable card | `noindex, nofollow` · `private, no-store` · `404` on expired center |
| `/api/nationwide` · `/api/evidence/{region}` · `/api/health` | Machine-readable JSON audit feeds and health check | Live server-side GenRank API v2 proxy (key never exposed) |
| `/sitemap.xml` · `/robots.txt` · `/og/glass.png` | Dynamic sitemap (regions, models, questions, evidence, hospitals) & PNG OG renderer | Weekly `lastmod` from live `week_start` |

---

## GenRank.com API v2 Endpoints Used

All upstream calls run strictly server-side using `Authorization: Bearer <GENRANK_API_KEY>` (never exposed to browsers or committed in source code):

- `GET /api/v2/runs?language=ko&weeks=4` — Monotonically detects newly published weekly measurements (`week_start`) and refreshes caches only after validating incoming payloads, keeping prior valid data for stale fallback.
- `GET /api/v2/questions/services-health-checkup--{region}/results?language=ko` — Retrieves live AI responses (`response_text`, `status`) and recommended regional checkup centers across 16 Korean regions.

---

## Run Locally & Run Automated Verification

Zero external Python dependencies (**Python 3.10+** standard library only):

```bash
export GENRANK_API_KEY="your_genrank_api_v2_key"
python server.py
# Open http://127.0.0.1:8787
```

Run the full automated regression test suite (`25` tests covering strict branch matching, AM/PM `13:30` & colonoscopy safety, no silent center fallback, KST midnight/year boundaries, honest denominator & zero fabricated mentions, `429`/`500`/`404`/timeout/empty/bad-JSON/IncompleteRead fault injection, concurrent monotonic week cache, rank-1 AI-model water split, same-week nationwide aggregation, multi-stage RFC 5545 stable-UID UTF-8 ICS folding, unique SEO tags & OG PNG bytes across active routes, CSP headers, and Python 3.10 AST syntax & secret checks):

```bash
python -m unittest discover -s tests -v
```

## License & Attribution

- Data source: **출처: GenRank.com** (https://www.genrank.com/ko-kr/c/services-health-checkup)
- MIT License.
