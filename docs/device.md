# Mobile & Desktop Viewport Verification (`docs/device.md`)

> Verified directly against live production (`https://genrank-radar.onrender.com`, commit `454dc9a`, live GenRank API v2 week `2026-12-27`, all `16` Korean regions, `96` eligible responses, zero offline demo banner) with real headless Google Chrome (`--headless=new`, Chrome DevTools Protocol) across 5 mobile and desktop viewports (`320×568`, `360×740`, `390×844`, `430×932`, `1440×900`) on `/` and `/nationwide`.

## 1. Live Production Visual Proof Captures

| Mobile Home (`360×740`, 2x DPR) | Mobile Tactile Water Glass (`360×740`, 2x DPR) | Mobile 4-Stage Return Pass (`360×740`, 2x DPR) |
| :---: | :---: | :---: |
| ![Mobile Home 360x740](screenshots/mobile-360x740-home.png) | ![Mobile Glass 360x740](screenshots/mobile-360x740-glass.png) | ![Mobile Return Pass 360x740](screenshots/mobile-360x740-return-pass.png) |

| Mobile Nationwide 16-Region Audit (`390×844`, 2x DPR) | Desktop Nightstand Workspace (`1440×900`, Live) | Desktop Nationwide 16-Region Audit (`1440×900`, Live) |
| :---: | :---: | :---: |
| ![Mobile Nationwide 390x844](screenshots/mobile-390x844-nationwide.png) | ![Desktop Home 1440x900](screenshots/desktop-1440x900-home.png) | ![Desktop Nationwide 1440x900](screenshots/desktop-1440x900-nationwide.png) |

---

## 2. Automated Real-Browser DOM Measurements (Live Production)

All metrics below were collected directly via CDP `Runtime.evaluate` inside headless Chrome against live `https://genrank-radar.onrender.com` (`demoBannerHidden: true`, zero console errors, zero uncaught exceptions):

| Route | Viewport | DPR | `scrollWidth` vs `innerWidth` | Horizontal Overflow | `body` Font Size | `h1` Font Size | `word-break` | Tabular Numerals | Interactive Tap Targets `>= 44px` | Console Errors |
|---|---|---:|---|---:|---:|---:|---|---|---:|---:|
| `/` | `320×568` (SE) | 2× | `320 <= 320` | **`0 px`** | `16.0 px` | `22.4 px` | `keep-all` | `lining-nums tabular-nums` | **`54 / 54`** (`min 44 px`) | **`0`** |
| `/` | `360×740` (Android) | 2× | `360 <= 360` | **`0 px`** | `16.0 px` | `22.4 px` | `keep-all` | `lining-nums tabular-nums` | **`54 / 54`** (`min 44 px`) | **`0`** |
| `/` | `390×844` (iPhone) | 2× | `390 <= 390` | **`0 px`** | `16.0 px` | `22.4 px` | `keep-all` | `lining-nums tabular-nums` | **`54 / 54`** (`min 44 px`) | **`0`** |
| `/` | `430×932` (Plus/Max) | 2× | `430 <= 430` | **`0 px`** | `16.0 px` | `23.7 px` | `keep-all` | `lining-nums tabular-nums` | **`54 / 54`** (`min 44 px`) | **`0`** |
| `/` | `1440×900` (Desktop) | 1× | `1440 <= 1440` | **`0 px`** | `16.0 px` | `33.9 px` | `keep-all` | `lining-nums tabular-nums` | **`54 / 54`** (`min 44 px`) | **`0`** |
| `/nationwide` | `390×844` (Mobile) | 2× | `390 <= 390` | **`0 px`** | `16.0 px` | `22.4 px` | `keep-all` | `lining-nums tabular-nums` | **All `>= 44 px`** | **`0`** |
| `/nationwide` | `1440×900` (Desktop) | 1× | `1440 <= 1440` | **`0 px`** | `16.0 px` | `33.9 px` | `keep-all` | `lining-nums tabular-nums` | **All `>= 44 px`** | **`0`** |

---

## 3. Live Interactive & Sensory Behavior Audit (Headless Chrome)

Verified programmatically at `390×844` mobile emulation with `0` runtime errors:

