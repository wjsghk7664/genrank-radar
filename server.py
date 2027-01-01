"""마지막 한 모금 (The Last Sip) — Zero-dependency SSR HTTP server on GenRank.com API v2.

Run locally with one command:
    python server.py

Optional environment variables:
    GENRANK_API_KEY       Live GenRank.com API v2 key (never hardcoded)
    GENRANK_RADAR_HOST    Bind host (default: 127.0.0.1)
    GENRANK_RADAR_PORT    Bind port (default: 8787)
    PUBLIC_BASE_URL       Public canonical base URL (recommended in production)
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
import mimetypes
import os
import re
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as xml_escape

from api.genrank_client import GenRankClient
from api.last_sip_pages import (
    render_center_detail_page,
    render_error_page,
    render_evidence_page,
    render_model_audit_page,
    render_nationwide_page,
    render_personal_share_card,
    render_question_audit_page,
    render_region_or_home_page,
)
from api.og_png import render_glass_og_png
from api.protocol_audit import (
    FEATURED_REGIONS,
    audit_nationwide_regions,
    audit_question_responses,
    build_last_sip_ics,
    genrank_regional_question_url,
    parse_exam_date_iso,
    parse_exam_time_hhmm,
)


APP_ROOT = Path(__file__).resolve().parent
STATIC_DIR = APP_ROOT / "static"
REGION_NAME_MAP = {r["slug"]: r["name_ko"] for r in FEATURED_REGIONS}
_VALID_REGION_SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")

CSP_HEADER = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; "
    "base-uri 'self'; "
    "frame-ancestors 'none'; "
    "object-src 'none'"
)


class GenRankRadarServer(ThreadingHTTPServer):
    """Threading HTTP server holding a shared week-aware GenRankClient."""

    def __init__(
        self,
        server_address: tuple[str, int],
        client: GenRankClient | None = None,
    ) -> None:
        self.client = client or GenRankClient()
        super().__init__(server_address, GenRankRadarHandler)


class GenRankRadarHandler(BaseHTTPRequestHandler):
    """Serves 100% SSR nightstand glass pages, evidence ledger, .ics alarms, PNG OG, and JSON APIs."""

    server: GenRankRadarServer

    def log_message(self, format: str, *args: Any) -> None:
        if os.environ.get("GENRANK_RADAR_QUIET") == "1":
            return
        super().log_message(format, *args)

    def _public_base_url(self) -> str:
        env_url = os.environ.get("PUBLIC_BASE_URL", "").strip().rstrip("/")
        if env_url:
            return env_url
        host = self.headers.get("Host") or "genrank-radar.onrender.com"
        proto = self.headers.get("X-Forwarded-Proto") or (
            "http" if host.startswith(("127.0.0.1", "localhost")) else "https"
        )
        return f"{proto}://{host}"

    def _send_bytes(
        self,
        payload: bytes,
        content_type: str,
        status: int = HTTPStatus.OK,
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(payload)

    def _send_html(
        self,
        html_text: str,
        status: int = HTTPStatus.OK,
        cache_control: str = "public, max-age=120",
    ) -> None:
        self._send_bytes(
            html_text.encode("utf-8"),
            "text/html; charset=utf-8",
            status=status,
            extra_headers={
                "Cache-Control": cache_control,
                "Content-Security-Policy": CSP_HEADER,
            },
        )

    def _send_json(self, data: Any, status: int = HTTPStatus.OK) -> None:
        body = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
        self._send_bytes(body, "application/json; charset=utf-8", status=status)

    @staticmethod
    def _parse_appointment_params(params: dict[str, list[str]]) -> tuple[int, int, str, dt.date, bool]:
        """Strictly parse time (HH:MM or legacy integer hour) and optional date (YYYY-MM-DD)."""
        raw_time = params.get("time", [None])[0]
        raw_hour = params.get("hour", [None])[0]
        if raw_time is not None:
            hh, mm, hhmm = parse_exam_time_hhmm(raw_time)
        elif raw_hour is not None:
            raw_h = raw_hour.strip()
            if not re.fullmatch(r"\d{1,2}", raw_h):
                raise ValueError(f"지원하지 않는 시각 파라미터입니다: {raw_h}")
            h_int = int(raw_h)
            if not (6 <= h_int <= 17):
                raise ValueError(f"지원하는 검진 시각 범위(06:00~17:59)를 벗어났습니다: {raw_h}")
            hh, mm, hhmm = h_int, 0, f"{h_int:02d}:00"
        else:
            hh, mm, hhmm = parse_exam_time_hhmm(None, default="09:00")

        raw_date = params.get("date", [None])[0]
        exam_date, is_explicit = parse_exam_date_iso(raw_date)
        return hh, mm, hhmm, exam_date, is_explicit

    @staticmethod
    def _parse_prep_profile(params: dict[str, list[str]]) -> str:
        raw = (params.get("prep", ["basic"])[0] or "basic").strip().lower()
        if raw not in ("basic", "colon", "meds"):
            raise ValueError(f"지원하지 않는 검진 유형(prep)입니다: {raw}")
        return raw

    @staticmethod
    def _http_status_for_diag(diag: dict[str, Any]) -> int:
        state = str(diag.get("state") or "")
        if state == "not_found":
            return HTTPStatus.NOT_FOUND
        if state == "empty":
            return HTTPStatus.OK
        if state in ("timeout", "rate_limit", "server_error", "bad_json", "network", "api_error", "no_key"):
            return HTTPStatus.SERVICE_UNAVAILABLE
        return HTTPStatus.OK

    @staticmethod
    def _find_center(audit: dict[str, Any], raw_center_slug: str) -> dict[str, Any] | None:
        norm = urllib.parse.unquote(raw_center_slug).strip().lower()
        if not norm:
            return None
        return next(
            (c for c in audit.get("centers", []) if c["slug"].lower() == norm or c["name"].lower() == norm),
            None,
        )

    def _load_region_audit(
        self,
        region_slug: str,
        override_key: str | None,
        exam_hour: int = 9,
        exam_minute: int = 0,
        exam_date: dt.date | None = None,
        exam_date_explicit: bool = False,
    ) -> tuple[dict[str, Any] | None, dict[str, Any], str]:
        safe_slug = region_slug.strip() or "seoul-gangnam"
        region_ko = REGION_NAME_MAP.get(safe_slug, safe_slug)
        raw_results, diag = self.server.client.get_regional_checkup_results(
            region_slug=safe_slug, override_key=override_key
        )
        if raw_results is None or diag.get("state") == "empty":
            return None, diag, region_ko
        audit = audit_question_responses(
            raw_results,
            region_slug=safe_slug,
            region_name_ko=region_ko,
            exam_hour=exam_hour,
            exam_minute=exam_minute,
            exam_date=exam_date,
            exam_date_explicit=exam_date_explicit,
        )
        return audit, diag, region_ko

    def _load_nationwide_audit(
        self,
        override_key: str | None,
        exam_hour: int = 9,
        exam_minute: int = 0,
    ) -> tuple[dict[str, Any] | None, dict[str, Any]]:
        region_slugs = [r["slug"] for r in FEATURED_REGIONS]
        raw_map, diag = self.server.client.get_nationwide_checkup_results(
            region_slugs=region_slugs, override_key=override_key
        )
        if not raw_map:
            return None, diag
        nw = audit_nationwide_regions(
            raw_map,
            exam_hour=exam_hour,
            exam_minute=exam_minute,
            target_week=str(diag.get("expected_week") or ""),
        )
        return nw, diag

    def do_GET(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        params = urllib.parse.parse_qs(parsed.query)
        override_key = self.headers.get("X-GenRank-Api-Key")
        base_url = self._public_base_url()

        # --- SEO & Open Graph ---
        if path == "/robots.txt":
            robots = f"User-agent: *\nAllow: /\nDisallow: /card\nSitemap: {base_url}/sitemap.xml\n"
            self._send_bytes(robots.encode("utf-8"), "text/plain; charset=utf-8")
            return

        if path == "/sitemap.xml":
            audit, diag, _ = self._load_region_audit("seoul-gangnam", override_key)
            nw_audit, _ = self._load_nationwide_audit(override_key)
            week_start = str((nw_audit or audit or {}).get("week_start") or diag.get("week_start") or "").strip()
            urls: list[str] = [f"{base_url}/", f"{base_url}/nationwide"]
            seen_u: set[str] = {f"{base_url}/", f"{base_url}/nationwide"}

            def _add_u(u: str) -> None:
                if u not in seen_u:
                    seen_u.add(u)
                    urls.append(u)

            for r in FEATURED_REGIONS:
                rs = urllib.parse.quote(r["slug"], safe="-_")
                _add_u(f"{base_url}/r/{rs}")
                _add_u(f"{base_url}/q/services-health-checkup--{rs}")
                _add_u(f"{base_url}/evidence/{rs}")
            if nw_audit:
                for m_row in nw_audit.get("model_scoreboard", []):
                    _add_u(f"{base_url}{m_row['local_url']}")
                for cu in nw_audit.get("unique_center_urls", []):
                    _add_u(f"{base_url}{cu['local_url']}")
            if audit:
                for c in audit.get("centers", [])[:12]:
                    _add_u(f"{base_url}{c['local_url']}")

            lastmod_tag = f"<lastmod>{xml_escape(week_start)}</lastmod>" if week_start else ""
            items = "".join(
                f"<url><loc>{xml_escape(u)}</loc>{lastmod_tag}<changefreq>weekly</changefreq></url>"
                for u in urls
            )
            xml = (
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                + items
                + "</urlset>"
            )
            self._send_bytes(xml.encode("utf-8"), "application/xml; charset=utf-8")
            return

        if path in ("/og/glass.png", "/og/card.png"):
            try:
                lvl = float(params.get("lvl", ["64"])[0])
                if not math.isfinite(lvl):
                    lvl = 64.0
            except ValueError:
                lvl = 64.0
            raw_head = params.get("headline", [""])[0]
            raw_center = params.get("center", [""])[0]
            if not raw_head and raw_center:
                c_hash = hashlib.sha256(raw_center.encode("utf-8")).hexdigest()[:6].upper()
                raw_head = f"CENTER {c_hash}"
            png = render_glass_og_png(
                region_code=params.get("region", ["SEOUL-GANGNAM"])[0],
                headline=raw_head or "THE LAST SIP",
                gap_line=params.get("gap", ["WATER CUTOFF CHECK"])[0],
                week_label=params.get("week", ["WEEK LIVE"])[0],
                water_level_pct=lvl,
            )
            self._send_bytes(png, "image/png", extra_headers={"Cache-Control": "public, max-age=3600"})
            return

        # --- Multi-Event RFC 5545 .ics Calendar ---
        if path == "/calendar/last-sip.ics":
            region_slug = params.get("region", ["seoul-gangnam"])[0]
            center_slug = params.get("center", [""])[0]
            try:
                hh, mm, _, exam_date, is_explicit = self._parse_appointment_params(params)
                prep_profile = self._parse_prep_profile(params)
            except ValueError as exc:
                self._send_bytes(
                    str(exc).encode("utf-8"),
                    "text/plain; charset=utf-8",
                    status=HTTPStatus.BAD_REQUEST,
                    extra_headers={"Cache-Control": "private, no-store"},
                )
                return

            audit, diag, region_ko = self._load_region_audit(
                region_slug,
                override_key,
                exam_hour=hh,
                exam_minute=mm,
                exam_date=exam_date,
                exam_date_explicit=is_explicit,
            )
            if audit is None:
                st = self._http_status_for_diag(diag)
                if st == HTTPStatus.OK:
                    st = HTTPStatus.NOT_FOUND
                self._send_bytes(
                    f"GenRank 데이터를 불러오지 못해 캘린더를 생성할 수 없습니다. ({diag.get('error_message') or '잠시 후 다시 시도해 주세요.'})".encode("utf-8"),
                    "text/plain; charset=utf-8",
                    status=st,
                    extra_headers={"Cache-Control": "private, no-store"},
                )
                return

            norm = urllib.parse.unquote(center_slug).strip().lower()
            if norm:
                center = next(
                    (c for c in audit["centers"] if c["slug"].lower() == norm or c["name"].lower() == norm),
                    None,
                )
                if center is None:
                    self._send_bytes(
                        "요청한 검진센터가 이번 주 지역 추천 목록에 없어 다른 병원 일정으로 대체하지 않습니다.".encode("utf-8"),
                        "text/plain; charset=utf-8",
                        status=HTTPStatus.NOT_FOUND,
                        extra_headers={"Cache-Control": "private, no-store"},
                    )
                    return
            else:
                center = audit.get("default_center")
                if center is None:
                    self._send_bytes(
                        "선택 가능한 검진센터 데이터가 없습니다.".encode("utf-8"),
                        "text/plain; charset=utf-8",
                        status=HTTPStatus.NOT_FOUND,
                        extra_headers={"Cache-Control": "private, no-store"},
                    )
                    return

            tm = center.get("timing") if (center.get("has_numeric_cutoff") and prep_profile != "colon") else None
            include_stages = params.get("stages", ["0"])[0].strip().lower() in ("1", "true", "yes")
            ics_text = build_last_sip_ics(
                center_name=center["name"],
                region_name_ko=region_ko,
                exam_date=exam_date,
                exam_hour=hh,
                exam_minute=mm,
                dinner_axis_min=tm["dinner_axis_min"] if tm else None,
                water_axis_min=tm["water_axis_min"] if tm else None,
                official_url=center["official_url"] if center.get("official_url") else "",
                genrank_url=center["genrank_url"],
                week_start=audit.get("week_start", ""),
                include_prep_stages=include_stages,
                prep_profile=prep_profile,
            )
            self._send_bytes(
                ics_text.encode("utf-8"),
                "text/calendar; charset=utf-8",
                extra_headers={
                    "Content-Disposition": 'attachment; filename="last-sip-checkup-prep.ics"',
                    "Cache-Control": "private, no-store",
                },
            )
            return

        # --- JSON Health & Evidence APIs ---
        if path == "/api/health":
            self._send_json(
                {
                    "status": "ok",
                    "service": "last-sip-genrank",
                    "auth_configured": bool(self.server.client.resolve_api_key(override_key)),
                    "base_url": self.server.client.config.get("base_url"),
                    "week_refresh_count": len(self.server.client.get_week_refresh_history(override_key)),
                }
            )
            return

        parts = [urllib.parse.unquote(p) for p in path.strip("/").split("/") if p]

        if path == "/api/nationwide":
            nw_audit, nw_diag = self._load_nationwide_audit(override_key)
            if nw_audit is None:
                self._send_json({"ok": False, "diag": nw_diag}, status=self._http_status_for_diag(nw_diag))
                return
            self._send_json({"ok": True, "diag": nw_diag, "nationwide": nw_audit})
            return

        if len(parts) == 3 and parts[0] == "api" and parts[1] == "evidence":
            if not _VALID_REGION_SLUG_RE.fullmatch(parts[2]):
                self._send_json({"ok": False, "error": "Invalid region slug"}, status=HTTPStatus.NOT_FOUND)
                return
            audit, diag, _ = self._load_region_audit(parts[2], override_key)
            if audit is None:
                st = self._http_status_for_diag(diag)
                self._send_json({"ok": False, "diag": diag}, status=st)
                return
            self._send_json({"ok": True, "diag": diag, "audit": audit})
            return

        # --- 100% SSR HTML Pages ---
        if path in ("/", ""):
            try:
                hh, mm, _, exam_date, is_explicit = self._parse_appointment_params(params)
                prep_profile = self._parse_prep_profile(params)
            except ValueError as exc:
                self._send_html(
                    render_error_page(
                        base_url=base_url,
                        region_slug="seoul-gangnam",
                        heading="잘못된 예약 시각 또는 날짜 형식입니다",
                        message=str(exc),
                    ),
                    status=HTTPStatus.BAD_REQUEST,
                    cache_control="private, no-store",
                )
                return
            audit, diag, region_ko = self._load_region_audit(
                "seoul-gangnam",
                override_key,
                exam_hour=hh,
                exam_minute=mm,
                exam_date=exam_date,
                exam_date_explicit=is_explicit,
            )
            req_center = params.get("center", [""])[0]
            if audit is not None and req_center.strip() and self._find_center(audit, req_center) is None:
                self._send_html(
                    render_error_page(
                        base_url=base_url,
                        region_slug="seoul-gangnam",
                        heading="요청한 검진센터를 이번 주 목록에서 찾지 못했습니다",
                        message="다른 병원 시간표나 캘린더로 자동 대체하지 않습니다. 아래 지역 목록에서 예약 병원을 다시 선택해 주세요.",
                        diag=diag,
                    ),
                    status=HTTPStatus.NOT_FOUND,
                    cache_control="no-store",
                )
                return
            nw_audit, nw_diag = (
                self._load_nationwide_audit(override_key, exam_hour=hh, exam_minute=mm)
                if audit is not None
                else (None, {})
            )
            html_out = render_region_or_home_page(
                base_url=base_url,
                audit=audit,
                diag=diag,
                region_slug="seoul-gangnam",
                region_name_ko=region_ko,
                selected_center_slug=req_center,
                is_home=True,
                nationwide=nw_audit,
                nationwide_diag=nw_diag,
                prep_profile=prep_profile,
            )
            st = HTTPStatus.OK if audit is not None else self._http_status_for_diag(diag)
            self._send_html(html_out, status=st, cache_control="public, max-age=120" if st == HTTPStatus.OK else "no-store")
            return

        # /nationwide — Full 16-Region × 6-AI-Model Live Empirical Discovery Page
        if path == "/nationwide":
            nw_audit, nw_diag = self._load_nationwide_audit(override_key)
            if nw_audit is None:
                self._send_html(
                    render_error_page(
                        base_url=base_url,
                        region_slug="seoul-gangnam",
                        heading="전국 집계를 불러오지 못했습니다",
                        message=str(nw_diag.get("error_message") or "잠시 후 다시 시도해 주세요."),
                        diag=nw_diag,
                    ),
                    status=self._http_status_for_diag(nw_diag),
                    cache_control="no-store",
                )
                return
            self._send_html(render_nationwide_page(base_url=base_url, nationwide=nw_audit, diag=nw_diag))
            return

        # /m/{model_slug} — Dedicated Per-AI-Model Nationwide Audit Page
        if len(parts) == 2 and parts[0] == "m":
            if not _VALID_REGION_SLUG_RE.fullmatch(parts[1]):
                self._send_html(
                    render_error_page(
                        base_url=base_url,
                        region_slug="seoul-gangnam",
                        heading="유효하지 않은 AI 모델 경로입니다",
                        message="전국 AI 모델 비교 목록에서 원하는 모델을 선택해 주세요.",
                    ),
                    status=HTTPStatus.NOT_FOUND,
                    cache_control="no-store",
                )
                return
            nw_audit, nw_diag = self._load_nationwide_audit(override_key)
            if nw_audit is None:
                self._send_html(
                    render_error_page(
                        base_url=base_url,
                        region_slug="seoul-gangnam",
                        heading="AI 모델 집계를 불러오지 못했습니다",
                        message=str(nw_diag.get("error_message") or "잠시 후 다시 시도해 주세요."),
                        diag=nw_diag,
                    ),
                    status=self._http_status_for_diag(nw_diag),
                    cache_control="no-store",
                )
                return
            html_out = render_model_audit_page(
                base_url=base_url, nationwide=nw_audit, diag=nw_diag, model_slug=parts[1]
            )
            if html_out is None:
                self._send_html(
                    render_error_page(
                        base_url=base_url,
                        region_slug="seoul-gangnam",
                        heading="요청한 AI 모델을 이번 주 측정 목록에서 찾지 못했습니다",
                        message="전국 집계 페이지에서 확인 가능한 AI 모델을 선택해 주세요.",
                        diag=nw_diag,
                    ),
                    status=HTTPStatus.NOT_FOUND,
                    cache_control="no-store",
                )
                return
            self._send_html(html_out)
            return

        # /r/{region_slug}
        if len(parts) == 2 and parts[0] == "r":
            if not _VALID_REGION_SLUG_RE.fullmatch(parts[1]):
                self._send_html(
                    render_error_page(
                        base_url=base_url,
                        region_slug="seoul-gangnam",
                        heading="지원하지 않는 지역 경로입니다",
                        message="올바른 지역 코드를 선택해 주세요.",
                    ),
                    status=HTTPStatus.NOT_FOUND,
                    cache_control="no-store",
                )
                return
            try:
                hh, mm, _, exam_date, is_explicit = self._parse_appointment_params(params)
                prep_profile = self._parse_prep_profile(params)
            except ValueError as exc:
                self._send_html(
                    render_error_page(
                        base_url=base_url,
                        region_slug=parts[1],
                        heading="잘못된 예약 시각 또는 날짜 형식입니다",
                        message=str(exc),
                    ),
                    status=HTTPStatus.BAD_REQUEST,
                    cache_control="private, no-store",
                )
                return
            audit, diag, region_ko = self._load_region_audit(
                parts[1],
                override_key,
                exam_hour=hh,
                exam_minute=mm,
                exam_date=exam_date,
                exam_date_explicit=is_explicit,
            )
            req_center = params.get("center", [""])[0]
            if audit is not None and req_center.strip() and self._find_center(audit, req_center) is None:
                self._send_html(
                    render_error_page(
                        base_url=base_url,
                        region_slug=parts[1],
                        heading="요청한 검진센터를 이번 주 목록에서 찾지 못했습니다",
                        message="다른 병원 시간표나 캘린더로 자동 대체하지 않습니다. 아래 지역 목록에서 예약 병원을 다시 선택해 주세요.",
                        diag=diag,
                    ),
                    status=HTTPStatus.NOT_FOUND,
                    cache_control="no-store",
                )
                return
            html_out = render_region_or_home_page(
                base_url=base_url,
                audit=audit,
                diag=diag,
                region_slug=parts[1],
                region_name_ko=region_ko,
                selected_center_slug=req_center,
                is_home=False,
                prep_profile=prep_profile,
            )
            st = HTTPStatus.OK if audit is not None else self._http_status_for_diag(diag)
            self._send_html(html_out, status=st, cache_control="public, max-age=120" if st == HTTPStatus.OK else "no-store")
            return

        # /e/{region_slug}/{center_slug}
        if len(parts) == 3 and parts[0] == "e":
            try:
                hh, mm, _, exam_date, is_explicit = self._parse_appointment_params(params)
                prep_profile = self._parse_prep_profile(params)
            except ValueError as exc:
                self._send_html(
                    render_error_page(
                        base_url=base_url,
                        region_slug=parts[1],
                        heading="잘못된 예약 시각 또는 날짜 형식입니다",
                        message=str(exc),
                    ),
                    status=HTTPStatus.BAD_REQUEST,
                    cache_control="private, no-store",
                )
                return
            audit, diag, region_ko = self._load_region_audit(
                parts[1],
                override_key,
                exam_hour=hh,
                exam_minute=mm,
                exam_date=exam_date,
                exam_date_explicit=is_explicit,
            )
            if audit is None:
                html_out = render_region_or_home_page(
                    base_url=base_url, audit=None, diag=diag, region_slug=parts[1], region_name_ko=region_ko, is_home=False
                )
                st = self._http_status_for_diag(diag)
                self._send_html(html_out, status=st if st != HTTPStatus.OK else HTTPStatus.NOT_FOUND, cache_control="no-store")
                return
            html_out = render_center_detail_page(
                base_url=base_url, audit=audit, diag=diag, center_slug=parts[2], prep_profile=prep_profile
            )
            if html_out is None:
                self._send_html(
                    render_error_page(
                        base_url=base_url,
                        region_slug=parts[1],
                        heading="요청한 검진센터를 이번 주 목록에서 찾지 못했습니다",
                        message="다른 병원 시간표로 자동 대체하지 않습니다. 아래 지역 목록에서 예약 병원을 다시 선택하거나 병원 공식 안내문을 확인해 주세요.",
                        diag=diag,
                    ),
                    status=HTTPStatus.NOT_FOUND,
                    cache_control="no-store",
                )
                return
            self._send_html(html_out)
            return

        # /q/{question_slug} — strictly require services-health-checkup--{valid_region}
        if len(parts) == 2 and parts[0] == "q":
            q_slug = parts[1]
            if not q_slug.startswith("services-health-checkup--"):
                self._send_html(
                    render_error_page(
                        base_url=base_url,
                        region_slug="seoul-gangnam",
                        heading="존재하지 않는 질문 페이지입니다",
                        message="건강검진 지역 질문(services-health-checkup--지역코드)만 지원합니다.",
                    ),
                    status=HTTPStatus.NOT_FOUND,
                    cache_control="no-store",
                )
                return
            region_slug = q_slug.split("--", 1)[1]
            if not _VALID_REGION_SLUG_RE.fullmatch(region_slug):
                self._send_html(
                    render_error_page(
                        base_url=base_url,
                        region_slug="seoul-gangnam",
                        heading="유효하지 않은 지역 질문입니다",
                        message="지역 목록에서 원하는 지역을 선택해 주세요.",
                    ),
                    status=HTTPStatus.NOT_FOUND,
                    cache_control="no-store",
                )
                return
            audit, diag, region_ko = self._load_region_audit(region_slug, override_key)
            if audit is None:
                html_out = render_region_or_home_page(
                    base_url=base_url, audit=None, diag=diag, region_slug=region_slug, region_name_ko=region_ko, is_home=False
                )
                self._send_html(html_out, status=self._http_status_for_diag(diag), cache_control="no-store")
                return
            self._send_html(render_question_audit_page(base_url=base_url, audit=audit, diag=diag))
            return

        # /evidence/{region_slug}
        if len(parts) == 2 and parts[0] == "evidence":
            if not _VALID_REGION_SLUG_RE.fullmatch(parts[1]):
                self._send_html(
                    render_error_page(
                        base_url=base_url,
                        region_slug="seoul-gangnam",
                        heading="유효하지 않은 지역 경로입니다",
                        message="올바른 지역 코드를 선택해 주세요.",
                    ),
                    status=HTTPStatus.NOT_FOUND,
                    cache_control="no-store",
                )
                return
            audit, diag, region_ko = self._load_region_audit(parts[1], override_key)
            if audit is None:
                html_out = render_region_or_home_page(
                    base_url=base_url, audit=None, diag=diag, region_slug=parts[1], region_name_ko=region_ko, is_home=False
                )
                self._send_html(html_out, status=self._http_status_for_diag(diag), cache_control="no-store")
                return
            self._send_html(render_evidence_page(base_url=base_url, audit=audit, diag=diag))
            return

        # /card (Link-accessible share card — strictly noindex + private, no-store, NEVER swaps missing center!)
        if path == "/card":
            region_slug = params.get("region", ["seoul-gangnam"])[0]
            center_slug = params.get("center", [""])[0]
            try:
                hh, mm, _, exam_date, is_explicit = self._parse_appointment_params(params)
                prep_profile = self._parse_prep_profile(params)
            except ValueError as exc:
                self._send_html(
                    render_error_page(
                        base_url=base_url,
                        region_slug=region_slug,
                        heading="잘못된 예약 시각 또는 날짜 형식입니다",
                        message=str(exc),
                    ),
                    status=HTTPStatus.BAD_REQUEST,
                    cache_control="private, no-store",
                )
                return
            audit, diag, region_ko = self._load_region_audit(
                region_slug,
                override_key,
                exam_hour=hh,
                exam_minute=mm,
                exam_date=exam_date,
                exam_date_explicit=is_explicit,
            )
            if audit is None:
                html_out = render_region_or_home_page(
                    base_url=base_url, audit=None, diag=diag, region_slug=region_slug, region_name_ko=region_ko, is_home=False
                )
                st = self._http_status_for_diag(diag)
                self._send_html(html_out, status=st if st != HTTPStatus.OK else HTTPStatus.NOT_FOUND, cache_control="private, no-store")
                return
            html_out = render_personal_share_card(
                base_url=base_url, audit=audit, diag=diag, center_slug=center_slug, prep_profile=prep_profile
            )
            if html_out is None:
                self._send_html(
                    render_error_page(
                        base_url=base_url,
                        region_slug=region_slug,
                        heading="공유된 검진센터 링크가 만료되었거나 목록에 없습니다",
                        message="다른 병원 시간표로 자동 대체하지 않습니다. 아래 지역 목록에서 예약 병원을 다시 선택해 새 링크를 만들어 주세요.",
                        diag=diag,
                    ),
                    status=HTTPStatus.NOT_FOUND,
                    cache_control="private, no-store",
                )
                return
            self._send_html(html_out, cache_control="private, no-store")
            return

        # --- Static Files ---
        rel = path.lstrip("/")
        if rel.startswith("static/"):
            rel = rel[len("static/"):]
        candidate = (STATIC_DIR / rel).resolve()
        try:
            candidate.relative_to(STATIC_DIR.resolve())
        except ValueError:
            self._send_json({"error": "Forbidden path"}, status=HTTPStatus.FORBIDDEN)
            return

        if candidate.is_file():
            ctype, _ = mimetypes.guess_type(str(candidate))
            if not ctype:
                ctype = "application/octet-stream"
            if ctype.startswith(("text/", "application/javascript", "application/json")):
                ctype = f"{ctype}; charset=utf-8"
            self._send_bytes(candidate.read_bytes(), ctype, extra_headers={"Cache-Control": "public, max-age=3600"})
        else:
            self._send_html(
                render_error_page(
                    base_url=base_url,
                    region_slug="seoul-gangnam",
                    heading="페이지를 찾을 수 없습니다",
                    message="요청한 주소가 존재하지 않습니다. 첫 화면으로 이동해 주세요.",
                ),
                status=HTTPStatus.NOT_FOUND,
                cache_control="no-store",
            )


def run_server(host: str | None = None, port: int | None = None) -> None:
    bind_host = host or os.environ.get("GENRANK_RADAR_HOST", "127.0.0.1")
    bind_port = port or int(os.environ.get("PORT", os.environ.get("GENRANK_RADAR_PORT", "8787")))
    httpd = GenRankRadarServer((bind_host, bind_port), client=GenRankClient())
    print(f"마지막 한 모금 (GenRank API v2 SSR) listening on http://{bind_host}:{bind_port}", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


if __name__ == "__main__":
    run_server()
