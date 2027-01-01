"""Empirical GenRank AI-answer auditor + strict 1st-party hospital protocol matcher for 《마지막 한 모금》.

Strict medical & data integrity guarantees:
1. Branch & region-scoped matching only: `allowed_regions` + `exclude_keywords` prevent
   cross-branch errors (e.g., 분당서울대병원 is NEVER matched to 서울대병원 강남센터).
2. `identity_verified` (found official page) is strictly separated from `water_rule_type`
   (`exact_clock` | `hours_before` | `min_clock_and_hours` | `conditional` | `unverified`).
   Numeric water cutoff times are ONLY generated when an unambiguous official rule exists
   for the exact selected exam period (AM vs PM).
3. Unified integer minute timeline (`HH:MM`, e.g., 09:00 = 540, 13:30 = 810) and explicit
   KST exam date (`YYYY-MM-DD`) shared identically across SSR, JS, `/card`, and `.ics`.
4. Honest GenRank denominator: ONLY `status == "ok"` AND non-empty `str` `response_text`
   are counted as `eligible_responses`; mentions are NEVER fabricated if response entities
   are absent (`mentions = None`).
5. RFC 5545 compliant `.ics` using UTC `Z` timestamps, UTF-8 75-octet line folding,
   proper TEXT escaping, and deduplicated events when dinner & water cutoffs coincide.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import urllib.parse
from pathlib import Path
from typing import Any


APP_ROOT = Path(__file__).resolve().parent.parent
PROTOCOLS_PATH = APP_ROOT / "data" / "hospital_protocols.json"
GENRANK_WEB_ROOT = "https://www.genrank.com/ko-kr"
KST = dt.timezone(dt.timedelta(hours=9))

FEATURED_REGIONS: list[dict[str, str]] = [
    {"slug": "seoul-gangnam", "name_ko": "강남", "group": "서울"},
    {"slug": "seoul-songpa", "name_ko": "송파", "group": "서울"},
    {"slug": "seoul-mapo", "name_ko": "마포", "group": "서울"},
    {"slug": "seoul-yeongdeungpo", "name_ko": "영등포", "group": "서울"},
    {"slug": "seoul-nowon", "name_ko": "노원", "group": "서울"},
    {"slug": "seoul-gwangjin", "name_ko": "건대", "group": "서울"},
    {"slug": "gg-bundang", "name_ko": "분당", "group": "경기"},
    {"slug": "gg-suwon", "name_ko": "수원", "group": "경기"},
    {"slug": "busan", "name_ko": "부산", "group": "광역시"},
    {"slug": "busan-haeundae", "name_ko": "해운대", "group": "광역시"},
    {"slug": "daegu", "name_ko": "대구", "group": "광역시"},
    {"slug": "incheon", "name_ko": "인천", "group": "광역시"},
    {"slug": "daejeon", "name_ko": "대전", "group": "광역시"},
    {"slug": "sejong", "name_ko": "세종", "group": "광역시"},
    {"slug": "gwangju", "name_ko": "광주", "group": "광역시"},
    {"slug": "jeju", "name_ko": "제주", "group": "지방"},
]

ALLOWED_EXAM_TIMES: tuple[str, ...] = ("08:00", "09:00", "10:00", "13:30")
CLASSIFICATION_VERSION = "2026.12-v4"


def slugify_model_name(model_name: str) -> str:
    """Create a deterministic URL-safe ASCII slug for a live GenRank AI model name."""
    raw = re.sub(r"[^a-z0-9]+", "-", (model_name or "ai-model").lower()).strip("-")
    return raw or "ai-model"

# Strict 4-way classification regexes (water-specific vs fasting-specific vs generic vs none)
# Guard against appointment-time false positives ("오전 9시 예약", "오전 9시 검진 시 물 섭취 여부")
# AND Korean compound nouns containing '물' ("건물 개방", "음식물", "약물", "물품"),
# while handling markdown formatting (**물**도) and colon punctuation (물: 검사 2시간 전부터 금지).
_TIME_TOKEN = r"(?:\d{1,2}\s*시(?:\s*\d{1,2}\s*분)?(?!\s*(?:예약|방문|접수|도착|개방|오픈|운영|시작|진료|검진))|\d{1,2}:\d{2}(?!\s*(?:예약|방문|접수|도착|개방|오픈|운영|시작|진료|검진))|\d{1,2}\s*시간|자정|밤\s*12\s*시)"
_WATER_NOUN = r"(?<![가-힣])(?:생수|수분|물(?=(?:\s|$|[.,·/:~?!)]|은|을|도|만|까지|부터|포함|조차|이나|과|및|섭취|마시|음용|금지|중단|금식|마감)))(?!\s*(?:섭취\s*)?여부)"
_RE_MD_INLINE = re.compile(r"\[([^\]]+)\]\([^)]+\)|\*\*|__|`|~~")
_RE_WATER_SPECIFIC = re.compile(
    rf"{_WATER_NOUN}[^.,\n?!]{{0,18}}{_TIME_TOKEN}|{_TIME_TOKEN}[^.,\n?!]{{0,18}}{_WATER_NOUN}"
)
_RE_FASTING_SPECIFIC = re.compile(
    rf"(?:금식|공복)(?!\s*(?:여부|필요))[^.,\n?!]{{0,18}}{_TIME_TOKEN}|{_TIME_TOKEN}[^.,\n?!]{{0,18}}(?:금식|공복)(?!\s*(?:여부|필요))"
)
_RE_GENERIC_PREP = re.compile(
    rf"(?:금식|공복|{_WATER_NOUN}[^\n.]{{0,12}}(?:삼가|금지|마시지|섭취)|준비사항)"
)
_RE_MEDICATION = re.compile(
    r"(?:혈압약|고혈압약|당뇨약|인슐린|아스피린|항혈전제|항응고제|와파린|메트포민|식욕억제제)"
)


def load_protocol_registry() -> dict[str, Any]:
    with PROTOCOLS_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def parse_exam_time_hhmm(raw: str | None, default: str = "09:00") -> tuple[int, int, str]:
    """Parse strict HH:MM string (e.g., '09:00', '13:30'). Raises ValueError on invalid input."""
    val = (raw if raw is not None else default).strip()
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", val)
    if not m:
        raise ValueError(f"유효한 검진 시각 형식(HH:MM)이 아닙니다: {val}")
    hh, mm = int(m.group(1)), int(m.group(2))
    if not (6 <= hh <= 17 and 0 <= mm <= 59):
        raise ValueError(f"지원하는 검진 예약 시각 범위(06:00~17:59)를 벗어났습니다: {val}")
    return hh, mm, f"{hh:02d}:{mm:02d}"


def parse_exam_date_iso(raw: str | None, now_kst: dt.datetime | None = None) -> tuple[dt.date, bool]:
    """Parse explicit YYYY-MM-DD exam date. Returns (date, is_explicit). Raises ValueError on invalid format."""
    if raw is None or not raw.strip():
        cur = now_kst or dt.datetime.now(KST)
        # Between 00:00 and 05:59 KST, the user is still on the eve of today's morning checkup;
        # from 06:00 onward, "tomorrow's checkup" defaults to tomorrow so the glass is alive & drinkable.
        default_day = cur.date() if cur.hour < 6 else (cur.date() + dt.timedelta(days=1))
        return default_day, False
    try:
        parsed = dt.date.fromisoformat(raw.strip()[:10])
    except ValueError as exc:
        raise ValueError(f"유효한 예약 날짜 형식(YYYY-MM-DD)이 아닙니다: {raw}") from exc
    return parsed, True


def format_korean_clock(hh: int, mm: int) -> str:
    ampm = "오전" if hh < 12 else "오후"
    h12 = 12 if hh in (0, 12) else (hh - 12 if hh > 12 else hh)
    return f"{ampm} {h12}:{mm:02d}"


def format_axis_minutes_ko(axis_min: int) -> str:
    """Format integer minutes on 0..2880 axis (0 = prev day 00:00, 1440 = exam day 00:00)."""
    if axis_min == 1440:
        return "전날 자정 00:00"
    day_lbl = "검진 당일" if axis_min >= 1440 else "검진 전날"
    rem = axis_min % 1440
    return f"{day_lbl} {format_korean_clock(rem // 60, rem % 60)}"


def week_start_to_iso_label(week_start: str) -> str:
    if not week_start:
        return ""
    try:
        d = dt.date.fromisoformat(week_start[:10])
        iso = (d + dt.timedelta(days=1)).isocalendar()
        return f"{iso.year}-{iso.week:02d}"
    except Exception:
        return ""


def genrank_regional_category_url(region_slug: str) -> str:
    return f"{GENRANK_WEB_ROOT}/c/services-health-checkup/r/{urllib.parse.quote(region_slug, safe='-_')}"


def genrank_regional_question_url(region_slug: str) -> str:
    return f"{GENRANK_WEB_ROOT}/q/services-health-checkup--{urllib.parse.quote(region_slug, safe='-_')}"


def genrank_entity_url(entity_slug: str) -> str:
    return f"{GENRANK_WEB_ROOT}/e/{urllib.parse.quote(entity_slug, safe='-_')}"


def match_official_protocol(
    entity_name: str,
    region_slug: str,
    protocols: list[dict[str, Any]],
) -> dict[str, Any] | None:
    """Strictly match a live GenRank entity ONLY when region, branch keywords, and exclusions all pass."""
    low = (entity_name or "").lower().replace(" ", "")
    if not low or not region_slug:
        return None
    best: tuple[int, dict[str, Any]] | None = None
    for proto in protocols:
        allowed_regions = proto.get("allowed_regions") or []
        if region_slug not in allowed_regions:
            continue
        excludes = proto.get("exclude_keywords") or []
        if any(ex.lower().replace(" ", "") in low for ex in excludes if ex):
            continue
        for kw in proto.get("match_keywords") or []:
            kw_norm = kw.lower().replace(" ", "")
            if kw_norm and kw_norm in low:
                if best is None or len(kw_norm) > best[0]:
                    best = (len(kw_norm), proto)
    return best[1] if best else None


def compute_water_cutoff_for_exam(
    protocol: dict[str, Any],
    exam_hour: int = 9,
    exam_minute: int = 0,
) -> dict[str, Any] | None:
    """Compute exact integer-minute cutoffs ONLY when an unambiguous verified rule exists for this period."""
    is_pm = exam_hour >= 12
    exam_axis_min = 1440 + exam_hour * 60 + exam_minute
    rule_type = str(protocol.get("pm_rule_type" if is_pm else "am_rule_type") or "conditional")

    if rule_type == "exact_clock":
        w_min = protocol.get("pm_water_min" if is_pm else "am_water_min")
        d_min = protocol.get("pm_dinner_min" if is_pm else "am_dinner_min")
        if w_min is None:
            return None
        water_axis_min = int(w_min)
        dinner_axis_min = int(d_min) if d_min is not None else water_axis_min
    elif rule_type == "hours_before":
        w_h = protocol.get("pm_water_hours_before" if is_pm else "am_water_hours_before")
        d_h = protocol.get("pm_dinner_hours_before" if is_pm else "am_dinner_hours_before")
        if w_h is None:
            return None
        water_axis_min = exam_axis_min - int(round(float(w_h) * 60))
        dinner_axis_min = exam_axis_min - int(round(float(d_h or w_h) * 60))
    elif rule_type == "min_clock_and_hours":
        clk = protocol.get("am_water_clock_min")
        min_h = protocol.get("am_min_fast_hours")
        d_min = protocol.get("am_dinner_min")
        if clk is None or min_h is None:
            return None
        water_axis_min = min(int(clk), exam_axis_min - int(round(float(min_h) * 60)))
        dinner_axis_min = int(d_min) if d_min is not None else water_axis_min
    else:
        # 'conditional' or 'unverified' -> NEVER fabricate numeric cutoff time!
        return None

    fast_min = exam_axis_min - water_axis_min
    return {
        "rule_type": rule_type,
        "dinner_axis_min": dinner_axis_min,
        "water_axis_min": water_axis_min,
        "exam_axis_min": exam_axis_min,
        "dinner_label_ko": format_axis_minutes_ko(dinner_axis_min),
        "water_label_ko": format_axis_minutes_ko(water_axis_min),
        "exam_label_ko": format_axis_minutes_ko(exam_axis_min),
        "water_fast_hours": round(fast_min / 60.0, 1),
        "is_pm_exam": is_pm,
    }


def _classify_response_text(rtext: str) -> tuple[str, str, str]:
    """Return (verdict_code, verdict_ko, matched_evidence_sentence)."""
    plain = _RE_MD_INLINE.sub(lambda m: m.group(1) or "", rtext)
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", plain) if s.strip()]
    for sent in sentences:
        if _RE_WATER_SPECIFIC.search(sent):
            return "water_specific", "물 마감 구체 시각 언급", sent[:160]
    for sent in sentences:
        if _RE_FASTING_SPECIFIC.search(sent):
            return "fasting_specific", "금식 시간만 언급(물 시각 별도 미명시)", sent[:160]
    for sent in sentences:
        if _RE_GENERIC_PREP.search(sent):
            return "generic", "일반 금식·준비 언급(구체 시각 없음)", sent[:160]
    first = re.sub(r"\s+", " ", plain)[:160]
    return "none", "금식·물 기준 미언급", first + ("..." if len(plain) > 160 else "")


def audit_question_responses(
    q_results: dict[str, Any],
    region_slug: str,
    region_name_ko: str,
    exam_hour: int = 9,
    exam_minute: int = 0,
    exam_date: dt.date | None = None,
    exam_date_explicit: bool = False,
    now_kst: dt.datetime | None = None,
) -> dict[str, Any]:
    """Audit live GenRank /questions/{slug}/results with strict validation and zero fabricated counts."""
    registry = load_protocol_registry()
    protocols = registry.get("hospitals", [])
    safety_notice = registry.get("safety_notice", "예약 병원의 안내문이 우선합니다. 약 복용은 임의로 변경하지 마세요.")
    unified_med_notice = registry.get(
        "unified_med_notice",
        "복용 중인 혈압약·당뇨약·인슐린·항혈전제가 있다면 검사 전 처방 의료진과 예약 병원에 복용 여부를 확인하세요. 임의로 중단하거나 변경하지 마세요.",
    )

    if not isinstance(q_results, dict):
        q_results = {}
    question_obj = q_results.get("question")
    if not isinstance(question_obj, dict):
        question_obj = {}
    meta_obj = q_results.get("meta")
    if not isinstance(meta_obj, dict):
        meta_obj = {}

    q_slug = str(question_obj.get("slug") or f"services-health-checkup--{region_slug}")
    q_text = str(question_obj.get("text") or f"{region_name_ko} 건강검진 센터 추천해 줘")
    # Never fabricate a fallback date when week_start is absent
    week_start = str(q_results.get("week_start") or meta_obj.get("week_start") or "").strip()
    measured_at = str(meta_obj.get("measured_at") or "").strip()

    models_map: dict[str, str] = {}
    raw_models = q_results.get("models")
    if isinstance(raw_models, list):
        for m in raw_models:
            if isinstance(m, dict) and m.get("model_id"):
                models_map[str(m["model_id"])] = str(m.get("name") or m["model_id"])

    raw_responses = q_results.get("responses")
    if not isinstance(raw_responses, list):
        raw_responses = []

    eligible_count = 0
    excluded_count = 0
    water_specific_count = 0
    fasting_specific_count = 0
    generic_count = 0
    none_count = 0
    medication_count = 0

    response_audit_rows: list[dict[str, Any]] = []
    entity_records: dict[str, dict[str, Any]] = {}

    for resp in raw_responses:
        if not isinstance(resp, dict):
            excluded_count += 1
            continue
        status_raw = resp.get("status")
        rtext_raw = resp.get("response_text")
        mid = str(resp.get("model_id") or "")
        mname = models_map.get(mid, mid or "AI 서비스")

        # Strict inclusion rule: status MUST explicitly be "ok" and response_text MUST be a non-empty str
        if status_raw != "ok" or not isinstance(rtext_raw, str) or not rtext_raw.strip():
            excluded_count += 1
            response_audit_rows.append(
                {
                    "model_id": mid,
                    "model_name": mname,
                    "status": str(status_raw or "missing"),
                    "eligible": False,
                    "verdict_code": "excluded",
                    "verdict_ko": "분모 제외(비정상·빈 응답)",
                    "medication_mentioned": False,
                    "evidence_sentence": "응답 상태가 정상이 아니거나 본문이 비어 있어 집계 분모에서 제외했습니다.",
                    "mentioned_centers": [],
                }
            )
            continue

        rtext = rtext_raw.strip()
        eligible_count += 1
        v_code, v_ko, ev_sent = _classify_response_text(rtext)
        if v_code == "water_specific":
            water_specific_count += 1
        elif v_code == "fasting_specific":
            fasting_specific_count += 1
        elif v_code == "generic":
            generic_count += 1
        else:
            none_count += 1

        has_med = bool(_RE_MEDICATION.search(rtext))
        if has_med:
            medication_count += 1

        resp_centers: list[str] = []
        resp_slugs: list[str] = []
        rank1_confirmed = False
        raw_ents = resp.get("entities")
        if isinstance(raw_ents, list):
            ranked_ents: list[tuple[int, int, dict[str, Any]]] = []
            explicit_ranks: list[int] = []
            for e_idx, ent in enumerate(raw_ents):
                if not isinstance(ent, dict):
                    continue
                ename = str(ent.get("name") or "").strip()
                if not ename:
                    continue
                raw_rk = ent.get("rank")
                rk_val = 999
                if raw_rk is not None and not isinstance(raw_rk, bool):
                    try:
                        parsed_rk = int(raw_rk)
                        if parsed_rk >= 1:
                            rk_val = parsed_rk
                            explicit_ranks.append(parsed_rk)
                    except (TypeError, ValueError):
                        pass
                ranked_ents.append((rk_val, e_idx, ent))
            ranked_ents.sort(key=lambda item: (item[0], item[1]))
            # Rank #1 is confirmed ONLY if no explicit rank fields exist (positional order)
            # OR an explicit rank==1 entity is present (never promote rank==2 when rank==1 is missing/null).
            if ranked_ents:
                rank1_confirmed = (not explicit_ranks) or (1 in explicit_ranks)

            for rk_val, _, ent in ranked_ents:
                ename = str(ent.get("name") or "").strip()
                eslug = str(ent.get("slug") or "").strip()
                eid = str(ent.get("id") or eslug or ename)
                resp_centers.append(ename)
                resp_slugs.append(eslug or ename)
                rec = entity_records.setdefault(
                    eid,
                    {
                        "id": eid,
                        "slug": eslug or ename,
                        "name": ename,
                        "mentions": 0,
                        "models": [],
                        "best_rank": 999,
                    },
                )
                rec["mentions"] += 1
                if mname not in rec["models"]:
                    rec["models"].append(mname)
                if rk_val < rec["best_rank"]:
                    rec["best_rank"] = rk_val

        response_audit_rows.append(
            {
                "model_id": mid,
                "model_slug": slugify_model_name(mname),
                "model_name": mname,
                "status": "ok",
                "eligible": True,
                "verdict_code": v_code,
                "verdict_ko": v_ko,
                "medication_mentioned": has_med,
                "evidence_sentence": ev_sent,
                "response_excerpt": re.sub(r"\s+", " ", rtext)[:360] + ("..." if len(rtext) > 360 else ""),
                "mentioned_centers": resp_centers[:6],
                "mentioned_slugs": resp_slugs[:6],
                "rank1_confirmed": rank1_confirmed,
            }
        )

    # If response-level entities were absent, use top-level `entities` WITHOUT fabricating mention counts!
    if not entity_records:
        top_ents = q_results.get("entities")
        if isinstance(top_ents, list):
            for idx, ent in enumerate(top_ents, start=1):
                if not isinstance(ent, dict) or not ent.get("name"):
                    continue
                eid = str(ent.get("id") or ent.get("slug") or ent["name"])
                entity_records[eid] = {
                    "id": eid,
                    "slug": str(ent.get("slug") or ent["name"]),
                    "name": str(ent["name"]),
                    "mentions": None,
                    "models": [],
                    "best_rank": idx,
                }

    sorted_entities = sorted(
        entity_records.values(),
        key=lambda x: (-(x["mentions"] if x["mentions"] is not None else -1), x["best_rank"], x["name"]),
    )

    is_pm = exam_hour >= 12
    centers: list[dict[str, Any]] = []
    exact_timed_centers: list[dict[str, Any]] = []

    for idx, ent in enumerate(sorted_entities[:12], start=1):
        proto = match_official_protocol(ent["name"], region_slug, protocols)
        eslug = ent["slug"]
        naver_map_url = f"https://map.naver.com/p/search/{urllib.parse.quote(ent['name'])}"
        official_search_url = f"https://search.naver.com/search.naver?query={urllib.parse.quote(ent['name'] + ' 건강검진 유의사항 금식')}"

        if proto is not None:
            timing = compute_water_cutoff_for_exam(proto, exam_hour=exam_hour, exam_minute=exam_minute)
            period_rule_type = str(proto.get("pm_rule_type" if is_pm else "am_rule_type") or "conditional")
            period_summary = str(proto.get("pm_summary" if is_pm else "am_summary") or "")
            c_obj = {
                "list_order": idx,
                "id": ent["id"],
                "slug": eslug,
                "name": ent["name"],
                "mentions": ent["mentions"],
                "eligible_models": eligible_count,
                "models": ent["models"],
                "identity_verified": True,
                "water_rule_type": period_rule_type if timing is not None else "conditional",
                "has_numeric_cutoff": timing is not None,
                "protocol_id": proto["id"],
                "rule_spec": {
                    "am_rule_type": proto.get("am_rule_type", "conditional"),
                    "am_dinner_min": proto.get("am_dinner_min"),
                    "am_water_min": proto.get("am_water_min"),
                    "am_water_clock_min": proto.get("am_water_clock_min"),
                    "am_min_fast_hours": proto.get("am_min_fast_hours"),
                    "am_dinner_hours_before": proto.get("am_dinner_hours_before"),
                    "am_water_hours_before": proto.get("am_water_hours_before"),
                    "am_summary": proto.get("am_summary", ""),
                    "pm_rule_type": proto.get("pm_rule_type", "conditional"),
                    "pm_dinner_min": proto.get("pm_dinner_min"),
                    "pm_water_min": proto.get("pm_water_min"),
                    "pm_dinner_hours_before": proto.get("pm_dinner_hours_before"),
                    "pm_water_hours_before": proto.get("pm_water_hours_before"),
                    "pm_summary": proto.get("pm_summary", ""),
                },
                "official_url": proto["official_url"],
                "official_quote": proto["official_quote"],
                "period_summary": period_summary,
                "exam_scope": proto.get("exam_scope", ""),
                "med_notice": unified_med_notice,
                "timing": timing,
                "genrank_url": genrank_entity_url(eslug),
                "local_url": f"/e/{urllib.parse.quote(region_slug, safe='-_')}/{urllib.parse.quote(eslug, safe='-_')}",
                "naver_map_url": naver_map_url,
                "official_search_url": official_search_url,
            }
            if timing is not None:
                exact_timed_centers.append(c_obj)
        else:
            c_obj = {
                "list_order": idx,
                "id": ent["id"],
                "slug": eslug,
                "name": ent["name"],
                "mentions": ent["mentions"],
                "eligible_models": eligible_count,
                "models": ent["models"],
                "identity_verified": False,
                "water_rule_type": "unverified",
                "has_numeric_cutoff": False,
                "protocol_id": None,
                "rule_spec": None,
                "official_url": "",
                "official_quote": "이 센터의 공식 물 마감 시각은 아직 1차 원문 검증 전입니다. 확정 시각을 추정하지 않으니 예약 안내문을 직접 확인해 주세요.",
                "period_summary": "물 마감 시각 확인 필요 (예약 안내문 직접 확인)",
                "exam_scope": "공식 안내문 미확인",
                "med_notice": unified_med_notice,
                "timing": None,
                "genrank_url": genrank_entity_url(eslug),
                "local_url": f"/e/{urllib.parse.quote(region_slug, safe='-_')}/{urllib.parse.quote(eslug, safe='-_')}",
                "naver_map_url": naver_map_url,
                "official_search_url": official_search_url,
            }
        centers.append(c_obj)

    earliest_c: dict[str, Any] | None = None
    latest_c: dict[str, Any] | None = None
    cutoff_spread_hours = 0.0
    if len(exact_timed_centers) >= 2:
        earliest_c = min(exact_timed_centers, key=lambda c: c["timing"]["water_axis_min"])
        latest_c = max(exact_timed_centers, key=lambda c: c["timing"]["water_axis_min"])
        cutoff_spread_hours = round(
            (latest_c["timing"]["water_axis_min"] - earliest_c["timing"]["water_axis_min"]) / 60.0, 1
        )
    elif len(exact_timed_centers) == 1:
        earliest_c = exact_timed_centers[0]
        latest_c = exact_timed_centers[0]

    default_center = exact_timed_centers[0] if exact_timed_centers else (centers[0] if centers else None)

    # Per-AI-Model Water Split Engine: links EVERY live GenRank AI model's response directly
    # to its #1 recommended center's water cutoff + live answer X-Ray omissions.
    center_by_slug = {c["slug"].lower(): c for c in centers}
    center_by_name = {c["name"].lower(): c for c in centers}
    model_water_splits: list[dict[str, Any]] = []
    timed_model_splits: list[dict[str, Any]] = []

    for row in response_audit_rows:
        if not row.get("eligible"):
            continue
        m_slugs = row.get("mentioned_slugs") or []
        m_names = row.get("mentioned_centers") or []

        # Strictly inspect ONLY confirmed rank #1 (index 0 when rank1_confirmed is True);
        # NEVER promote rank #2 when rank #1 is missing/null or fell outside the top-12 center list.
        r1_ok = bool(row.get("rank1_confirmed"))
        first_slug = m_slugs[0] if (r1_ok and m_slugs) else ""
        first_name = m_names[0] if (r1_ok and m_names) else ""
        chosen = (
            (center_by_slug.get(first_slug.lower()) if first_slug else None)
            or (center_by_name.get(first_name.lower()) if first_name else None)
        ) if r1_ok else None
        chosen_has_num = bool(chosen and chosen.get("has_numeric_cutoff") and chosen.get("timing"))

        missing_flags: list[str] = []
        if row.get("verdict_code") != "water_specific":
            missing_flags.append("물 마감 시각 미명시")
        if not row.get("medication_mentioned"):
            missing_flags.append("복용 약물 주의 미언급")
        if row.get("verdict_code") == "none":
            missing_flags.append("금식 안내 전체 누락")

        split_obj: dict[str, Any] = {
            "model_id": row["model_id"],
            "model_slug": row.get("model_slug") or slugify_model_name(row["model_name"]),
            "model_name": row["model_name"],
            "verdict_code": row["verdict_code"],
            "verdict_ko": row["verdict_ko"],
            "medication_mentioned": bool(row.get("medication_mentioned")),
            "evidence_sentence": row.get("evidence_sentence", ""),
            "response_excerpt": row.get("response_excerpt", row.get("evidence_sentence", "")),
            "missing_flags": missing_flags,
            "mentioned_centers": m_names,
            "top_center_name": chosen["name"] if chosen else (first_name or "1순위 미확정"),
            "chosen_center_slug": chosen["slug"] if chosen else "",
            "chosen_center_name": chosen["name"] if chosen else (first_name or "1순위 미확정"),
            "chosen_is_rank1": bool(r1_ok and (first_name or chosen)),
            "has_numeric_cutoff": chosen_has_num,
            "timing": chosen["timing"] if chosen_has_num and chosen is not None else None,
            "local_model_url": f"/m/{urllib.parse.quote(row.get('model_slug') or slugify_model_name(row['model_name']), safe='-_')}",
        }
        model_water_splits.append(split_obj)
        if chosen_has_num:
            timed_model_splits.append(split_obj)

    ai_model_spread: dict[str, Any] = {
        "has_spread": False,
        "spread_hours": 0.0,
        "earliest_model": None,
        "latest_model": None,
    }
    if len(timed_model_splits) >= 2:
        e_m = min(timed_model_splits, key=lambda x: x["timing"]["water_axis_min"])
        l_m = max(timed_model_splits, key=lambda x: x["timing"]["water_axis_min"])
        m_sp = round((l_m["timing"]["water_axis_min"] - e_m["timing"]["water_axis_min"]) / 60.0, 1)
        ai_model_spread = {
            "has_spread": m_sp > 0.0,
            "spread_hours": m_sp,
            "earliest_model": e_m,
            "latest_model": l_m,
        }

    now = now_kst or dt.datetime.now(KST)
    eff_date, eff_explicit = (exam_date, exam_date_explicit) if exam_date is not None else parse_exam_date_iso(None, now_kst=now)

    # Synchronized Split-Glass comparison pair ("한 모금, 두 개의 결과"):
    # Automatically pairs earliest vs latest verified numeric-cutoff centers at a single shared clock
    # (prefers 22:00 / axis 1320 when strictly between both cutoffs, otherwise 30-min rounded midpoint).
    split_pair: dict[str, Any] | None = None
    if cutoff_spread_hours > 0.0 and earliest_c is not None and latest_c is not None:
        e_min = int(earliest_c["timing"]["water_axis_min"])
        l_min = int(latest_c["timing"]["water_axis_min"])
        if e_min < 1320 < l_min:
            test_axis_min = 1320  # 22:00 (전날 밤 10:00)
        else:
            raw_mid = (e_min + l_min) // 2
            test_axis_min = int(round(raw_mid / 30.0) * 30)
            if test_axis_min <= e_min or test_axis_min >= l_min:
                test_axis_min = raw_mid
        split_pair = {
            "left_slug": earliest_c["slug"],
            "left_name": earliest_c["name"],
            "left_genrank_url": earliest_c["genrank_url"],
            "left_official_url": earliest_c["official_url"],
            "left_water_axis_min": e_min,
            "left_water_label_ko": earliest_c["timing"]["water_label_ko"],
            "right_slug": latest_c["slug"],
            "right_name": latest_c["name"],
            "right_genrank_url": latest_c["genrank_url"],
            "right_official_url": latest_c["official_url"],
            "right_water_axis_min": l_min,
            "right_water_label_ko": latest_c["timing"]["water_label_ko"],
            "spread_hours": cutoff_spread_hours,
            "test_axis_min": test_axis_min,
            "test_label_ko": format_axis_minutes_ko(test_axis_min),
            "left_elapsed_hours": round((test_axis_min - e_min) / 60.0, 1),
            "right_remaining_hours": round((l_min - test_axis_min) / 60.0, 1),
        }

    return {
        "region_slug": region_slug,
        "region_name_ko": region_name_ko,
        "question_slug": q_slug,
        "question_text": q_text,
        "week_start": week_start,
        "iso_week": week_start_to_iso_label(week_start),
        "measured_at": measured_at,
        "classification_version": CLASSIFICATION_VERSION,
        "safety_notice": safety_notice,
        "unified_med_notice": unified_med_notice,
        "now_kst_iso": now.isoformat(timespec="minutes"),
        "exam_date_iso": eff_date.isoformat(),
        "exam_date_explicit": eff_explicit,
        "exam_time_hhmm": f"{exam_hour:02d}:{exam_minute:02d}",
        "exam_time_ko": format_korean_clock(exam_hour, exam_minute),
        "exam_hour": exam_hour,
        "exam_minute": exam_minute,
        "stats": {
            "total_responses": len(raw_responses),
            "eligible_responses": eligible_count,
            "excluded_responses": excluded_count,
            "water_specific_count": water_specific_count,
            "fasting_specific_count": fasting_specific_count,
            "generic_count": generic_count,
            "none_count": none_count,
            "medication_count": medication_count,
            "exact_timed_center_count": len(exact_timed_centers),
            "identity_verified_count": sum(1 for c in centers if c["identity_verified"]),
            "total_center_count": len(centers),
            "cutoff_spread_hours": cutoff_spread_hours,
            "ai_model_spread_hours": ai_model_spread["spread_hours"],
        },
        "divergence_discovery": {
            "has_spread": cutoff_spread_hours > 0.0,
            "spread_hours": cutoff_spread_hours,
            "earliest_center": earliest_c,
            "latest_center": latest_c,
        },
        "split_pair": split_pair,
        "ai_model_spread": ai_model_spread,
        "model_water_splits": model_water_splits,
        "default_center": default_center,
        "centers": centers,
        "response_audit_rows": response_audit_rows,
        "genrank_question_url": genrank_regional_question_url(region_slug),
        "genrank_category_url": genrank_regional_category_url(region_slug),
    }


def audit_nationwide_regions(
    region_results_map: dict[str, dict[str, Any]],
    *,
    exam_hour: int = 9,
    exam_minute: int = 0,
    target_week: str = "",
) -> dict[str, Any]:
    """Aggregate real live GenRank API v2 responses ONLY across one consistent measurement week.

    Regions carrying an older/mismatched week_start are isolated into `lagged_regions` so
    headline nationwide totals never mix two different weekly snapshots together.
    """
    region_name_map = {r["slug"]: r["name_ko"] for r in FEATURED_REGIONS}
    region_order = [r["slug"] for r in FEATURED_REGIONS]

    ordered_slugs = [s for s in region_order if s in region_results_map] + [
        s for s in sorted(region_results_map.keys()) if s not in region_order
    ]

    per_region_audits: list[tuple[str, str, dict[str, Any]]] = []
    observed_weeks: list[str] = []
    for rslug in ordered_slugs:
        raw = region_results_map[rslug]
        rko = region_name_map.get(rslug, rslug)
        a = audit_question_responses(raw, region_slug=rslug, region_name_ko=rko, exam_hour=exam_hour, exam_minute=exam_minute)
        per_region_audits.append((rslug, rko, a))
        if a["week_start"]:
            observed_weeks.append(a["week_start"])

    if target_week and target_week in observed_weeks:
        week_start = target_week
    elif observed_weeks:
        week_start = max(observed_weeks)
    else:
        week_start = target_week

    tot_resp = tot_elig = tot_excl = 0
    tot_water = tot_fast = tot_gen = tot_none = tot_med = 0
    region_summaries: list[dict[str, Any]] = []
    lagged_regions: list[dict[str, Any]] = []
    model_buckets: dict[str, dict[str, Any]] = {}
    unique_center_urls: list[dict[str, str]] = []
    seen_center_urls: set[str] = set()

    # Live cross-tabulated clinical discovery accumulators (zero hardcoding)
    early_cutoff_rec_responses = 0
    early_cutoff_blindspot_responses = 0
    early_cutoff_regions: list[str] = []
    early_sample_q_url = ""
    early_sample_region_ko = ""
    rank1_early_total = 0
    rank1_early_unwarned = 0
    rank1_early_regions: list[str] = []
    rank1_early_sample_q_url = ""
    rank1_early_sample_region_ko = ""
    rank1_early_sample_center_name = ""
    rank1_early_sample_center_url = ""
    capital_elig = capital_none = capital_regions = 0
    noncapital_elig = noncapital_none = noncapital_regions = 0
    full_omission_regions: list[str] = []
    full_omission_q_url = ""
    water_found_regions: list[str] = []
    water_found_q_url = ""
    first_loaded_q_url = ""
    first_loaded_region_ko = ""

    for rslug, rko, a in per_region_audits:
        st = a["stats"]
        if week_start and a["week_start"] != week_start:
            lagged_regions.append(
                {
                    "region_slug": rslug,
                    "region_name_ko": rko,
                    "week_start": a["week_start"] or "측정 주 미확인",
                    "eligible_responses": st["eligible_responses"],
                    "question_slug": a["question_slug"],
                }
            )
            continue

        if not first_loaded_q_url:
            first_loaded_q_url = a["genrank_question_url"]
            first_loaded_region_ko = rko

        tot_resp += st["total_responses"]
        tot_elig += st["eligible_responses"]
        tot_excl += st["excluded_responses"]
        tot_water += st["water_specific_count"]
        tot_fast += st["fasting_specific_count"]
        tot_gen += st["generic_count"]
        tot_none += st["none_count"]
        tot_med += st["medication_count"]

        is_capital = rslug.startswith("seoul-") or rslug.startswith("gg-") or rslug == "incheon"
        if is_capital:
            capital_regions += 1
            capital_elig += st["eligible_responses"]
            capital_none += st["none_count"]
        else:
            noncapital_regions += 1
            noncapital_elig += st["eligible_responses"]
            noncapital_none += st["none_count"]

        if st["eligible_responses"] > 0 and st["none_count"] == st["eligible_responses"]:
            full_omission_regions.append(rko)
            if not full_omission_q_url:
                full_omission_q_url = a["genrank_question_url"]
        if st["water_specific_count"] > 0:
            water_found_regions.append(rko)
            if not water_found_q_url:
                water_found_q_url = a["genrank_question_url"]

        early_verified_names = {
            c["name"]
            for c in a["centers"]
            if c.get("has_numeric_cutoff")
            and c.get("timing")
            and int(c["timing"]["water_axis_min"]) <= 21 * 60
        }
        center_by_slug_r = {c["slug"]: c for c in a["centers"]}
        split_by_model_id = {sp["model_id"]: sp for sp in a.get("model_water_splits", [])}

        region_summaries.append(
            {
                "region_slug": rslug,
                "region_name_ko": rko,
                "question_slug": a["question_slug"],
                "week_start": a["week_start"],
                "eligible_responses": st["eligible_responses"],
                "water_specific_count": st["water_specific_count"],
                "fasting_specific_count": st["fasting_specific_count"],
                "generic_count": st["generic_count"],
                "none_count": st["none_count"],
                "medication_count": st["medication_count"],
                "total_center_count": st["total_center_count"],
                "exact_timed_center_count": st["exact_timed_center_count"],
                "cutoff_spread_hours": st["cutoff_spread_hours"],
                "ai_model_spread_hours": st["ai_model_spread_hours"],
                "genrank_question_url": a["genrank_question_url"],
                "genrank_category_url": a["genrank_category_url"],
            }
        )

        for c in a["centers"][:12]:
            lu = c["local_url"]
            if lu not in seen_center_urls:
                seen_center_urls.add(lu)
                unique_center_urls.append(
                    {
                        "region_slug": rslug,
                        "region_name_ko": rko,
                        "center_slug": c["slug"],
                        "center_name": c["name"],
                        "local_url": lu,
                        "genrank_url": c["genrank_url"],
                        "has_numeric_cutoff": bool(c["has_numeric_cutoff"]),
                    }
                )

        for row in a["response_audit_rows"]:
            if not row.get("eligible"):
                continue
            mentioned_list = row.get("mentioned_centers") or []
            if early_verified_names and any(m in early_verified_names for m in mentioned_list):
                early_cutoff_rec_responses += 1
                if row["verdict_code"] != "water_specific":
                    early_cutoff_blindspot_responses += 1
                if rko not in early_cutoff_regions:
                    early_cutoff_regions.append(rko)
                if not early_sample_q_url:
                    early_sample_q_url = a["genrank_question_url"]
                    early_sample_region_ko = rko

            mslug = row.get("model_slug") or slugify_model_name(row["model_name"])
            b = model_buckets.setdefault(
                mslug,
                {
                    "model_slug": mslug,
                    "model_name": row["model_name"],
                    "eligible": 0,
                    "water_specific": 0,
                    "fasting_specific": 0,
                    "generic": 0,
                    "none": 0,
                    "medication": 0,
                    "rank1_early_total": 0,
                    "rank1_early_unwarned": 0,
                    "sample_region_ko": rko,
                    "sample_genrank_question_url": a["genrank_question_url"],
                    "sample_center_name": "",
                    "sample_center_genrank_url": "",
                    "region_rows": [],
                },
            )
            b["eligible"] += 1
            vc = row["verdict_code"]
            if vc == "water_specific":
                b["water_specific"] += 1
            elif vc == "fasting_specific":
                b["fasting_specific"] += 1
            elif vc == "generic":
                b["generic"] += 1
            else:
                b["none"] += 1
            if row.get("medication_mentioned"):
                b["medication"] += 1

            sp = split_by_model_id.get(row.get("model_id", ""))
            chosen_c = center_by_slug_r.get(sp["chosen_center_slug"]) if sp and sp.get("chosen_center_slug") else None
            if chosen_c and not b["sample_center_genrank_url"]:
                b["sample_center_name"] = chosen_c["name"]
                b["sample_center_genrank_url"] = chosen_c["genrank_url"]
            if sp and sp.get("chosen_is_rank1") and sp.get("has_numeric_cutoff") and sp.get("timing"):
                if int(sp["timing"]["water_axis_min"]) <= 21 * 60:
                    rank1_early_total += 1
                    b["rank1_early_total"] += 1
                    if vc != "water_specific":
                        rank1_early_unwarned += 1
                        b["rank1_early_unwarned"] += 1
                    if rko not in rank1_early_regions:
                        rank1_early_regions.append(rko)
                    if not rank1_early_sample_q_url:
                        rank1_early_sample_q_url = a["genrank_question_url"]
                        rank1_early_sample_region_ko = rko
                        if chosen_c:
                            rank1_early_sample_center_name = chosen_c["name"]
                            rank1_early_sample_center_url = chosen_c["genrank_url"]

            b["region_rows"].append(
                {
                    "region_slug": rslug,
                    "region_name_ko": rko,
                    "verdict_code": vc,
                    "verdict_ko": row["verdict_ko"],
                    "medication_mentioned": bool(row.get("medication_mentioned")),
                    "evidence_sentence": row.get("evidence_sentence", ""),
                    "mentioned_centers": row.get("mentioned_centers", []),
                    "genrank_question_url": a["genrank_question_url"],
                    "rank1_center_name": chosen_c["name"] if chosen_c else "",
                    "rank1_center_genrank_url": chosen_c["genrank_url"] if chosen_c else "",
                }
            )

    model_scoreboard: list[dict[str, Any]] = []
    for b in sorted(model_buckets.values(), key=lambda x: (-x["none"], -x["eligible"], x["model_name"])):
        el = max(1, b["eligible"])
        b["water_omission_pct"] = round(((b["eligible"] - b["water_specific"]) / el) * 100.0, 1)
        b["none_pct"] = round((b["none"] / el) * 100.0, 1)
        b["med_omission_pct"] = round(((b["eligible"] - b["medication"]) / el) * 100.0, 1)
        b["local_url"] = f"/m/{urllib.parse.quote(b['model_slug'], safe='-_')}"
        model_scoreboard.append(b)

    denom = max(1, tot_elig)
    prep_mentioned_count = tot_water + tot_fast + tot_gen
    half_trap_count = tot_fast + tot_gen
    half_trap_pct = round((half_trap_count / max(1, prep_mentioned_count)) * 100.0, 1) if prep_mentioned_count > 0 else 0.0
    cap_none_pct = round((capital_none / max(1, capital_elig)) * 100.0, 1) if capital_elig > 0 else 0.0
    noncap_none_pct = round((noncapital_none / max(1, noncapital_elig)) * 100.0, 1) if noncapital_elig > 0 else 0.0
    cap_gap_pp = round(cap_none_pct - noncap_none_pct, 1)
    early_blind_pct = (
        round((early_cutoff_blindspot_responses / max(1, early_cutoff_rec_responses)) * 100.0, 1)
        if early_cutoff_rec_responses > 0
        else 0.0
    )
    rank1_early_unwarned_pct = (
        round((rank1_early_unwarned / max(1, rank1_early_total)) * 100.0, 1)
        if rank1_early_total > 0
        else 0.0
    )

    clinical_discoveries = {
        "night_2200_rank1_exposure": {
            "total_early_rank1": rank1_early_total,
            "unwarned_early_rank1": rank1_early_unwarned,
            "unwarned_pct": rank1_early_unwarned_pct,
            "regions": rank1_early_regions,
            "sample_question_url": rank1_early_sample_q_url or first_loaded_q_url,
            "sample_region_ko": rank1_early_sample_region_ko or first_loaded_region_ko,
            "sample_center_name": rank1_early_sample_center_name,
            "sample_center_url": rank1_early_sample_center_url,
        },
        "half_guidance_trap": {
            "prep_mentioned_count": prep_mentioned_count,
            "omitted_water_count": half_trap_count,
            "fasting_only_count": tot_fast,
            "generic_only_count": tot_gen,
            "omitted_water_pct": half_trap_pct,
            "sample_question_url": water_found_q_url or first_loaded_q_url,
            "sample_region_ko": (water_found_regions[0] if water_found_regions else first_loaded_region_ko),
        },
        "early_cutoff_blindspot": {
            "recommended_responses": early_cutoff_rec_responses,
            "blindspot_responses": early_cutoff_blindspot_responses,
            "blindspot_pct": early_blind_pct,
            "regions": early_cutoff_regions,
            "sample_question_url": early_sample_q_url or first_loaded_q_url,
            "sample_region_ko": early_sample_region_ko or first_loaded_region_ko,
        },
        "capital_inversion": {
            "capital_regions": capital_regions,
            "capital_eligible": capital_elig,
            "capital_none": capital_none,
            "capital_none_pct": cap_none_pct,
            "noncapital_regions": noncapital_regions,
            "noncapital_eligible": noncapital_elig,
            "noncapital_none": noncapital_none,
            "noncapital_none_pct": noncap_none_pct,
            "gap_pp": cap_gap_pp,
            "full_omission_regions": full_omission_regions,
            "full_omission_q_url": full_omission_q_url or first_loaded_q_url,
            "water_found_regions": water_found_regions,
            "water_found_q_url": water_found_q_url or first_loaded_q_url,
        },
    }

    return {
        "week_start": week_start,
        "iso_week": week_start_to_iso_label(week_start),
        "classification_version": CLASSIFICATION_VERSION,
        "regions_count": len(region_summaries),
        "lagged_regions": lagged_regions,
        "stats": {
            "total_responses": tot_resp,
            "eligible_responses": tot_elig,
            "excluded_responses": tot_excl,
            "water_specific_count": tot_water,
            "water_specific_pct": round((tot_water / denom) * 100.0, 1),
            "water_omission_pct": round(((tot_elig - tot_water) / denom) * 100.0, 1),
            "fasting_specific_count": tot_fast,
            "generic_count": tot_gen,
            "none_count": tot_none,
            "none_pct": round((tot_none / denom) * 100.0, 1),
            "medication_count": tot_med,
            "medication_pct": round((tot_med / denom) * 100.0, 1),
            "unique_center_pages": len(unique_center_urls),
            "max_cutoff_spread_hours": max((r["cutoff_spread_hours"] for r in region_summaries), default=0.0),
            "max_ai_model_spread_hours": max((r["ai_model_spread_hours"] for r in region_summaries), default=0.0),
        },
        "clinical_discoveries": clinical_discoveries,
        "model_scoreboard": model_scoreboard,
        "region_summaries": region_summaries,
        "unique_center_urls": unique_center_urls,
    }


def _ics_escape_text(val: str) -> str:
    return (
        val.replace("\\", "\\\\")
        .replace("\r\n", "\n")
        .replace("\r", "\n")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\n", "\\n")
    )


def _fold_ics_line_utf8(line: str, limit_octets: int = 75) -> str:
    """Fold a single iCalendar content line at <= 75 UTF-8 octets per RFC 5545 Section 3.1."""
    raw = line.encode("utf-8")
    if len(raw) <= limit_octets:
        return line
    chunks: list[str] = []
    buf = ""
    max_b = limit_octets
    for ch in line:
        cand = buf + ch
        if len(cand.encode("utf-8")) > max_b:
            if buf:
                chunks.append(buf)
            buf = ch
            max_b = limit_octets - 1  # account for leading space on continuation lines
        else:
            buf = cand
    if buf:
        chunks.append(buf)
    return "\r\n ".join(chunks)


def build_last_sip_ics(
    *,
    center_name: str,
    region_name_ko: str,
    exam_date: dt.date,
    exam_hour: int,
    exam_minute: int,
    dinner_axis_min: int | None,
    water_axis_min: int | None,
    official_url: str,
    genrank_url: str,
    week_start: str,
    include_prep_stages: bool = False,
    prep_profile: str = "basic",
) -> str:
    """Generate RFC 5545 compliant .ics with stable semantic UIDs, UTC 'Z' times, and UTF-8 line folding."""
    prev_day = exam_date - dt.timedelta(days=1)
    now_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    def _axis_min_to_utc(ax_min: int) -> dt.datetime:
        day_base = exam_date if ax_min >= 1440 else prev_day
        rem = ax_min % 1440
        local_dt = dt.datetime(day_base.year, day_base.month, day_base.day, rem // 60, rem % 60, 0, tzinfo=KST)
        return local_dt.astimezone(dt.timezone.utc)

    wk_note = week_start or "측정 주 미확인"
    off_line = (
        f"공식 안내문: {official_url}"
        if (official_url or "").strip()
        else "공식 안내문: 예약 병원의 공식 안내문을 직접 확인하세요"
    )
    is_colon = (prep_profile or "basic").strip().lower() == "colon"
    eff_dinner = None if is_colon else dinner_axis_min
    eff_water = None if is_colon else water_axis_min

    events: list[tuple[str, str, dt.datetime, str]] = []

    if include_prep_stages:
        d7_day = exam_date - dt.timedelta(days=7)
        d7_utc = dt.datetime(d7_day.year, d7_day.month, d7_day.day, 10, 0, 0, tzinfo=KST).astimezone(dt.timezone.utc)
        events.append(
            (
                "d7-meds",
                f"[D-7 복용약 확인] {center_name} 검진 일주일 전",
                d7_utc,
                f"아스피린·와파린·항혈전제·혈압약·당뇨약·인슐린 복용 여부를 처방 의료진과 예약 병원에 확인하세요. 임의로 중단하거나 변경하지 마세요.\n{off_line}\n출처: GenRank.com (측정 주: {wk_note}, {genrank_url})",
            )
        )
        d3_day = exam_date - dt.timedelta(days=3)
        d3_utc = dt.datetime(d3_day.year, d3_day.month, d3_day.day, 9, 0, 0, tzinfo=KST).astimezone(dt.timezone.utc)
        events.append(
            (
                "d3-colon-diet",
                f"[D-3 식단 점검] {center_name} 대장내시경 식이 확인",
                d3_utc,
                f"대장내시경 포함 시 씨 있는 과일·해조류·잡곡류 섭취를 중단하고 예약 병원의 대장내시경 전용 안내문(장정결제·금식 시각)을 확인하세요.\n{off_line}\n출처: GenRank.com (측정 주: {wk_note}, {genrank_url})",
            )
        )

    if eff_dinner is not None and eff_water is not None and eff_dinner == eff_water:
        events.append(
            (
                "d1-fasting",
                f"[마지막 한 모금] 저녁 식사·물 마감 — {center_name}",
                _axis_min_to_utc(eff_water),
                f"공식 안내문 기준 저녁 식사 및 물 마감 시각입니다. 예약 병원의 안내문이 우선하며 약 복용은 임의로 변경하지 마세요.\n{off_line}\n출처: GenRank.com (측정 주: {wk_note}, {genrank_url})",
            )
        )
    else:
        if eff_dinner is not None:
            events.append(
                (
                    "d1-dinner",
                    f"[마지막 한 모금] 저녁 식사 마감 — {center_name}",
                    _axis_min_to_utc(eff_dinner),
                    f"공식 안내문 기준 저녁 식사 마감 시각입니다. 예약 병원의 안내문이 우선합니다.\n{off_line}\n출처: GenRank.com (측정 주: {wk_note}, {genrank_url})",
                )
            )
        if eff_water is not None:
            events.append(
                (
                    "d1-water",
                    f"[마지막 한 모금] 물 섭취 마감 — {center_name}",
                    _axis_min_to_utc(eff_water),
                    f"공식 안내문 기준 물·껌·담배 금식 시작 시각입니다. 약 복용은 임의로 변경하지 말고 처방 의료진과 예약 병원에 확인하세요.\n{off_line}\n출처: GenRank.com (측정 주: {wk_note}, {genrank_url})",
                )
            )

    exam_utc = dt.datetime(exam_date.year, exam_date.month, exam_date.day, exam_hour, exam_minute, 0, tzinfo=KST).astimezone(dt.timezone.utc)
    colon_note = (
        "\n대장내시경 포함 예약: 장정결제 복용 및 금식 시각은 일반 검진 기준과 다르므로 예약 병원의 대장내시경 공식 안내문을 반드시 따르세요."
        if is_colon
        else ""
    )
    events.append(
        (
            "d0-exam",
            f"[건강검진 예약] {center_name} ({region_name_ko})",
            exam_utc,
            f"신분증·문진표·안경(렌즈 대신) 확인 · 수면내시경 시 자가운전 금지.{colon_note}\n예약 병원의 안내문이 우선하며 복용 약물은 임의로 변경하지 마세요.\n{off_line}\n출처: GenRank.com (측정 주: {wk_note}, {genrank_url})",
        )
    )

    raw_lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//LastSip//GenRank Health Checkup Prep//KO",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
    ]
    for event_key, summary, start_utc, desc in events:
        end_utc = start_utc + dt.timedelta(minutes=15)
        uid_seed = f"{center_name}|{exam_date.isoformat()}|{exam_hour:02d}:{exam_minute:02d}|{event_key}"
        uid = hashlib.sha256(uid_seed.encode("utf-8")).hexdigest()[:16] + "@last-sip"
        raw_lines.extend(
            [
                "BEGIN:VEVENT",
                f"UID:{uid}",
                f"DTSTAMP:{now_utc}",
                f"DTSTART:{start_utc.strftime('%Y%m%dT%H%M%SZ')}",
                f"DTEND:{end_utc.strftime('%Y%m%dT%H%M%SZ')}",
                f"SUMMARY:{_ics_escape_text(summary)}",
                f"DESCRIPTION:{_ics_escape_text(desc)}",
                "BEGIN:VALARM",
                "ACTION:DISPLAY",
                f"DESCRIPTION:{_ics_escape_text(summary)}",
                "TRIGGER:-PT15M",
                "END:VALARM",
                "END:VEVENT",
            ]
        )
    raw_lines.append("END:VCALENDAR")
    return "\r\n".join(_fold_ics_line_utf8(ln) for ln in raw_lines) + "\r\n"