1. **AI-Model Water Split Switching (`#ai-model-bar .model-pill`)**:
   - Clicking from `GPT-6 Luna` (`KMI 한국의학연구소 강남검진센터`, `20:00`) to `Claude Haiku 5.5` (`서울대학교병원 헬스케어시스템 강남센터`, `01:00`) instantaneously updated `#active-center-name`, switched `#xray-model-title` to `Claude Haiku 5.5 실제 응답 엑스레이`, and lifted `#glass-water-fill` height from `25.3 px` to `88.7 px` (without overwriting the user's saved hospital booking).
2. **Tactile Sip Simulator (`#sip-btn`)**:
   - Clicking `한 모금 마셔보기 (-25mL)` drained `#glass-water-fill` smoothly from `88.7 px` to `79.8 px`, animated the curved SVG meniscus wave (`#glass-wave-path`), and updated `#sip-counter` to `250mL 잔 기준 · 남은 체험 9모금 (225mL)`.
3. **4-Stage Return Pass & Colonoscopy Safety (`[data-prep-profile="colon"]`)**:
   - Selecting `대장내시경 포함` highlighted the `D-3 · 3일 전` low-residue diet card with `.is-priority` (`2px` amber inset top rule), switched the glass/card/calendar to conditional colonoscopy guidance (omitting regular checkup cutoffs), disabled the sip simulator, and propagated `&prep=colon` to `.ics` and `/card`.
4. **Device Motion & Accessibility Safety**:
   - `DeviceOrientationEvent` tilt sloshing activates only on explicit user button gesture (`#tilt-toggle-btn`, handling iOS `requestPermission()` gracefully) and desktop pointer drag tilts horizontally without scroll hijack (`touch-action: none` scoped exclusively to `#glass-touch-zone`).
   - Web Audio API water-droplet / cutoff feedback defaults to **off** (`aria-pressed="false"`) and requires explicit opt-in (`#sound-toggle-btn`).
   - `@media (prefers-reduced-motion: reduce)` disables all CSS transitions and stops the `requestAnimationFrame` wave loop cleanly.

---

## 4. Nightstand Design System, Color Contrast & Mobile-First Rules

Built specifically for **8 PM the night before a health checkup** (low-glare nocturnal bedroom lighting, anxious patient or adult child checking on a phone):

| Token | Value | Role | Readability / Design Discipline |
|---|---|---|---|
| `--night` | `#0D131A` | Primary nocturnal canvas | Zero pure `#000000` halation; calm dark slate for bedtime viewing |
| `--surface` | `#141D27` | Elevated workspace well | Monotonic luminance step (`+4% L`) separated by `1px` `--rule` hairlines (`#243344`) |
| `--well` | `#1A2532` | Recessed quote / pill surface | Distinct structural nesting without heavy drop shadows or glowing gradients |
| `--ink` | `#EBF0F5` | Primary body & clock ink | High contrast (`> 14:1` WCAG AAA against `--night`, zero `#FFFFFF` glare) |
| `--ink-2` | `#A6B6C6` | Secondary descriptions | `> 7.5:1` WCAG AAA contrast against `--surface` |
| `--water` | `#4AB3C8` | Active drinkable water signal | Clear liquid cue; dark text (`#0D131A`) on primary CTA buttons (`> 7.5:1`) |
| `--amber` | `#E39A3C` | Cutoff threshold & medical alert | Strictly reserved for cutoff boundaries, spread highlights, and safety notice |

- **Typography**: `Noto Serif KR` display headings paired with `Pretendard Variable` / `Noto Sans KR` UI copy, `word-break: keep-all` across all Korean prose and tables, and `font-variant-numeric: tabular-nums lining-nums` so live countdown digits never jitter horizontally.
- **Zero Hidden Mobile Evidence**: On viewports `<= 780px`, `.audit-table` preserves every AI model's matched evidence sentence via native `<details class="mobile-excerpt">` rows and wraps multi-column nationwide tables inside `.table-scroll` (`overflow-x: auto`) so zero evidence is ever hidden or clipped on mobile.
- **Complete Operational States**: Explicit UI states verified by automated tests (`tests/test_last_sip.py`) for Live (`200`), Offline Demo (`200` with explicit warning banner), Stale Cache Fallback (`200` with stale timestamp banner), Empty Week (`200` with zero-state recovery), Upstream Fault (`503` with diagnostic cause and reload button), Invalid Params (`400`), and Missing/Expired Center (`404`, never silently swapping another hospital).
