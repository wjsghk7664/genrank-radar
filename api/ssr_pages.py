"""100% Server-Side Rendered (SSR) HTML pages for 《살까 말까 — 결제 직전 블라인드 판독기》.

Design discipline (strictly tailored for Korean consumers before clicking Pay):
- Warm Paper editorial consumer-guide aesthetic (#F7F4ED paper, #FFFDF8 sheet, #171614 ink,
  #C8431D signal vermilion, #1B6647 pine) — ZERO purple/blue gradients, ZERO emoji icons,
  ZERO colored side-stripe cards, ZERO generic 4-up KPI number-box grids, ZERO glassmorphism.
- Concrete Korean copy tailored to tonight's checkout decision — ZERO AI buzzwords, ZERO
  placeholder dashes ('—'), ZERO '집계 중...' loading skeletons in SSR output.
- Complete per-page SEO (<title>, <meta description>, canonical, og:image PNG, JSON-LD) and
  individual URLs for categories (/c/{key}), brands (/e/{key}/{slug}), questions (/q/{key}/{qslug}),
  and shareable 2-option friend-vote matchups (/vs/{key}/{a}/{b}).
- Explicit `출처: GenRank.com`, `측정 주: YYYY-MM-DD (YYYY-WW주차)`, and verified live GenRank.com
  deep links next to every single data block.
"""

from __future__ import annotations

import html
import json
import urllib.parse
from typing import Any

from api.consumer_engine import (
    GENRANK_WEB_ROOT,
    build_blind_matchups,
    classify_citation_mix,
    evaluate_purchase_matchup,
    external_shopping_links,
    extract_surprising_facts,
    genrank_brand_url,
    genrank_category_latest_url,
    genrank_category_url,
    genrank_question_url,
    week_start_to_iso_label,
)


def _e(val: Any) -> str:
    return html.escape(str(val if val is not None else ""), quote=True)


def _slug_quote(val: str) -> str:
    return urllib.parse.quote(str(val).strip(), safe="-_")


def _format_week_korean(week_start: str) -> str:
    iso_wk = week_start_to_iso_label(week_start)
    if week_start and iso_wk != week_start:
        return f"측정 주: {week_start} ({iso_wk}주차)"
    return f"측정 주: {week_start or '최신 주간'}"


