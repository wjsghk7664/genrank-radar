# The Last Sip (`마지막 한 모금`) v6 — Bedside Nightstand Fasting Clock & Printable Hospital Water-Cutoff Slip on GenRank.com API v2

[English](README.md) · [한국어](README.ko.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

- **What It Does**: A **night-before-checkup bedside fasting clock, zero-blue-light nightstand guard, and printable Korean hospital paper prescription slip** powered by live **GenRank.com API v2** health-checkup data across 16 Korean regions. Pick your booked hospital and checkup time to get a live ticking water-cutoff countdown, per-appointment water intake log (`+150mL`), parents' large-print pharmacy envelope PNG (`1080×1350`), 1-page refrigerator print slip (`@media print`), D-7→D-0 return pass, and 4-stage `.ics` calendar alarms.
- **Live Deployment**: https://genrank-radar.onrender.com · **Attribution**: `출처: GenRank.com`
- **Verification**: [Mobile & Desktop Viewport Audit (`docs/device.md`)](docs/device.md) · [81-Route Live SEO & OG-PNG Audit (`docs/url-check.json`)](docs/url-check.json)

> **Medical Safety Notice**: Always follow your reserved hospital's official instructions first. Never stop or change prescribed medications on your own.

---

## Quick Start — Run Locally & Verify (Zero External Dependencies)

Requires **Python 3.10+** standard library only (`pip install` not needed):

```bash
export GENRANK_API_KEY="your_genrank_api_v2_key"   # Optional: offline Gangnam demo runs if omitted
python server.py                                    # Starts SSR server at http://127.0.0.1:8787
python -m unittest discover -s tests -v             # Runs all 27 automated regression & security tests
```

---

## GenRank.com API v2 Endpoints Used (Server-Side Only)

All upstream requests execute exclusively on the server (`api/genrank_client.py`) using `Authorization: Bearer <GENRANK_API_KEY>` (never exposed to browser JavaScript or committed in source):

| GenRank.com API v2 Endpoint | Caller | Purpose & Cache Behavior |
|---|---|---|
| `GET /api/v2/runs?language=ko&weeks=4` | `api/genrank_client.py` | Monotonically tracks the latest published weekly measurement (`week_start`) and refreshes caches only after validating schema; preserves prior valid cache on upstream faults. |
| `GET /api/v2/questions/services-health-checkup--{region}/results?language=ko` | `api/genrank_client.py` | Fetches live checkup center recommendations and responses (`response_text`, `status`) across 16 Korean regions, driving the bedside cutoff slip, live hospital safety stamp, and 16-region clinical paradox audit. |

---

## Per-Route Dynamic SEO & Open Graph Implementation

Every indexable route computes its own distinct `<title>`, `<meta name="description">`, `<link rel="canonical">`, JSON-LD (`WebApplication` / `Dataset` / `WebPage`), and unique dynamically rendered PNG Open Graph image via **`build_route_seo_meta()`** in [`api/last_sip_pages.py`](api/last_sip_pages.py) and **`render_glass_og_png()`** in [`api/og_png.py`](api/og_png.py):

| Route | Purpose | SEO / Cache Policy |
|---|---|---|
| `/` | Bedside fasting clock, Nightstand Guard Mode, hydration log, printable paper slip & D-7→D-0 return pass | Indexable SSR · unique `<title>`/`meta`/OG PNG · `WebApplication` JSON-LD |
| `/nationwide` | 16-region live clinical paradox discoveries & regional audit ledger | Indexable SSR · unique `<title>`/`meta`/OG PNG · `Dataset` JSON-LD |
| `/m/{model_slug}` | Dedicated nationwide safety-audit ledger per AI response source | Indexable SSR · unique `<title>`/`meta`/OG PNG · `WebPage` JSON-LD |
| `/r/{region_slug}` | Regional bedside prescription clock & official cutoff spread across 16 Korean regions | Indexable SSR · unique `<title>`/`meta`/OG PNG · `WebApplication` JSON-LD |
| `/e/{region_slug}/{center_slug}` | Per-hospital official water cutoff, source quote & medication safety page | Indexable SSR · unique `<title>`/`meta`/OG PNG · HTTP `404` on unknown slug |
| `/q/services-health-checkup--{region}` | Question-level safety audit table with per-row clickable `GenRank.com` links | Indexable SSR · unique `<title>`/`meta`/OG PNG · `WebPage` JSON-LD |
| `/evidence/{region_slug}` | Transparent classification criteria, JSON ledger & 1st-party hospital URLs | Indexable SSR · unique `<title>`/`meta`/OG PNG · `Dataset` JSON-LD |
| `/calendar/last-sip.ics` · `/card` | RFC 5545 UTC `Z` 4-stage `.ics` (`?stages=1`) & private family share card | `noindex, nofollow` · `private, no-store` · HTTP `404` on expired center |
| `/api/nationwide` · `/api/evidence/{region}` · `/api/health` | Machine-readable JSON audit feeds & health check | Server-side proxy (API key never exposed) |

---

## Mobile & Desktop UI Craft, Typography & Real-Browser Proof

Styled as an authentic **Korean university hospital pre-checkup paper prescription sheet** (zero dark glassmorphism boxes, zero blue gradients, zero decorative emoji grids), plus a **zero-blue-light warm-amber Bedside Nightstand Guard Mode** (`#141210` obsidian + `#E5984B` amber) designed for 2 AM wake-ups before endoscopy:

| Mobile Home (`360×740`, 2x DPR) | Mobile Bedside Glass & Hydration Log (`360×740`) | Mobile Nightstand Clock Mode (`360×740`) |
| :---: | :---: | :---: |
| ![Mobile Home 360x740](docs/screenshots/mobile-360x740-home.png) | ![Mobile Glass 360x740](docs/screenshots/mobile-360x740-glass.png) | ![Mobile Nightstand Mode 360x740](docs/screenshots/mobile-360x740-bedside-night.png) |

![Desktop Prescription Workspace 1440x900](docs/screenshots/desktop-1440x900-home.png)

| Visual & Responsive Specification | Verified Implementation (`static/styles.css` · Chrome CDP) |
|---|---|
| **Typography & Hierarchy** | `16px` root body (`Pretendard` / `Noto Sans KR`), editorial serif display (`Noto Serif KR` `clamp(1.24rem, 3.6vw, 1.92rem)`), `word-break: keep-all`, `font-variant-numeric: tabular-nums lining-nums` for flicker-free ticking countdowns. |
| **Color & WCAG AAA Contrast** | Archival cotton paper `#F6F2EA`, prescription sheet `#FCFBF8`, print ink `#181715` (`>15:1` contrast), flat mineral teal `#1F6F7E` liquid fill, vermilion `#B83820` cutoff/warning stamp, clinical pine `#1D684A` verified badge. |
| **Mobile Layout & Touch Discipline** | Verified via headless Chrome CDP across `320×568`, `360×740`, `390×844`, `430×932`, and `1440×900`: **`0px` horizontal overflow** on all viewports, **100% interactive tap targets `>= 44px`**, `0` console errors, `@media print` 1-page refrigerator slip, and native `<details class="mobile-excerpt">` preserving all evidence on small screens. |

---

## Live Cross-Tabulated Clinical Discoveries (16 Korean Regions · 96 Responses)

Computed dynamically in `audit_nationwide_regions()` ([`api/protocol_audit.py`](api/protocol_audit.py)) directly from live `GenRank.com API v2` weekly responses (`week_start: 2026-12-27`, `2026-53주차`), with clickable `GenRank.com` source links adjacent to every finding:

1. **The "Half-Guidance" Trap (`30 / 31` · `96.8%`)**: Even among the `31` AI checkup recommendations that explicitly mentioned fasting or preparation, **`30` (`96.8%`) still omitted when to stop drinking water** (`7` gave fasting hours only + `23` gave generic "fasting required" only; just `1` gave an exact water cutoff).
2. **Early-Cutoff Hospital Blindspot (`24 / 25` · `96.0%`)**: Across `25` live responses in **7 regions** (Gangnam, Yeongdeungpo, Suwon, Busan, Daegu, Gwangju, Jeju) recommending verified early-cutoff hospitals requiring 20:00–21:00 water cutoffs (12–13h fast, 4–5 hours earlier than midnight/01:00 university hospitals), **`24` (`96.0%`) omitted explicit water-cutoff warnings**.
3. **Capital vs. Non-Capital Inversion (`+18.8%p`)**: Across **9 Seoul/Gyeonggi/Incheon metropolitan regions (`54` responses)**, complete preparation omission reached **`75.9%` (`41/54`, with Bundang at `100%`)**, whereas **7 non-capital regions (`42` responses)** recorded **`57.1%` (`24/42`)** — and the sole specific water-cutoff answer nationwide appeared in **Gwangju**, not Seoul.

---

## Key Capabilities & Verification Summary

- **Night-Before Bedside Toolkit**: Live 1-second water-cutoff countdown, draggable ink glass (`250mL` / `10` sips), WebAudio gentle water tone, DeviceOrientation tilt meniscus, fullscreen warm-amber **Bedside Nightstand Mode**, and per-appointment **`+150mL` water intake logger** (`localStorage`) that locks automatically once cutoff passes.
- **Family & D-7→D-0 Continuity**: 1-tap **Parents' Large-Print Pharmacy Envelope PNG (`1080×1350`)**, 1-page **`@media print` refrigerator slip**, persistent **Saved Checkup Pass** (tracking D-Day stage, water cups, checklist `0/4–4/4`, browser `Notification` 60m/15m prior, and weekly GenRank drift), plus RFC 5545 UTC `Z` 4-stage `.ics` calendar export (`?stages=1`).
- **Medical Safety & Resilience**: Branch-exact 1st-party hospital protocol registry (never extrapolates missing PM rules or colonoscopy protocols; never tells patients to stop prescribed medications), zero secrets in client JS, strict CSP, and **`27/27` automated unit, fault-injection, Python 3.10 AST, and SEO tests passing**.
