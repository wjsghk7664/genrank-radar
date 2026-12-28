# The Last Sip (`마지막 한 모금`) — Health Checkup Water-Cutoff Clock on GenRank.com API v2

[English](README.md) · [한국어](README.ko.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

**Live Deployment**: https://genrank-radar.onrender.com  
**Data Attribution**: `출처: GenRank.com` (official weekly live API v2)

> **Medical Safety Notice**: Always follow your reserved hospital's official instructions first. Never stop or change prescribed medications on your own.

## What It Is

**The Last Sip (`마지막 한 모금`)** is built for a specific, anxious moment: **8 PM the night before a scheduled health checkup**, when a patient (or adult child helping their parents) asks *"Until what exact hour can I still take a sip of water before tomorrow's checkup?"*

Cross-matching live **GenRank.com API v2** regional health-checkup AI recommendations (`services-health-checkup--{region}`) against **first-party official hospital precaution pages** (`.or.kr`, `.ac.kr`, `.healthcare`, `.org`, `.com`) revealed a concrete gap that changes real preparation behavior:
- Even within the **same district (Gangnam)** for the **same 09:00 AM checkup**, verified numeric water cutoffs among GenRank-recommended hospitals span **5 hours** (`KMI 20:00` → `Gangnam Severance / KBSMC 21:00` → `Samsung Medical Center 23:00` under its `min(24:00, exam-10h)` rule → `SNUH Gangnam Center 01:00`, 8h prior).
- Across live AI recommendation answers, exact water cutoffs and medication confirmation notes are rarely stated.
- **Strict Medical Honesty (`identity_verified` vs. `has_numeric_cutoff`)**: Branch- and region-scoped matching (`allowed_regions` + `exclude_keywords`) prevents cross-branch misattribution (e.g., Bundang SNUH is never matched to SNUH Gangnam). Conditional instructions (e.g., *"until bedtime"*, or afternoon exams without an explicit official PM cutoff) and unverified centers **never display guessed numeric times**—they link directly to official hospital instructions instead.

## Key Features

1. **Tactile Draggable Water Glass (`/` · `/r/{region}`)**: Drag the water surface up or down (touch, mouse, or accessible keyboard range slider with `aria-valuetext`) to scrub tonight's timeline from `18:00` through dinner cutoff, last-sip cutoff (with subtle haptic vibration `navigator.vibrate` at the exact cutoff pixel), and the selected exam date and time (`08:00`, `09:00`, `10:00`, `13:30`). Switching between AI-recommended hospitals visibly shifts the cutoff line.
2. **100% SSR Empirical Evidence & Reproducible Ledger (`/q/{slug}` · `/evidence/{region}` · `/api/evidence/{region}`)**: Counts only explicit `status == "ok"` responses with non-empty text, separates answers into 4 buckets (`water_specific`, `fasting_specific`, `generic`, `none`) with the matched evidence sentence visible on both desktop and mobile, never fabricates mention counts or missing `week_start` dates, and links directly to official `GenRank.com` pages.
3. **Actionable Prep Tools (`/calendar/last-sip.ics` · `/card`)**: Downloads an RFC 5545 compliant `.ics` calendar (UTC `Z` timestamps, UTF-8 75-octet line folding, 1 to 3 events depending on whether verified numeric dinner/water cutoffs exist and differ, with 15-min `VALARM`), persists an appointment-scoped morning checklist locally, and generates a `noindex` / `private, no-store` **link-accessible shareable timetable card** for parents or family (returning HTTP `404` if a shared hospital is no longer in the regional list rather than silently swapping another hospital).
4. **Resilience & Monotonic Week-Change Cache**: Serialized week detection, response-schema validation before replacing valid cached snapshots, unique temp-file atomic writes, and explicit UI banners plus proper HTTP status codes (`503` on upstream outages, `404` on missing routes/centers, `400` on invalid time/date parameters, and an explicit offline Gangnam-only demo banner when `GENRANK_API_KEY` is absent).

## GenRank.com API v2 Endpoints Used

All upstream calls run strictly server-side using `Authorization: Bearer <GENRANK_API_KEY>` (never exposed to browsers or source code):

- `GET /api/v2/runs?language=ko&weeks=4` — Monotonically detects newly published weekly measurements (`week_start`) and refreshes caches only after validating incoming payloads, keeping prior valid data for stale fallback.
- `GET /api/v2/questions/services-health-checkup--{region}/results?language=ko` — Retrieves live AI responses (`response_text`, `status`) and recommended regional checkup centers across Korean regions.

## Run Locally & Run Automated Regression Tests

Zero external Python dependencies (**Python 3.10+** standard library only):

```bash
export GENRANK_API_KEY="your_genrank_api_v2_key"
python server.py
# Open http://127.0.0.1:8787
```

Run the automated test suite (strict branch matching, AM/PM & 13:30 consistency, no silent center fallback, KST midnight/year boundaries, honest denominator & zero fabricated mentions, `429`/`500`/timeout/empty/bad-JSON fault injection, concurrent monotonic week cache, RFC 5545 UTF-8 ICS folding, PNG OG card, Python 3.10 syntax check, and SSR/SEO checks):

```bash
python -m unittest discover -s tests -v
```

## License & Attribution

- Data source: **출처: GenRank.com** (https://www.genrank.com/ko-kr/c/services-health-checkup)
- MIT License.
