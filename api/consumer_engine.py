"""Consumer blind-buy challenge, surprising-fact finder, pre-purchase verdict, and .ics engine.

Turns live GenRank.com API v2 weekly telemetry into an interactive consumer decision
workflow ("살까 말까 — 결제 직전 블라인드 판독기") rather than a passive B2B dashboard:
  1. Blind-Buy 2-Choice Challenge (brand names hidden; pick purely by source mix,
     11-week trajectory, and 6-model agreement -> instant reveal + surprising gap).
  2. Pre-Purchase 1-Minute Verdict combining live GenRank telemetry with user price,
     usage horizon (cost-per-day), and goal (value / gift / longterm).
  3. Concrete Surprising Facts backed by exact GenRank figures and official deep links.
  4. RFC 5545 iCalendar (.ics) 7-day cooling-off reminder synced to the next GenRank week.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import urllib.parse
from typing import Any


GENRANK_WEB_ROOT = "https://www.genrank.com/ko-kr"


def week_start_to_iso_label(week_start: str) -> str:
    """Convert YYYY-MM-DD (Sunday KST start of GenRank week) into 'YYYY-Www'."""
    try:
        d = dt.date.fromisoformat(week_start[:10])
        # GenRank weeks start Sunday; Monday (+1 day) aligns with ISO week label on genrank.com/w/YYYY-WW
        iso = (d + dt.timedelta(days=1)).isocalendar()
        return f"{iso.year}-{iso.week:02d}"
    except Exception:
        return week_start or "latest"


def next_monday_from_today(days_ahead: int = 7) -> dt.date:
    """Return the next GenRank weekly check date (~7 days out, snapped to Monday)."""
    base = dt.date.today() + dt.timedelta(days=max(1, days_ahead))
    offset = (7 - base.weekday()) % 7
    return base + dt.timedelta(days=offset)


def genrank_category_url(category_key: str, week_start: str = "") -> str:
    safe_key = urllib.parse.quote(category_key.strip(), safe="-_")
    if week_start:
        iso_wk = week_start_to_iso_label(week_start)
        if "-" in iso_wk and len(iso_wk) == 7:
            return f"{GENRANK_WEB_ROOT}/w/{iso_wk}/c/{safe_key}"
    return f"{GENRANK_WEB_ROOT}/c/{safe_key}"


def genrank_category_latest_url(category_key: str) -> str:
    safe_key = urllib.parse.quote(category_key.strip(), safe="-_")
    return f"{GENRANK_WEB_ROOT}/c/{safe_key}"


def genrank_brand_url(brand_slug: str) -> str:
    safe_slug = urllib.parse.quote(brand_slug.strip(), safe="-_")
    return f"{GENRANK_WEB_ROOT}/e/{safe_slug}"


def genrank_question_url(question_slug: str) -> str:
    safe_slug = urllib.parse.quote(question_slug.strip(), safe="-_")
    return f"{GENRANK_WEB_ROOT}/q/{safe_slug}"


def external_shopping_links(brand_name: str, category_name: str = "") -> dict[str, str]:
    q_price = urllib.parse.quote(brand_name.strip())
    q_review = urllib.parse.quote(f"{brand_name.strip()} 내돈내산 후기 단점")
    q_danawa = urllib.parse.quote(f"{brand_name.strip()} {category_name}".strip())
    return {
        "naver_shopping": f"https://search.shopping.naver.com/search/all?query={q_price}",
        "danawa": f"https://search.danawa.com/dsearch.php?query={q_danawa}",
        "youtube_review": f"https://www.youtube.com/results?search_query={q_review}",
        "coupang": f"https://www.coupang.com/np/search?q={q_price}",
    }


def classify_citation_mix(citations: list[dict[str, Any]]) -> dict[str, float]:
    """Group cited web domains into consumer-readable evidence buckets."""
    blog_comm = 0.0
    video = 0.0
    shopping = 0.0
    official_other = 0.0
    for c in citations:
        dom = str(c.get("domain", "")).lower()
        share = float(c.get("share_pct") or 0.0)
        if any(k in dom for k in ("blog", "cafe", "reddit", "tistory", "brunch", "dcinside", "clien", "ppomppu", "note.com")):
            blog_comm += share
        elif any(k in dom for k in ("youtube", "youtu.be", "tiktok", "instagram")):
            video += share
        elif any(k in dom for k in ("shopping", "coupang", "musinsa", "oliveyoung", "danawa", "29cm", "kurly", "amazon", "poizon", "gmarket", "11st")):
            shopping += share
        else:
            official_other += share
    return {
        "blog_comm_pct": round(blog_comm, 1),
        "video_pct": round(video, 1),
        "shopping_pct": round(shopping, 1),
        "other_pct": round(official_other, 1),
    }


def _describe_momentum_ko(mom: dict[str, Any]) -> str:
    st = mom.get("status", "")
    delta = float(mom.get("wow_score_delta") or 0.0)
    rank_d = int(mom.get("wow_rank_delta") or 0)
    snr = float(mom.get("snr") or 0.0)
    if st == "BREAKOUT":
        extra = f" (순위 {rank_d}계단 상승)" if rank_d > 0 else ""
        return f"지난주 대비 급상승 (+{delta:.1f}점 · 신호대잡음비 {snr:.2f}배){extra}"
    if st == "SHOCK_DROP":
        return f"지난주 대비 뚜렷한 하락 ({delta:.1f}점 · 신호대잡음비 {snr:.2f}배)"
    if delta > 0:
        return f"소폭 상승세 (+{delta:.1f}점 · 오차 범위 내 안정)"
    if delta < 0:
        return f"소폭 조정 ({delta:.1f}점 · 오차 범위 내 유지)"
    return "최근 주간 순위 변동 없이 유지"


def build_blind_matchups(
    analysis: dict[str, Any],
    week_start: str,
) -> list[dict[str, Any]]:
    """Build up to 3 intriguing blind 2-choice rounds from real GenRank data."""
    divs = analysis.get("divergences", [])
    mom_by_id = {m["brand_id"]: m for m in analysis.get("momenta", [])}
    cit_mix = classify_citation_mix(analysis.get("citations", {}).get("sources", []))
    cat_id = analysis.get("category_id", "")
    cat_name = analysis.get("name_ko", cat_id)

    if len(divs) < 2:
        return []

    # Sort copy by overall rank and by spread so we create genuinely contrasting blind pairs
    by_rank = sorted(divs, key=lambda d: (d.get("rank") or 999, -d.get("mean_score", 0.0)))
    by_spread = sorted(divs, key=lambda d: d.get("spread", 0.0), reverse=True)
    by_breakout = sorted(
        divs,
        key=lambda d: (
            1 if mom_by_id.get(d["brand_id"], {}).get("status") == "BREAKOUT" else 0,
            float(mom_by_id.get(d["brand_id"], {}).get("snr") or 0.0),
        ),
        reverse=True,
    )

    candidate_pairs: list[tuple[str, str, dict[str, Any], dict[str, Any]]] = []
    used_pairs: set[tuple[str, str]] = set()

    def _add_pair(round_tag: str, prompt_q: str, a: dict[str, Any], b: dict[str, Any]) -> None:
        if a["brand_id"] == b["brand_id"]:
            return
        key = tuple(sorted((a["brand_id"], b["brand_id"])))
        if key in used_pairs:
            return
        used_pairs.add(key)
        candidate_pairs.append((round_tag, prompt_q, a, b))

    # Round 1: Top-ranked leader vs highest cross-AI divergence or closest challenger
    _add_pair(
        "라운드 1 · 1위 검증 대결",
        f"'{cat_name}' 구매 전, 브랜드 이름을 가린 두 후보 중 어느 쪽을 장바구니에 담으시겠어요?",
        by_rank[0],
        by_rank[1],
    )
    # Round 2: Biggest cross-AI split vs steadier peer
    steadier = next((d for d in by_rank[1:] if not d.get("significant_divergence")), by_rank[min(2, len(by_rank) - 1)])
    _add_pair(
        "라운드 2 · 편향 vs 균형 대결",
        "한 AI만 강하게 밀어주는 후보와 여러 AI가 고르게 언급한 후보, 당신의 선택은?",
        by_spread[0],
        steadier,
    )
    # Round 3: Weekly breakout riser vs established top-5 brand
    riser = by_breakout[0]
    incumbent = next((d for d in by_rank if d["brand_id"] != riser["brand_id"]), by_rank[0])
    _add_pair(
        "라운드 3 · 급상승 신흥 vs 기존 강자",
        "최근 1주 사이 추천이 확 뛴 후보와 기존 상위권 후보 중 오늘 살 물건은?",
        riser,
        incumbent,
    )

    rounds: list[dict[str, Any]] = []
    for idx, (tag, prompt_q, a, b) in enumerate(candidate_pairs[:3], start=1):
        # Deterministic per-week A/B side order so round isn't always "A = Rank #1"
        h = int(hashlib.sha256(f"{week_start}:{cat_id}:{idx}".encode("utf-8")).hexdigest()[:4], 16)
        left, right = (b, a) if (h % 2 == 1) else (a, b)

        def _pack_candidate(d: dict[str, Any], label: str) -> dict[str, Any]:
            mom = mom_by_id.get(d["brand_id"], {})
            entries = d.get("entries", [])
            active_models = sum(1 for e in entries if float(e.get("score") or 0.0) > 0.0)
            total_models = len(entries)
            best = d.get("best_platform") or {}
            worst = d.get("worst_platform") or {}
            gap_note = (
                f"AI별 최고 {best.get('score', 0):.1f}% · 최저 {worst.get('score', 0):.1f}% (95% 신뢰구간이 겹치지 않는 {d.get('spread', 0):.1f}p 격차)"
                if d.get("significant_divergence")
                else f"AI별 최고 {best.get('score', 0):.1f}% · 최저 {worst.get('score', 0):.1f}% (AI 간 큰 편차 없이 고른 편)"
            )
            return {
                "code": label,
                "brand_id": d["brand_id"],
                "brand_name": d["brand_name"],
                "slug": d.get("domain") or d["brand_id"],
                "rank": d.get("rank", 0),
                "mean_score": d.get("mean_score", 0.0),
                "spread": d.get("spread", 0.0),
                "ci_gap": d.get("ci_gap", 0.0),
                "significant_divergence": bool(d.get("significant_divergence")),
                "active_models": active_models,
                "total_models": total_models,
                "best_label": best.get("platform_label", ""),
                "best_score": best.get("score", 0.0),
                "worst_label": worst.get("platform_label", ""),
                "worst_score": worst.get("score", 0.0),
                "gap_note": gap_note,
                "momentum_note": _describe_momentum_ko(mom),
                "momentum_status": mom.get("status", "WITHIN_CI_NOISE"),
                "wow_delta": float(mom.get("wow_score_delta") or 0.0),
                "snr": float(mom.get("snr") or 0.0),
                "genrank_url": genrank_brand_url(d.get("domain") or d["brand_id"]),
                "local_brand_url": f"/e/{urllib.parse.quote(cat_id, safe='-_')}/{urllib.parse.quote(d.get('domain') or d['brand_id'], safe='-_')}",
                "shopping_links": external_shopping_links(d["brand_name"], cat_name),
            }

        c_a = _pack_candidate(left, "후보 A")
        c_b = _pack_candidate(right, "후보 B")
        rounds.append(
            {
                "round_no": idx,
                "tag": tag,
                "prompt": prompt_q,
                "week_start": week_start,
                "citation_context": cit_mix,
                "option_a": c_a,
                "option_b": c_b,
                "vs_url": f"/vs/{urllib.parse.quote(cat_id, safe='-_')}/{urllib.parse.quote(c_a['slug'], safe='-_')}/{urllib.parse.quote(c_b['slug'], safe='-_')}",
            }
        )
    return rounds


def extract_surprising_facts(
    analysis: dict[str, Any],
    week_start: str,
) -> list[dict[str, Any]]:
    """Find 3 concrete, evidence-backed surprises directly from live GenRank numbers."""
    facts: list[dict[str, Any]] = []
    divs = analysis.get("divergences", [])
    moms = analysis.get("momenta", [])
    cits = analysis.get("citations", {})
    sources = cits.get("sources", [])
    cat_id = analysis.get("category_id", "")
    cat_name = analysis.get("name_ko", cat_id)

    # Fact 1: Largest statistically verified cross-AI split
    if divs:
        top_div = divs[0]
        best = top_div.get("best_platform") or {}
        worst = top_div.get("worst_platform") or {}
        if best and worst:
            facts.append(
                {
                    "tag": "발견 01 · 같은 질문, 다른 답",
                    "headline": f"'{top_div['brand_name']}'은(는) {best['platform_label']}에서 {best['score']:.1f}%지만 {worst['platform_label']}에서는 {worst['score']:.1f}%에 그칩니다",
                    "evidence": (
                        f"95% 신뢰구간이 [{best['ci_low']:.1f}~{best['ci_high']:.1f}%] 대 [{worst['ci_low']:.1f}~{worst['ci_high']:.1f}%]로 "
                        f"아예 겹치지 않습니다(격차 {top_div['spread']:.1f}p). 한 AI 답변만 믿고 결제하면 놓칠 수 있는 차이입니다."
                        if top_div.get("significant_divergence")
                        else f"최고·최저 플랫폼 격차는 {top_div['spread']:.1f}p이며 95% 신뢰구간 범위에서 근접한 분포를 보입니다."
                    ),
                    "link_label": f"GenRank.com에서 {top_div['brand_name']} 원본 보기",
                    "link_url": genrank_brand_url(top_div.get("domain") or top_div["brand_id"]),
                    "local_url": f"/e/{urllib.parse.quote(cat_id, safe='-_')}/{urllib.parse.quote(top_div.get('domain') or top_div['brand_id'], safe='-_')}",
                    "week_start": week_start,
                }
            )

    # Fact 2: Biggest real weekly breakout above CI noise floor
    breakouts = [m for m in moms if m.get("status") == "BREAKOUT"]
    target_mom = breakouts[0] if breakouts else (moms[0] if moms else None)
    if target_mom:
        slug = target_mom.get("domain") or target_mom["brand_id"]
        r_delta = int(target_mom.get("wow_rank_delta") or 0)
        rank_phrase = f"순위가 {r_delta}계단 뛰며 " if r_delta > 0 else ""
        facts.append(
            {
                "tag": "발견 02 · 이번 주 진짜 급상승",
                "headline": f"'{target_mom['brand_name']}'은(는) 한 주 만에 {target_mom['wow_score_delta']:+.1f}점 움직였습니다",
                "evidence": (
                    f"{rank_phrase}표본 오차 기준선(±{target_mom['noise_floor']:.1f}점)의 {target_mom['snr']:.2f}배를 넘긴 실제 변동입니다. "
                    f"유행 초기인지 일시 반등인지 다음 주 월요일 측정까지 7일 보류해 확인해 볼 가치가 큽니다."
                ),
                "link_label": f"GenRank.com {cat_name} 주간 추이 보기",
                "link_url": genrank_category_url(cat_id, week_start),
                "local_url": f"/e/{urllib.parse.quote(cat_id, safe='-_')}/{urllib.parse.quote(slug, safe='-_')}",
                "week_start": week_start,
            }
        )

    # Fact 3: Citation ecosystem concentration (where AI actually gets its shopping recommendations)
    if sources:
        top_src = sources[0]
        mix = classify_citation_mix(sources)
        facts.append(
            {
                "tag": "발견 03 · AI가 실제로 읽은 후기 출처",
                "headline": f"'{cat_name}' AI 추천에서 가장 많이 인용된 곳은 {top_src['domain']} ({top_src['share_pct']:.1f}%)입니다",
                "evidence": (
                    f"블로그·커뮤니티 {mix['blog_comm_pct']:.1f}%, 영상 리뷰 {mix['video_pct']:.1f}%, 쇼핑몰 {mix['shopping_pct']:.1f}% 비중으로 "
                    f"추천 근거가 형성돼 있습니다(출처 집중도 HHI {cits.get('hhi', 0)}). 체험단·협찬 비중이 높은 채널일수록 실구매자 단점 후기 교차 확인이 필요합니다."
                ),
                "link_label": "GenRank.com 전체 출처 순위 보기",
                "link_url": f"{GENRANK_WEB_ROOT}/sources",
                "local_url": f"/c/{urllib.parse.quote(cat_id, safe='-_')}",
                "week_start": week_start,
            }
        )
    return facts


def evaluate_purchase_matchup(
    analysis: dict[str, Any],
    slug_a: str,
    slug_b: str,
    price_krw: int = 89000,
    months: int = 12,
    goal: str = "value",
    week_start: str = "",
) -> dict[str, Any]:
    """Compute a concrete consumer pre-purchase verdict for two brands + budget + goal."""
    divs = analysis.get("divergences", [])
    mom_by_id = {m["brand_id"]: m for m in analysis.get("momenta", [])}
    cat_id = analysis.get("category_id", "")
    cat_name = analysis.get("name_ko", cat_id)
    sources = analysis.get("citations", {}).get("sources", [])
    cit_mix = classify_citation_mix(sources)

    def _find(slug: str, fallback_idx: int) -> dict[str, Any]:
        norm = urllib.parse.unquote(slug or "").strip().lower()
        for d in divs:
            if norm and (
                str(d.get("domain", "")).lower() == norm
                or str(d.get("brand_id", "")).lower() == norm
                or str(d.get("brand_name", "")).lower() == norm
            ):
                return d
        return divs[min(fallback_idx, len(divs) - 1)]

    if not divs:
        return {"ok": False, "error": "현재 카테고리에서 비교할 브랜드 데이터를 찾지 못했습니다."}

    a = _find(slug_a, 0)
    b = _find(slug_b, 1 if len(divs) > 1 else 0)
    if a["brand_id"] == b["brand_id"] and len(divs) > 1:
        b = next((d for d in divs if d["brand_id"] != a["brand_id"]), divs[1])

    price_krw = max(1000, min(50_000_000, int(price_krw or 89000)))
    months = max(1, min(120, int(months or 12)))
    days = months * 30
    cost_per_day = int(round(price_krw / days))
    cost_per_month = int(round(price_krw / months))

    goal_map = {
        "value": "내돈내산 가성비·후회 최소화",
        "gift": "실패 없는 선물 (대중 인지도 우선)",
        "longterm": "오래 쓸 물건 (여러 AI 합의·안정성 우선)",
    }
    goal_key = goal if goal in goal_map else "value"

    def _score_candidate(d: dict[str, Any]) -> tuple[float, dict[str, Any]]:
        mom = mom_by_id.get(d["brand_id"], {})
        entries = d.get("entries", [])
        active_cnt = sum(1 for e in entries if float(e.get("score") or 0.0) > 0.0)
        tot_cnt = max(1, len(entries))
        coverage = active_cnt / tot_cnt
        mean_sc = float(d.get("mean_score") or 0.0)
        spread = float(d.get("spread") or 0.0)
        snr = float(mom.get("snr") or 0.0) if mom.get("status") == "BREAKOUT" else 0.0

        # Goal-dependent decision score combining coverage, stability, and momentum
        if goal_key == "gift":
            # Gifts favor high overall recognition + broad coverage
            pts = mean_sc * 1.4 + coverage * 12.0 + (2.5 if (d.get("rank") or 99) <= 3 else 0.0)
        elif goal_key == "longterm":
            # Long-term use penalizes sharp cross-AI disagreement and rewards wide consensus
            pts = mean_sc * 1.1 + coverage * 16.0 - (spread * 0.45 if d.get("significant_divergence") else 0.0)
        else:
            # Value buyers balance consensus + genuine weekly rising momentum
            pts = mean_sc * 1.1 + coverage * 12.0 + min(snr * 3.0, 6.0) - (spread * 0.25 if d.get("significant_divergence") else 0.0)

        return round(pts, 2), {
            "brand_id": d["brand_id"],
            "brand_name": d["brand_name"],
            "slug": d.get("domain") or d["brand_id"],
            "rank": d.get("rank", 0),
            "mean_score": d.get("mean_score", 0.0),
            "spread": spread,
            "significant_divergence": bool(d.get("significant_divergence")),
            "active_models": active_cnt,
            "total_models": len(entries),
            "best_platform": d.get("best_platform"),
            "worst_platform": d.get("worst_platform"),
            "entries": entries,
            "momentum": mom,
            "momentum_note": _describe_momentum_ko(mom),
            "genrank_url": genrank_brand_url(d.get("domain") or d["brand_id"]),
            "local_url": f"/e/{urllib.parse.quote(cat_id, safe='-_')}/{urllib.parse.quote(d.get('domain') or d['brand_id'], safe='-_')}",
            "shopping_links": external_shopping_links(d["brand_name"], cat_name),
        }

    score_a, info_a = _score_candidate(a)
    score_b, info_b = _score_candidate(b)

    winner, runner = (info_a, info_b) if score_a >= score_b else (info_b, info_a)
    margin = abs(score_a - score_b)

    if margin < 1.8:
        verdict_badge = "7일 보류 권장 · 박빙 구간"
        verdict_title = f"'{info_a['brand_name']}'와 '{info_b['brand_name']}'는 근거상 우열이 매우 좁습니다"
        verdict_action = "오늘 바로 결제하지 말고 7일 보류 캘린더(.ics)를 받아 다음 주 월요일 순위 변화와 최저가를 한 번 더 대조해 보세요."
    elif winner["significant_divergence"]:
        verdict_badge = f"{winner['brand_name']} 우세 · 단, 실사용 단점 후기 필수 확인"
        verdict_title = f"'{goal_map[goal_key]}' 기준 '{winner['brand_name']}' 쪽이 더 탄탄하지만 AI별 온도차가 있습니다"
        verdict_action = (
            f"6개 AI 중 {winner['active_models']}곳에서 추천됐지만 최고·최저 모델 격차가 {winner['spread']:.1f}p입니다. "
            f"아래 유튜브 내돈내산 단점 후기와 네이버 쇼핑 최저가를 확인한 뒤 결제하세요."
        )
    else:
        verdict_badge = f"{winner['brand_name']} 추천 · 여러 AI 합의 확인"
        verdict_title = f"'{goal_map[goal_key]}' 기준으로는 '{winner['brand_name']}'가 가장 무난한 선택입니다"
        verdict_action = (
            f"6개 AI 중 {winner['active_models']}곳에서 고르게 추천됐고(평균 {winner['mean_score']:.1f}%), "
            f"{months}개월 사용 시 하루 {cost_per_day:,}원 수준입니다. 아래 최저가 비교 후 구매하거나 함께 살 분에게 투표 링크를 보내 보세요."
        )

    ics_query = urllib.parse.urlencode(
        {
            "category": cat_id,
            "brand_a": info_a["slug"],
            "brand_b": info_b["slug"],
            "price": str(price_krw),
            "week": week_start,
        }
    )

    return {
        "ok": True,
        "category_id": cat_id,
        "category_name": cat_name,
        "week_start": week_start,
        "iso_week": week_start_to_iso_label(week_start),
        "price_krw": price_krw,
        "months": months,
        "cost_per_day": cost_per_day,
        "cost_per_month": cost_per_month,
        "goal": goal_key,
        "goal_label": goal_map[goal_key],
        "option_a": info_a,
        "option_b": info_b,
        "winner_slug": winner["slug"],
        "runner_slug": runner["slug"],
        "verdict_badge": verdict_badge,
        "verdict_title": verdict_title,
        "verdict_action": verdict_action,
        "citation_mix": cit_mix,
        "ics_url": f"/calendar/cooling-off.ics?{ics_query}",
        "share_path": f"/vs/{urllib.parse.quote(cat_id, safe='-_')}/{urllib.parse.quote(info_a['slug'], safe='-_')}/{urllib.parse.quote(info_b['slug'], safe='-_')}?price={price_krw}&months={months}&goal={goal_key}",
    }


def build_cooling_off_ics(
    brand_a_name: str,
    brand_b_name: str,
    category_name: str,
    price_krw: int,
    share_url: str,
    genrank_url: str,
    week_start: str,
) -> str:
    """Generate an RFC 5545 .ics calendar event for a 7-day impulse-buy recheck."""
    target_day = next_monday_from_today(days_ahead=7)
    dt_start = f"{target_day.strftime('%Y%m%d')}T090000"
    dt_end = f"{target_day.strftime('%Y%m%d')}T093000"
    now_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    uid = hashlib.sha256(f"{brand_a_name}:{brand_b_name}:{target_day}".encode("utf-8")).hexdigest()[:16] + "@salkka-malkka"

    summary = f"[살까 말까 7일 재확인] {brand_a_name} vs {brand_b_name} ({price_krw:,}원)"
    desc = (
        f"충동구매 7일 보류 알림입니다.\\n"
        f"- 분야: {category_name} (저장 당시 측정 주: {week_start})\\n"
        f"- 비교 후보: {brand_a_name} vs {brand_b_name}\\n"
        f"- 예상 예산: {price_krw:,}원\\n"
        f"- 다시 비교하기: {share_url}\\n"
        f"- GenRank.com 새 측정 주 원본 확인: {genrank_url}\\n"
        f"출처: GenRank.com"
    )
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//SalkkaMalkka//GenRank Pre-Purchase Recheck//KO",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "BEGIN:VEVENT",
        f"UID:{uid}",
        f"DTSTAMP:{now_utc}",
        f"DTSTART;TZID=Asia/Seoul:{dt_start}",
        f"DTEND;TZID=Asia/Seoul:{dt_end}",
        f"SUMMARY:{summary}",
        f"DESCRIPTION:{desc}",
        f"URL:{share_url}",
        "END:VEVENT",
        "END:VCALENDAR",
    ]
    return "\r\n".join(lines) + "\r\n"