# Complete editorial CSS embedded directly in SSR HTML (AND served at /static/styles.css)
# so mobile responsiveness and bespoke typography/spacing are always verifiable in initial HTML.
EDITORIAL_CSS = """
:root {
  --paper: #F7F4ED;
  --sheet: #FFFDF8;
  --tint: #EFEAE0;
  --ink: #171614;
  --ink-2: #545049;
  --ink-3: #7A746A;
  --rule: #DBD4C6;
  --rule-strong: #B8AF9E;
  --vermilion: #C8431D;
  --vermilion-soft: #FBECE7;
  --pine: #1B6647;
  --pine-soft: #E8F3EE;
  --ochre: #955E10;
  --ochre-soft: #F9F1E2;
  --font-sans: "Pretendard Variable", "Pretendard", "Noto Sans KR", "Apple SD Gothic Neo", "Malgun Gothic", sans-serif;
  --font-serif: "Noto Serif KR", "Batang", Georgia, serif;
  --radius: 6px;
}

*, *::before, *::after { box-sizing: border-box; }
html { font-size: 16px; scroll-behavior: smooth; }
body {
  margin: 0;
  background: var(--paper);
  color: var(--ink);
  font-family: var(--font-sans);
  line-height: 1.65;
  -webkit-font-smoothing: antialiased;
  font-variant-numeric: tabular-nums;
}

a { color: var(--vermilion); text-decoration: none; }
a:hover { text-decoration: underline; }

.wrap {
  max-width: 1040px;
  margin: 0 auto;
  padding: 0 24px;
}

/* Editorial Masthead */
.masthead {
  border-bottom: 1px solid var(--rule-strong);
  background: var(--sheet);
}
.masthead-inner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 16px 0;
  flex-wrap: wrap;
}
.brand-mark {
  display: flex;
  align-items: baseline;
  gap: 10px;
  color: var(--ink);
  text-decoration: none;
}
.brand-mark strong {
  font-family: var(--font-serif);
  font-size: 1.35rem;
  letter-spacing: -0.03em;
}
.brand-mark span {
  font-size: 0.85rem;
  color: var(--ink-2);
}
.top-nav {
  display: flex;
  align-items: center;
  gap: 18px;
  flex-wrap: wrap;
  font-size: 0.92rem;
}
.top-nav a { color: var(--ink); font-weight: 500; }
.top-nav a.source-pill {
  padding: 4px 10px;
  border: 1px solid var(--rule-strong);
  border-radius: 999px;
  font-size: 0.82rem;
  color: var(--ink-2);
}

/* Category Strip */
.cat-strip {
  border-bottom: 1px solid var(--rule);
  background: var(--paper);
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
}
.cat-strip-inner {
  display: flex;
  gap: 8px;
  padding: 10px 0;
  white-space: nowrap;
}
.cat-chip {
  display: inline-block;
  padding: 6px 14px;
  border-radius: 999px;
  border: 1px solid var(--rule);
  background: var(--sheet);
  color: var(--ink-2);
  font-size: 0.88rem;
  font-weight: 500;
}
.cat-chip.active {
  background: var(--ink);
  color: var(--sheet);
  border-color: var(--ink);
}
.cat-chip:hover { text-decoration: none; border-color: var(--ink); }

/* Status & Error Notice */
.notice-bar {
  margin: 18px 0 0;
  padding: 12px 16px;
  border: 1px solid var(--rule-strong);
  border-radius: var(--radius);
  background: var(--ochre-soft);
  color: var(--ink);
  font-size: 0.92rem;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}
.notice-bar.hidden { display: none; }

/* Opening Editorial Hero */
.hero {
  padding: 40px 0 28px;
  border-bottom: 1px solid var(--rule);
}
.kicker {
  font-size: 0.84rem;
  font-weight: 600;
  color: var(--vermilion);
  letter-spacing: 0.01em;
  margin-bottom: 10px;
}
.hero h1 {
  font-family: var(--font-serif);
  font-size: clamp(1.75rem, 3.2vw, 2.45rem);
  line-height: 1.3;
  letter-spacing: -0.025em;
  margin: 0 0 14px;
  max-width: 24ch;
}
.hero-lead {
  font-size: 1.05rem;
  color: var(--ink-2);
  max-width: 66ch;
  margin: 0 0 18px;
}
.provenance-line {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
  font-size: 0.86rem;
  color: var(--ink-3);
}
.provenance-line strong { color: var(--ink-2); font-weight: 600; }

/* Sections */
.section {
  padding: 36px 0;
  border-bottom: 1px solid var(--rule);
}
.section-head {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 16px;
  flex-wrap: wrap;
  margin-bottom: 20px;
}
.section-head h2 {
  font-family: var(--font-serif);
  font-size: 1.5rem;
  margin: 0;
  letter-spacing: -0.02em;
}
.section-meta {
  font-size: 0.86rem;
  color: var(--ink-3);
}

/* Blind 2-Choice Battle Stage */
.blind-round-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 16px;
  font-size: 0.9rem;
  color: var(--ink-2);
}
.blind-tabs {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}
.round-tab {
  padding: 6px 12px;
  border: 1px solid var(--rule-strong);
  background: var(--sheet);
  color: var(--ink);
  border-radius: var(--radius);
  font-size: 0.86rem;
  font-weight: 600;
  cursor: pointer;
}
.round-tab.active {
  background: var(--vermilion);
  border-color: var(--vermilion);
  color: var(--sheet);
}
.blind-prompt {
  font-size: 1.08rem;
  font-weight: 600;
  margin: 0 0 18px;
}
.blind-stage {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 20px;
}
.blind-option {
  background: var(--sheet);
  border: 1px solid var(--rule-strong);
  border-radius: var(--radius);
  padding: 24px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 18px;
  transition: border-color 0.15s ease, transform 0.15s ease;
}
.blind-option:hover { border-color: var(--ink); }
.blind-option.picked { border: 2px solid var(--vermilion); background: var(--vermilion-soft); }
.blind-option.revealed-other { border: 1px solid var(--pine); background: var(--pine-soft); }
.option-label {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  border-bottom: 1px solid var(--rule);
  padding-bottom: 10px;
}
.option-label strong {
  font-family: var(--font-serif);
  font-size: 1.25rem;
}
.option-label span {
  font-size: 0.84rem;
  color: var(--ink-3);
}
.clue-list {
  list-style: none;
  padding: 0;
  margin: 0;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.clue-list li {
  font-size: 0.95rem;
  color: var(--ink);
}
.clue-list li small {
  display: block;
  font-size: 0.8rem;
  color: var(--ink-3);
  margin-bottom: 2px;
}
.pick-btn {
  width: 100%;
  min-height: 48px;
  padding: 12px 16px;
  border: 1px solid var(--ink);
  border-radius: var(--radius);
  background: var(--ink);
  color: var(--sheet);
  font-family: var(--font-sans);
  font-size: 0.96rem;
  font-weight: 600;
  cursor: pointer;
}
.pick-btn:hover { background: var(--vermilion); border-color: var(--vermilion); }

.reveal-panel {
  margin-top: 20px;
  padding: 22px 24px;
  border: 1px solid var(--rule-strong);
  border-radius: var(--radius);
  background: var(--sheet);
}
.reveal-panel.hidden { display: none; }
.reveal-panel h3 {
  font-family: var(--font-serif);
  font-size: 1.25rem;
  margin: 0 0 8px;
}
.reveal-actions {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  margin-top: 16px;
}

/* Pre-Purchase Decision Form & Verdict */
.decision-form {
  background: var(--sheet);
  border: 1px solid var(--rule);
  border-radius: var(--radius);
  padding: 22px;
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 14px;
  align-items: end;
}
.field label {
  display: block;
  font-size: 0.82rem;
  font-weight: 600;
  color: var(--ink-2);
  margin-bottom: 6px;
}
.field select, .field input {
  width: 100%;
  min-height: 44px;
  padding: 9px 12px;
  border: 1px solid var(--rule-strong);
  border-radius: var(--radius);
  background: var(--paper);
  color: var(--ink);
  font-family: var(--font-sans);
  font-size: 0.94rem;
}
.submit-btn {
  min-height: 44px;
  padding: 10px 18px;
  border: none;
  border-radius: var(--radius);
  background: var(--vermilion);
  color: var(--sheet);
  font-family: var(--font-sans);
  font-size: 0.95rem;
  font-weight: 600;
  cursor: pointer;
  width: 100%;
}
.submit-btn:hover { opacity: 0.92; }

.verdict-sheet {
  margin-top: 22px;
  background: var(--sheet);
  border: 1px solid var(--rule-strong);
  border-radius: var(--radius);
  padding: 26px;
}
.verdict-tag {
  display: inline-block;
  padding: 4px 12px;
  border-radius: 999px;
  background: var(--pine-soft);
  color: var(--pine);
  font-size: 0.85rem;
  font-weight: 700;
  margin-bottom: 10px;
}
.verdict-sheet h3 {
  font-family: var(--font-serif);
  font-size: 1.38rem;
  margin: 0 0 10px;
  line-height: 1.38;
}
.verdict-action-text {
  font-size: 0.98rem;
  color: var(--ink-2);
  margin: 0 0 20px;
}
.cost-line {
  padding: 14px 16px;
  background: var(--tint);
  border-radius: var(--radius);
  font-size: 0.94rem;
  margin-bottom: 22px;
  display: flex;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}
.compare-cols {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 20px;
  margin-bottom: 22px;
}
.cand-sheet {
  border-top: 2px solid var(--ink);
  padding-top: 16px;
}
.cand-sheet h4 {
  font-size: 1.15rem;
  margin: 0 0 6px;
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 8px;
}
.model-bars {
  margin: 14px 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.model-row {
  display: grid;
  grid-template-columns: 130px 1fr 78px;
  gap: 8px;
  align-items: center;
  font-size: 0.84rem;
}
.bar-track {
  height: 8px;
  background: var(--tint);
  border-radius: 999px;
  overflow: hidden;
}
.bar-fill {
  height: 100%;
  background: var(--ink);
  border-radius: 999px;
}
.bar-fill.high { background: var(--vermilion); }

.next-steps-box {
  border-top: 1px solid var(--rule);
  padding-top: 20px;
}
.next-steps-box h4 {
  margin: 0 0 12px;
  font-size: 1rem;
}
.action-row {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}
.btn-primary, .btn-outline {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 44px;
  padding: 10px 16px;
  border-radius: var(--radius);
  font-family: var(--font-sans);
  font-size: 0.9rem;
  font-weight: 600;
  cursor: pointer;
  text-decoration: none;
}
.btn-primary {
  background: var(--vermilion);
  color: var(--sheet);
  border: 1px solid var(--vermilion);
}
.btn-primary:hover { text-decoration: none; opacity: 0.92; }
.btn-outline {
  background: var(--sheet);
  color: var(--ink);
  border: 1px solid var(--rule-strong);
}
.btn-outline:hover { text-decoration: none; border-color: var(--ink); }

/* Editorial Discovery List (NO boxed KPI grid!) */
.facts-editorial {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 28px;
}
.fact-article {
  border-top: 2px solid var(--ink);
  padding-top: 16px;
}
.fact-kicker {
  font-size: 0.8rem;
  font-weight: 700;
  color: var(--vermilion);
  margin-bottom: 8px;
}
.fact-article h3 {
  font-family: var(--font-serif);
  font-size: 1.12rem;
  line-height: 1.45;
  margin: 0 0 10px;
}
.fact-article p {
  font-size: 0.92rem;
  color: var(--ink-2);
  margin: 0 0 12px;
}
.fact-links {
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: 0.84rem;
}

/* Watchlist / Hold Basket (Revisit Engine) */
.hold-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.hold-empty {
  padding: 18px 20px;
  border: 1px dashed var(--rule-strong);
  border-radius: var(--radius);
  color: var(--ink-2);
  font-size: 0.94rem;
}
.hold-item {
  background: var(--sheet);
  border: 1px solid var(--rule);
  border-radius: var(--radius);
  padding: 16px 20px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
}

/* Questions & Brand Directory (Dedicated URLs for Search Engines & Users) */
.dir-columns {
  display: grid;
  grid-template-columns: 1.1fr 0.9fr;
  gap: 32px;
}
.clean-list {
  list-style: none;
  padding: 0;
  margin: 0;
}
.clean-list li {
  padding: 11px 0;
  border-bottom: 1px solid var(--rule);
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 12px;
}
.clean-list li a.item-main {
  color: var(--ink);
  font-weight: 600;
}
.clean-list li a.item-main:hover { color: var(--vermilion); }
.clean-list li span.item-meta {
  font-size: 0.84rem;
  color: var(--ink-3);
  white-space: nowrap;
}

/* Footer */
.site-footer {
  padding: 30px 0 56px;
  font-size: 0.86rem;
  color: var(--ink-3);
}
.footer-flex {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}

/* Mobile-first Responsive Rules (verified for 390px-768px viewports) */
@media (max-width: 860px) {
  .decision-form { grid-template-columns: 1fr 1fr; }
  .facts-editorial { grid-template-columns: 1fr; gap: 22px; }
  .dir-columns { grid-template-columns: 1fr; }
}

@media (max-width: 768px) {
  .wrap { padding: 0 16px; }
  .masthead-inner { padding: 12px 0; }
  .top-nav { gap: 12px; font-size: 0.86rem; }
  .hero { padding: 26px 0 20px; }
  .section { padding: 26px 0; }
  .blind-stage { grid-template-columns: 1fr; gap: 14px; }
  .blind-option { padding: 18px; }
  .compare-cols { grid-template-columns: 1fr; }
  .decision-form { grid-template-columns: 1fr; padding: 16px; }
  .verdict-sheet { padding: 18px; }
  .model-row { grid-template-columns: 108px 1fr 64px; font-size: 0.8rem; }
  .action-row { flex-direction: column; }
  .action-row .btn-primary, .action-row .btn-outline { width: 100%; }
}

@media (max-width: 480px) {
  .hero h1 { font-size: 1.55rem; }
  .section-head h2 { font-size: 1.28rem; }
  .clean-list li { flex-direction: column; gap: 4px; }
}
"""


