# GenRank Radar — Cross-LLM Visibility Divergence & Citation Telemetry

**Languages**: **English** | [한국어](README.ko.md) | [简体中文](README.zh-CN.md) | [日本語](README.ja.md)

**GenRank Radar** is a zero-dependency telemetry web application built specifically for the **GenRank.com 2027 Development Contest**. Every core module depends strictly on GenRank.com's weekly multi-LLM measurement architecture — cross-platform visibility scores (`ChatGPT`, `Claude`, `Gemini`, `Naver AI Briefing`), 95% confidence intervals, week-over-week rank series, and citation source attribution — so the application derives its analytical value directly from GenRank.com data.

---

## Core Implemented Features

1. **01 // Cross-LLM Visibility Divergence Matrix**
   - Plots visibility scores and exact **95% confidence-interval whiskers** across all 4 AI platforms in a Tufte inline SVG dot-whisker chart.
   - Flags brands whose highest-ranked and lowest-ranked AI platforms have **statistically non-overlapping 95% confidence intervals** ($\text{CI}_{\text{low}}(\max) > \text{CI}_{\text{high}}(\min)$).
2. **02 // Weekly Rank Shock & Momentum Detector (SNR)**
   - Compares each brand's Week-over-Week score change ($\Delta s$) against the combined 95% CI noise floor ($\sqrt{\text{hw}_t^2 + \text{hw}_{t-1}^2}$).
   - Separates statistically significant **`BREAKOUT`** and **`SHOCK_DROP`** events from **`WITHIN_CI_NOISE`** weekly sampling variance, accompanied by a 6-week CI-band trajectory chart.
3. **03 // Citation Source Dependency Graph**
   - Renders a bipartite SVG attribution flow graph from web domains to AI platforms and computes each category's and brand's **Herfindahl-Hirschman Index (`HHI`)** to surface single-source dependency risk (`LOW` / `ELEVATED` / `CRITICAL`).
4. **04 // Brand vs Category Benchmark Card Exporter & `⌘K` Command Palette**
   - Compares any brand against category median, P75, and leader across all 4 LLMs with one-click **Copy Markdown**, **Download `.md`**, and UTF-8 BOM **Download `.csv`**.
   - Includes a keyboard-first `⌘K` (`Ctrl+K`) command palette, dual-polarity Light/Dark UI (`ATELIER SILICON`), full operational states (`LIVE/DEMO`, `LOADING`, `EMPTY`, `ERROR`), and a live **API Connection & Schema Inspector** drawer.

---

## Quick Start (Zero External Dependencies)

Requires **Python 3.10+** (standard library only — zero `pip install` needed).

```bash
cd contests/genrank2027/app
python server.py
```

Open `http://127.0.0.1:8787` in your browser.

### Connecting a Live `GENRANK_API_KEY`

1. Register for the contest at `https://www.genrank.com/ko-kr/contest` to upgrade your quota from `100` to `1,000 req/day`.
2. Export your API key via environment variable (never hardcode keys in source files):
   ```powershell
   $env:GENRANK_API_KEY = "your-live-key"
   python server.py
   ```
3. Open **API INSPECTOR** in the top bar to test live `https://www.genrank.com/api/v2` calls and inspect response keys.
4. If the logged-in GenRank v2 dashboard uses different path names or response keys, update only [`config/endpoints.json`](config/endpoints.json) — no frontend rewrite is required.

> **Transparency Notice**: When `GENRANK_API_KEY` is not set, GenRank Radar explicitly displays **`DEMO SNAPSHOT — LIVE API KEY 미연결`** across the top bar, provenance banner, and all exported reports so offline preview data is never mistaken for live API output.

---

## Static Hosting Support

`static/` can also be deployed directly to Cloudflare Pages, Vercel, or GitHub Pages. When no Python backend proxy is detected, the UI transparently switches to offline snapshot preview mode with client-side Markdown/CSV export.

---

## Verification & Automated Tests

```bash
cd contests/genrank2027/app
python -m unittest discover -s tests -v
```

Tests verify CI non-overlap math, WoW SNR shock classification, HHI citation risk, Markdown/CSV exporters, SSRF host allowlisting (`genrank.com` only), live HTTP server E2E endpoints, and security/compliance hygiene.
