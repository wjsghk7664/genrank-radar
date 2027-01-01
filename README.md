# The Last Sip (`마지막 한 모금`) v7 — "One Sip, Two Outcomes" Split-Glass Tilt Demo & Bedside Water-Cutoff Prescription on GenRank.com API v2

[English](README.md) · [한국어](README.ko.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

- **What It Does**: Open the page and tilt once — **`"한 모금, 두 개의 결과"` (One Sip, Two Outcomes)** splits a 250mL glass into two synchronized hospital glasses at the **exact same clock (`22:00`) for the exact same `09:00` checkup**: the early-cutoff hospital (`강남세브란스병원 헬스체크업`, explicit `21:00` water cutoff) slams shut behind a crimson **`물 금지 봉인 (0mL)`** stamp with a hollow knock, while the later-cutoff hospital (`서울대학교병원 헬스케어시스템 강남센터`, explicit 8-hour water fast → `01:00`) tilts and pours **`-25mL`** freely with a water splash — exposing a **verified 4-hour same-city water-cutoff gap** that live **GenRank.com API v2** AI recommendations routinely omit. Tap `내 병원 물 시계` or pick any hospital to switch into your personal 1-second bedside countdown, `+150mL` hydration log, parents' large-print PNG envelope (`1080×1350`), 1-page refrigerator print slip (`static/print.css`), D-7→D-0 return pass, and RFC 5545 `.ics` calendar alarms.
- **Live Deployment**: https://genrank-radar.onrender.com · **Attribution**: `출처: GenRank.com`
- **Verification**: [Real-Chrome 6-Viewport & Split-Glass Audit (`docs/device.md`)](docs/device.md) · [Automated Chrome Report (`docs/phone-audit.json`)](docs/phone-audit.json) · [81-Route Live SEO & OG-PNG Audit (`docs/url-check.json`)](docs/url-check.json)

> **Medical Safety Notice**: The synchronized split-glass comparison is an interactive demonstration (`체험용 비교`) that never modifies your saved booking or real hydration log. Always follow your reserved hospital's official instructions first, and never stop or change prescribed medications on your own.

---

## Quick Start — Run Locally & Verify (Zero External Dependencies)

Requires **Python 3.10+** standard library only (`pip install` not needed):

```bash
export GENRANK_API_KEY="your_genrank_api_v2_key"   # Optional: offline Gangnam demo (4 responses) runs if omitted
python server.py                                    # Starts SSR server at http://127.0.0.1:8787
python -m unittest discover -s tests -v             # Runs all 30 unit, safety, regex, SEO & fault-injection tests
python tests/phone_audit.py                         # Runs real headless Chrome across 320/360/375/390/430/1440px
```

---

## GenRank.com API v2 Endpoints & Direct Per-Datum Links

All upstream requests execute exclusively on the server (`api/genrank_client.py`) with `Authorization: Bearer <GENRANK_API_KEY>` (never exposed to browser JS or committed in source). Every hospital, regional discovery, and AI model row links directly inside initial SSR HTML to its exact verified public `GenRank.com` page:

| GenRank.com API v2 Endpoint / Public Link | Caller / Surface | Purpose & Cache / Link Discipline |
|---|---|---|
| `GET /api/v2/runs?language=ko&weeks=4` | `api/genrank_client.py` | Monotonically tracks published weekly snapshots (`week_start`) and prevents out-of-order regression. |
| `GET /api/v2/questions/services-health-checkup--{region}/results?language=ko` | `api/genrank_client.py` | Fetches live checkup center recommendations and responses across 16 Korean regions; validates schema before updating cache and preserves prior valid cache on upstream faults. |
| `https://www.genrank.com/ko-kr/e/{entity_slug}` | `api/last_sip_pages.py` | Named hospital links (`강남세브란스병원 헬스체크업 · GenRank ↗`, `서울대병원 강남센터 · GenRank ↗`) placed inside the first 6KB beside the split-glass stage, prescription header, and comparison list. |
| `https://www.genrank.com/ko-kr/q/services-health-checkup--{region}` | `api/last_sip_pages.py` | Named regional question links adjacent to every discovery card, AI model row, and response audit row. |
| `https://www.genrank.com/ko-kr/c/services-health-checkup/r/{region}` | `api/last_sip_pages.py` | Regional ranking links in the topbar attribution chip, hero stamp, and hospital ledger. |

---

## Split External CSS Architecture & Real-Browser Proof

Instead of inlining monolithic CSS into `<head>`, every SSR page links four focused external stylesheets so `<body>` starts cleanly around character `2,500` and responsive rules are directly inspectable:

- [`static/base.css`](static/base.css) — Editorial Monolith archival cotton palette (`#F6F2EA` paper, `#FCFBF8` sheet, `#181715` print ink at `16.04:1`–`17.31:1` WCAG AAA contrast, `#1F6F7E` mineral teal, `#B83820` vermilion seal, `#1D684A` clinical pine), synchronized Split-Glass layout, and low-brightness amber nightstand overlay (`#141210` / `#E5984B`).
- [`static/phone.css`](static/phone.css) (`media="(max-width: 760px)"`) — Dedicated mobile layout (`320px`, `360px`, `375px`, `390px`, `430px`): slim 42px masthead, zero-intro first screen placing both side-by-side split glasses + tilt CTA above the `360×740` fold, 4-column wrapping time grid, `>= 44px` tap targets, and native `<details class="mobile-excerpt">` evidence preservation.
- [`static/wide.css`](static/wide.css) (`media="(min-width: 761px)"`) — Desktop two-column workspace (`348px` interactive glass stage + prescription sheet) and 3-column clinical discovery grid.
- [`static/print.css`](static/print.css) (`media="print"`) — Clean 1-page refrigerator/bedside paper prescription slip.

| Mobile First-Screen Split-Glass (`360×740`, 2×) | Mobile Synchronized Pour vs Seal (`360×740`, 2×) | Mobile Single Bedside Glass (`360×740`, 2×) |
| :---: | :---: | :---: |
| ![Mobile First-Screen Split-Glass 360x740](docs/screenshots/mobile-360x740-home.png) | ![Mobile Split-Glass Active Pour 360x740](docs/screenshots/mobile-360x740-split-2200.png) | ![Mobile Single Glass 360x740](docs/screenshots/mobile-360x740-glass.png) |

![Desktop Synchronized Split-Glass Workspace 1440x900](docs/screenshots/desktop-1440x900-split-2200.png)

---

## Live Cross-Tabulated Clinical Discoveries (`api/protocol_audit.py`)

Computed dynamically in `audit_nationwide_regions()` directly from same-week `GenRank.com API v2` responses paired with branch-verified 1st-party Korean hospital instructions (`data/hospital_protocols.json`):
- **Scope note**: When `GENRANK_API_KEY` is omitted locally, the offline Gangnam demo evaluates **4 responses** (`seoul-gangnam`, `week_start: 2026-12-27`); in live production across **16 Korean regions** (`week_start: 2026-12-27`, 6 AI models, **96 eligible responses**), `audit_nationwide_regions()` surfaces:
  1. **22:00 Rank-#1 Blindspot (`밤 10시 1순위 추천 사각지대`)**: Counts every confirmed rank-#1 AI recommendation whose official water cutoff is already past by `22:00` (`20:00`–`21:00`) yet whose AI response omitted explicit water-cutoff timing (linking directly to the specific regional `/ko-kr/q/...` and hospital `/ko-kr/e/...` pages).
  2. **The "Half-Guidance" Trap (`30 / 31` · `96.8%` in live 16-region snapshot)**: Even when AI responses mention fasting/preparation, nearly all omit when to stop drinking water.
  3. **Capital vs. Non-Capital Inversion (`+18.8%p` in live 16-region snapshot)**: Seoul/Gyeonggi/Incheon metropolitan regions (`75.9%` complete omission) omitted preparation warnings more frequently than non-capital regions (`57.1%`).

---

## Per-Route Dynamic SEO, Safety & Test Coverage

- **Indexable SSR Routes**: `/`, `/nationwide`, `/m/{model_slug}`, `/r/{region_slug}`, `/e/{region_slug}/{center_slug}`, `/q/services-health-checkup--{region}`, `/evidence/{region_slug}` — each generating a distinct `<title>`, `<meta name="description">`, `<link rel="canonical">`, JSON-LD (`WebApplication` / `Dataset` / `WebPage`), and unique PNG Open Graph card (`/og/glass.png`).
- **Private Utility Routes**: `/calendar/last-sip.ics` (`?stages=1` for D-7/D-3/D-1/D-0 UTC `Z` folded alarms) and `/card` (`noindex, nofollow`, `private, no-store`, HTTP `404` on expired center).
- **Automated Verification**: **`30 / 30`** unit/regression/security/AST tests (`tests/test_last_sip.py`, including Hangul compound-noun water regex guards for `"건물 개방"` / `"음식물"` / `"약물"`) + **`tests/phone_audit.py`** real-Chrome 6-viewport E2E audit (`0px` overflow, `0` console errors, `storageUnchanged: true` isolation, permission-denial resilience, `prefers-reduced-motion`).
