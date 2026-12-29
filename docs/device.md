# Mobile & Desktop Viewport Verification (`docs/device.md`)

> v5 Editorial Paper Redesign verified directly against **live production** (`https://genrank-radar.onrender.com`, all 16 Korean regions, 6 AI models, 96 live eligible responses, zero demo banner) via headless Google Chrome (`--headless=new`, Chrome DevTools Protocol `Emulation.setDeviceMetricsOverride`) across 5 mobile and desktop viewports (`320×568`, `360×740`, `390×844`, `430×932`, `1440×900`) on `/` and `/nationwide`, plus an 81-route live SEO/OG-PNG byte audit (`docs/url-check.json`, `248` sitemap URLs).

## 1. v5 Editorial Prescription Visual Proof Captures

| Mobile Prescription Home (`360×740`, 2x DPR) | Mobile Tactile Ink Glass (`360×740`, 2x DPR) | Mobile Prescription & Actions (`360×740`, 2x DPR) |
| :---: | :---: | :---: |
| ![Mobile Home 360x740](screenshots/mobile-360x740-home.png) | ![Mobile Glass 360x740](screenshots/mobile-360x740-glass.png) | ![Mobile Return Pass 360x740](screenshots/mobile-360x740-return-pass.png) |

| Mobile Nationwide Audit (`390×844`, 2x DPR) | Desktop Prescription Workspace (`1440×900`, 1x) | Desktop Nationwide Audit (`1440×900`, 1x) |
| :---: | :---: | :---: |
| ![Mobile Nationwide 390x844](screenshots/mobile-390x844-nationwide.png) | ![Desktop Home 1440x900](screenshots/desktop-1440x900-home.png) | ![Desktop Nationwide 1440x900](screenshots/desktop-1440x900-nationwide.png) |

---

## 2. Automated Real-Browser DOM Measurements (Chrome CDP)

All metrics below were collected directly via CDP `Runtime.evaluate` inside headless Chrome (`0` runtime exceptions, `0` console errors):

| Route | Viewport | DPR | `scrollWidth` vs `innerWidth` | Horizontal Overflow | `word-break` | Tabular Numerals | Interactive Tap Targets `>= 44px` | Console Errors |
|---|---|---:|---|---:|---|---|---:|---:|
| `/` | `320×568` (SE) | 2× | `320 <= 320` | **`0 px`** | `keep-all` | `lining-nums tabular-nums` | **`43 / 43`** (`min 44 px`) | **`0`** |
| `/` | `360×740` (Android) | 2× | `360 <= 360` | **`0 px`** | `keep-all` | `lining-nums tabular-nums` | **`43 / 43`** (`min 44 px`) | **`0`** |
| `/` | `390×844` (iPhone) | 2× | `390 <= 390` | **`0 px`** | `keep-all` | `lining-nums tabular-nums` | **`43 / 43`** (`min 44 px`) | **`0`** |
| `/` | `430×932` (Plus/Max) | 2× | `430 <= 430` | **`0 px`** | `keep-all` | `lining-nums tabular-nums` | **`43 / 43`** (`min 44 px`) | **`0`** |
| `/` | `1440×900` (Desktop) | 1× | `1440 <= 1440` | **`0 px`** | `keep-all` | `lining-nums tabular-nums` | **`43 / 43`** (`min 44 px`) | **`0`** |
| `/nationwide` | `390×844` (Mobile) | 2× | `390 <= 390` | **`0 px`** | `keep-all` | `lining-nums tabular-nums` | **All `>= 44 px`** | **`0`** |
| `/nationwide` | `1440×900` (Desktop) | 1× | `1440 <= 1440` | **`0 px`** | `keep-all` | `lining-nums tabular-nums` | **All `>= 44 px`** | **`0`** |

---

## 3. Automated Interactive E2E Audit (`390×844` Mobile)

Verified programmatically in headless Chrome with `0` runtime errors:

1. **Saved Checkup Return Pass (`#save-pass-btn` → `#saved-pass-bar`)**:
   - Clicking `내 검진표로 저장` persisted the appointment to `localStorage` and updated `#saved-pass-title` to `내 검진표 저장됨 · D-1 · KMI 한국의학연구소 강남검진센터 (2026-12-31 오전 9:00)` with live checklist counter (`0/4`–`4/4`) and opt-in browser reminder trigger (`#notify-cutoff-btn`).
2. **Tactile Sip Simulator (`#sip-btn`)**:
   - Clicking `한 모금 마셔보기 (-25mL)` updated `#sip-counter` to `250mL 잔 기준 · 남은 체험 9모금 (225mL)` and smoothly drained `#glass-water-fill` using flat mineral-teal ink (`#257684`, zero blue gradients).
3. **AI Red-Pen Clinical Audit (`#ai-model-bar .model-pill`)**:
   - Clicking `Claude Haiku 5.5` updated `#xray-model-title` to `Claude Haiku 5.5 실제 응답 붉은펜 검수` with cleaned readable Korean text (`hasRawMd: false`, zero `**` markdown tokens) and shifted the glass cutoff without overwriting the user's saved booking.
4. **Instant Hospital Search (`#hospital-search-input`)**:
   - Typing `서울대` filtered `#hospital-comparison-list` cleanly to `1` matching center in real time.

---

## 4. v5 Editorial Monolith Design System & Contrast Rules

Designed as an authentic **Korean university hospital pre-checkup prescription sheet** (zero dark-slate glass boxes, zero blue gradients, zero uniform KPI bento grids):

| Token | Value | Role | Readability / Design Discipline |
|---|---|---|---|
| `--paper` | `#F6F2EA` | Primary archival cotton canvas | Warm paper base eliminating pure `#FFFFFF` glare |
| `--sheet` | `#FCFBF8` | Printed prescription slip | Clean typographic hierarchy framed by `1px–3px` `#181715` print rules |
| `--ink` | `#181715` | Primary ink & headings | `> 15:1` WCAG AAA contrast against `--paper` / `--sheet` |
| `--ink-2` | `#49453E` | Secondary body copy | `> 8.5:1` WCAG AAA contrast |
| `--water` | `#1F6F7E` | Flat mineral-teal water fill | Crisp liquid signal with zero gradient blur |
| `--amber` | `#B83820` | Vermilion cutoff & red-pen audit | Strictly reserved for cutoff boundaries, omissions, and medical warnings |
| `--pine` | `#1D684A` | Verified official protocol badge | High-contrast clinical confirmation ink |

- **Zero Hidden Mobile Evidence**: On viewports `<= 780px`, `.audit-table` preserves every AI model's matched evidence sentence via native `<details class="mobile-excerpt">` rows and wraps tables inside `.table-scroll` (`overflow-x: auto`).
- **Complete Operational States**: Automated unit tests (`26/26` PASS in `tests/test_last_sip.py`) cover Live (`200`), Offline Demo (`200`), Stale Cache Fallback (`200`), Empty Week (`200`), Upstream Fault (`503`), Invalid Params (`400`), and Missing/Expired Center (`404`).