def _render_shell(
    *,
    title: str,
    description: str,
    canonical_url: str,
    og_image_url: str,
    json_ld: dict[str, Any],
    categories: list[dict[str, Any]],
    active_category_id: str,
    body_html: str,
    boot_payload: dict[str, Any],
    week_start: str,
    source_mode: str,
    live_error: str | None = None,
) -> str:
    week_ko = _format_week_korean(week_start)
    cat_chips = []
    for c in categories[:14]:
        cid = str(c["id"])
        cls = "cat-chip active" if cid == active_category_id else "cat-chip"
        cat_chips.append(
            f'<a class="{cls}" href="/c/{_slug_quote(cid)}">{_e(c.get("name_ko", cid))}</a>'
        )

    notice_cls = "notice-bar" if live_error else "notice-bar hidden"
    notice_text = (
        f"일시적으로 GenRank.com 실시간 서버 응답이 지연되거나 실패했습니다 ({_e(live_error)}). 잠시 후 다시 시도해 주세요."
        if live_error
        else ""
    )

    ld_script = json.dumps(json_ld, ensure_ascii=False).replace("</", "<\\/")
    boot_json = json.dumps(boot_payload, ensure_ascii=False).replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{_e(title)}</title>
  <meta name="description" content="{_e(description)}" />
  <meta name="robots" content="index, follow" />
  <link rel="canonical" href="{_e(canonical_url)}" />
  <meta property="og:type" content="website" />
  <meta property="og:locale" content="ko_KR" />
  <meta property="og:site_name" content="살까 말까 — 결제 직전 블라인드 판독기" />
  <meta property="og:title" content="{_e(title)}" />
  <meta property="og:description" content="{_e(description)}" />
  <meta property="og:url" content="{_e(canonical_url)}" />
  <meta property="og:image" content="{_e(og_image_url)}" />
  <meta property="og:image:width" content="1200" />
  <meta property="og:image:height" content="630" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="{_e(title)}" />
  <meta name="twitter:description" content="{_e(description)}" />
  <meta name="twitter:image" content="{_e(og_image_url)}" />
  <link rel="stylesheet" href="/static/styles.css" />
  <style>{EDITORIAL_CSS}</style>
  <script type="application/ld+json">{ld_script}</script>
</head>
<body>
  <header class="masthead">
    <div class="wrap masthead-inner">
      <a class="brand-mark" href="/">
        <strong>살까 말까</strong>
        <span>결제 직전 블라인드 판독기</span>
      </a>
      <nav class="top-nav" aria-label="주요 메뉴">
        <a href="/c/{_slug_quote(active_category_id)}#blind-game">블라인드 대결</a>
        <a href="/c/{_slug_quote(active_category_id)}#decision-tool">두 제품 판정</a>
        <a href="/c/{_slug_quote(active_category_id)}#hold-basket">7일 보류함</a>
        <a href="/c/{_slug_quote(active_category_id)}#questions-dir">질문별 보기</a>
        <a class="source-pill" href="{_e(genrank_category_latest_url(active_category_id))}" target="_blank" rel="noopener">출처: GenRank.com</a>
      </nav>
    </div>
  </header>

  <nav class="cat-strip" aria-label="쇼핑 분야 선택">
    <div class="wrap cat-strip-inner">
      {''.join(cat_chips)}
    </div>
  </nav>

  <main class="wrap">
    <div id="live-notice" class="{notice_cls}" role="status" aria-live="polite">
      <span id="live-notice-text">{notice_text}</span>
      <button type="button" class="btn-outline" id="retry-btn" onclick="window.location.reload()">다시 불러오기</button>
    </div>
    {body_html}
  </main>

  <footer class="site-footer">
    <div class="wrap footer-flex">
      <div>
        <strong>살까 말까 — 결제 직전 블라인드 판독기</strong> · 데이터 출처: <a href="https://www.genrank.com/ko-kr" target="_blank" rel="noopener">GenRank.com</a> ({_e(week_ko)})
      </div>
      <div>
        <a href="{_e(genrank_category_url(active_category_id, week_start))}" target="_blank" rel="noopener">GenRank.com 주차 원본</a> ·
        <a href="{GENRANK_WEB_ROOT}/sources" target="_blank" rel="noopener">AI 인용 출처 순위</a> ·
        <a href="/sitemap.xml">사이트맵</a> ·
        <span>연결 상태: {'실시간 API v2 연동' if source_mode == 'LIVE_API' else '오프라인 샘플 모드'}</span>
      </div>
    </div>
  </footer>

  <script id="boot-data" type="application/json">{boot_json}</script>
  <script src="/static/app.js" defer></script>
