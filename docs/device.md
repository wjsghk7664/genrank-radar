# Mobile & Desktop Viewport Verification (`docs/device.md`)

> v6 Bedside Nightstand Clock & Printable Hospital Prescription Redesign verified directly against **live production** (`https://genrank-radar.onrender.com`, all 16 Korean regions, 6 AI models, 96 live eligible responses, zero demo banner) via headless Google Chrome (`--headless=new`, Chrome DevTools Protocol `Emulation.setDeviceMetricsOverride`) across 5 mobile and desktop viewports (`320×568`, `360×740`, `390×844`, `430×932`, `1440×900`) on `/` and `/nationwide` (`0` console errors, `0px` horizontal overflow, `47/47` tap targets `>= 44px`, live countdown timer visible above the `360×740` mobile fold at `y = 559px`), plus an **81-route live SEO & unique OG-PNG byte audit** (`docs/url-check.json`, `248` sitemap URLs).

## 1. v6 Bedside Paper Prescription & Nightstand Mode Captures

| Mobile Prescription Home (`360×740`, 2x DPR) | Mobile Glass & Hydration Log (`360×740`, 2x DPR) | Mobile Bedside Nightstand Mode (`360×740`, 2x DPR) |
| :---: | :---: | :---: |
| ![Mobile Home 360x740](screenshots/mobile-360x740-home.png) | ![Mobile Glass 360x740](screenshots/mobile-360x740-glass.png) | ![Mobile Bedside Nightstand Mode 360x740](screenshots/mobile-360x740-bedside-night.png) |

| Mobile Nationwide Audit (`390×844`, 2x DPR) | Desktop Prescription Workspace (`1440×900`, 1x) | Desktop Nationwide Clinical Discoveries (`1440×900`, 1x) |
| :---: | :---: | :---: |
| ![Mobile Nationwide 390x844](screenshots/mobile-390x844-nationwide.png) | ![Desktop Home 1440x900](screenshots/desktop-1440x900-home.png) | ![Desktop Nationwide 1440x900](screenshots/desktop-1440x900-nationwide.png) |

---

## 2. Automated Real-Browser DOM Measurements (Chrome CDP)

All metrics below were collected directly via CDP `Runtime.evaluate` inside headless Chrome (`0` runtime exceptions, `0` console errors):

| Route | Viewport | DPR | `scrollWidth` vs `innerWidth` | Horizontal Overflow | `word-break` | Tabular Numerals | Interactive Tap Targets `>= 44px` | Console Errors |
|---|---|---:|---|---:|---|---|---:|---:|
| `/` | `320×568` (SE) | 2× | `320 <= 320` | **`0 px`** | `keep-all` | `lining-nums tabular-nums` | **`47 / 47`** (`min 44 px`) | **`0`** |
| `/` | `360×740` (Android) | 2× | `360 <= 360` | **`0 px`** | `keep-all` | `lining-nums tabular-nums` | **`47 / 47`** (`min 44 px`) | **`0`** |
| `/` | `390×844` (iPhone) | 2× | `390 <= 390` | **`0 px`** | `keep-all` | `lining-nums tabular-nums` | **`47 / 47`** (`min 44 px`) | **`0`** |
| `/` | `430×932` (Plus/Max) | 2× | `430 <= 430` | **`0 px`** | `keep-all` | `lining-nums tabular-nums` | **`47 / 47`** (`min 44 px`) | **`0`** |
| `/` | `1440×900` (Desktop) | 1× | `1440 <= 1440` | **`0 px`** | `keep-all` | `lining-nums tabular-nums` | **`47 / 47`** (`min 44 px`) | **`0`** |
| `/nationwide` | `390×844` (Mobile) | 2× | `390 <= 390` | **`0 px`** | `keep-all` | `lining-nums tabular-nums` | **100% (`min 44 px`)** | **`0`** |
| `/nationwide` | `1440×900` (Desktop) | 1× | `1440 <= 1440` | **`0 px`** | `keep-all` | `lining-nums tabular-nums` | **100% (`min 44 px`)** | **`0`** |

---

## 3. Automated Interactive E2E Audit (`360×740` Mobile)

Verified programmatically in headless Chrome with `0` runtime errors:

1. **Live 1-Second Bedside Countdown (`#live-bedside-timer`)**: Ticks live `HH:MM:SS` to official KST cutoff and switches to crimson lock badge once cutoff passes.
2. **Warm-Amber Bedside Nightstand Guard Mode (`#bedside-mode-btn` → `#bedside-overlay`)**: Opens fullscreen zero-blue-light nightstand overlay (`#141210` + `#E5984B`) with giant hospital name, countdown, draining horizon bar, `+150mL` cup logger, and `Esc` close.
3. **Per-Appointment Water Intake Log (`#log-cup-btn` → `#hydration-log-status` & `#saved-pass-summary`)**: Persists real cups/mL per `(region, center, examDate)` in `localStorage` and locks automatically after cutoff.
4. **Parents' Large-Print Pharmacy Envelope PNG (`#large-print-toggle` + `#download-card-png-btn`) & `@media print` 1-Page Refrigerator Slip (`#print-slip-btn`)**: Generates `1080×1350` high-contrast prescription PNG or crisp perforated print sheet.

---

## 4. Editorial Paper & Nightstand Design Tokens

| Token | Value | Role | Readability / Design Discipline |
|---|---|---|---|
| `--paper` | `#F6F2EA` | Primary archival cotton canvas | Warm paper base eliminating pure `#FFFFFF` glare |
| `--sheet` | `#FCFBF8` | Printed prescription slip | Clean typographic hierarchy framed by `1px–3px` `#181715` print rules |
| `--ink` | `#181715` | Primary ink & headings | `> 15:1` WCAG AAA contrast against `--paper` / `--sheet` |
| `--water` | `#1F6F7E` | Flat mineral-teal water fill | Crisp liquid signal with zero gradient blur |
| `--amber` | `#B83820` | Vermilion cutoff & warning stamp | Strictly reserved for cutoff boundaries, omissions, and medical warnings |
| `--pine` | `#1D684A` | Verified official protocol badge | High-contrast clinical confirmation ink |
| Nightstand | `#141210` / `#E5984B` | Zero-blue-light bedside overlay | Preserves night vision during midnight wake-ups |
