# Mobile & Desktop Viewport Verification (`docs/device.md`)

> **v7 Synchronized Split-Glass ("한 모금, 두 개의 결과") & Split-CSS Responsive Architecture** verified automatically via **`python tests/phone_audit.py --save-screenshots --json-out docs/phone-audit.json`** (zero-dependency stdlib Chrome DevTools Protocol harness running real headless Google Chrome `--headless=new` across **6 viewports**: `320×568`, `360×740`, `375×812`, `390×844`, `430×932`, `1440×900`) on `/` and `/nationwide`.
>
> All responsive rules live in dedicated external stylesheets linked directly in `<head>` (zero large inline `<style>`): [`static/base.css`](../static/base.css), [`static/phone.css`](../static/phone.css) (`max-width: 760px` + `345px` SE guard), [`static/wide.css`](../static/wide.css) (`min-width: 761px`), and [`static/print.css`](../static/print.css) (`@media print`).

## 1. v7 Captures (First-Screen Split-Glass, Active Pour/Seal, Single Glass & Nightstand Mode)

| Mobile First-Screen Split-Glass (`360×740`, 2×) | Mobile Synchronized Pour vs Seal (`360×740`, 2×) | Mobile Single Bedside Glass (`360×740`, 2×) | Mobile Amber Nightstand (`360×740`, 2×) |
| :---: | :---: | :---: | :---: |
| ![Mobile First-Screen Split-Glass 360x740](screenshots/mobile-360x740-home.png) | ![Mobile Split-Glass Active Pour 360x740](screenshots/mobile-360x740-split-2200.png) | ![Mobile Single Glass 360x740](screenshots/mobile-360x740-glass.png) | ![Mobile Amber Nightstand 360x740](screenshots/mobile-360x740-bedside-night.png) |

| Desktop First-Screen Split-Glass (`1440×900`, 1×) | Desktop Synchronized Pour vs Seal (`1440×900`, 1×) |
| :---: | :---: |
| ![Desktop Split-Glass 1440x900](screenshots/desktop-1440x900-home.png) | ![Desktop Active Pour 1440x900](screenshots/desktop-1440x900-split-2200.png) |

---

## 2. Automated Real-Chrome DOM Measurements (`docs/phone-audit.json`)

Measured programmatically via `tests/phone_audit.py` (`0` console errors, `0` uncaught exceptions, `prefers-reduced-motion: reduce` verified, WCAG AAA ink contrast **`16.04:1`** on `#F6F2EA` paper and **`17.31:1`** on `#FCFBF8` sheet):

| Route | Viewport | DPR | `scrollWidth` vs `innerWidth` | Horizontal Overflow | Split-Glass Side-by-Side | Primary CTA Above Fold | Tap Targets `>= 44px` | Console Errors |
|---|---|---:|---|---:|---|---|---:|---:|
| `/` | `320×568` (SE) | 2× | `320 <= 320` | **`0 px`** | **YES (`0px` overflow)** | Mode tabs `y=247px` | **100% (`60/60 >= 44px`)** | **`0`** |
| `/` | `360×740` (Android) | 2× | `360 <= 360` | **`0 px`** | **YES (`0px` overflow)** | **Glasses + Tilt CTA `y=618px <= 740px`** | **100% (`60/60 >= 44px`)** | **`0`** |
| `/` | `375×812` (iPhone) | 2× | `375 <= 375` | **`0 px`** | **YES (`0px` overflow)** | **Glasses + Tilt CTA `y=603px <= 812px`** | **100% (`60/60 >= 44px`)** | **`0`** |
| `/` | `390×844` (iPhone) | 2× | `390 <= 390` | **`0 px`** | **YES (`0px` overflow)** | **Glasses + Tilt CTA `y=582px <= 844px`** | **100% (`60/60 >= 44px`)** | **`0`** |
| `/` | `430×932` (Plus) | 2× | `430 <= 430` | **`0 px`** | **YES (`0px` overflow)** | **Glasses + Tilt CTA `y=568px <= 932px`** | **100% (`60/60 >= 44px`)** | **`0`** |
| `/` | `1440×900` (Desktop) | 1× | `1425 <= 1440` | **`0 px`** | **YES (`0px` overflow)** | **Glasses + Tilt CTA `y=628px`** | **100% (`60/60 >= 44px`)** | **`0`** |
| `/nationwide` | `320×568`..`1440×900` | 1–2× | Exact fit | **`0 px`** | N/A | Full audit table | **100% (`min 44px`)** | **`0`** |

---

## 3. Automated E2E Invariants Verified in Real Chrome (`tests/phone_audit.py`)

1. **Synchronized Split-Glass Isolation (`split_320x568`, `split_360x740`, `split_1440x900`)**: Clicking `#split-tilt-btn` simultaneously seals the left early-cutoff cup (`강남세브란스병원 헬스체크업 · 오후 9:00` → `기울임 차단 · 0mL (1시간 전 마감)`) while pouring `-25mL` from the right later-cutoff cup (`서울대병원 강남센터 · 당일 오전 1:00` → `한 모금 허용 · 남은 9모금 (225mL)`) with `storageUnchanged: true` (never mutates saved bookings or real hydration logs).
2. **Dynamic Per-Hospital GenRank Links**: Switching hospital chips updates both `#hero-entity-genrank-link` and `#glass-entity-genrank-link` directly to the selected center's exact `https://www.genrank.com/ko-kr/e/{slug}` page.
3. **Sensor Permission-Denial & Muted Resilience**: Rejecting `DeviceOrientationEvent.requestPermission()` falls back cleanly to `"센서 권한 거부 (버튼 체험)"` with `0` console errors; visual pour/seal states communicate identically when muted.
4. **Low-Brightness Warm-Amber Nightstand Overlay (`#141210` / `#E5984B`)**: Opens via `#bedside-mode-btn`, closes cleanly via button or `Esc`, and keeps live 1-second cutoff state synchronized with the single SVG glass.