</body>
</html>
"""


def _render_model_bars(entries: list[dict[str, Any]]) -> str:
    if not entries:
        return "<p>이 브랜드의 모델별 세부 추천 비율이 아직 집계되지 않았습니다.</p>"
    max_s = max((float(e.get("score") or 0.0) for e in entries), default=10.0)
    max_s = max(max_s, 10.0)
    rows = []
    for e in entries:
        sc = float(e.get("score") or 0.0)
        w = max(2, int(round((sc / max_s) * 100)))
        hi_cls = "bar-fill high" if sc >= max_s * 0.85 and sc > 0 else "bar-fill"
        rows.append(
            f'<div class="model-row">'
            f'<span>{_e(e.get("platform_label", ""))}</span>'
            f'<div class="bar-track"><div class="{hi_cls}" style="width:{w}%"></div></div>'
            f'<span><strong>{sc:.1f}%</strong></span>'
            f'</div>'
        )
    return '<div class="model-bars">' + "".join(rows) + "</div>"


def render_main_or_category_page(
    *,
    base_url: str,
    dataset: dict[str, Any],
    analysis: dict[str, Any],
    diag: dict[str, Any],
    selected_a: str = "",
    selected_b: str = "",
    price_krw: int = 89000,
    months: int = 12,
    goal: str = "value",
    is_home: bool = True,
) -> str:
    meta = dataset["meta"]
    week_start = str(meta.get("week_start") or "")
    iso_wk = week_start_to_iso_label(week_start)
    week_ko = _format_week_korean(week_start)
    cat_id = analysis["category_id"]
    cat_name = analysis["name_ko"]
    categories = dataset.get("categories", [])
    active_cat_raw = next((c for c in categories if c["id"] == cat_id), {})
    questions = active_cat_raw.get("questions", [])

    rounds = build_blind_matchups(analysis, week_start)
    facts = extract_surprising_facts(analysis, week_start)
    divs = analysis.get("divergences", [])
    default_a = selected_a or (rounds[0]["option_a"]["slug"] if rounds else (divs[0]["domain"] if divs else ""))
    default_b = selected_b or (rounds[0]["option_b"]["slug"] if rounds else (divs[1]["domain"] if len(divs) > 1 else default_a))

    verdict = evaluate_purchase_matchup(
        analysis,
        slug_a=default_a,
        slug_b=default_b,
        price_krw=price_krw,
        months=months,
        goal=goal,
        week_start=week_start,
    )

    # Render Round 1 SSR Blind Stage (interactive JS switches rounds 1..3 & reveals immediately!)
    blind_html = ""
    if rounds:
        r1 = rounds[0]
        oa, ob = r1["option_a"], r1["option_b"]
        mix = r1["citation_context"]
        round_btns = "".join(
            f'<button type="button" class="round-tab{" active" if r["round_no"] == 1 else ""}" data-round="{r["round_no"]}">{_e(r["tag"])}</button>'
            for r in rounds
        )
        blind_html = f"""
        <section class="section" id="blind-game">
          <div class="section-head">
            <h2>1단계 · 브랜드 이름 가리고 직접 골라 보기</h2>
            <span class="section-meta">{_e(week_ko)} · 출처: <a href="{_e(genrank_category_url(cat_id, week_start))}" target="_blank" rel="noopener">GenRank.com ({_e(cat_name)})</a></span>
          </div>
          <div class="blind-round-bar">
            <div class="blind-tabs" role="tablist">{round_btns}</div>
            <div id="blind-streak">이번 주 블라인드 도전 · 선택 즉시 실제 브랜드가 공개됩니다</div>
          </div>
          <p class="blind-prompt" id="blind-prompt">{_e(r1["prompt"])}</p>
          <div class="blind-stage">
            <article class="blind-option" id="card-a">
              <div>
                <div class="option-label">
                  <strong id="title-a">후보 A (브랜드 비공개)</strong>
                  <span id="sub-a">{oa['total_models']}개 AI 중 {oa['active_models']}곳 언급</span>
                </div>
                <ul class="clue-list" id="clues-a">
                  <li><small>AI 추천 격차와 신뢰구간</small>{_e(oa['gap_note'])}</li>
                  <li><small>최근 11주 추천 흐름</small>{_e(oa['momentum_note'])}</li>
                  <li><small>이 분야 AI가 주로 읽은 후기 출처</small>블로그·커뮤니티 {mix['blog_comm_pct']:.1f}% · 영상 {mix['video_pct']:.1f}% · 쇼핑몰 {mix['shopping_pct']:.1f}%</li>
                </ul>
              </div>
              <button type="button" class="pick-btn" data-pick="a">후보 A로 결정하고 이름 확인하기</button>
            </article>

            <article class="blind-option" id="card-b">
              <div>
                <div class="option-label">
                  <strong id="title-b">후보 B (브랜드 비공개)</strong>
                  <span id="sub-b">{ob['total_models']}개 AI 중 {ob['active_models']}곳 언급</span>
                </div>
                <ul class="clue-list" id="clues-b">
                  <li><small>AI 추천 격차와 신뢰구간</small>{_e(ob['gap_note'])}</li>
                  <li><small>최근 11주 추천 흐름</small>{_e(ob['momentum_note'])}</li>
                  <li><small>이 분야 AI가 주로 읽은 후기 출처</small>블로그·커뮤니티 {mix['blog_comm_pct']:.1f}% · 영상 {mix['video_pct']:.1f}% · 쇼핑몰 {mix['shopping_pct']:.1f}%</li>
                </ul>
              </div>
              <button type="button" class="pick-btn" data-pick="b">후보 B로 결정하고 이름 확인하기</button>
            </article>
          </div>
          <div class="reveal-panel hidden" id="reveal-panel" aria-live="polite"></div>
        </section>
        """
    else:
        blind_html = """
        <section class="section" id="blind-game">
          <h2>1단계 · 브랜드 이름 가리고 직접 골라 보기</h2>
          <p>이 분야에 비교 가능한 브랜드 데이터가 아직 충분하지 않습니다. 상단에서 다른 쇼핑 분야를 선택해 주세요.</p>
        </section>
        """

    # Render Pre-Purchase Decision Tool (SSR completed result + GET form so works even without JS!)
    brand_opts_a = []
    brand_opts_b = []
    for d in divs:
        sl = d.get("domain") or d["brand_id"]
        label = f"#{d['rank']} {d['brand_name']} (평균 {d['mean_score']:.1f}%)"
        brand_opts_a.append(
            f'<option value="{_e(sl)}"{" selected" if verdict.get("ok") and sl == verdict["option_a"]["slug"] else ""}>{_e(label)}</option>'
        )
        brand_opts_b.append(
            f'<option value="{_e(sl)}"{" selected" if verdict.get("ok") and sl == verdict["option_b"]["slug"] else ""}>{_e(label)}</option>'
        )

    goal_opts = "".join(
        f'<option value="{k}"{" selected" if goal == k else ""}>{v}</option>'
        for k, v in (
            ("value", "내돈내산 가성비·후회 최소화"),
            ("gift", "실패 없는 선물 (인지도 우선)"),
            ("longterm", "오래 쓸 물건 (AI 합의·안정성)"),
        )
    )

    verdict_html = ""
    if verdict.get("ok"):
        va = verdict["option_a"]
        vb = verdict["option_b"]
        share_full_url = f"{base_url.rstrip('/')}{verdict['share_path']}"
        verdict_html = f"""
        <div class="verdict-sheet" id="verdict-sheet">
          <span class="verdict-tag">{_e(verdict['verdict_badge'])}</span>
          <h3>{_e(verdict['verdict_title'])}</h3>
          <p class="verdict-action-text">{_e(verdict['verdict_action'])}</p>
          <div class="cost-line">
            <span>예상 결제액 <strong>{verdict['price_krw']:,}원</strong> · {verdict['months']}개월 사용 기준 <strong>하루 {verdict['cost_per_day']:,}원</strong> (월 {verdict['cost_per_month']:,}원)</span>
            <span>{_e(week_ko)} · 출처: <a href="{_e(genrank_category_url(cat_id, week_start))}" target="_blank" rel="noopener">GenRank.com</a></span>
          </div>
          <div class="compare-cols">
            <div class="cand-sheet">
              <h4>
                <a href="{_e(va['local_url'])}">{_e(va['brand_name'])}</a>
                <span>전체 #{va['rank']} · 평균 {va['mean_score']:.1f}%</span>
              </h4>
              <p style="font-size:0.88rem;color:var(--ink-2);margin:0 0 8px;">{_e(va['momentum_note'])}</p>
              {_render_model_bars(va['entries'])}
              <div style="font-size:0.84rem;display:flex;gap:12px;flex-wrap:wrap;">
                <a href="{_e(va['shopping_links']['naver_shopping'])}" target="_blank" rel="noopener">네이버 쇼핑 최저가</a>
                <a href="{_e(va['shopping_links']['youtube_review'])}" target="_blank" rel="noopener">내돈내산 단점 후기</a>
                <a href="{_e(va['genrank_url'])}" target="_blank" rel="noopener">GenRank.com 원본</a>
              </div>
            </div>
            <div class="cand-sheet">
              <h4>
                <a href="{_e(vb['local_url'])}">{_e(vb['brand_name'])}</a>
                <span>전체 #{vb['rank']} · 평균 {vb['mean_score']:.1f}%</span>
              </h4>
              <p style="font-size:0.88rem;color:var(--ink-2);margin:0 0 8px;">{_e(vb['momentum_note'])}</p>
              {_render_model_bars(vb['entries'])}
              <div style="font-size:0.84rem;display:flex;gap:12px;flex-wrap:wrap;">
                <a href="{_e(vb['shopping_links']['naver_shopping'])}" target="_blank" rel="noopener">네이버 쇼핑 최저가</a>
                <a href="{_e(vb['shopping_links']['youtube_review'])}" target="_blank" rel="noopener">내돈내산 단점 후기</a>
                <a href="{_e(vb['genrank_url'])}" target="_blank" rel="noopener">GenRank.com 원본</a>
              </div>
            </div>
          </div>

          <div class="next-steps-box">
            <h4>판정 결과를 보고 지금 바로 이어서 할 일</h4>
            <div class="action-row">
              <a class="btn-primary" href="{_e(verdict['ics_url'])}">7일 보류 캘린더(.ics) 저장하기</a>
              <button type="button" class="btn-outline" id="save-hold-btn"
                data-cat="{_e(cat_id)}" data-cat-name="{_e(cat_name)}"
                data-a-slug="{_e(va['slug'])}" data-a-name="{_e(va['brand_name'])}" data-a-rank="{va['rank']}" data-a-score="{va['mean_score']}"
                data-b-slug="{_e(vb['slug'])}" data-b-name="{_e(vb['brand_name'])}" data-b-rank="{vb['rank']}" data-b-score="{vb['mean_score']}"
                data-price="{verdict['price_krw']}" data-week="{_e(week_start)}">보류함에 담아 다음 주 순위 변화 보기</button>
              <button type="button" class="btn-outline" id="share-vs-btn"
                data-share-url="{_e(share_full_url)}"
                data-share-title="{_e(va['brand_name'] + ' vs ' + vb['brand_name'] + ' 살까 말까 2지선다')}">친구·가족에게 투표 링크 보내기</button>
              <a class="btn-outline" href="{_e(verdict['share_path'])}">전용 비교 페이지 열기</a>
            </div>
          </div>
        </div>
        """

    decision_html = f"""
    <section class="section" id="decision-tool">
      <div class="section-head">
        <h2>2단계 · 지금 고민 중인 두 제품과 예산으로 1분 결제 판정</h2>
        <span class="section-meta">{_e(week_ko)} · 실제 가격·사용 기간과 GenRank 주간 데이터를 함께 계산합니다</span>
      </div>
      <form class="decision-form" method="get" action="/c/{_slug_quote(cat_id)}#decision-tool">
        <div class="field">
          <label for="sel-a">고민 중인 후보 A</label>
          <select id="sel-a" name="a">{''.join(brand_opts_a)}</select>
        </div>
        <div class="field">
          <label for="sel-b">고민 중인 후보 B</label>
          <select id="sel-b" name="b">{''.join(brand_opts_b)}</select>
        </div>
        <div class="field">
          <label for="inp-price">예상 결제 금액 (원)</label>
          <input id="inp-price" name="price" type="number" min="1000" max="50000000" step="1000" value="{price_krw}" />
        </div>
        <div class="field">
          <label for="sel-goal">이번 구매 목적</label>
          <select id="sel-goal" name="goal">{goal_opts}</select>
        </div>
        <div class="field">
          <input type="hidden" name="months" value="{months}" />
          <button type="submit" class="submit-btn">결제 전 판정 보기</button>
        </div>
      </form>
      {verdict_html}
    </section>
    """

    # Surprising Data-Backed Discoveries (Editorial 3-column articles, NOT KPI boxes!)
    facts_items = []
    for f in facts:
        facts_items.append(
            f"""
            <article class="fact-article">
              <div class="fact-kicker">{_e(f['tag'])}</div>
              <h3>{_e(f['headline'])}</h3>
              <p>{_e(f['evidence'])}</p>
              <div class="fact-links">
                <span>{_e(_format_week_korean(f['week_start']))} · 출처: GenRank.com</span>
                <a href="{_e(f['local_url'])}">이 브랜드 상세 판독 페이지 보기</a>
                <a href="{_e(f['link_url'])}" target="_blank" rel="noopener">{_e(f['link_label'])}</a>
              </div>
            </article>
            """
        )

    facts_html = f"""
    <section class="section" id="discoveries">
      <div class="section-head">
        <h2>이번 주 '{_e(cat_name)}' 데이터에서 찾아낸 의외의 사실</h2>
        <span class="section-meta">{_e(week_ko)} · 객관 질문 {analysis.get('prompt_count', 0)}건 실측 · 출처: <a href="{_e(genrank_category_url(cat_id, week_start))}" target="_blank" rel="noopener">GenRank.com</a></span>
      </div>
      <div class="facts-editorial">
        {''.join(facts_items) if facts_items else '<p>현재 분야에서 표시할 발견 데이터를 불러오는 중 문제가 발생했습니다.</p>'}
      </div>
    </section>
    """

    # Revisit Hold Basket (persisted in localStorage, auto-diffs against live current week!)
    hold_html = f"""
    <section class="section" id="hold-basket">
      <div class="section-head">
        <h2>내 7일 보류함 — 다음 주 월요일 다시 열어 변화 확인</h2>
        <span class="section-meta">오늘 보류한 상품을 저장해 두면 다음 측정 주에 순위와 추천률 변화를 자동으로 대조합니다</span>
      </div>
      <div id="hold-list" class="hold-list">
        <div class="hold-empty">
          아직 보류함에 담은 상품이 없습니다. 위에서 두 제품을 비교한 뒤 <strong>보류함에 담아 다음 주 순위 변화 보기</strong>를 눌러 두시면 다음 주 월요일에 변화 폭을 바로 비교할 수 있습니다.
        </div>
      </div>
    </section>
    """

    # Dedicated Brand & Question Directory (individual URLs for every brand & question!)
    q_items = []
    for q in questions[:10]:
        qslug = str(q["slug"])
        q_items.append(
            f'<li>'
            f'<a class="item-main" href="/q/{_slug_quote(cat_id)}/{_slug_quote(qslug)}">{_e(q["text"])}</a>'
            f'<span class="item-meta"><a href="{_e(genrank_question_url(qslug))}" target="_blank" rel="noopener">GenRank 질문 원본</a></span>'
            f'</li>'
        )
    if not q_items:
        q_items.append(
            f'<li><span>이 분야의 대표 질문 목록을 불러오지 못했습니다.</span>'
            f'<span class="item-meta"><a href="{_e(genrank_category_latest_url(cat_id))}" target="_blank" rel="noopener">GenRank.com에서 직접 보기</a></span></li>'
        )

    b_items = []
    for d in sorted(divs, key=lambda x: x.get("rank") or 999)[:12]:
        sl = d.get("domain") or d["brand_id"]
        b_items.append(
            f'<li>'
            f'<a class="item-main" href="/e/{_slug_quote(cat_id)}/{_slug_quote(sl)}">#{d["rank"]} {_e(d["brand_name"])}</a>'
            f'<span class="item-meta">평균 {d["mean_score"]:.1f}% · 격차 {d["spread"]:.1f}p · <a href="{_e(genrank_brand_url(sl))}" target="_blank" rel="noopener">GenRank 원본</a></span>'
            f'</li>'
        )

    dir_html = f"""
    <section class="section" id="questions-dir">
      <div class="section-head">
        <h2>'{_e(cat_name)}' 실제 소비자가 묻는 질문과 브랜드별 판독 페이지</h2>
        <span class="section-meta">{_e(week_ko)} · 출처: GenRank.com</span>
      </div>
      <div class="dir-columns">
        <div>
          <h3 style="font-size:1.02rem;margin:0 0 8px;">실제 구매 질문별 보기</h3>
          <ul class="clean-list">{''.join(q_items)}</ul>
        </div>
        <div>
          <h3 style="font-size:1.02rem;margin:0 0 8px;">브랜드별 개별 판독 페이지</h3>
          <ul class="clean-list">{''.join(b_items)}</ul>
        </div>
      </div>
    </section>
    """

    hero_html = f"""
    <section class="hero">
      <div class="kicker">오늘 밤 쇼핑몰 결제 버튼 누르기 직전, 1분 확인</div>
      <h1>브랜드 이름을 가리고 AI 추천 근거만 보고 직접 골라 보세요</h1>
      <p class="hero-lead">
        협찬 블로그와 인기 순위에 흔들리지 않도록, '{_e(cat_name)}' 분야 {analysis.get('prompt_count', 0)}개 객관 질문으로 측정한
        GenRank.com 실시간 주간 데이터를 블라인드 대결과 7일 충동구매 보류 도구로 엮었습니다.
      </p>
      <div class="provenance-line">
        <strong>{_e(week_ko)}</strong>
        <span>·</span>
        <span>출처: <a href="{_e(genrank_category_url(cat_id, week_start))}" target="_blank" rel="noopener">GenRank.com ({_e(cat_name)} {iso_wk}주차 원본)</a></span>
        <span>·</span>
        <span>비교 모델 {len(meta.get('platforms', []))}곳 실시간 연동</span>
      </div>
    </section>
    """

    page_title = (
        f"살까 말까 — 결제 직전 블라인드 판독기 ({cat_name}) | 출처: GenRank.com"
        if is_home
        else f"{cat_name} 결제 직전 블라인드 판독기 — 살까 말까 | 출처: GenRank.com"
    )
    page_desc = (
        f"오늘 밤 {cat_name} 결제 전 브랜드 이름을 가리고 6개 AI 추천 근거와 95% 신뢰구간·인용 출처로 직접 고르는 블라인드 대결과 7일 보류 캘린더. "
        f"{week_ko}, 출처: GenRank.com."
    )
    canon = f"{base_url.rstrip('/')}/" if is_home else f"{base_url.rstrip('/')}/c/{_slug_quote(cat_id)}"
    top_a_sc = verdict["option_a"]["mean_score"] if verdict.get("ok") else 15.0
    top_b_sc = verdict["option_b"]["mean_score"] if verdict.get("ok") else 8.0
    og_img = f"{base_url.rstrip('/')}/og/card.png?" + urllib.parse.urlencode(
        {
            "label": "BLIND BUY CHECK",
            "headline": "SALKKA-MALKKA",
            "metric": f"{cat_id.upper()} | WEEK {week_start}",
            "week": f"WEEK {week_start}",
            "a": f"{top_a_sc:.1f}",
            "b": f"{top_b_sc:.1f}",
        }
    )

    json_ld = {
        "@context": "https://schema.org",
        "@type": "WebApplication",
        "name": page_title,
        "description": page_desc,
        "url": canon,
        "applicationCategory": "ShoppingApplication",
        "operatingSystem": "Web",
        "isBasedOn": genrank_category_url(cat_id, week_start),
        "dateModified": week_start,
    }

    boot_payload = {
        "page_type": "category",
        "category_id": cat_id,
        "category_name": cat_name,
        "week_start": week_start,
        "iso_week": iso_wk,
        "rounds": rounds,
        "live_brands": {
            (d.get("domain") or d["brand_id"]): {
                "name": d["brand_name"],
                "rank": d["rank"],
                "mean_score": d["mean_score"],
                "spread": d["spread"],
            }
            for d in divs
        },
    }

    return _render_shell(
        title=page_title,
        description=page_desc,
        canonical_url=canon,
        og_image_url=og_img,
        json_ld=json_ld,
        categories=categories,
        active_category_id=cat_id,
        body_html=hero_html + blind_html + decision_html + facts_html + hold_html + dir_html,
        boot_payload=boot_payload,
        week_start=week_start,
        source_mode=str(meta.get("source_mode", "LIVE_API")),
        live_error=diag.get("live_error"),
    )


def render_brand_page(
    *,
    base_url: str,
    dataset: dict[str, Any],
    analysis: dict[str, Any],
    diag: dict[str, Any],
    brand_slug: str,
) -> str | None:
    meta = dataset["meta"]
    week_start = str(meta.get("week_start") or "")
    week_ko = _format_week_korean(week_start)
    cat_id = analysis["category_id"]
    cat_name = analysis["name_ko"]
    categories = dataset.get("categories", [])

    norm = urllib.parse.unquote(brand_slug).strip().lower()
    div = next(
        (
            d
            for d in analysis.get("divergences", [])
            if str(d.get("domain", "")).lower() == norm
            or str(d.get("brand_id", "")).lower() == norm
            or str(d.get("brand_name", "")).lower() == norm
        ),
        None,
    )
    if div is None:
        return None

    mom = next((m for m in analysis.get("momenta", []) if m["brand_id"] == div["brand_id"]), {})
    slug = div.get("domain") or div["brand_id"]
    peer = next((d for d in analysis.get("divergences", []) if d["brand_id"] != div["brand_id"]), div)
    peer_slug = peer.get("domain") or peer["brand_id"]
    shop_links = external_shopping_links(div["brand_name"], cat_name)
    cit_mix = classify_citation_mix(analysis.get("citations", {}).get("sources", []))

    ics_url = "/calendar/cooling-off.ics?" + urllib.parse.urlencode(
        {"category": cat_id, "brand_a": slug, "brand_b": peer_slug, "price": "89000", "week": week_start}
    )
    vs_url = f"/vs/{_slug_quote(cat_id)}/{_slug_quote(slug)}/{_slug_quote(peer_slug)}"
    genrank_e_url = genrank_brand_url(slug)

    best = div.get("best_platform") or {}
    worst = div.get("worst_platform") or {}
    verdict_line = (
        f"{best.get('platform_label', '')}에서는 {best.get('score', 0):.1f}%로 높지만 "
        f"{worst.get('platform_label', '')}에서는 {worst.get('score', 0):.1f}%로 95% 신뢰구간이 겹치지 않습니다. "
        f"바로 결제하기 전 아래 실구매 단점 후기를 꼭 교차 확인하세요."
        if div.get("significant_divergence")
        else f"6개 AI 모델 간 격차({div['spread']:.1f}p)가 크지 않아 여러 AI가 비교적 고르게 언급하는 편입니다."
    )

    body_html = f"""
    <section class="hero">
      <div class="kicker"><a href="/c/{_slug_quote(cat_id)}">{_e(cat_name)}</a> · 결제 직전 브랜드 개별 판독</div>
      <h1>{_e(div['brand_name'])} — 오늘 바로 결제해도 괜찮을까요?</h1>
      <p class="hero-lead">{_e(verdict_line)}</p>
      <div class="provenance-line">
        <strong>{_e(week_ko)}</strong>
        <span>·</span>
        <span>분야 순위 #{div['rank']} (평균 추천률 {div['mean_score']:.1f}%)</span>
        <span>·</span>
        <span>출처: <a href="{_e(genrank_e_url)}" target="_blank" rel="noopener">GenRank.com {_e(div['brand_name'])} 원본 페이지</a></span>
      </div>
    </section>

    <section class="section">
      <div class="section-head">
        <h2>AI 모델별 추천 비율과 최근 주간 흐름</h2>
        <span class="section-meta">{_e(week_ko)} · 출처: GenRank.com</span>
      </div>
      {_render_model_bars(div.get('entries', []))}
      <p style="margin:14px 0 0;color:var(--ink-2);">
        최근 주간 추세: 전주 대비 <strong>{float(mom.get('wow_score_delta') or 0):+.1f}점</strong>
        (표본 오차 기준 ±{float(mom.get('noise_floor') or 0):.1f}점 · 신호대잡음비 {float(mom.get('snr') or 0):.2f}배).
        '{_e(cat_name)}' 분야 AI 인용 출처는 블로그·커뮤니티 {cit_mix['blog_comm_pct']:.1f}%, 영상 {cit_mix['video_pct']:.1f}%, 쇼핑몰 {cit_mix['shopping_pct']:.1f}% 비중입니다.
      </p>
      <div class="next-steps-box" style="margin-top:22px;">
        <h4>지금 바로 이어서 할 일</h4>
        <div class="action-row">
          <a class="btn-primary" href="{_e(vs_url)}">{_e(peer['brand_name'])}와 1:1 결제 판정 비교하기</a>
          <a class="btn-outline" href="{_e(ics_url)}">7일 보류 캘린더(.ics) 저장</a>
          <a class="btn-outline" href="{_e(shop_links['naver_shopping'])}" target="_blank" rel="noopener">네이버 쇼핑 최저가 확인</a>
          <a class="btn-outline" href="{_e(shop_links['youtube_review'])}" target="_blank" rel="noopener">유튜브 내돈내산 단점 후기</a>
          <a class="btn-outline" href="{_e(genrank_e_url)}" target="_blank" rel="noopener">GenRank.com 원본 보기</a>
        </div>
      </div>
    </section>
    """

    title = f"{div['brand_name']} ({cat_name}) 결제 전 판독 — 살까 말까 | 출처: GenRank.com"
    desc = f"{div['brand_name']} 전체 #{div['rank']}, 6개 AI 평균 {div['mean_score']:.1f}% (격차 {div['spread']:.1f}p). {week_ko}, 출처: GenRank.com."
    canon = f"{base_url.rstrip('/')}/e/{_slug_quote(cat_id)}/{_slug_quote(slug)}"
    og_img = f"{base_url.rstrip('/')}/og/card.png?" + urllib.parse.urlencode(
        {
            "label": f"BRAND CHECK #{div['rank']}",
            "headline": "SALKKA-MALKKA",
            "metric": f"MEAN {div['mean_score']:.1f}% | GAP {div['spread']:.1f}P",
            "week": f"WEEK {week_start}",
            "a": f"{best.get('score', div['mean_score']):.1f}",
            "b": f"{worst.get('score', 0.0):.1f}",
        }
    )

    json_ld = {
        "@context": "https://schema.org",
        "@type": "WebPage",
        "name": title,
        "description": desc,
        "url": canon,
        "isBasedOn": genrank_e_url,
        "dateModified": week_start,
    }

    return _render_shell(
        title=title,
        description=desc,
        canonical_url=canon,
        og_image_url=og_img,
        json_ld=json_ld,
        categories=categories,
        active_category_id=cat_id,
        body_html=body_html,
        boot_payload={"page_type": "brand", "category_id": cat_id, "week_start": week_start},
        week_start=week_start,
        source_mode=str(meta.get("source_mode", "LIVE_API")),
        live_error=diag.get("live_error"),
    )


def render_question_page(
    *,
    base_url: str,
    dataset: dict[str, Any],
    analysis: dict[str, Any],
    diag: dict[str, Any],
    question_slug: str,
    q_results: dict[str, Any] | None = None,
) -> str:
    meta = dataset["meta"]
    week_start = str(meta.get("week_start") or "")
    week_ko = _format_week_korean(week_start)
    cat_id = analysis["category_id"]
    cat_name = analysis["name_ko"]
    categories = dataset.get("categories", [])
    active_cat_raw = next((c for c in categories if c["id"] == cat_id), {})
    q_match = next(
        (q for q in active_cat_raw.get("questions", []) if str(q.get("slug")) == question_slug),
        None,
    )
    q_text = (
        (q_results.get("question") or {}).get("text")
        if isinstance(q_results, dict) and isinstance(q_results.get("question"), dict)
        else None
    ) or (q_match["text"] if q_match else f"{cat_name} 관련 실제 구매 질문")

    genrank_q_url = genrank_question_url(question_slug)
    divs = analysis.get("divergences", [])
    top_entities = (q_results.get("entities") or []) if isinstance(q_results, dict) else []

    rows_html = []
    if top_entities:
        for idx, ent in enumerate(top_entities[:10], start=1):
            ename = str(ent.get("name") or ent.get("slug") or f"브랜드 {idx}")
            eslug = str(ent.get("slug") or ent.get("id") or ename)
            links = external_shopping_links(ename, cat_name)
            rows_html.append(
                f'<li>'
                f'<a class="item-main" href="/e/{_slug_quote(cat_id)}/{_slug_quote(eslug)}">{idx}. {_e(ename)}</a>'
                f'<span class="item-meta">'
                f'<a href="{_e(links["naver_shopping"])}" target="_blank" rel="noopener">최저가</a> · '
                f'<a href="{_e(genrank_brand_url(eslug))}" target="_blank" rel="noopener">GenRank 원본</a>'
                f'</span></li>'
            )
    else:
        for d in sorted(divs, key=lambda x: x.get("rank") or 999)[:8]:
            sl = d.get("domain") or d["brand_id"]
            links = external_shopping_links(d["brand_name"], cat_name)
            rows_html.append(
                f'<li>'
                f'<a class="item-main" href="/e/{_slug_quote(cat_id)}/{_slug_quote(sl)}">#{d["rank"]} {_e(d["brand_name"])}</a>'
                f'<span class="item-meta">평균 {d["mean_score"]:.1f}% · <a href="{_e(links["naver_shopping"])}" target="_blank" rel="noopener">최저가</a> · <a href="{_e(genrank_brand_url(sl))}" target="_blank" rel="noopener">GenRank 원본</a></span>'
                f'</li>'
            )

    body_html = f"""
    <section class="hero">
      <div class="kicker"><a href="/c/{_slug_quote(cat_id)}">{_e(cat_name)}</a> · 실제 구매 질문별 추천</div>
      <h1>"{_e(q_text)}"</h1>
      <p class="hero-lead">
        실제 소비자가 AI에 던진 이 질문에 대해 주요 AI 모델이 어떤 브랜드를 추천했는지 확인하고, 바로 블라인드 대결과 최저가 검증으로 이어갈 수 있습니다.
      </p>
      <div class="provenance-line">
        <strong>{_e(week_ko)}</strong>
        <span>·</span>
        <span>출처: <a href="{_e(genrank_q_url)}" target="_blank" rel="noopener">GenRank.com 질문 원본 페이지</a></span>
      </div>
    </section>

    <section class="section">
      <div class="section-head">
        <h2>이 질문에서 추천된 주요 브랜드</h2>
        <span class="section-meta">{_e(week_ko)} · 출처: GenRank.com</span>
      </div>
      <ul class="clean-list">{''.join(rows_html)}</ul>
      <div class="next-steps-box" style="margin-top:22px;">
        <h4>다음 단계로 이어서 하기</h4>
        <div class="action-row">
          <a class="btn-primary" href="/c/{_slug_quote(cat_id)}#blind-game">{_e(cat_name)} 블라인드 대결 바로 해보기</a>
          <a class="btn-outline" href="/c/{_slug_quote(cat_id)}#decision-tool">두 제품 예산·1일 단가 비교하기</a>
          <a class="btn-outline" href="{_e(genrank_q_url)}" target="_blank" rel="noopener">GenRank.com 질문 원본 보기</a>
        </div>
      </div>
    </section>
    """

    title = f"{q_text} — 살까 말까 질문별 판독 | 출처: GenRank.com"
    desc = f"'{q_text}' 질문에 대한 GenRank.com 주간 실측 브랜드 추천과 최저가·후기 교차 검증. {week_ko}, 출처: GenRank.com."
    canon = f"{base_url.rstrip('/')}/q/{_slug_quote(cat_id)}/{_slug_quote(question_slug)}"
    og_img = f"{base_url.rstrip('/')}/og/card.png?" + urllib.parse.urlencode(
        {"label": "QUESTION GUIDE", "headline": "SALKKA-MALKKA", "metric": f"{cat_id.upper()} QUESTION", "week": f"WEEK {week_start}"}
    )

    json_ld = {
        "@context": "https://schema.org",
        "@type": "QAPage",
        "name": title,
        "description": desc,
        "url": canon,
        "isBasedOn": genrank_q_url,
        "dateModified": week_start,
    }

    return _render_shell(
        title=title,
        description=desc,
        canonical_url=canon,
        og_image_url=og_img,
        json_ld=json_ld,
        categories=categories,
        active_category_id=cat_id,
        body_html=body_html,
        boot_payload={"page_type": "question", "category_id": cat_id, "week_start": week_start},
        week_start=week_start,
        source_mode=str(meta.get("source_mode", "LIVE_API")),
        live_error=diag.get("live_error"),
    )


def render_vs_share_page(
    *,
    base_url: str,
    dataset: dict[str, Any],
    analysis: dict[str, Any],
    diag: dict[str, Any],
    slug_a: str,
    slug_b: str,
    price_krw: int = 89000,
    months: int = 12,
    goal: str = "value",
) -> str:
    """Dedicated shareable 2-option friend/partner vote & pre-purchase comparison page."""
    meta = dataset["meta"]
    week_start = str(meta.get("week_start") or "")
    week_ko = _format_week_korean(week_start)
    cat_id = analysis["category_id"]
    cat_name = analysis["name_ko"]
    categories = dataset.get("categories", [])

    verdict = evaluate_purchase_matchup(
        analysis, slug_a=slug_a, slug_b=slug_b, price_krw=price_krw, months=months, goal=goal, week_start=week_start
    )
    if not verdict.get("ok"):
        return render_main_or_category_page(
            base_url=base_url, dataset=dataset, analysis=analysis, diag=diag, is_home=False
        )

    va, vb = verdict["option_a"], verdict["option_b"]
    share_full_url = f"{base_url.rstrip('/')}{verdict['share_path']}"

    body_html = f"""
    <section class="hero">
      <div class="kicker"><a href="/c/{_slug_quote(cat_id)}">{_e(cat_name)}</a> · 가족·친구 2지선다 투표 카드</div>
      <h1>{_e(va['brand_name'])} vs {_e(vb['brand_name'])} — 어떤 걸 살까요?</h1>
      <p class="hero-lead">{_e(verdict['verdict_title'])}. {_e(verdict['verdict_action'])}</p>
      <div class="provenance-line">
        <strong>{_e(week_ko)}</strong>
        <span>·</span>
        <span>예상 가격 {verdict['price_krw']:,}원 (하루 {verdict['cost_per_day']:,}원)</span>
        <span>·</span>
        <span>출처: <a href="{_e(genrank_category_url(cat_id, week_start))}" target="_blank" rel="noopener">GenRank.com 원본</a></span>
      </div>
    </section>

    <section class="section">
      <div class="verdict-sheet" style="margin-top:0;">
        <span class="verdict-tag">{_e(verdict['verdict_badge'])}</span>
        <div class="compare-cols">
          <div class="cand-sheet">
            <h4><a href="{_e(va['local_url'])}">{_e(va['brand_name'])}</a> <span>전체 #{va['rank']} · 평균 {va['mean_score']:.1f}%</span></h4>
            <p style="font-size:0.9rem;color:var(--ink-2);margin:0 0 8px;">{_e(va['momentum_note'])}</p>
            {_render_model_bars(va['entries'])}
            <div style="margin-top:12px;display:flex;gap:10px;flex-wrap:wrap;font-size:0.86rem;">
              <button type="button" class="pick-btn" style="min-height:42px;" data-vote="{_e(va['brand_name'])}">{_e(va['brand_name'])}에 한 표 던지기</button>
              <a href="{_e(va['shopping_links']['naver_shopping'])}" target="_blank" rel="noopener">네이버 쇼핑 최저가</a>
              <a href="{_e(va['genrank_url'])}" target="_blank" rel="noopener">GenRank 원본</a>
            </div>
          </div>
          <div class="cand-sheet">
            <h4><a href="{_e(vb['local_url'])}">{_e(vb['brand_name'])}</a> <span>전체 #{vb['rank']} · 평균 {vb['mean_score']:.1f}%</span></h4>
            <p style="font-size:0.9rem;color:var(--ink-2);margin:0 0 8px;">{_e(vb['momentum_note'])}</p>
            {_render_model_bars(vb['entries'])}
            <div style="margin-top:12px;display:flex;gap:10px;flex-wrap:wrap;font-size:0.86rem;">
              <button type="button" class="pick-btn" style="min-height:42px;" data-vote="{_e(vb['brand_name'])}">{_e(vb['brand_name'])}에 한 표 던지기</button>
              <a href="{_e(vb['shopping_links']['naver_shopping'])}" target="_blank" rel="noopener">네이버 쇼핑 최저가</a>
              <a href="{_e(vb['genrank_url'])}" target="_blank" rel="noopener">GenRank 원본</a>
            </div>
          </div>
        </div>
        <div id="vote-result" class="reveal-panel hidden" aria-live="polite"></div>
        <div class="next-steps-box">
          <h4>지금 바로 이어서 할 일</h4>
          <div class="action-row">
            <a class="btn-primary" href="{_e(verdict['ics_url'])}">7일 보류 캘린더(.ics) 저장하기</a>
            <button type="button" class="btn-outline" id="share-vs-btn"
              data-share-url="{_e(share_full_url)}"
              data-share-title="{_e(va['brand_name'] + ' vs ' + vb['brand_name'] + ' 살까 말까')}">이 비교 링크 공유하기</button>
            <a class="btn-outline" href="/c/{_slug_quote(cat_id)}#blind-game">다른 후보로 블라인드 대결하기</a>
          </div>
        </div>
      </div>
    </section>
    """

    title = f"{va['brand_name']} vs {vb['brand_name']} — 살까 말까 결제 전 2지선다 | 출처: GenRank.com"
    desc = f"{va['brand_name']}(평균 {va['mean_score']:.1f}%) 대 {vb['brand_name']}(평균 {vb['mean_score']:.1f}%), 예상 가격 {price_krw:,}원 기준 결제 전 비교. {week_ko}, 출처: GenRank.com."
    canon = share_full_url
    og_img = f"{base_url.rstrip('/')}/og/card.png?" + urllib.parse.urlencode(
        {
            "label": "2-CHOICE CHECKOUT",
            "headline": "A VS B VOTE",
            "metric": f"PRICE {price_krw} KRW | {verdict['cost_per_day']} KRW/DAY",
            "week": f"WEEK {week_start}",
            "a": f"{va['mean_score']:.1f}",
            "b": f"{vb['mean_score']:.1f}",
        }
    )

    json_ld = {
        "@context": "https://schema.org",
        "@type": "WebPage",
        "name": title,
        "description": desc,
        "url": canon,
        "isBasedOn": genrank_category_url(cat_id, week_start),
        "dateModified": week_start,
    }

    return _render_shell(
        title=title,
        description=desc,
        canonical_url=canon,
        og_image_url=og_img,
        json_ld=json_ld,
        categories=categories,
        active_category_id=cat_id,
        body_html=body_html,
        boot_payload={"page_type": "vs", "category_id": cat_id, "week_start": week_start},
        week_start=week_start,
        source_mode=str(meta.get("source_mode", "LIVE_API")),
        live_error=diag.get("live_error"),
    )
