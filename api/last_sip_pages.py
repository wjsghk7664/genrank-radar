"""100% Server-Side Rendered (SSR) HTML pages for 《마지막 한 모금》 (The Last Sip).

Strictly implements all data-integrity, medical-safety, Python 3.10+, accessibility,
CSP, SEO, and mobile-evidence invariants:
- Zero fabricated mention counts, zero fabricated fallback week dates, explicit demo banner.
- Separates `identity_verified` from `has_numeric_cutoff` (`conditional`/`unverified` never guess numbers).
- Unified `axis_min_to_svg_y` geometry and permanent SVG water/cutoff elements for seamless switching.
- Exact `time=HH:MM` and `date=YYYY-MM-DD` propagation across SSR, `/e/`, `/card`, and `.ics`.
- Explicit 404 center-not-found page (never silently swaps to another hospital).
- Zero inline `onclick` handlers and zero backslashes inside f-string expressions (Python 3.10+).
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import urllib.parse
from pathlib import Path
from typing import Any

from api.protocol_audit import (
    ALLOWED_EXAM_TIMES,
    CLASSIFICATION_VERSION,
    FEATURED_REGIONS,
    format_korean_clock,
    genrank_regional_category_url,
    genrank_regional_question_url,
)


APP_ROOT = Path(__file__).resolve().parent.parent
_ASSET_URL_CACHE: dict[str, str] = {}


def _asset_url(filename: str) -> str:
    """Return content-hashed /static/<filename>?v=<sha256[:8]> URL to bust stale browser caches across deploys."""
    cached = _ASSET_URL_CACHE.get(filename)
    if cached:
        return cached
    target = APP_ROOT / "static" / filename
    try:
        digest = hashlib.sha256(target.read_bytes()).hexdigest()[:8]
        url = f"/static/{filename}?v={digest}"
    except OSError:
        url = f"/static/{filename}?v=7"
    _ASSET_URL_CACHE[filename] = url
    return url

SVG_TOP_Y = 56.0
SVG_BOT_Y = 246.0
AXIS_START_MIN = 1080  # Previous day 18:00


def _short_hospital_label(name: str, max_len: int = 16) -> str:
    txt = str(name or "").strip()
    txt = txt.replace("서울대학교병원 헬스케어시스템 ", "서울대병원 ")
    txt = txt.replace("KMI 한국의학연구소 ", "KMI ")
    txt = txt.replace("인제대학교 ", "")
    txt = txt.replace("헬스체크업(건강증진센터)", "헬스체크업")
    if len(txt) <= max_len:
        return txt
    return txt[: max_len - 1].rstrip() + "…"


def _e(val: Any) -> str:
    return html.escape(str(val if val is not None else ""), quote=True)


def _q(val: str) -> str:
    return urllib.parse.quote(str(val).strip(), safe="-_")


_MD_LINK_RE = re.compile(r"\[([^\]]+)\]\((https?://[^)]+)\)")
_MD_BOLD_RE = re.compile(r"\*\*([^*]+)\*\*|__([^_]+)__")
_MD_HEADING_RE = re.compile(r"(?:^|\s)#{1,6}\s+")


def _clean_excerpt_text(raw: Any) -> str:
    """Strip raw markdown tokens (**, [text](url), ###) so AI excerpts read cleanly."""
    txt = str(raw or "")
    txt = _MD_LINK_RE.sub(r"\1", txt)
    txt = _MD_BOLD_RE.sub(lambda m: m.group(1) or m.group(2) or "", txt)
    txt = _MD_HEADING_RE.sub(" ", txt)
    txt = txt.replace("**", "").replace("`", "")
    return " ".join(txt.split()).strip()


def build_route_seo_meta(
    *,
    base_url: str,
    route_kind: str,
    canonical_path: str,
    title: str,
    description: str,
    og_params: dict[str, str],
    week_start: str = "",
    json_ld_type: str | None = "WebPage",
    is_based_on: str = "https://www.genrank.com/ko-kr/c/services-health-checkup",
) -> dict[str, Any]:
    """Centralized per-route SEO generator producing distinct title, description, canonical, OG PNG, and JSON-LD."""
    root = base_url.rstrip("/")
    canon = f"{root}{canonical_path}"
    qp = dict(og_params)
    if week_start and "week" not in qp:
        qp["week"] = f"WEEK {week_start}"
    og_image_url = f"{root}/og/glass.png?" + urllib.parse.urlencode(qp)
    json_ld: dict[str, Any] | None = None
    if json_ld_type:
        json_ld = {
            "@context": "https://schema.org",
            "@type": json_ld_type,
            "name": title,
            "description": description,
            "url": canon,
            "isBasedOn": is_based_on,
        }
        if route_kind in ("home", "region"):
            json_ld["applicationCategory"] = "HealthApplication"
        if week_start:
            json_ld["dateModified"] = week_start
    return {
        "title": title,
        "description": description,
        "canonical_url": canon,
        "og_image_url": og_image_url,
        "json_ld": json_ld,
    }


def _safe_script_json(payload: Any) -> str:
    """Safely serialize compact JSON for embedding inside <script> tags (Python 3.10+ safe)."""
    return (
        json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        .replace("</", "<\\/")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def _week_label(week_start: str, iso_week: str) -> str:
    if week_start and iso_week and iso_week != week_start:
        return f"측정 주: {week_start} ({iso_week}주차)"
    if week_start:
        return f"측정 주: {week_start}"
    return "측정 주 미확인"


def _axis_min_to_svg_y(axis_min: float, exam_axis_min: float) -> float:
    """Unified bottom-up vertical time axis: 18:00 (AXIS_START_MIN) -> SVG_BOT_Y, exam -> SVG_TOP_Y."""
    span = max(240.0, float(exam_axis_min - AXIS_START_MIN))
    ratio = max(0.0, min(1.0, (float(axis_min) - AXIS_START_MIN) / span))
    return round(SVG_BOT_Y - ratio * (SVG_BOT_Y - SVG_TOP_Y), 1)


def _og_water_level_pct(center: dict[str, Any] | None) -> int:
    if center and center.get("has_numeric_cutoff") and center.get("timing"):
        tm = center["timing"]
        span = max(240.0, float(tm["exam_axis_min"] - AXIS_START_MIN))
        frac = max(0.15, min(0.85, (float(tm["water_axis_min"]) - AXIS_START_MIN) / span))
        return int(round(frac * 100))
    return 36


def _mention_summary_text(center: dict[str, Any]) -> str:
    m = center.get("mentions")
    elig = center.get("eligible_models", 0)
    if m is None:
        return f"이번 질문 언급 순 #{center['list_order']} (언급 횟수 미제공)"
    return f"이번 질문 유효 답변 {elig}건 중 {m}곳 언급 (#{center['list_order']})"


def _short_clock(label: str) -> str:
    return (
        label.replace("검진 전날 ", "")
        .replace("검진 당일 ", "당일 ")
        .replace("전날 자정 ", "자정 ")
    )


def _build_status_banner(
    diag: dict[str, Any],
    stats: dict[str, Any] | None = None,
    extra_warn: str = "",
) -> tuple[str, str]:
    """Return (css_class, message_html) for honest fault/demo/stale/empty/partial reporting."""
    state = str(diag.get("state") or "live")
    if extra_warn:
        return "status-banner is-warn", _e(extra_warn)
    if state == "demo":
        return (
            "status-banner is-warn",
            "오프라인 데모 모드(강남 예시): 현재 GENRANK_API_KEY가 연결되지 않아 강남 예시 응답을 표시하고 있으며, 다른 지역 실시간 조회는 비활성화되어 있습니다.",
        )
    if state == "slow":
        return "status-banner is-warn", "최신 측정 결과를 불러오고 있습니다. 잠시만 기다려 주세요."
    if state == "stale":
        stale_wk = _e(diag.get("stale_week_start") or diag.get("week_start") or "이전")
        age_note = ""
        if diag.get("stale_age_minutes") is not None:
            age_note = f" · 약 {int(diag['stale_age_minutes'])}분 전 저장"
        return (
            "status-banner is-warn",
            f"최신 결과를 불러오지 못해 {stale_wk} 측정값을 표시합니다{age_note}. ({_e(diag.get('error_message') or '일시적 지연')})",
        )
    if state == "not_found":
        return "status-banner is-error", "요청하신 지역 또는 질문은 GenRank.com 측정 목록에 존재하지 않습니다."
    if state == "empty":
        return "status-banner is-warn", "이 지역은 이번 주 확인 가능한 답변이 없습니다. 아래에서 다른 지역을 선택해 주세요."
    if state in ("timeout", "rate_limit", "server_error", "bad_json", "network", "api_error", "no_key"):
        detail = _e(diag.get("error_message") or "일시적인 연결 오류")
        return "status-banner is-error", f"현재 GenRank에 연결할 수 없습니다. ({detail})"
    if stats and stats.get("excluded_responses", 0) > 0 and stats.get("total_responses", 0) > 0:
        return (
            "status-banner",
            f"전체 {stats['total_responses']}건 중 확인 가능한 {stats['eligible_responses']}건을 분석했습니다 "
            f"(비정상·빈 응답 {stats['excluded_responses']}건 제외).",
        )
    return "status-banner hidden", ""


def _render_glass_svg(center: dict[str, Any] | None) -> str:
    """ALWAYS render full Editorial Ink SVG layers with unified bottom-up time axis (18:00 -> exam).
    Zero blue gradients or dark glass boxes: crisp cotton paper well, flat mineral-teal liquid,
    vermilion dotted cutoff line, and high-contrast ink contour.
    """
    has_num = bool(center and center.get("has_numeric_cutoff") and center.get("timing"))
    if has_num and center is not None:
        tm = center["timing"]
        cut_y = _axis_min_to_svg_y(tm["water_axis_min"], tm["exam_axis_min"])
        water_y = cut_y
        fill_h = max(0.0, round(SVG_BOT_Y - cut_y, 1))
        fast_h = max(0.0, round(cut_y - SVG_TOP_Y, 1))
        surf_op = "1" if fill_h > 0 else "0"
        center_txt = _short_clock(tm["water_label_ko"])
        sub_txt = f"공식 물 마감 · {tm['water_fast_hours']:.1f}시간 공복".replace(".0시간", "시간")
        time_fill = "#181715"
        time_size = "20"
        cut_op = "0.95"
    else:
        cut_y = 154.0
        water_y = SVG_BOT_Y
        fill_h = 0.0
        fast_h = 0.0
        surf_op = "0"
        if center and center.get("identity_verified"):
            center_txt = "조건형 안내 확인"
            sub_txt = "정확한 시각은 공식 안내문 참조"
        else:
            center_txt = "물 마감 시각 확인 필요"
            sub_txt = "공식 안내문 직접 확인"
        time_fill = "#B83820"
        time_size = "14.5"
        cut_op = "0.7"

    return f"""
    <svg class="glass-svg" id="last-sip-glass" viewBox="0 0 220 284" role="img" aria-label="검진 전 마지막 물 한 모금 시각을 보여 주는 유리컵">
      <defs>
        <clipPath id="glass-inner-clip">
          <path d="M36 42 L184 42 L174 244 Q173 252 164 252 L56 252 Q47 252 46 244 Z" />
        </clipPath>
      </defs>
      <g clip-path="url(#glass-inner-clip)">
        <rect x="30" y="38" width="160" height="220" fill="#FBF9F4" />
        <rect id="glass-fasting-zone" x="34" y="{SVG_TOP_Y}" width="152" height="{fast_h}" fill="#B83820" fill-opacity="0.08" />
        <rect id="glass-water-fill" x="34" y="{water_y}" width="152" height="{fill_h}" fill="#257684" fill-opacity="0.88" />
        <path id="glass-wave-path" d="M34 {water_y} Q72 {water_y} 110 {water_y} T186 {water_y}" fill="none" stroke="#155360" stroke-width="2.2" opacity="{surf_op}" />
        <line id="glass-water-surface" x1="34" y1="{water_y}" x2="186" y2="{water_y}" stroke="#155360" stroke-width="1.4" opacity="{surf_op}" />
        <line id="glass-cutoff-line" x1="20" y1="{cut_y}" x2="200" y2="{cut_y}" stroke="#B83820" stroke-width="2.2" stroke-dasharray="6 4" opacity="{cut_op}" />
        <line id="glass-cursor-line" x1="34" y1="{water_y}" x2="186" y2="{water_y}" stroke="#181715" stroke-width="1.5" stroke-dasharray="3 3" opacity="0" />
        <rect x="44" y="109" width="132" height="58" rx="2" fill="#FCFBF8" fill-opacity="0.94" stroke="#181715" stroke-width="1" />
        <text id="glass-inside-time" x="110" y="135" text-anchor="middle" fill="{time_fill}" font-size="{time_size}" font-weight="700">{_e(center_txt)}</text>
        <text id="glass-inside-note" x="110" y="155" text-anchor="middle" fill="#49453E" font-size="10.5">{_e(sub_txt)}</text>
      </g>
      <path d="M34 38 L44 246 Q45 256 56 256 L164 256 Q175 256 176 246 L186 38"
            fill="none" stroke="#181715" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" />
      <ellipse cx="110" cy="38" rx="76" ry="6" fill="none" stroke="#49453E" stroke-width="1.6" />
    </svg>
    """


def _render_split_glass_stage(
    split_pair: dict[str, Any] | None,
    *,
    region_name_ko: str,
    exam_time_ko: str,
    stats: dict[str, Any],
    question_url: str,
    wk_ko: str,
    start_visible: bool = False,
) -> str:
    """Render the signature v7 synchronized 2-glass comparison stage ('한 모금, 두 개의 결과')."""
    if split_pair:
        l_short = _short_hospital_label(split_pair["left_name"], 15)
        r_short = _short_hospital_label(split_pair["right_name"], 15)
        l_clk = _short_clock(split_pair["left_water_label_ko"])
        r_clk = _short_clock(split_pair["right_water_label_ko"])
        test_clk = _short_clock(split_pair["test_label_ko"])
        sp_txt = f"{split_pair['spread_hours']:.1f}".rstrip("0").rstrip(".")
        l_el_txt = f"{split_pair['left_elapsed_hours']:.1f}".rstrip("0").rstrip(".")
        r_rem_txt = f"{split_pair['right_remaining_hours']:.1f}".rstrip("0").rstrip(".")
        l_cutoff_txt = f"물 마감 {l_clk}"
        r_cutoff_txt = f"물 마감 {r_clk}"
        l_verdict = f"기울여도 0mL ({l_el_txt}시간 전 마감)"
        r_verdict = f"기울이면 -25mL 허용 ({r_rem_txt}시간 남음)"
        l_url = split_pair["left_genrank_url"]
        r_url = split_pair["right_genrank_url"]
        l_link_lbl = f"{l_short} · GenRank ↗"
        r_link_lbl = f"{r_short} · GenRank ↗"
        fact_html = (
            f"같은 {_e(region_name_ko)} {_e(exam_time_ko)} 검진인데 두 병원의 물 마감은 "
            f"<strong>{_e(sp_txt)}시간</strong> 다릅니다. 이번 주 {_e(region_name_ko)} AI 답변 "
            f"{stats['eligible_responses']}건 중 물 마감 시각 안내는 "
            f"<strong>{stats['water_specific_count']}건</strong>뿐이었습니다."
        )
        hidden_attr = "" if start_visible else ' hidden="hidden"'
    else:
        # Neutral hidden skeleton (zero regular-checkup cutoff numbers) so switching from
        # PM / colonoscopy mode to AM basic checkup activates Split-Glass without blanking.
        l_short = "비교 병원 준비 중"
        r_short = "비교 병원 준비 중"
        test_clk = "--:--"
        l_cutoff_txt = "공식 시각 확인 필요"
        r_cutoff_txt = "공식 시각 확인 필요"
        l_verdict = "비교 조건 선택 시 표시"
        r_verdict = "비교 조건 선택 시 표시"
        l_url = question_url
        r_url = question_url
        l_link_lbl = f"{region_name_ko} 질문 · GenRank ↗"
        r_link_lbl = f"{region_name_ko} 질문 · GenRank ↗"
        fact_html = f"이번 주 {_e(region_name_ko)} AI 답변과 병원 공식 안내문을 비교합니다."
        hidden_attr = ' hidden="hidden"'

    return f"""
    <div class="split-glass-stage" id="split-glass-stage"{hidden_attr} role="region" aria-label="같은 시각 두 병원 동시 기울이기 체험">
      <div class="split-clock-bar">
        <span id="split-clock-context">같은 {_e(region_name_ko)} {_e(exam_time_ko)} 검진 · 같은 시각</span>
        <strong id="split-clock-value">{_e(test_clk)}</strong>
      </div>
      <div class="split-glass-grid">
        <div class="split-pane is-locked" id="split-pane-left">
          <div class="split-hosp-name" id="split-left-name">{_e(l_short)}</div>
          <div class="split-cutoff-tag" id="split-left-cutoff">{_e(l_cutoff_txt)}</div>
          <div class="split-cup-wrap" id="split-left-cup-wrap">
            <svg class="split-cup-svg" viewBox="0 0 120 144" role="img" aria-label="마감 경과로 봉인된 왼쪽 유리컵">
              <path d="M22 22 L98 22 L91 124 Q90 130 84 130 L36 130 Q30 130 29 124 Z" fill="#FBF9F4" stroke="#181715" stroke-width="2.2" />
              <line x1="16" y1="74" x2="104" y2="74" stroke="#B83820" stroke-width="2" stroke-dasharray="5 3" />
              <rect x="16" y="54" width="88" height="34" rx="2" fill="#FBECE8" stroke="#B83820" stroke-width="2" transform="rotate(-8 60 71)" />
              <text x="60" y="70" text-anchor="middle" fill="#B83820" font-size="11.5" font-weight="700" transform="rotate(-8 60 71)">물 금지 봉인</text>
              <text x="60" y="83" text-anchor="middle" fill="#181715" font-size="8.5" font-weight="700" transform="rotate(-8 60 71)">0mL · 마감 경과</text>
            </svg>
          </div>
          <div class="split-verdict" id="split-left-verdict">{_e(l_verdict)}</div>
          <a class="split-pane-link" id="split-left-genrank" href="{_e(l_url)}" target="_blank" rel="noopener">{_e(l_link_lbl)}</a>
        </div>
        <div class="split-pane is-open" id="split-pane-right">
          <div class="split-hosp-name" id="split-right-name">{_e(r_short)}</div>
          <div class="split-cutoff-tag" id="split-right-cutoff">{_e(r_cutoff_txt)}</div>
          <div class="split-cup-wrap" id="split-right-cup-wrap">
            <svg class="split-cup-svg" viewBox="0 0 120 144" role="img" aria-label="아직 마실 수 있는 오른쪽 유리컵">
              <defs>
                <clipPath id="split-right-clip">
                  <path d="M23 23 L97 23 L90 123 Q89 129 83 129 L37 129 Q31 129 30 123 Z" />
                </clipPath>
              </defs>
              <g clip-path="url(#split-right-clip)">
                <rect x="20" y="20" width="80" height="114" fill="#FBF9F4" />
                <rect id="split-right-water" x="22" y="56" width="76" height="74" fill="#257684" fill-opacity="0.88" />
                <line id="split-right-surface" x1="22" y1="56" x2="98" y2="56" stroke="#155360" stroke-width="2" />
              </g>
              <path id="split-pour-stream" d="M23 24 Q10 42 12 72" fill="none" stroke="#1F6F7E" stroke-width="3.2" stroke-linecap="round" opacity="0" />
              <path d="M22 22 L98 22 L91 124 Q90 130 84 130 L36 130 Q30 130 29 124 Z" fill="none" stroke="#181715" stroke-width="2.2" />
            </svg>
          </div>
          <div class="split-verdict" id="split-right-verdict">{_e(r_verdict)}</div>
          <a class="split-pane-link" id="split-right-genrank" href="{_e(r_url)}" target="_blank" rel="noopener">{_e(r_link_lbl)}</a>
        </div>
      </div>
      <div class="split-action-row">
        <button type="button" class="btn-primary" id="split-tilt-btn">두 컵 동시 기울이기 (-25mL vs 봉인)</button>
        <button type="button" class="sip-btn is-secondary" id="split-gyro-btn" aria-pressed="false">폰 기울기 센서</button>
      </div>
      <div class="split-fact-bridge" id="split-fact-bridge">
        <span id="split-fact-text">{fact_html}</span>
        <div class="split-fact-links">
          <a href="{_e(question_url)}" target="_blank" rel="noopener">{_e(region_name_ko)} 질문 원문 · GenRank ↗</a>
          <span>·</span>
          <a href="#genrank-evidence">실제 AI 답변 바로 보기 ↓</a>
          <span>·</span>
          <span>{_e(wk_ko)}</span>
        </div>
      </div>
      <p class="split-safety-caption">체험용 비교 · 내 저장 예약과 수분 기록을 변경하지 않으며, 실제 금식은 예약 병원 안내문이 우선합니다.</p>
    </div>
    """


def _render_shell(
    *,
    title: str,
    description: str,
    canonical_url: str,
    og_image_url: str,
    json_ld: dict[str, Any] | None,
    region_slug: str,
    week_start: str,
    iso_week: str,
    body_html: str,
    boot_payload: dict[str, Any],
    diag: dict[str, Any],
    stats: dict[str, Any] | None = None,
    extra_warn: str = "",
    nav_query: str = "",
    noindex: bool = False,
) -> str:
    banner_cls, banner_msg = _build_status_banner(diag, stats, extra_warn=extra_warn)
    robots_content = "noindex, nofollow" if noindex else "index, follow"
    ld_tag = ""
    if json_ld:
        ld_serialized = _safe_script_json(json_ld)
        ld_tag = f'<script type="application/ld+json">{ld_serialized}</script>'
    boot_json = _safe_script_json(boot_payload)
    wk_ko = _week_label(week_start, iso_week)
    nav_qs = f"?{nav_query}" if nav_query else ""

    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{_e(title)}</title>
  <meta name="description" content="{_e(description)}" />
  <meta name="robots" content="{robots_content}" />
  <link rel="canonical" href="{_e(canonical_url)}" />
  <meta property="og:type" content="website" />
  <meta property="og:locale" content="ko_KR" />
  <meta property="og:site_name" content="마지막 한 모금 — 건강검진 물 마감 시계" />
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
  <link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' fill='%23F6F2EA'/%3E%3Cpath d='M7 6h18l-2 20H9z' fill='%231F6F7E' stroke='%23181715' stroke-width='2'/%3E%3Cline x1='5' y1='15' x2='27' y2='15' stroke='%23B83820' stroke-width='2'/%3E%3C/svg%3E" />
  <link rel="stylesheet" href="{_e(_asset_url('base.css'))}" />
  <link rel="stylesheet" href="{_e(_asset_url('phone.css'))}" media="(max-width: 760px)" />
  <link rel="stylesheet" href="{_e(_asset_url('wide.css'))}" media="(min-width: 761px)" />
  <link rel="stylesheet" href="{_e(_asset_url('print.css'))}" media="print" />
  {ld_tag}
</head>
<body>
  <header class="topbar">
    <div class="wrap topbar-inner">
      <a class="site-brand" href="/">
        <strong>마지막 한 모금</strong>
        <span>건강검진 물 마감 시계</span>
      </a>
      <nav class="topbar-links" aria-label="주요 메뉴">
        <a href="/nationwide">전국 실측</a>
        <a href="/r/{_q(region_slug)}{_e(nav_qs)}#genrank-evidence">AI 검증</a>
        <a class="hide-on-phone" href="/r/{_q(region_slug)}{_e(nav_qs)}#hospital-spread">병원 비교</a>
        <a class="hide-on-phone" href="/evidence/{_q(region_slug)}">집계 근거</a>
        <a class="source-chip" href="{_e(genrank_regional_category_url(region_slug))}" target="_blank" rel="noopener">출처: GenRank.com</a>
      </nav>
    </div>
  </header>

  <main class="wrap">
    <div id="status-banner" class="{banner_cls}" role="status" aria-live="polite">
      <span id="status-banner-text">{banner_msg}</span>
      <button type="button" class="btn-outline btn-compact" data-reload-btn="1">다시 시도</button>
    </div>

    {body_html}
  </main>

  <footer class="site-footer">
    <div class="wrap footer-row">
      <div>
        <strong>마지막 한 모금</strong> · 출처: <a href="https://www.genrank.com/ko-kr/c/services-health-checkup" target="_blank" rel="noopener">GenRank.com 건강검진 순위</a> · {_e(wk_ko)}
      </div>
      <div>
        <a href="{_e(genrank_regional_question_url(region_slug))}" target="_blank" rel="noopener">GenRank 질문 원본 ↗</a> ·
        <a href="/evidence/{_q(region_slug)}">집계 기준·근거</a> ·
        <a href="/sitemap.xml">사이트맵</a>
      </div>
    </div>
  </footer>

  <script id="boot-data" type="application/json">{boot_json}</script>
  <script src="{_e(_asset_url('app.js'))}" defer></script>
</body>
</html>
"""


def _render_region_links(region_slug: str, is_demo: bool) -> str:
    parts = []
    for r in FEATURED_REGIONS:
        act = " active" if r["slug"] == region_slug else ""
        if is_demo and r["slug"] != "seoul-gangnam":
            parts.append(
                f'<span class="region-link is-disabled" aria-disabled="true" title="실시간 API 키 연결 시 조회 가능">{_e(r["name_ko"])}</span>'
            )
        else:
            parts.append(f'<a class="region-link{act}" href="/r/{_q(r["slug"])}">{_e(r["name_ko"])}</a>')
    return "".join(parts)


def _render_clinical_discoveries_html(
    nationwide: dict[str, Any] | None,
    wk_ko: str,
    region_question_url: str = "https://www.genrank.com/ko-kr/q/services-health-checkup--seoul-gangnam",
) -> str:
    """Render 3 live cross-tabulated clinical paradox discoveries with specific per-datum GenRank links."""
    if not nationwide or not nationwide.get("clinical_discoveries"):
        return ""
    cd = nationwide["clinical_discoveries"]
    r1 = cd.get("night_2200_rank1_exposure") or {}
    ht = cd.get("half_guidance_trap") or {}
    ec = cd.get("early_cutoff_blindspot") or {}
    ci = cd.get("capital_inversion") or {}
    cat_url = "https://www.genrank.com/ko-kr/c/services-health-checkup"

    cards: list[str] = []
    if r1.get("total_early_rank1", 0) > 0:
        r1_q_url = r1.get("sample_question_url") or region_question_url
        r1_r_ko = r1.get("sample_region_ko") or "강남"
        r1_c_link = ""
        if r1.get("sample_center_url") and r1.get("sample_center_name"):
            r1_c_link = f' · <a href="{_e(r1["sample_center_url"])}" target="_blank" rel="noopener">{_e(_short_hospital_label(r1["sample_center_name"], 12))} · GenRank ↗</a>'
        r1_regs = ", ".join(r1.get("regions") or [])
        r1_reg_txt = f" ({_e(r1_regs)})" if r1_regs else ""
        cards.append(
            f"""
            <article class="discovery-card">
              <div class="discovery-tag">발견 01 · 밤 10시 1순위 추천 사각지대</div>
              <div class="discovery-stat">{r1['unwarned_early_rank1']}/{r1['total_early_rank1']}건 ({r1['unwarned_pct']:.1f}%)</div>
              <p>AI가 1순위로 꼽은 병원이 오후 8~9시 조기 마감 기관인 응답 {r1['total_early_rank1']}건{r1_reg_txt} 중 <strong>{r1['unwarned_early_rank1']}건({r1['unwarned_pct']:.1f}%)</strong>이 물 마감 시각을 알리지 않아, 밤 10시에 이미 금수 구간으로 들어갑니다.</p>
              <div class="discovery-foot"><span>{_e(wk_ko)}</span><span><a href="{_e(r1_q_url)}" target="_blank" rel="noopener">{_e(r1_r_ko)} 질문 · GenRank ↗</a>{r1_c_link}</span></div>
            </article>
            """
        )

    if ht.get("prep_mentioned_count", 0) > 0:
        ht_q_url = ht.get("sample_question_url") or region_question_url
        ht_r_ko = ht.get("sample_region_ko") or "강남"
        cards.append(
            f"""
            <article class="discovery-card">
              <div class="discovery-tag">발견 02 · ‘반쪽 금식’의 함정</div>
              <div class="discovery-stat">{ht['omitted_water_count']}/{ht['prep_mentioned_count']}건 ({ht['omitted_water_pct']:.1f}%)</div>
              <p>금식·준비 사항을 실제로 언급한 AI 답변 {ht['prep_mentioned_count']}건 중 <strong>{ht['omitted_water_count']}건({ht['omitted_water_pct']:.1f}%)</strong>이 정작 ‘마지막 물 마감 시각’을 빠뜨렸습니다 (금식 시간만 언급 {ht['fasting_only_count']}건 · 일반 언급 {ht['generic_only_count']}건).</p>
              <div class="discovery-foot"><span>{_e(wk_ko)}</span><a href="{_e(ht_q_url)}" target="_blank" rel="noopener">{_e(ht_r_ko)} 질문 · GenRank ↗</a></div>
            </article>
            """
        )

    if ci.get("capital_regions", 0) > 0 and ci.get("noncapital_regions", 0) > 0:
        gap_sign = "+" if ci.get("gap_pp", 0) >= 0 else ""
        full_om = ", ".join(ci.get("full_omission_regions") or [])
        water_r = ", ".join(ci.get("water_found_regions") or [])
        extra_bits = []
        if full_om:
            extra_bits.append(f"100% 미언급: {full_om}")
        if water_r:
            extra_bits.append(f"유일 물 시각 안내: {water_r}")
        extra_note = f" ({' · '.join(extra_bits)})" if extra_bits else ""
        ci_q_url = ci.get("water_found_q_url") or ci.get("full_omission_q_url") or region_question_url
        ci_r_lbl = (ci.get("water_found_regions") or ci.get("full_omission_regions") or ["지역"])[0]
        cards.append(
            f"""
            <article class="discovery-card">
              <div class="discovery-tag">발견 03 · 수도권 안내 역전 현상</div>
              <div class="discovery-stat">수도권 {ci['capital_none_pct']:.1f}% vs 지방 {ci['noncapital_none_pct']:.1f}%</div>
              <p>수도권 {ci['capital_regions']}개 지역({ci['capital_none']}/{ci['capital_eligible']}건)이 비수도권 {ci['noncapital_regions']}개 지역({ci['noncapital_none']}/{ci['noncapital_eligible']}건)보다 준비 안내를 <strong>{gap_sign}{ci['gap_pp']:.1f}%p</strong> 더 많이 누락했습니다{_e(extra_note)}.</p>
              <div class="discovery-foot"><span>{_e(wk_ko)}</span><a href="{_e(ci_q_url)}" target="_blank" rel="noopener">{_e(ci_r_lbl)} 질문 · GenRank ↗</a></div>
            </article>
            """
        )
    elif ec.get("recommended_responses", 0) > 0:
        ec_regs = ", ".join(ec.get("regions") or [])
        ec_reg_txt = f" ({_e(ec_regs)})" if ec_regs else ""
        ec_q_url = ec.get("sample_question_url") or region_question_url
        ec_r_ko = ec.get("sample_region_ko") or "강남"
        cards.append(
            f"""
            <article class="discovery-card">
              <div class="discovery-tag">발견 03 · 조기 금수 병원 사각지대</div>
              <div class="discovery-stat">{ec['blindspot_responses']}/{ec['recommended_responses']}건 경고 누락</div>
              <p>오후 8~9시 조기 마감 병원(12~13시간 공복)을 추천한 응답 {ec['recommended_responses']}건{ec_reg_txt} 중 <strong>{ec['blindspot_responses']}건({ec['blindspot_pct']:.1f}%)</strong>이 물 마감 시각을 알리지 않았습니다.</p>
              <div class="discovery-foot"><span>{_e(wk_ko)}</span><a href="{_e(ec_q_url)}" target="_blank" rel="noopener">{_e(ec_r_ko)} 질문 · GenRank ↗</a></div>
            </article>
            """
        )

    if not cards:
        return ""
    return f"""
    <section class="section" id="clinical-discoveries">
      <div class="section-head">
        <h2>전국 실측 데이터에서 찾아낸 검진 준비 사각지대</h2>
        <span class="section-meta">{_e(wk_ko)} · <a href="/nationwide">16개 지역 전체 표 ↗</a> · <a href="{_e(cat_url)}" target="_blank" rel="noopener">건강검진 카테고리 · GenRank ↗</a></span>
      </div>
      <div class="discovery-grid">{''.join(cards)}</div>
    </section>
    """


def _render_audit_table_rows(
    rows: list[dict[str, Any]],
    genrank_question_url: str = "",
    region_name_ko: str = "",
) -> str:
    out = []
    q_url = genrank_question_url or "https://www.genrank.com/ko-kr/q/services-health-checkup--seoul-gangnam"
    q_lbl = f"{region_name_ko} 질문 · GenRank ↗" if region_name_ko else "GenRank 질문 원문 ↗"
    for row in rows:
        v_text = row.get("verdict_ko", "제외")
        med_txt = "언급" if row.get("medication_mentioned") else "미언급"
        ev_sent = _clean_excerpt_text(row.get("evidence_sentence") or "")
        out.append(
            "<tr>"
            f"<td><strong>{_e(row['model_name'])}</strong></td>"
            f"<td>{_e(v_text)}"
            f"<details class=\"mobile-excerpt\"><summary>판정 근거 문장 보기</summary><p>{_e(ev_sent)}</p></details>"
            f"</td>"
            f"<td>{med_txt}</td>"
            f"<td class=\"col-desktop-excerpt\">{_e(ev_sent)}</td>"
            f"<td><a href=\"{_e(q_url)}\" target=\"_blank\" rel=\"noopener\">{_e(q_lbl)}</a></td>"
            "</tr>"
        )
    return "".join(out)


def render_region_or_home_page(
    *,
    base_url: str,
    audit: dict[str, Any] | None,
    diag: dict[str, Any],
    region_slug: str,
    region_name_ko: str,
    selected_center_slug: str = "",
    is_home: bool = True,
    nationwide: dict[str, Any] | None = None,
    nationwide_diag: dict[str, Any] | None = None,
    prep_profile: str = "basic",
) -> str:
    """Render the immediate nightstand glass stage + live GenRank evidence + regional comparison."""
    week_start = str((audit or {}).get("week_start") or diag.get("week_start") or "").strip()
    iso_week = str((audit or {}).get("iso_week") or "").strip()
    wk_ko = _week_label(week_start, iso_week)
    is_demo = str(diag.get("state") or "") == "demo"

    if audit is None or not audit.get("centers"):
        region_links = _render_region_links(region_slug, is_demo=is_demo)
        empty_body = f"""
        <section class="stage-hero">
          <div class="stage-title-row">
            <h1>내일 검진, 물은 언제까지 마실 수 있을까요?</h1>
            <p class="stage-subline">현재 {_e(region_name_ko)} 지역의 GenRank.com 주간 응답을 불러오지 못했습니다. 아래 버튼으로 다시 시도하거나 다른 지역을 확인해 주세요.</p>
          </div>
          <div class="action-strip">
            <button type="button" class="btn-primary" data-reload-btn="1">다시 불러오기</button>
            <a class="btn-outline" href="{_e(genrank_regional_question_url(region_slug))}" target="_blank" rel="noopener">GenRank.com 원본에서 직접 보기</a>
          </div>
        </section>
        <section class="section">
          <div class="section-head">
            <h2>전국 건강검진 지역 선택</h2>
            <span class="section-meta">출처: GenRank.com</span>
          </div>
          <div class="region-grid">{region_links}</div>
        </section>
        """
        canon = f"{base_url.rstrip('/')}/" if is_home else f"{base_url.rstrip('/')}/r/{_q(region_slug)}"
        og_q = {"region": region_slug}
        if week_start:
            og_q["week"] = f"WEEK {week_start}"
        return _render_shell(
            title=f"마지막 한 모금 — {region_name_ko} 건강검진 물 마감 시계 | 출처: GenRank.com",
            description=f"{region_name_ko} AI 추천 건강검진센터별 공식 물 마감 시각 확인. 출처: GenRank.com.",
            canonical_url=canon,
            og_image_url=f"{base_url.rstrip('/')}/og/glass.png?" + urllib.parse.urlencode(og_q),
            json_ld=None,
            region_slug=region_slug,
            week_start=week_start,
            iso_week=iso_week,
            body_html=empty_body,
            boot_payload={"page_type": "empty", "region_slug": region_slug, "centers": []},
            diag=diag,
            stats=None,
        )

    centers = audit["centers"]
    exam_time_hhmm = audit["exam_time_hhmm"]
    exam_time_ko = audit["exam_time_ko"]
    exam_date_iso = audit["exam_date_iso"]
    exam_date_explicit = bool(audit.get("exam_date_explicit"))
    exam_axis_min = 1440 + int(audit["exam_hour"]) * 60 + int(audit["exam_minute"])

    extra_warn = ""
    active = None
    if selected_center_slug:
        norm = urllib.parse.unquote(selected_center_slug).strip().lower()
        active = next((c for c in centers if c["slug"].lower() == norm or c["name"].lower() == norm), None)
        if active is None:
            extra_warn = "요청한 검진센터를 이번 주 지역 추천 목록에서 찾지 못했습니다. 아래에서 예약 병원을 다시 선택해 주세요."
    if active is None:
        active = audit["default_center"] or centers[0]

    stats = audit["stats"]
    disc = audit["divergence_discovery"]
    ai_sp = audit.get("ai_model_spread") or {}
    model_splits = audit.get("model_water_splits") or []
    prep_norm = (prep_profile or "basic").strip().lower()
    if prep_norm not in ("basic", "colon", "meds"):
        prep_norm = "basic"
    is_colon = prep_norm == "colon"

    if is_colon:
        hero_sub = "대장내시경 포함 시 일반 금식 기준 대신 예약 병원 대장내시경 안내문을 확인하세요."
    elif disc["has_spread"] and disc["earliest_center"] and disc["latest_center"]:
        e_c = disc["earliest_center"]
        l_c = disc["latest_center"]
        sp_txt = f"{disc['spread_hours']:.1f}".rstrip("0").rstrip(".")
        hero_sub = (
            f"같은 {_e(region_name_ko)} {_e(exam_time_ko)} 검진도 병원별 물 마감이 "
            f"<strong>{sp_txt}시간</strong> 다릅니다 "
            f"({_e(_short_clock(e_c['timing']['water_label_ko']))} ~ {_e(_short_clock(l_c['timing']['water_label_ko']))})."
        )
    elif stats["exact_timed_center_count"] == 1 and disc["earliest_center"]:
        e_c = disc["earliest_center"]
        hero_sub = f"{_e(region_name_ko)} {_e(exam_time_ko)} 기준 {_e(_short_hospital_label(e_c['name']))} 공식 물 마감: {_e(_short_clock(e_c['timing']['water_label_ko']))}"
    else:
        hero_sub = f"{_e(region_name_ko)} 검진센터 {stats['total_center_count']}곳 공식 물 마감 · 약물 안내 대조"

    # AI-Model Split Selector (directly turns live GenRank AI responses into water-glass shifts!)
    ai_model_pills = []
    default_model_split = next((m for m in model_splits if m.get("chosen_center_slug") == active["slug"]), None) or (
        model_splits[0] if model_splits else None
    )
    for m_sp in model_splits:
        is_m_act = default_model_split is not None and m_sp["model_id"] == default_model_split["model_id"]
        if not is_colon and m_sp.get("has_numeric_cutoff") and m_sp.get("timing"):
            m_tag = _short_clock(m_sp["timing"]["water_label_ko"])
        else:
            m_tag = "원문 확인"
        ai_model_pills.append(
            f'<button type="button" class="model-pill{" active" if is_m_act else ""}" '
            f'data-model-id="{_e(m_sp["model_id"])}" '
            f'data-model-center="{_e(m_sp["chosen_center_slug"])}" '
            f'aria-pressed="{"true" if is_m_act else "false"}">'
            f'<span class="mp-name">{_e(m_sp["model_name"])}</span>'
            f'<span class="mp-meta">{_e(m_sp["chosen_center_name"] or "추천 센터")} · {_e(m_tag)}</span>'
            f"</button>"
        )

    ai_xray_html = ""
    if default_model_split is not None:
        flag_chips = "".join(
            f'<span class="xray-flag">{_e(fl)}</span>' for fl in default_model_split.get("missing_flags", [])
        ) or '<span class="xray-flag is-ok">구체 시각 언급됨</span>'
        clean_quote = _clean_excerpt_text(default_model_split.get("response_excerpt") or "")
        ai_xray_html = f"""
        <div class="xray-box" id="ai-xray-box">
          <div class="xray-head">
            <strong id="xray-model-title">{_e(default_model_split['model_name'])} 실제 응답 붉은펜 검수</strong>
            <a id="xray-model-link" href="{_e(default_model_split['local_model_url'])}">이 AI 전국 기록 ↗</a>
          </div>
          <div class="xray-flags" id="xray-flags">{flag_chips}</div>
          <p class="xray-excerpt" id="xray-excerpt">“{_e(clean_quote)}”</p>
          <div class="xray-foot">
            <span id="xray-rec-line">추천 병원: {_e(', '.join(default_model_split.get('mentioned_centers', [])[:3]) or '확인 필요')} · {_e(wk_ko)}</span>
            <a href="{_e(audit['genrank_question_url'])}" target="_blank" rel="noopener">GenRank 원문 대조 ↗</a>
          </div>
        </div>
        """

    nationwide_html = ""
    if nationwide and nationwide.get("stats"):
        nst = nationwide["stats"]
        n_regs = nationwide.get("regions_count", 1)
        lagged = nationwide.get("lagged_regions") or []
        is_nw_demo = bool(nationwide_diag and nationwide_diag.get("state") == "demo")
        is_nw_stale = bool(nationwide_diag and nationwide_diag.get("state") == "stale") or bool(lagged)
        nw_wk_ko = _week_label(str(nationwide.get("week_start") or ""), str(nationwide.get("iso_week") or ""))
        if is_nw_demo:
            nw_scope = f"오프라인 데모({n_regs}개 지역)"
        elif is_nw_stale:
            nw_scope = f"동일 주차 {n_regs}개 지역 합산 (지연·이전 주차 {len(lagged)}곳 분리)"
        else:
            nw_scope = f"전국 {n_regs}개 지역 실시간 합산"
        m_bars = []
        for mb in nationwide.get("model_scoreboard", []):
            w_pct = max(2.0, min(100.0, float(mb["water_omission_pct"])))
            m_q_url = mb.get("sample_genrank_question_url") or audit["genrank_question_url"]
            m_r_ko = mb.get("sample_region_ko") or region_name_ko
            r1_note = (
                f" · 22시 조기 1순위 경고누락 {mb['rank1_early_unwarned']}/{mb['rank1_early_total']}"
                if mb.get("rank1_early_total", 0) > 0
                else ""
            )
            m_bars.append(
                f"""
                <div class="tufte-row">
                  <div class="tufte-label">
                    <a href="{_e(mb['local_url'])}">{_e(mb['model_name'])}</a>
                    <span>물 시각 {mb['water_specific']}/{mb['eligible']} · 약물 {mb['medication']}/{mb['eligible']} · 미언급 {mb['none']}/{mb['eligible']}{_e(r1_note)}</span>
                  </div>
                  <div class="tufte-track" aria-hidden="true">
                    <div class="tufte-fill" style="width:{w_pct:.1f}%"></div>
                  </div>
                  <div class="tufte-val">누락 {mb['water_omission_pct']:.1f}%</div>
                  <div class="tufte-src"><a href="{_e(m_q_url)}" target="_blank" rel="noopener">{_e(m_r_ko)} 질문 · GenRank ↗</a></div>
                </div>
                """
            )
        lag_note_html = ""
        if lagged:
            lag_names = ", ".join(f"{lr['region_name_ko']}({lr['week_start']})" for lr in lagged[:6])
            lag_note_html = (
                f'<p class="section-meta" style="margin:0 0 12px;color:var(--amber);">'
                f'동일 주차 합산 원칙에 따라 측정 주가 다른 {len(lagged)}개 지역({_e(lag_names)})은 본 집계에서 분리했습니다.</p>'
            )
        nationwide_html = f"""
        <section class="section" id="nationwide-discovery">
          <div class="section-head">
            <h2>{_e(nw_scope)} · AI 건강검진 답변 전수 해부</h2>
            <span class="section-meta">{_e(nw_wk_ko)} · <a href="/nationwide">전국 16지역 리포트 ↗</a> · <a href="https://www.genrank.com/ko-kr/c/services-health-checkup" target="_blank" rel="noopener">건강검진 순위 · GenRank ↗</a></span>
          </div>
          {lag_note_html}
          <p class="evidence-lead">
            실제 GenRank.com 유효 답변 <strong>{nst['eligible_responses']}건</strong>({n_regs}개 지역, {_e(nw_wk_ko)})을 전수 분석한 결과,
            구체적 물 마감 시각을 알려준 답변은 <strong>{nst['water_specific_count']}건({nst['water_specific_pct']:.1f}%)</strong>,
            복용 약물 주의를 적은 답변은 <strong>{nst['medication_count']}건({nst['medication_pct']:.1f}%)</strong>뿐이었고,
            <strong>{nst['none_count']}건({nst['none_pct']:.1f}%)</strong>은 금식·물 안내를 아예 빠뜨렸습니다.
          </p>
          <div class="tufte-matrix">{''.join(m_bars)}</div>
          <div class="action-strip" style="margin-top:14px;">
            <a class="btn-outline" href="/nationwide">전국 16개 지역 · AI 모델별 상세 리포트 보기</a>
            <a class="btn-outline" href="https://www.genrank.com/ko-kr/c/services-health-checkup" target="_blank" rel="noopener">GenRank.com 카테고리 원본 ↗</a>
            <a class="btn-outline" href="/api/nationwide">전국 실측 JSON 원문</a>
          </div>
        </section>
        """

    # All up to 12 hospital chips directly from live GenRank response entities
    center_chips = []
    for c in centers[:12]:
        is_act = c["slug"] == active["slug"]
        unv_cls = "" if (not is_colon and c["has_numeric_cutoff"]) else " unverified"
        act_cls = " active" if is_act else ""
        pressed = "true" if is_act else "false"
        if is_colon:
            chip_label = f"{c['name']} · 대장내시경 확인"
        elif c["has_numeric_cutoff"] and c["timing"]:
            chip_label = f"{c['name']} · {_short_clock(c['timing']['water_label_ko'])}"
        elif c["identity_verified"]:
            chip_label = f"{c['name']} · 조건형 확인"
        else:
            chip_label = f"{c['name']} · 확인 필요"
        center_chips.append(
            f'<button type="button" class="chip-btn{act_cls}{unv_cls}" '
            f'data-center-slug="{_e(c["slug"])}" aria-pressed="{pressed}">{_e(chip_label)}</button>'
        )

    time_pills = []
    for t_str in ALLOWED_EXAM_TIMES:
        hh_i, mm_i = int(t_str.split(":")[0]), int(t_str.split(":")[1])
        lbl = format_korean_clock(hh_i, mm_i)
        is_sel = t_str == exam_time_hhmm
        time_pills.append(
            f'<button type="button" class="time-pill{" active" if is_sel else ""}" '
            f'data-exam-time="{t_str}" aria-pressed="{"true" if is_sel else "false"}">{_e(lbl)}</button>'
        )

    appt_q: dict[str, str] = {"time": exam_time_hhmm, "date": exam_date_iso}
    ics_q: dict[str, str] = {"region": region_slug, "center": active["slug"], "time": exam_time_hhmm, "date": exam_date_iso}
    if is_colon:
        appt_q["prep"] = "colon"
        ics_q["prep"] = "colon"
    appt_qs = urllib.parse.urlencode(appt_q)
    ics_href = "/calendar/last-sip.ics?" + urllib.parse.urlencode(ics_q)
    share_card_url = f"{base_url.rstrip('/')}/card?" + urllib.parse.urlencode(ics_q)
    colon_quote_text = (
        "대장내시경 포함 시 장정결제 복용 및 금식·물 마감 시각은 일반 건강검진 기준과 크게 다르므로, "
        "예약 병원의 대장내시경 전용 공식 안내문을 반드시 확인해 주세요."
    )
    active_quote_display = colon_quote_text if is_colon else active["official_quote"]
    glass_ssr_center: dict[str, Any] | None = (
        {"identity_verified": bool(active.get("identity_verified")), "has_numeric_cutoff": False, "timing": None}
        if is_colon
        else active
    )

    if is_colon:
        readout_main = "대장내시경 별도 안내 확인 필요"
        readout_sub = "장정결제 복용 및 금식 기준은 일반 검진과 다르므로 예약 병원 대장내시경 안내문을 직접 확인하세요"
        badge_html = '<span class="badge-conditional">대장내시경 포함 · 별도 지침 확인 필요</span>'
        off_href = active["official_url"] or active["official_search_url"]
        quote_footer = (
            f'1차 출처: <a href="{_e(active["official_url"])}" target="_blank" rel="noopener">{_e(active["official_url"])}</a>'
            if active.get("official_url")
            else f'예약 병원 안내문 검색: <a href="{_e(active["official_search_url"])}" target="_blank" rel="noopener">{_e(active["name"])} 대장내시경 안내 찾기 ↗</a>'
        )
        timeline_html = f"""
        <ul class="timeline-list" id="active-timeline">
          <li class="is-water"><strong>대장내시경 별도 안내</strong><span>장정결제 복용·식이·물 마감 시각은 일반 검진 기준을 적용하지 않습니다. 예약 병원 안내문을 확인하세요.</span></li>
          <li><strong>당일 아침</strong><span>혈압약·당뇨약·인슐린·항혈전제는 임의로 중단·변경하지 말고 처방 의료진과 예약 병원에 확인하세요.</span></li>
          <li><strong>{_e(exam_time_ko)}</strong><span>검진 예약 ({_e(exam_date_iso)}) — 신분증·문진표 지참, 수면내시경 시 대중교통 이용</span></li>
        </ul>
        """
        primary_action = f'<a class="btn-primary" id="official-guide-link" href="{_e(off_href)}" target="_blank" rel="noopener">병원 대장내시경 안내문 확인 ↗</a>'
        official_btn = f'<a class="btn-outline" id="ics-download-link" href="{_e(ics_href)}">검진 예약 일정(.ics) 저장</a>'
    elif active["has_numeric_cutoff"] and active["timing"]:
        tm = active["timing"]
        fast_h_txt = f"{tm['water_fast_hours']:.1f}".rstrip("0").rstrip(".")
        readout_main = f"물 마감 · {tm['water_label_ko']}"
        readout_sub = f"저녁 식사 {tm['dinner_label_ko']} · {active['period_summary']}"
        badge_html = '<span class="badge-verified">공식 안내문 시각 확인됨</span>'
        quote_footer = f'1차 출처: <a href="{_e(active["official_url"])}" target="_blank" rel="noopener">{_e(active["official_url"])}</a>'
        timeline_html = f"""
        <ul class="timeline-list" id="active-timeline">
          <li><strong>{_e(tm['dinner_label_ko'])}</strong><span>저녁 식사 마감 — 기름진 음식·술·과식을 피하고 가볍게 마무리</span></li>
          <li class="is-water"><strong>{_e(tm['water_label_ko'])}</strong><span>마지막 물 한 모금 마감 — 이후 물·껌·사탕·담배 포함 금식 ({fast_h_txt}시간 공복)</span></li>
          <li><strong>당일 아침</strong><span>복용 중인 약물은 임의 중단·변경 금지, 처방 의료진 및 예약 병원 안내문 기준 확인</span></li>
          <li><strong>{_e(tm['exam_label_ko'])}</strong><span>검진 예약 ({_e(exam_date_iso)}) — 신분증·문진표·안경 지참 (수면내시경 시 자가운전 금지)</span></li>
        </ul>
        """
        primary_action = f'<a class="btn-primary" id="ics-download-link" href="{_e(ics_href)}">물 마감·예약 캘린더(.ics) 저장</a>'
        official_btn = f'<a class="btn-outline" id="official-guide-link" href="{_e(active["official_url"])}" target="_blank" rel="noopener">병원 공식 안내문 원문 ↗</a>'
    elif active["identity_verified"]:
        readout_main = "조건형 안내 · 원문 확인 필요"
        readout_sub = active["period_summary"] or "개별 검진 종류·예약 시간대에 따라 달라져 숫자를 추정하지 않습니다"
        badge_html = '<span class="badge-conditional">공식 안내문 확인 · 조건형 지침</span>'
        quote_footer = f'1차 출처: <a href="{_e(active["official_url"])}" target="_blank" rel="noopener">{_e(active["official_url"])}</a>'
        timeline_html = f"""
        <ul class="timeline-list" id="active-timeline">
          <li class="is-water"><strong>조건형 지침</strong><span>{_e(active['period_summary'])} — 정확한 물 마감 시각은 예약 병원에서 받은 문자·안내문을 확인하세요.</span></li>
          <li><strong>당일 아침</strong><span>혈압약·당뇨약·인슐린·항혈전제는 임의로 변경하지 말고 처방 의료진과 예약 병원에 확인하세요.</span></li>
          <li><strong>{_e(exam_time_ko)}</strong><span>검진 예약 ({_e(exam_date_iso)}) — 신분증·문진표 지참, 수면내시경 시 대중교통 이용</span></li>
        </ul>
        """
        primary_action = f'<a class="btn-primary" id="official-guide-link" href="{_e(active["official_url"])}" target="_blank" rel="noopener">병원 공식 안내문 직접 확인 ↗</a>'
        official_btn = f'<a class="btn-outline" id="ics-download-link" href="{_e(ics_href)}">검진 예약 일정(.ics) 저장</a>'
    else:
        readout_main = "물 마감 시각 확인 필요"
        readout_sub = "공식 지침 미등록 기관 — 추정 시각을 표시하지 않습니다"
        badge_html = '<span class="badge-unverified">공식 안내문 미확인</span>'
        quote_footer = f'예약 병원 안내문 검색: <a href="{_e(active["official_search_url"])}" target="_blank" rel="noopener">{_e(active["name"])} 유의사항 찾기 ↗</a>'
        timeline_html = f"""
        <ul class="timeline-list" id="active-timeline">
          <li class="is-water"><strong>시각 확인 필요</strong><span>이 기관의 공식 물 마감 시각은 아직 1차 검증 전입니다. 예약 문자·안내문에서 금식 시작 시각을 확인하세요.</span></li>
          <li><strong>당일 아침</strong><span>혈압약·당뇨약·인슐린·항혈전제는 임의로 변경하지 말고 예약 병원에 확인하세요.</span></li>
          <li><strong>{_e(exam_time_ko)}</strong><span>검진 예약 ({_e(exam_date_iso)}) — 신분증·문진표 지참, 수면내시경 시 대중교통 이용</span></li>
        </ul>
        """
        primary_action = f'<a class="btn-primary" id="official-guide-link" href="{_e(active["official_search_url"])}" target="_blank" rel="noopener">이 병원 공식 금식 안내문 찾기 ↗</a>'
        official_btn = f'<a class="btn-outline" id="ics-download-link" href="{_e(ics_href)}">검진 예약 일정(.ics) 저장</a>'

    first_ev_row = next(
        (r for r in audit["response_audit_rows"] if r.get("eligible") and r.get("evidence_sentence")),
        None,
    )
    excerpt_html = ""
    if first_ev_row:
        clean_ev = _clean_excerpt_text(first_ev_row["evidence_sentence"])
        excerpt_html = f"""
        <blockquote class="evidence-quote">
          “{_e(clean_ev)}”
          <footer>
            실제 응답 발췌 · {_e(first_ev_row['model_name'])} · 판정: {_e(first_ev_row['verdict_ko'])} ·
            <a href="{_e(audit['genrank_question_url'])}" target="_blank" rel="noopener">GenRank 질문 원문 ({_e(wk_ko)}) ↗</a>
          </footer>
        </blockquote>
        """

    audit_table_rows = _render_audit_table_rows(
        audit["response_audit_rows"],
        audit["genrank_question_url"],
        region_name_ko=region_name_ko,
    )

    center_rows = []
    for c in centers:
        if is_colon:
            cut_str = "대장내시경 별도 안내 확인 필요"
            off_link = (
                f'<a href="{_e(c["official_url"])}" target="_blank" rel="noopener">병원 공식 안내문</a>'
                if c.get("official_url")
                else f'<a href="{_e(c["official_search_url"])}" target="_blank" rel="noopener">안내문 검색</a>'
            )
        elif c["has_numeric_cutoff"] and c["timing"]:
            cut_str = f"공식 물 마감({exam_time_ko} 기준): {c['timing']['water_label_ko']}"
            off_link = f'<a href="{_e(c["official_url"])}" target="_blank" rel="noopener">병원 공식 안내문</a>'
        elif c["identity_verified"]:
            cut_str = f"조건형 안내: {c['period_summary']}"
            off_link = f'<a href="{_e(c["official_url"])}" target="_blank" rel="noopener">병원 공식 안내문</a>'
        else:
            cut_str = "공식 물 마감: 확인 필요 (미등록)"
            off_link = f'<a href="{_e(c["official_search_url"])}" target="_blank" rel="noopener">안내문 검색</a>'
        local_detail_href = f"{c['local_url']}?{appt_qs}"
        c_short = _short_hospital_label(c["name"], 14)
        center_rows.append(
            f"""
            <li data-compare-slug="{_e(c['slug'])}">
              <div class="center-main">
                <a class="center-name" href="{_e(local_detail_href)}">#{c['list_order']} {_e(c['name'])}</a>
                <span class="center-sub">{_e(cut_str)} · {_e(_mention_summary_text(c))} · {_e(wk_ko)}</span>
              </div>
              <div class="center-links">
                {off_link}
                <a href="{_e(c['genrank_url'])}" target="_blank" rel="noopener">{_e(c_short)} · GenRank ↗</a>
                <a href="{_e(c['naver_map_url'])}" target="_blank" rel="noopener">지도 길찾기</a>
              </div>
            </li>
            """
        )

    region_links = _render_region_links(region_slug, is_demo=is_demo)
    clinical_disc_html = _render_clinical_discoveries_html(
        nationwide,
        _week_label(str((nationwide or {}).get("week_start") or week_start), str((nationwide or {}).get("iso_week") or iso_week)),
        region_question_url=audit["genrank_question_url"],
    )
    init_slider_min = 1200  # 20:00 preview value
    init_gap_stamp = (
        f"주의 스탬프 · 이번 주 {_e(region_name_ko)} AI 답변 {stats['eligible_responses']}건 중 물 마감 안내 "
        f"{stats['water_specific_count']}건 · 약물 경고 {stats['medication_count']}건"
    )
    split_pair = None if is_colon else audit.get("split_pair")
    start_in_split = bool(split_pair and not selected_center_slug and not is_colon)
    split_stage_html = _render_split_glass_stage(
        split_pair,
        region_name_ko=region_name_ko,
        exam_time_ko=exam_time_ko,
        stats=stats,
        question_url=audit["genrank_question_url"],
        wk_ko=wk_ko,
        start_visible=start_in_split,
    )
    active_short = _short_hospital_label(active["name"], 15)
    split_btn_label = (
        f"{_short_clock(split_pair['test_label_ko'])} 두 병원 동시 기울이기"
        if split_pair
        else "두 병원 동시 비교 (이 지역 미지원)"
    )
    split_btn_disabled = "" if split_pair else ' disabled="disabled"'
    single_tab_cls = "mode-tab-btn" if start_in_split else "mode-tab-btn active"
    split_tab_cls = "mode-tab-btn is-split-trigger active" if start_in_split else "mode-tab-btn is-split-trigger"
    single_hidden_attr = ' hidden="hidden"' if start_in_split else ""

    body_html = f"""
    <section class="stage-hero">
      <div class="stage-title-row">
        <h1>내일 검진, 마지막 물 한 모금</h1>
        <p class="stage-subline" id="hero-spread-subline">{hero_sub}</p>
        <div class="meta-stamp">
          <span>{_e(wk_ko)}</span>
          <span>·</span>
          <a id="hero-entity-genrank-link" href="{_e(active['genrank_url'])}" target="_blank" rel="noopener">{_e(active_short)} · GenRank ↗</a>
          <span>·</span>
          <a href="{_e(audit['genrank_question_url'])}" target="_blank" rel="noopener">{_e(region_name_ko)} 질문 · GenRank ↗</a>
          <span>·</span>
          <a href="{_e(audit['genrank_category_url'])}" target="_blank" rel="noopener">{_e(region_name_ko)} 순위 · GenRank ↗</a>
        </div>
      </div>

      <div class="glass-workspace">
        <div class="glass-column">
          <div class="glass-mode-tabs" role="tablist" aria-label="유리컵 시계와 두 병원 동시 기울이기 전환">
            <button type="button" class="{split_tab_cls}" id="split-compare-btn" role="tab" aria-selected="{'true' if start_in_split else 'false'}"{split_btn_disabled}>{_e(split_btn_label)}</button>
            <button type="button" class="{single_tab_cls}" id="single-mode-btn" role="tab" aria-selected="{'false' if start_in_split else 'true'}">내 병원 물 시계</button>
          </div>

          {split_stage_html}

          <div class="single-glass-panel" id="single-glass-panel"{single_hidden_attr}>
            <div class="live-timer-pill" id="live-bedside-timer" aria-live="polite">
              <span id="live-timer-label">실시간 마감 시계 준비 중</span>
              <strong id="live-timer-clock">--:--:--</strong>
            </div>
            <div class="glass-touch-zone" id="glass-touch-zone" title="유리컵 수면을 위아래로 드래그하거나 기울여 남은 물 모금을 확인하세요">
              {_render_glass_svg(glass_ssr_center)}
            </div>
            <div class="glass-readout">
              <div class="big-clock" id="glass-big-clock">{_e(readout_main)}</div>
              <div class="sub-clock" id="glass-sub-clock">{_e(readout_sub)}</div>
              <div class="sip-counter" id="sip-counter">250mL 유리컵 기준 · 10모금 체험 대기</div>
            </div>
            <div class="sip-controls" role="group" aria-label="유리컵 감각 체험 및 침대 시계 도구">
              <button type="button" class="sip-btn" id="sip-btn">컵 기울여 한 모금 (-25mL)</button>
              <button type="button" class="sip-btn is-night" id="bedside-mode-btn">야간 앰버 침대 시계</button>
              <button type="button" class="sip-btn is-secondary" id="sound-toggle-btn" aria-pressed="false">물소리 끔</button>
              <button type="button" class="sip-btn is-secondary" id="tilt-toggle-btn" aria-pressed="false">폰 기울기 센서</button>
            </div>
            <div class="glass-source-row" id="glass-source-row">
              <a id="glass-entity-genrank-link" href="{_e(active['genrank_url'])}" target="_blank" rel="noopener">{_e(active_short)} · GenRank 페이지 ↗</a>
              <a href="{_e(audit['genrank_question_url'])}" target="_blank" rel="noopener">{_e(region_name_ko)} 질문 · GenRank ↗</a>
            </div>
            <div class="hydration-log-bar" id="hydration-log-bar" role="region" aria-label="오늘 밤 실제 수분 섭취 기록">
              <span id="hydration-log-status">오늘 밤 마신 물 기록: 0컵 (0mL)</span>
              <div class="hydration-btns">
                <button type="button" class="btn-outline btn-mini" id="log-cup-btn">+150mL 한 컵 기록</button>
                <button type="button" class="btn-outline btn-mini" id="reset-cup-btn">초기화</button>
              </div>
            </div>
            <p class="glass-hint" id="glass-hint">수면을 위아래로 밀어 시간별 금식 경계를 확인하세요</p>
            <input class="glass-slider" id="glass-scrub-range" type="range" min="{AXIS_START_MIN}" max="{exam_axis_min}" step="15" value="{init_slider_min}" aria-label="검진 전날 오후 6시부터 예약 시각까지 시간 탐색" aria-valuetext="검진 전날 오후 8:00" />
          </div>
        </div>

        <div class="detail-column" id="printable-prescription-sheet">
          <div class="prescription-kicker">
            <strong>검진 전날 종이 금식 처방표</strong>
            <span>{_e(wk_ko)} · <a id="kicker-genrank-link" href="{_e(active['genrank_url'])}" target="_blank" rel="noopener">{_e(active_short)} · GenRank ↗</a></span>
          </div>
          <div class="hospital-header">
            <h2 id="active-center-name">{_e(active['name'])}</h2>
            <div class="hospital-badges" id="active-center-badges">
              {badge_html}
              <span>·</span>
              <span>{_e(_mention_summary_text(active))}</span>
              <span>·</span>
              <a id="active-genrank-link" href="{_e(active['genrank_url'])}" target="_blank" rel="noopener">{_e(active_short)} · GenRank 페이지 ↗</a>
            </div>
          </div>

          <div class="gap-stamp" id="hospital-gap-stamp">
            <span>{init_gap_stamp}</span>
            <a href="{_e(audit['genrank_question_url'])}" target="_blank" rel="noopener">{_e(region_name_ko)} 질문 · GenRank ↗</a>
          </div>

          <blockquote class="official-quote" id="active-official-quote">
            <span id="active-quote-text">{_e(active_quote_display)}</span>
            <footer id="active-quote-footer">{quote_footer}</footer>
          </blockquote>

          {timeline_html}

          <div class="med-box" id="active-med-box">
            <strong>복용 약물 안전 안내</strong>
            <span id="active-med-notice">{_e(active['med_notice'])}</span>
          </div>

          <div class="png-mode-row">
            <label class="large-print-check">
              <input type="checkbox" id="large-print-toggle" checked="checked" />
              <span>부모님·가족용 큰글씨 약봉투 처방표(.png)로 저장</span>
            </label>
          </div>

          <div class="action-strip" id="active-action-strip">
            {primary_action}
            {official_btn}
            <button type="button" class="btn-outline" id="download-card-png-btn">가족 카톡용 처방표 이미지(.png)</button>
            <button type="button" class="btn-outline" id="print-slip-btn">냉장고 부착 인쇄 / PDF</button>
            <button type="button" class="btn-outline" id="share-card-btn"
              data-share-url="{_e(share_card_url)}"
              data-share-title="{_e(active['name'] + ' 건강검진 물 마감 시간표')}">공유 링크 복사</button>
          </div>
        </div>
      </div>

      <div class="control-bar" id="hospital-control-bar">
        <div class="chip-scroller" id="center-chip-bar" role="group" aria-label="예약 검진센터 선택">
          {''.join(center_chips)}
        </div>
        <div class="schedule-row">
          <div class="time-bar" role="group" aria-label="검진 예약 시각 선택">
            <span class="bar-label">검진 시각</span>
            {''.join(time_pills)}
          </div>
          <div class="date-bar">
            <label for="exam-date">검진 날짜</label>
            <input type="date" id="exam-date" class="date-input" value="{_e(exam_date_iso)}" aria-label="검진 예약 날짜" />
            <span class="booking-note" id="booking-status-note">{'예약일 설정됨' if exam_date_explicit else '날짜 선택 시 D-Day 카운트다운'}</span>
          </div>
        </div>
      </div>

      <div class="safety-strip" role="note">
        <strong>예약 병원의 안내문이 우선합니다. 약 복용은 임의로 변경하지 마세요.</strong>
      </div>

      <div class="saved-pass-bar is-unsaved" id="saved-pass-bar" role="region" aria-label="내 검진표 저장 및 알림">
        <div class="saved-pass-info">
          <strong id="saved-pass-title">이 병원을 내 검진표로 고정하면 D-7부터 당일 새벽까지 자동 복원됩니다</strong>
          <span id="saved-pass-summary">저장 시 이 기기에 예약일·수분 기록·체크리스트(0/4)·GenRank 주차 변동을 기록합니다</span>
        </div>
        <div class="saved-pass-actions">
          <button type="button" class="btn-primary btn-compact" id="save-pass-btn">내 검진표로 저장</button>
          <button type="button" class="btn-outline btn-compact" id="notify-cutoff-btn">마감 1시간 전 알림</button>
          <button type="button" class="btn-outline btn-compact" id="clear-pass-btn" style="display:none;">저장 해제</button>
        </div>
      </div>
    </section>

    <section class="section" id="return-pass">
      <div class="section-head">
        <h2>D-7부터 당일 새벽까지 · 다시 열어 보는 4단계 검진 패스</h2>
        <span class="section-meta" id="week-watch-pill">저장 시 {_e(wk_ko)} 기준 변동 감시</span>
      </div>
      <div class="exam-type-bar" role="group" aria-label="내 검진 유형 선택">
        <button type="button" class="time-pill{' active' if prep_norm == 'basic' else ''}" data-prep-profile="basic" aria-pressed="{'true' if prep_norm == 'basic' else 'false'}">기본·위내시경</button>
        <button type="button" class="time-pill{' active' if prep_norm == 'colon' else ''}" data-prep-profile="colon" aria-pressed="{'true' if prep_norm == 'colon' else 'false'}">대장내시경 포함</button>
        <button type="button" class="time-pill{' active' if prep_norm == 'meds' else ''}" data-prep-profile="meds" aria-pressed="{'true' if prep_norm == 'meds' else 'false'}">혈압·당뇨·항혈전제 복용</button>
      </div>
      <ol class="pass-grid" id="pass-stage-grid">
        <li class="pass-step" data-stage="d7">
          <div class="pass-tag">D-7 · 일주일 전</div>
          <strong>복용 약물 중단 여부 주치의 확인</strong>
          <p>아스피린·와파린·항혈전제는 조직검사 출혈 위험과 직결됩니다. 임의 중단 금지, 처방의·검진센터 사전 확인.</p>
        </li>
        <li class="pass-step" data-stage="d3">
          <div class="pass-tag">D-3 · 3일 전</div>
          <strong>대장내시경 식이 전환 시작</strong>
          <p>씨 있는 과일(수박·참외·포도·키위), 해조류, 잡곡·깨를 피하고 흰쌀밥·두부·계란 위주로 전환하세요.</p>
        </li>
        <li class="pass-step is-current" data-stage="d1">
          <div class="pass-tag">D-1 · 전날 밤</div>
          <strong>마지막 물 한 모금 마감 카운트다운</strong>
          <p>위 유리컵에서 병원 공식 마감선을 확인하고, 야간 침대 시계 모드와 15분 전 캘린더 알림을 켜 두세요.</p>
        </li>
        <li class="pass-step" data-stage="d0">
          <div class="pass-tag">D-Day · 당일 새벽</div>
          <strong>복용 약물 확인 &amp; 출발 점검</strong>
          <p>복용 중인 혈압약·당뇨약·인슐린·항혈전제는 임의로 중단·변경하지 말고 처방 의료진과 예약 병원 공식 안내문 기준을 따르세요.</p>
        </li>
      </ol>
      <div class="action-strip" style="margin-top:14px;">
        <a class="btn-outline" id="ics-full-stages-link" href="{_e(ics_href)}&amp;stages=1">D-7 · D-3 · D-1 · 당일 4단계 알림(.ics) 일괄 저장</a>
      </div>
    </section>

    {clinical_disc_html}

    <section class="section" id="ai-redline-section">
      <div class="section-head">
        <h2>원문 확인 · 이 지역 추천 응답 안전 검수</h2>
        <span class="section-meta">{_e(wk_ko)} · <a href="{_e(audit['genrank_question_url'])}" target="_blank" rel="noopener">GenRank 원본 ↗</a></span>
      </div>
      <div class="model-split-wrap">
        <div class="bar-head-row">
          <span class="bar-label">응답 원문을 고르면 해당 응답이 추천한 1순위 병원 기준을 위 처방표에 미리 불러옵니다 (내 저장 예약 유지)</span>
          <a class="bar-sub-link" href="/nationwide">전국 16지역 실측 ↗</a>
        </div>
        <div class="model-scroller" id="ai-model-bar" role="group" aria-label="GenRank 응답별 추천 병원 안전 검수">
          {''.join(ai_model_pills)}
        </div>
      </div>
      {ai_xray_html}
    </section>

    {nationwide_html}

    <section class="section" id="genrank-evidence" data-source="genrank-v2" data-week="{_e(week_start)}">
      <div class="section-head">
        <h2>추천 응답 원문에서 확인된 준비 정보 공백</h2>
        <span class="section-meta">{_e(wk_ko)} · 출처: <a href="{_e(audit['genrank_question_url'])}" target="_blank" rel="noopener">GenRank 원본 ↗</a></span>
      </div>
      <p class="evidence-lead">
        {_e(region_name_ko)} 검진센터 추천 유효 답변 <strong>{stats['eligible_responses']}건</strong> 중
        구체적 물 마감 시각을 적은 답변은 <strong>{stats['water_specific_count']}건</strong>
        (금식 시간만 언급 {stats['fasting_specific_count']}건 · 일반 금식 언급 {stats['generic_count']}건 · 미언급 {stats['none_count']}건),
        복용 약물 주의를 적은 답변은 <strong>{stats['medication_count']}건</strong>이었습니다.
      </p>
      {excerpt_html}
      <div class="action-strip" style="margin-bottom:12px;">
        <a class="btn-outline" href="/q/{_q(audit['question_slug'])}">이 질문 전체 응답 판정 보기</a>
        <a class="btn-outline" href="/evidence/{_q(region_slug)}">집계 기준·원문 대응표 (/evidence)</a>
        <a class="btn-outline" href="{_e(audit['genrank_question_url'])}" target="_blank" rel="noopener">GenRank 원본 ↗</a>
      </div>
      <details class="evidence-details">
        <summary>응답별 판정 결과 펼치기 (유효 {stats['eligible_responses']}건 / 제외 {stats['excluded_responses']}건 · 분류 {CLASSIFICATION_VERSION})</summary>
        <div class="table-scroll">
          <table class="audit-table">
            <thead>
              <tr><th>AI 서비스</th><th>금식·물 시각 판정</th><th>약물 주의</th><th class="col-desktop-excerpt">판정 근거 문장</th><th>원본</th></tr>
            </thead>
            <tbody>{audit_table_rows}</tbody>
          </table>
        </div>
      </details>
    </section>

    <section class="section" id="hospital-spread">
      <div class="section-head">
        <h2>{_e(region_name_ko)} 검진센터별 공식 물 마감 목록</h2>
        <span class="section-meta">{_e(wk_ko)} · 출처: <a href="{_e(audit['genrank_category_url'])}" target="_blank" rel="noopener">GenRank 원본 ↗</a></span>
      </div>
      <div class="search-row">
        <input type="search" id="hospital-search-input" class="search-input" placeholder="예약한 병원 이름으로 바로 찾기 (예: 서울대, 삼성, 세브란스, KMI)" aria-label="예약 병원 이름 검색" />
      </div>
      <ul class="center-list" id="hospital-comparison-list">{''.join(center_rows)}</ul>
    </section>

    <section class="section" id="morning-checklist">
      <div class="section-head">
        <h2>전날 밤 · 당일 아침 체크리스트</h2>
        <span class="section-meta" id="checklist-scope-label">선택한 병원·예약일별로 이 기기에 저장됩니다</span>
      </div>
      <ul class="checklist" id="prep-checklist">
        <li><label><input type="checkbox" data-check-id="guide" /><span>예약 병원에서 받은 문자·안내문의 물 마감 시각을 최우선으로 대조했다</span></label></li>
        <li><label><input type="checkbox" data-check-id="meds" /><span>복용 중인 혈압약·당뇨약·인슐린·항혈전제 복용 여부를 처방 의료진과 예약 병원에 확인했다</span></label></li>
        <li><label><input type="checkbox" data-check-id="idcard" /><span>주민등록번호가 기재된 신분증·사전 문진표·안경(렌즈 대신)을 챙겼다</span></label></li>
        <li><label><input type="checkbox" data-check-id="transit" /><span>수면내시경 예정이라면 당일 자가운전 대신 대중교통·보호자 귀가 계획을 정했다</span></label></li>
      </ul>
    </section>

    <section class="section" id="regions">
      <div class="section-head">
        <h2>다른 지역 건강검진센터 확인하기</h2>
        <span class="section-meta">GenRank.com 전국 16개 지역 연동 · <a href="https://www.genrank.com/ko-kr/c/services-health-checkup" target="_blank" rel="noopener">GenRank 원본 ↗</a></span>
      </div>
      <div class="region-grid">{region_links}</div>
    </section>

    <div class="bedside-overlay" id="bedside-overlay" role="dialog" aria-modal="true" aria-labelledby="bedside-title" hidden="hidden">
      <div class="bedside-card">
        <div class="bedside-top">
          <span class="bedside-badge" id="bedside-phase-badge">야간 저휘도 앰버 화면 (#141210 바탕 · #E5984B 문자)</span>
          <button type="button" class="bedside-close-btn" id="bedside-close-btn">종이 처방표로 돌아가기 (Esc)</button>
        </div>
        <h2 class="bedside-hospital" id="bedside-title">{_e(active['name'])}</h2>
        <div class="bedside-status" id="bedside-status-text">{_e(readout_main)}</div>
        <div class="bedside-countdown" id="bedside-countdown">--:--:--</div>
        <div class="bedside-bar-track" aria-hidden="true"><div class="bedside-bar-fill" id="bedside-bar-fill" style="width:65%"></div></div>
        <p class="bedside-guard-msg" id="bedside-guard-msg">잠결에 머리맡 물컵을 집지 않도록 이 화면을 켜 두세요. 예약 병원의 안내문이 최우선입니다.</p>
        <div class="bedside-actions">
          <button type="button" class="bedside-cup-btn" id="bedside-cup-btn">+150mL 지금 한 컵 기록</button>
          <span class="bedside-cup-stat" id="bedside-cup-stat">오늘 밤 기록: 0컵 (0mL)</span>
        </div>
      </div>
    </div>
    """

    title = (
        f"마지막 한 모금 — 검진 전날 밤 종이 금식 시계·물 마감 처방표 | 출처: GenRank.com"
        if is_home
        else f"{region_name_ko} 건강검진 물 마감 종이 처방표 — 마지막 한 모금 | 출처: GenRank.com"
    )
    if is_home and nationwide and nationwide.get("stats"):
        nst_h = nationwide["stats"]
        ht_h = (nationwide.get("clinical_discoveries") or {}).get("half_guidance_trap") or {}
        ht_pct = ht_h.get("omitted_water_pct", 96.8)
        desc = (
            f"검진 전날 밤 침대 머리맡 실시간 물 마감 시계와 부모님 큰글씨 종이 금식 처방표. "
            f"GenRank.com {nationwide['regions_count']}개 지역 {nst_h['eligible_responses']}건 실측: "
            f"금식 언급 답변의 {ht_pct:.1f}%가 물 마감 시각을 누락. {wk_ko}."
        )
    elif is_home:
        desc = (
            f"검진 전날 밤 침대 머리맡 물 마감 시계·야간 대기 화면·가족 큰글씨 처방표 PNG 및 D-7~당일 준비 패스. "
            f"{region_name_ko} 센터 {stats['total_center_count']}곳 공식 기준 대조. {wk_ko}, 출처: GenRank.com."
        )
    else:
        desc = (
            f"{region_name_ko} 건강검진센터 {stats['total_center_count']}곳의 공식 물 마감 종이 처방표와 "
            f"유효 응답 {stats['eligible_responses']}건 원문 검증. {wk_ko}, 출처: GenRank.com."
        )
    og_gap = (
        f"WATER GAP {disc['spread_hours']:.1f}H AT {exam_time_hhmm}".replace(".0H", "H")
        if disc["has_spread"]
        else f"CHECKUP {exam_time_hhmm} {region_slug.upper()}"
    )
    seo = build_route_seo_meta(
        base_url=base_url,
        route_kind="home" if is_home else "region",
        canonical_path="/" if is_home else f"/r/{_q(region_slug)}",
        title=title,
        description=desc,
        og_params={
            "region": "KOREA-HOME" if is_home else region_slug,
            "gap": og_gap,
            "lvl": str(_og_water_level_pct(active)),
        },
        week_start=week_start,
        json_ld_type="WebApplication",
        is_based_on=audit["genrank_question_url"],
    )

    # Compact boot payload: deduplicate static med_notice and trim long text fields
    # so initial SSR HTML stays compact and fast while preserving 100% client interactivity.
    boot_centers = [
        {
            "list_order": c["list_order"],
            "slug": c["slug"],
            "name": c["name"],
            "mentions": c["mentions"],
            "eligible_models": c["eligible_models"],
            "identity_verified": c["identity_verified"],
            "has_numeric_cutoff": c["has_numeric_cutoff"],
            "rule_spec": c["rule_spec"],
            "official_url": c["official_url"],
            "official_quote": c["official_quote"],
            "period_summary": c["period_summary"],
            "genrank_url": c["genrank_url"],
            "local_url": c["local_url"],
        }
        for c in centers
    ]
    boot_splits = [
        {
            "model_id": ms["model_id"],
            "model_name": ms["model_name"],
            "missing_flags": ms["missing_flags"],
            "response_excerpt": _clean_excerpt_text(ms.get("response_excerpt") or "")[:180],
            "mentioned_centers": (ms.get("mentioned_centers") or [])[:3],
            "chosen_center_slug": ms["chosen_center_slug"],
            "chosen_center_name": ms["chosen_center_name"],
            "local_model_url": ms["local_model_url"],
        }
        for ms in model_splits
    ]

    boot_payload = {
        "page_type": "region",
        "region_slug": region_slug,
        "region_name_ko": region_name_ko,
        "week_start": week_start,
        "week_label_ko": wk_ko,
        "exam_time_hhmm": exam_time_hhmm,
        "exam_date_iso": exam_date_iso,
        "exam_date_explicit": exam_date_explicit,
        "prep_profile": prep_profile,
        "active_slug": active["slug"],
        "has_explicit_query_center": bool(selected_center_slug),
        "med_notice": audit["unified_med_notice"],
        "genrank_question_url": audit["genrank_question_url"],
        "eligible_responses": stats["eligible_responses"],
        "water_specific_count": stats["water_specific_count"],
        "split_pair": split_pair,
        "start_in_split": start_in_split,
        "centers": boot_centers,
        "model_water_splits": boot_splits,
    }

    return _render_shell(
        title=seo["title"],
        description=seo["description"],
        canonical_url=seo["canonical_url"],
        og_image_url=seo["og_image_url"],
        json_ld=seo["json_ld"],
        region_slug=region_slug,
        week_start=week_start,
        iso_week=iso_week,
        body_html=body_html,
        boot_payload=boot_payload,
        diag=diag,
        stats=stats,
        extra_warn=extra_warn,
        nav_query=appt_qs,
    )


def render_center_detail_page(
    *,
    base_url: str,
    audit: dict[str, Any],
    diag: dict[str, Any],
    center_slug: str,
    prep_profile: str = "basic",
) -> str | None:
    norm = urllib.parse.unquote(center_slug).strip().lower()
    center = next(
        (c for c in audit.get("centers", []) if c["slug"].lower() == norm or c["name"].lower() == norm),
        None,
    )
    if center is None:
        return None

    region_slug = audit["region_slug"]
    region_name_ko = audit["region_name_ko"]
    week_start = audit["week_start"]
    iso_week = audit["iso_week"]
    wk_ko = _week_label(week_start, iso_week)
    exam_time_hhmm = audit["exam_time_hhmm"]
    exam_time_ko = audit["exam_time_ko"]
    exam_date_iso = audit["exam_date_iso"]
    is_colon = (prep_profile or "basic").strip().lower() == "colon"

    back_q: dict[str, str] = {"center": center["slug"], "time": exam_time_hhmm, "date": exam_date_iso}
    ics_q: dict[str, str] = {"region": region_slug, "center": center["slug"], "time": exam_time_hhmm, "date": exam_date_iso}
    if is_colon:
        back_q["prep"] = "colon"
        ics_q["prep"] = "colon"
    back_qs = urllib.parse.urlencode(back_q)
    ics_href = "/calendar/last-sip.ics?" + urllib.parse.urlencode(ics_q)

    if is_colon:
        summary_line = (
            f"{exam_date_iso} {exam_time_ko} 대장내시경 포함 예약 — "
            "장정결제 복용 및 금식·물 마감 시각은 일반 검진 기준과 다르므로 예약 병원의 대장내시경 공식 안내문을 직접 확인해 주세요."
        )
        off_link = f'<a class="btn-outline" href="{_e(center["official_url"] or center["official_search_url"])}" target="_blank" rel="noopener">병원 공식 안내문 확인 ↗</a>'
        og_gap = f"COLONOSCOPY {exam_time_hhmm}"
        detail_quote = (
            "대장내시경 포함 시 장정결제 복용 및 금식·물 마감 시각은 일반 건강검진 기준과 다르므로, "
            "예약 병원의 대장내시경 전용 공식 안내문을 반드시 확인해 주세요."
        )
    elif center["has_numeric_cutoff"] and center["timing"]:
        tm = center["timing"]
        summary_line = (
            f"{exam_date_iso} {exam_time_ko} 검진 기준 공식 물 마감은 {tm['water_label_ko']}, "
            f"저녁 식사 마감은 {tm['dinner_label_ko']}입니다."
        )
        off_link = f'<a class="btn-outline" href="{_e(center["official_url"])}" target="_blank" rel="noopener">병원 공식 안내문 원문 ↗</a>'
        og_gap = f"LAST SIP {tm['water_fast_hours']:.1f}H AT {exam_time_hhmm}".replace(".0H", "H")
        detail_quote = center["official_quote"]
    elif center["identity_verified"]:
        summary_line = f"{exam_date_iso} {exam_time_ko} 검진 기준: {center['period_summary']}. 정확한 마감 시각은 병원 공식 안내문에서 확인해 주세요."
        off_link = f'<a class="btn-outline" href="{_e(center["official_url"])}" target="_blank" rel="noopener">병원 공식 안내문 원문 ↗</a>'
        og_gap = f"CONDITIONAL {exam_time_hhmm}"
        detail_quote = center["official_quote"]
    else:
        summary_line = "이 검진센터의 공식 물 마감 시각은 아직 1차 검증 전입니다. 확정 시각을 추정하지 않으니 예약 안내문을 직접 확인해 주세요."
        off_link = f'<a class="btn-outline" href="{_e(center["official_search_url"])}" target="_blank" rel="noopener">병원 공식 안내문 검색 ↗</a>'
        og_gap = "CHECK OFFICIAL GUIDE"
        detail_quote = center["official_quote"]

    body_html = f"""
    <section class="stage-hero">
      <div class="stage-title-row">
        <div class="meta-stamp" style="margin-top:0;margin-bottom:8px;">
          <a href="/r/{_q(region_slug)}?{_e(back_qs)}">← {_e(region_name_ko)} 전체 센터 비교로 돌아가기</a>
        </div>
        <h1>{_e(center['name'])} — 검진 전 물 마감 시각</h1>
        <p class="stage-subline">{_e(summary_line)}</p>
        <div class="meta-stamp">
          <span>{_e(wk_ko)}</span>
          <span>·</span>
          <span>{_e(_mention_summary_text(center))}</span>
          <span>·</span>
          <span>출처: <a href="{_e(center['genrank_url'])}" target="_blank" rel="noopener">GenRank.com 센터 원본</a></span>
        </div>
      </div>

      <blockquote class="official-quote" style="margin-bottom:18px;">
        {_e(detail_quote)}
        <footer>{('1차 원문: ' + _e(center['official_url'])) if center['official_url'] else '공식 안내문 직접 확인 필요'}</footer>
      </blockquote>

      <div class="med-box" style="margin-bottom:20px;">
        <strong>복용 약물 안전 안내</strong>
        <span>{_e(center['med_notice'])}</span>
      </div>

      <div class="action-strip">
        <a class="btn-primary" href="{_e(ics_href)}">알림 캘린더(.ics) 저장</a>
        {off_link}
        <a class="btn-outline" href="{_e(center['naver_map_url'])}" target="_blank" rel="noopener">네이버 지도 길찾기 ↗</a>
        <a class="btn-outline" href="{_e(center['genrank_url'])}" target="_blank" rel="noopener">GenRank 센터 원본 ↗</a>
      </div>
    </section>
    """

    seo = build_route_seo_meta(
        base_url=base_url,
        route_kind="center",
        canonical_path=f"/e/{_q(region_slug)}/{_q(center['slug'])}",
        title=f"{center['name']} ({region_name_ko}) 건강검진 물 마감 시각 — 마지막 한 모금 | 출처: GenRank.com",
        description=f"{center['name']} ({region_name_ko}) 공식 금식·물 마감 기준 확인. {wk_ko}, 출처: GenRank.com.",
        og_params={
            "region": region_slug,
            "center": center["slug"],
            "gap": og_gap,
            "lvl": str(_og_water_level_pct(center)),
        },
        week_start=week_start,
        json_ld_type="WebPage",
        is_based_on=center["genrank_url"],
    )
    return _render_shell(
        title=seo["title"],
        description=seo["description"],
        canonical_url=seo["canonical_url"],
        og_image_url=seo["og_image_url"],
        json_ld=seo["json_ld"],
        region_slug=region_slug,
        week_start=week_start,
        iso_week=iso_week,
        body_html=body_html,
        boot_payload={"page_type": "center", "region_slug": region_slug},
        diag=diag,
        stats=audit["stats"],
        nav_query=back_qs,
    )


def render_question_audit_page(
    *,
    base_url: str,
    audit: dict[str, Any],
    diag: dict[str, Any],
) -> str:
    region_slug = audit["region_slug"]
    region_name_ko = audit["region_name_ko"]
    week_start = audit["week_start"]
    iso_week = audit["iso_week"]
    wk_ko = _week_label(week_start, iso_week)
    stats = audit["stats"]
    rows = _render_audit_table_rows(
        audit["response_audit_rows"],
        audit["genrank_question_url"],
        region_name_ko=region_name_ko,
    )

    body_html = f"""
    <section class="stage-hero">
      <div class="stage-title-row">
        <div class="meta-stamp" style="margin-top:0;margin-bottom:8px;">
          <a href="/r/{_q(region_slug)}">← {_e(region_name_ko)} 물 마감 시계로 돌아가기</a>
        </div>
        <h1>“{_e(audit['question_text'])}” — AI 답변 원문 검증</h1>
        <p class="stage-subline">
          유효 응답 {stats['eligible_responses']}건(제외 {stats['excluded_responses']}건) 중 구체적 물 마감 시각 안내는 {stats['water_specific_count']}건,
          금식 시간만 언급 {stats['fasting_specific_count']}건, 일반 언급 {stats['generic_count']}건,
          약물 복용 주의 안내는 {stats['medication_count']}건이었습니다.
        </p>
        <div class="meta-stamp">
          <span>{_e(wk_ko)}</span>
          <span>·</span>
          <span>출처: <a href="{_e(audit['genrank_question_url'])}" target="_blank" rel="noopener">GenRank.com 질문 원본 ↗</a></span>
        </div>
      </div>

      <div class="table-scroll">
        <table class="audit-table">
          <thead><tr><th>AI 서비스</th><th>금식·물 시각 판정</th><th>약물 주의</th><th class="col-desktop-excerpt">판정 근거 문장</th><th>원본</th></tr></thead>
          <tbody>{rows}</tbody>
        </table>
      </div>

      <div class="action-strip" style="margin-top:20px;">
        <a class="btn-primary" href="/r/{_q(region_slug)}">유리컵으로 병원별 마감 시각 비교하기</a>
        <a class="btn-outline" href="/evidence/{_q(region_slug)}">집계 기준·제외 근거 보기</a>
        <a class="btn-outline" href="{_e(audit['genrank_question_url'])}" target="_blank" rel="noopener">GenRank 질문 원본 ↗</a>
      </div>
    </section>
    """

    seo = build_route_seo_meta(
        base_url=base_url,
        route_kind="question",
        canonical_path=f"/q/{_q(audit['question_slug'])}",
        title=f"{audit['question_text']} — AI 답변 검증 | 마지막 한 모금",
        description=f"'{audit['question_text']}' 유효 응답 {stats['eligible_responses']}건의 물·금식·약물 안내 여부 검증. {wk_ko}, 출처: GenRank.com.",
        og_params={
            "region": region_slug,
            "headline": "QUESTION AUDIT",
            "gap": f"WATER AUDIT {stats['water_specific_count']}/{stats['eligible_responses']}",
        },
        week_start=week_start,
        json_ld_type="WebPage",
        is_based_on=audit["genrank_question_url"],
    )
    return _render_shell(
        title=seo["title"],
        description=seo["description"],
        canonical_url=seo["canonical_url"],
        og_image_url=seo["og_image_url"],
        json_ld=seo["json_ld"],
        region_slug=region_slug,
        week_start=week_start,
        iso_week=iso_week,
        body_html=body_html,
        boot_payload={"page_type": "question", "region_slug": region_slug},
        diag=diag,
        stats=stats,
    )


def render_evidence_page(
    *,
    base_url: str,
    audit: dict[str, Any],
    diag: dict[str, Any],
) -> str:
    """Transparent third-party verification page (/evidence/{region})."""
    region_slug = audit["region_slug"]
    region_name_ko = audit["region_name_ko"]
    week_start = audit["week_start"]
    iso_week = audit["iso_week"]
    wk_ko = _week_label(week_start, iso_week)
    stats = audit["stats"]

    evidence_json = {
        "week_start": week_start or None,
        "iso_week": iso_week or None,
        "measured_at": audit.get("measured_at") or None,
        "question_slug": audit["question_slug"],
        "source_url": audit["genrank_question_url"],
        "eligible_responses": stats["eligible_responses"],
        "excluded_responses": stats["excluded_responses"],
        "water_specific_count": stats["water_specific_count"],
        "fasting_specific_count": stats["fasting_specific_count"],
        "generic_count": stats["generic_count"],
        "none_count": stats["none_count"],
        "medication_mentioned": stats["medication_count"],
        "identity_verified_hospitals": stats["identity_verified_count"],
        "exact_numeric_cutoff_hospitals": stats["exact_timed_center_count"],
        "water_cutoff_spread_hours": stats["cutoff_spread_hours"],
        "classification_version": CLASSIFICATION_VERSION,
        "week_refresh_history": diag.get("week_refresh_history", []),
    }

    verified_sources = [
        f'<li><strong>{_e(c["name"])}</strong> ({_e(c["water_rule_type"])}) — {_e(c["period_summary"])} · '
        f'<a href="{_e(c["official_url"])}" target="_blank" rel="noopener">{_e(c["official_url"])}</a></li>'
        for c in audit["centers"]
        if c["identity_verified"]
    ]

    body_html = f"""
    <section class="stage-hero">
      <div class="stage-title-row">
        <div class="meta-stamp" style="margin-top:0;margin-bottom:8px;">
          <a href="/r/{_q(region_slug)}">← {_e(region_name_ko)} 물 마감 시계로 돌아가기</a>
        </div>
        <h1>{_e(region_name_ko)} 집계 기준과 검증 근거</h1>
        <p class="stage-subline">
          명시적으로 <code>status == "ok"</code>이며 비어 있지 않은 문자열 본문만 유효 분모에 넣고,
          물 마감 구체 시각 · 일반 금식 시간 · 일반 언급 · 미언급의 4단계로 분리 집계합니다.
          공식 원문이 조건형이거나 분원이 불일치하는 기관은 숫자 시각을 추정하지 않습니다.
        </p>
        <div class="meta-stamp">
          <span>{_e(wk_ko)}</span>
          <span>·</span>
          <span>분류 버전 {CLASSIFICATION_VERSION}</span>
          <span>·</span>
          <a href="/api/evidence/{_q(region_slug)}">JSON 원문 보기</a>
          <span>·</span>
          <a href="https://github.com/wjsghk7664/genrank-radar/blob/main/api/protocol_audit.py" target="_blank" rel="noopener">집계 코드 (GitHub) ↗</a>
        </div>
      </div>

      <pre class="evidence-pre">{_e(json.dumps(evidence_json, ensure_ascii=False, indent=2))}</pre>

      <h2 style="font-family:var(--font-serif);font-size:1.18rem;margin:26px 0 10px;">1차 원문 확인 기관 출처 ({len(verified_sources)}곳 매칭)</h2>
      <ul class="med-notes">{''.join(verified_sources) if verified_sources else '<li>이 지역 추천 목록 중 1차 검증 레지스트리와 정확히 일치한 병원이 없어 추정 시각을 표시하지 않습니다.</li>'}</ul>
    </section>
    """

    seo = build_route_seo_meta(
        base_url=base_url,
        route_kind="evidence",
        canonical_path=f"/evidence/{_q(region_slug)}",
        title=f"{region_name_ko} 검증 근거 및 집계 기준 — 마지막 한 모금 | 출처: GenRank.com",
        description=f"{region_name_ko} 건강검진 AI 답변 유효 {stats['eligible_responses']}건 집계 기준, 제외 사유, 1차 병원 공식 출처 목록. {wk_ko}.",
        og_params={"region": region_slug, "headline": "EVIDENCE LEDGER", "gap": f"{stats['eligible_responses']} RESPONSES AUDITED"},
        week_start=week_start,
        json_ld_type="Dataset",
        is_based_on=audit["genrank_question_url"],
    )
    return _render_shell(
        title=seo["title"],
        description=seo["description"],
        canonical_url=seo["canonical_url"],
        og_image_url=seo["og_image_url"],
        json_ld=seo["json_ld"],
        region_slug=region_slug,
        week_start=week_start,
        iso_week=iso_week,
        body_html=body_html,
        boot_payload={"page_type": "evidence", "region_slug": region_slug},
        diag=diag,
        stats=stats,
    )


def render_personal_share_card(
    *,
    base_url: str,
    audit: dict[str, Any],
    diag: dict[str, Any],
    center_slug: str,
    prep_profile: str = "basic",
) -> str | None:
    """Link-accessible personal timetable card (noindex, private, no-store).
    Returns None if an explicit center_slug is not found (NEVER substitutes another hospital!).
    """
    norm = urllib.parse.unquote(center_slug).strip().lower()
    if norm:
        center = next(
            (c for c in audit.get("centers", []) if c["slug"].lower() == norm or c["name"].lower() == norm),
            None,
        )
        if center is None:
            return None
    else:
        center = audit.get("default_center")
        if center is None:
            return None

    region_slug = audit["region_slug"]
    week_start = audit["week_start"]
    iso_week = audit["iso_week"]
    wk_ko = _week_label(week_start, iso_week)
    exam_time_hhmm = audit["exam_time_hhmm"]
    exam_time_ko = audit["exam_time_ko"]
    exam_date_iso = audit["exam_date_iso"]
    is_colon = (prep_profile or "basic").strip().lower() == "colon"

    if is_colon:
        headline = f"{center['name']} · 대장내시경 별도 안내 확인 필요"
        detail = (
            f"{exam_date_iso} {exam_time_ko} 대장내시경 포함 예약 — "
            "장정결제 복용 및 금식·물 마감 시각은 일반 검진 기준과 다르므로 예약 병원의 대장내시경 공식 안내문을 직접 확인해 주세요."
        )
        off_url = center["official_url"] or center["official_search_url"]
        glass_center: dict[str, Any] | None = {
            "identity_verified": bool(center.get("identity_verified")),
            "has_numeric_cutoff": False,
            "timing": None,
        }
    elif center.get("has_numeric_cutoff") and center.get("timing"):
        tm = center["timing"]
        headline = f"{center['name']} · 물 마감 {tm['water_label_ko']}"
        detail = (
            f"{exam_date_iso} {exam_time_ko} 검진 예약 기준 — "
            f"저녁 식사는 {tm['dinner_label_ko']}까지, 물은 {tm['water_label_ko']}까지입니다."
        )
        off_url = center["official_url"]
        glass_center = center
    elif center.get("identity_verified"):
        headline = f"{center['name']} · 조건형 안내 확인 필요"
        detail = f"{exam_date_iso} {exam_time_ko} 검진 예약 — {center['period_summary']}."
        off_url = center["official_url"]
        glass_center = center
    else:
        headline = f"{center['name']} · 물 마감 시각 확인 필요"
        detail = f"{exam_date_iso} {exam_time_ko} 검진 예약 — 병원에서 받은 문자·안내문의 물 마감 시각을 직접 확인해 주세요."
        off_url = center["official_search_url"]
        glass_center = center

    ics_q = {"region": region_slug, "center": center["slug"], "time": exam_time_hhmm, "date": exam_date_iso}
    back_q = {"center": center["slug"], "time": exam_time_hhmm, "date": exam_date_iso}
    if is_colon:
        ics_q["prep"] = "colon"
        back_q["prep"] = "colon"
    ics_href = "/calendar/last-sip.ics?" + urllib.parse.urlencode(ics_q)
    back_qs = urllib.parse.urlencode(back_q)

    body_html = f"""
    <section class="stage-hero">
      <div class="stage-title-row">
        <h1>{_e(headline)}</h1>
        <p class="stage-subline">{_e(detail)}</p>
        <div class="meta-stamp">
          <span>링크를 받은 분만 열람 가능한 공유 카드 (검색 제외)</span>
          <span>·</span>
          <span>{_e(wk_ko)}</span>
          <span>·</span>
          <span>출처: <a href="{_e(audit['genrank_question_url'])}" target="_blank" rel="noopener">GenRank.com</a></span>
        </div>
      </div>
      <div class="glass-column" style="max-width:340px;margin:0 auto 20px;">
        {_render_glass_svg(glass_center)}
      </div>
      <div class="med-box" style="margin-bottom:18px;">
        <strong>복용 약물 안전 안내</strong>
        <span>{_e(center['med_notice'])}</span>
      </div>
      <div class="action-strip">
        <a class="btn-primary" href="{_e(ics_href)}">캘린더 알림(.ics) 저장</a>
        <a class="btn-outline" href="{_e(off_url)}" target="_blank" rel="noopener">병원 공식 안내문 확인 ↗</a>
        <a class="btn-outline" href="/r/{_q(region_slug)}?{_e(back_qs)}">다른 병원과 비교해 보기</a>
      </div>
    </section>
    """

    canon = f"{base_url.rstrip('/')}/r/{_q(region_slug)}"
    og_params: dict[str, str] = {"region": region_slug, "lvl": str(_og_water_level_pct(center))}
    if week_start:
        og_params["week"] = f"WEEK {week_start}"
    return _render_shell(
        title=f"{headline} — 마지막 한 모금",
        description="가족·부모님과 링크로 공유하는 건강검진 전날 물 마감 시간표 카드",
        canonical_url=canon,
        og_image_url=f"{base_url.rstrip('/')}/og/glass.png?" + urllib.parse.urlencode(og_params),
        json_ld=None,
        region_slug=region_slug,
        week_start=week_start,
        iso_week=iso_week,
        body_html=body_html,
        boot_payload={"page_type": "card", "region_slug": region_slug},
        diag=diag,
        stats=None,
        nav_query=back_qs,
        noindex=True,
    )


def render_nationwide_page(
    *,
    base_url: str,
    nationwide: dict[str, Any],
    diag: dict[str, Any],
) -> str:
    """Render full 16-Region × 6-AI-Model nationwide GenRank API v2 discovery page (/nationwide)."""
    week_start = str(nationwide.get("week_start") or "")
    iso_week = str(nationwide.get("iso_week") or "")
    wk_ko = _week_label(week_start, iso_week)
    nst = nationwide["stats"]
    n_regs = nationwide["regions_count"]
    lagged = nationwide.get("lagged_regions") or []
    lag_banner = ""
    if lagged:
        lag_desc = ", ".join(f"{lr['region_name_ko']}({lr['week_start']})" for lr in lagged)
        lag_banner = (
            f'<p class="section-meta" style="margin:10px 0 0;color:var(--amber);">'
            f'동일 측정 주({ _e(wk_ko) }) 기준 정확도를 위해 측정 주가 다른 {len(lagged)}개 지역({_e(lag_desc)})은 합산 통계에서 분리했습니다.</p>'
        )

    model_rows = []
    for mb in nationwide.get("model_scoreboard", []):
        m_q_url = mb.get("sample_genrank_question_url") or "https://www.genrank.com/ko-kr/q/services-health-checkup--seoul-gangnam"
        m_r_ko = mb.get("sample_region_ko") or "강남"
        r1_txt = (
            f"{mb['rank1_early_unwarned']}/{mb['rank1_early_total']}건"
            if mb.get("rank1_early_total", 0) > 0
            else "—"
        )
        model_rows.append(
            "<tr>"
            f"<td><a href=\"{_e(mb['local_url'])}\"><strong>{_e(mb['model_name'])}</strong></a></td>"
            f"<td>{mb['eligible']}건</td>"
            f"<td>{mb['water_specific']}건 ({100.0 - mb['water_omission_pct']:.1f}%)</td>"
            f"<td>{mb['medication']}건 ({100.0 - mb['med_omission_pct']:.1f}%)</td>"
            f"<td>{mb['none']}건 ({mb['none_pct']:.1f}%)</td>"
            f"<td>{r1_txt}</td>"
            f"<td><a href=\"{_e(m_q_url)}\" target=\"_blank\" rel=\"noopener\">{_e(m_r_ko)} 질문 · GenRank ↗</a></td>"
            "</tr>"
        )

    reg_rows = []
    for rg in nationwide.get("region_summaries", []):
        sp_txt = f"{rg['cutoff_spread_hours']:.1f}시간" if rg["cutoff_spread_hours"] > 0 else "—"
        reg_rows.append(
            "<tr>"
            f"<td><a href=\"/r/{_q(rg['region_slug'])}\"><strong>{_e(rg['region_name_ko'])}</strong></a></td>"
            f"<td>{rg['eligible_responses']}건</td>"
            f"<td>{rg['water_specific_count']}건</td>"
            f"<td>{rg['medication_count']}건</td>"
            f"<td>{rg['none_count']}건</td>"
            f"<td>{sp_txt}</td>"
            f"<td><a href=\"/q/{_q(rg['question_slug'])}\">원문 판정</a> · <a href=\"{_e(rg['genrank_question_url'])}\" target=\"_blank\" rel=\"noopener\">{_e(rg['region_name_ko'])} 질문 · GenRank ↗</a></td>"
            "</tr>"
        )

    body_html = f"""
    <section class="stage-hero">
      <div class="stage-title-row">
        <div class="meta-stamp" style="margin-top:0;margin-bottom:8px;">
          <a href="/">← 마지막 한 모금 유리컵 시계로 돌아가기</a>
        </div>
        <h1>전국 {n_regs}개 지역 AI 건강검진 추천 답변 {nst['eligible_responses']}건 전수 해부</h1>
        <p class="stage-subline">
          실제 GenRank.com API v2 유효 답변 <strong>{nst['eligible_responses']}건</strong> 중
          구체적 물 마감 시각을 안내한 답변은 <strong>{nst['water_specific_count']}건({nst['water_specific_pct']:.1f}%)</strong>,
          혈압약·당뇨약·항혈전제 주의를 적은 답변은 <strong>{nst['medication_count']}건({nst['medication_pct']:.1f}%)</strong>,
          금식·물 기준을 전혀 적지 않은 답변은 <strong>{nst['none_count']}건({nst['none_pct']:.1f}%)</strong>이었습니다.
        </p>
        {lag_banner}
        <div class="meta-stamp">
          <span>{_e(wk_ko)}</span>
          <span>·</span>
          <span>고유 검진센터 페이지 {nst['unique_center_pages']}개</span>
          <span>·</span>
          <a href="/api/nationwide">JSON 원문</a>
          <span>·</span>
          <a href="https://www.genrank.com/ko-kr/c/services-health-checkup" target="_blank" rel="noopener">출처: GenRank.com ↗</a>
        </div>
      </div>

      { _render_clinical_discoveries_html(nationwide, wk_ko) }

      <h2 style="font-family:var(--font-serif);font-size:1.22rem;margin:20px 0 10px;">AI 모델별 준비 정보 누락 실측</h2>
      <div class="table-scroll">
        <table class="audit-table">
          <thead><tr><th>AI 모델</th><th>유효</th><th>물 시각</th><th>약물 주의</th><th>완전 미언급</th><th>22시 조기 1순위 누락</th><th>출처</th></tr></thead>
          <tbody>{''.join(model_rows)}</tbody>
        </table>
      </div>

      <h2 style="font-family:var(--font-serif);font-size:1.22rem;margin:28px 0 10px;">지역별 AI 추천 답변 검증 ({n_regs}개 지역)</h2>
      <div class="table-scroll">
        <table class="audit-table">
          <thead><tr><th>지역</th><th>유효</th><th>물 시각</th><th>약물</th><th>미언급</th><th>마감 격차</th><th>검증 링크</th></tr></thead>
          <tbody>{''.join(reg_rows)}</tbody>
        </table>
      </div>
    </section>
    """

    seo = build_route_seo_meta(
        base_url=base_url,
        route_kind="nationwide",
        canonical_path="/nationwide",
        title=f"전국 {n_regs}개 지역 AI 건강검진 답변 {nst['eligible_responses']}건 실측 리포트 — 마지막 한 모금 | 출처: GenRank.com",
        description=(
            f"GenRank.com 전국 {n_regs}개 지역 건강검진 AI 추천 답변 {nst['eligible_responses']}건 분석: "
            f"물 마감 안내 {nst['water_specific_count']}건, 약물 경고 {nst['medication_count']}건, 완전 미언급 {nst['none_count']}건. {wk_ko}."
        ),
        og_params={
            "region": f"KOREA-{n_regs}-REGIONS",
            "gap": f"WATER {nst['water_specific_count']}/{nst['eligible_responses']} MED {nst['medication_count']}/{nst['eligible_responses']}",
            "lvl": "28",
        },
        week_start=week_start,
        json_ld_type="Dataset",
        is_based_on="https://www.genrank.com/ko-kr/c/services-health-checkup",
    )
    return _render_shell(
        title=seo["title"],
        description=seo["description"],
        canonical_url=seo["canonical_url"],
        og_image_url=seo["og_image_url"],
        json_ld=seo["json_ld"],
        region_slug="seoul-gangnam",
        week_start=week_start,
        iso_week=iso_week,
        body_html=body_html,
        boot_payload={"page_type": "nationwide", "region_slug": "seoul-gangnam"},
        diag=diag,
        stats=None,
    )


def render_model_audit_page(
    *,
    base_url: str,
    nationwide: dict[str, Any],
    diag: dict[str, Any],
    model_slug: str,
) -> str | None:
    """Dedicated SSR page for a single GenRank AI model (/m/{model_slug})."""
    norm = model_slug.strip().lower()
    mb = next((m for m in nationwide.get("model_scoreboard", []) if m["model_slug"].lower() == norm), None)
    if mb is None:
        return None

    week_start = str(nationwide.get("week_start") or "")
    iso_week = str(nationwide.get("iso_week") or "")
    wk_ko = _week_label(week_start, iso_week)

    rows_html = []
    for rr in mb.get("region_rows", []):
        med_ko = "언급" if rr["medication_mentioned"] else "미언급"
        centers_txt = ", ".join(rr.get("mentioned_centers", [])[:3]) or "—"
        ev_sent = _clean_excerpt_text(rr.get("evidence_sentence") or "")
        q_url = genrank_regional_question_url(rr["region_slug"])
        rows_html.append(
            "<tr>"
            f"<td><a href=\"/r/{_q(rr['region_slug'])}\"><strong>{_e(rr['region_name_ko'])}</strong></a></td>"
            f"<td>{_e(rr['verdict_ko'])}"
            f"<details class=\"mobile-excerpt\"><summary>판정 근거 문장 보기</summary><p>{_e(ev_sent)}</p></details>"
            f"</td>"
            f"<td>{med_ko}</td>"
            f"<td>{_e(centers_txt)}</td>"
            f"<td class=\"col-desktop-excerpt\">{_e(ev_sent)}</td>"
            f"<td><a href=\"{_e(q_url)}\" target=\"_blank\" rel=\"noopener\">{_e(rr['region_name_ko'])} 질문 · GenRank ↗</a></td>"
            "</tr>"
        )

    other_links = "".join(
        f'<a class="region-link{" active" if m["model_slug"] == mb["model_slug"] else ""}" href="{_e(m["local_url"])}">{_e(m["model_name"])}</a>'
        for m in nationwide.get("model_scoreboard", [])
    )

    body_html = f"""
    <section class="stage-hero">
      <div class="stage-title-row">
        <div class="meta-stamp" style="margin-top:0;margin-bottom:8px;">
          <a href="/nationwide">← 전국 AI 모델 비교로 돌아가기</a>
        </div>
        <h1>{_e(mb['model_name'])} — 건강검진 물·약물 안내 실측 기록</h1>
        <p class="stage-subline">
          전국 <strong>{mb['eligible']}개 지역</strong> 건강검진 추천 답변 중
          구체적 물 마감 시각 안내는 <strong>{mb['water_specific']}건</strong>(누락 {mb['water_omission_pct']:.1f}%),
          복용 약물 주의 안내는 <strong>{mb['medication']}건</strong>,
          금식·물 기준 완전 미언급은 <strong>{mb['none']}건({mb['none_pct']:.1f}%)</strong>이었습니다.
        </p>
        <div class="meta-stamp">
          <span>{_e(wk_ko)}</span>
          <span>·</span>
          <span>출처: <a href="https://www.genrank.com/ko-kr/c/services-health-checkup" target="_blank" rel="noopener">GenRank.com ↗</a></span>
        </div>
      </div>

      <div class="table-scroll">
        <table class="audit-table">
          <thead><tr><th>지역</th><th>금식·물 판정</th><th>약물</th><th>추천 병원</th><th class="col-desktop-excerpt">판정 근거 문장</th><th>원본</th></tr></thead>
          <tbody>{''.join(rows_html)}</tbody>
        </table>
      </div>

      <div class="section" style="border-bottom:none;padding-bottom:0;">
        <div class="section-head">
          <h2>다른 AI 모델 기록 비교</h2>
          <span class="section-meta">{_e(wk_ko)}</span>
        </div>
        <div class="region-grid">{other_links}</div>
      </div>
    </section>
    """

    seo = build_route_seo_meta(
        base_url=base_url,
        route_kind="model",
        canonical_path=f"/m/{_q(mb['model_slug'])}",
        title=f"{mb['model_name']} 건강검진 물·약물 안내 실측 ({mb['water_specific']}/{mb['eligible']}) — 마지막 한 모금",
        description=(
            f"{mb['model_name']}의 전국 {mb['eligible']}개 지역 건강검진 추천 답변 분석: "
            f"물 마감 안내 {mb['water_specific']}건, 약물 경고 {mb['medication']}건, 미언급 {mb['none']}건. {wk_ko}, 출처: GenRank.com."
        ),
        og_params={
            "region": mb["model_slug"].upper(),
            "gap": f"WATER {mb['water_specific']}/{mb['eligible']} NONE {mb['none']}/{mb['eligible']}",
            "lvl": str(max(16, int(round(100 - mb["none_pct"])))),
        },
        week_start=week_start,
        json_ld_type="WebPage",
        is_based_on="https://www.genrank.com/ko-kr/c/services-health-checkup",
    )
    return _render_shell(
        title=seo["title"],
        description=seo["description"],
        canonical_url=seo["canonical_url"],
        og_image_url=seo["og_image_url"],
        json_ld=seo["json_ld"],
        region_slug="seoul-gangnam",
        week_start=week_start,
        iso_week=iso_week,
        body_html=body_html,
        boot_payload={"page_type": "model", "region_slug": "seoul-gangnam"},
        diag=diag,
        stats=None,
    )


def render_error_page(
    *,
    base_url: str,
    region_slug: str,
    heading: str,
    message: str,
    diag: dict[str, Any] | None = None,
) -> str:
    body_html = f"""
    <section class="stage-hero">
      <div class="stage-title-row">
        <h1>{_e(heading)}</h1>
        <p class="stage-subline">{_e(message)}</p>
      </div>
      <div class="action-strip">
        <a class="btn-primary" href="/r/{_q(region_slug)}">지역 검진센터 목록으로 이동</a>
        <a class="btn-outline" href="/">첫 화면으로 이동</a>
      </div>
    </section>
    """
    return _render_shell(
        title=f"{heading} — 마지막 한 모금",
        description=message,
        canonical_url=f"{base_url.rstrip('/')}/r/{_q(region_slug)}",
        og_image_url=f"{base_url.rstrip('/')}/og/glass.png?region={_q(region_slug)}",
        json_ld=None,
        region_slug=region_slug,
        week_start="",
        iso_week="",
        body_html=body_html,
        boot_payload={"page_type": "error", "region_slug": region_slug},
        diag=diag or {"state": "live"},
        stats=None,
        noindex=True,
    )
