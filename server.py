"""살까 말까 (GenRank Radar v2) — Zero-dependency SSR HTTP server & GenRank API v2 proxy.

Run locally with one command:
    python server.py

Optional environment variables:
    GENRANK_API_KEY       Live GenRank.com API v2 key (never hardcoded)
    GENRANK_RADAR_HOST    Bind host (default: 127.0.0.1)
    GENRANK_RADAR_PORT    Bind port (default: 8787)
    PUBLIC_BASE_URL       Public base URL for canonical/OG/sitemap links
"""

from __future__ import annotations

import json
import mimetypes
import os
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from api.analytics import (
    analyze_category,
    export_brand_benchmark_csv,
    export_brand_benchmark_markdown,
)
from api.consumer_engine import (
    build_cooling_off_ics,
    genrank_category_url,
)
from api.genrank_client import GenRankClient
from api.og_png import render_og_card_png
from api.ssr_pages import (
    EDITORIAL_CSS,
    render_brand_page,
    render_main_or_category_page,
    render_question_page,
    render_vs_share_page,
)


APP_ROOT = Path(__file__).resolve().parent
STATIC_DIR = APP_ROOT / "static"
DATA_DIR = APP_ROOT / "data"


class GenRankRadarServer(ThreadingHTTPServer):
    """Threading HTTP server holding a shared week-aware GenRankClient instance."""

    def __init__(
        self,
        server_address: tuple[str, int],
        client: GenRankClient | None = None,
    ) -> None:
        self.client = client or GenRankClient()
        super().__init__(server_address, GenRankRadarHandler)


class GenRankRadarHandler(BaseHTTPRequestHandler):
    """Serves 100% SSR consumer pages, .ics calendars, PNG OG cards, SEO endpoints, and JSON APIs."""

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
        proto = self.headers.get("X-Forwarded-Proto") or ("http" if host.startswith(("127.0.0.1", "localhost")) else "https")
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
            for key, val in extra_headers.items():
                self.send_header(key, val)
        self.end_headers()
        self.wfile.write(payload)

    def _send_html(self, html_text: str, status: int = HTTPStatus.OK) -> None:
        self._send_bytes(
            html_text.encode("utf-8"),
            "text/html; charset=utf-8",
            status=status,
            extra_headers={"Cache-Control": "public, max-age=120"},
        )

    def _send_json(self, data: Any, status: int = HTTPStatus.OK) -> None:
        body = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
        self._send_bytes(body, "application/json; charset=utf-8", status=status)

    def _read_json_body(self) -> dict[str, Any]:
        length_raw = self.headers.get("Content-Length", "0")
        try:
            length = min(int(length_raw), 65_536)
        except ValueError:
            length = 0
        if length <= 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8", errors="replace")
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}

    def _resolve_category(
        self, dataset: dict[str, Any], category_id: str | None
    ) -> dict[str, Any] | None:
        categories = dataset.get("categories", [])
        if not categories:
            return None
        if not category_id:
            # Prefer first populated category (brands present)
            populated = next((c for c in categories if c.get("brands")), None)
            return populated or categories[0]
        for cat in categories:
            if cat.get("id") == category_id:
                return cat
        return None

    @staticmethod
    def _parse_int(raw: str | None, default: int, lo: int, hi: int) -> int:
        try:
            val = int(str(raw or default).replace(",", "").strip())
            return max(lo, min(hi, val))
        except ValueError:
            return default

    def _load_category_context(
        self,
        category_id: str | None,
        override_key: str | None,
        prefer_live: bool | None = None,
        language: str | None = None,
    ) -> tuple[dict[str, Any], dict[str, Any] | None, dict[str, Any] | None, dict[str, Any]]:
        dataset, diag = self.server.client.get_dataset(
            prefer_live=prefer_live,
            override_key=override_key,
            category_id=category_id,
            language=language,
        )
        cat = self._resolve_category(dataset, category_id)
        if cat is None:
            return dataset, None, None, diag
        analysis = analyze_category(cat, dataset["meta"]["platforms"])
        return dataset, cat, analysis, diag

    def do_GET(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        params = urllib.parse.parse_qs(parsed.query)
        override_key = self.headers.get("X-GenRank-Api-Key")
        base_url = self._public_base_url()

        # --- SEO & Open Graph Assets ---
        if path == "/robots.txt":
            robots = f"User-agent: *\nAllow: /\nSitemap: {base_url}/sitemap.xml\n"
            self._send_bytes(robots.encode("utf-8"), "text/plain; charset=utf-8")
            return

        if path == "/sitemap.xml":
            dataset, cat, analysis, _ = self._load_category_context(None, override_key)
            week_start = str(dataset.get("meta", {}).get("week_start") or "2026-12-27")
            urls: list[str] = [f"{base_url}/"]
            for c in dataset.get("categories", [])[:25]:
                urls.append(f"{base_url}/c/{urllib.parse.quote(str(c['id']), safe='-_')}")
            if cat and analysis:
                cid = urllib.parse.quote(str(cat["id"]), safe="-_")
                for d in analysis.get("divergences", [])[:15]:
                    sl = urllib.parse.quote(str(d.get("domain") or d["brand_id"]), safe="-_")
                    urls.append(f"{base_url}/e/{cid}/{sl}")
                for q in cat.get("questions", [])[:12]:
                    qs = urllib.parse.quote(str(q.get("slug", "")), safe="-_")
                    if qs:
                        urls.append(f"{base_url}/q/{cid}/{qs}")
            xml_items = "".join(
                f"<url><loc>{u}</loc><lastmod>{week_start}</lastmod><changefreq>weekly</changefreq></url>"
                for u in urls
            )
            xml_body = (
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                + xml_items
                + "</urlset>"
            )
            self._send_bytes(xml_body.encode("utf-8"), "application/xml; charset=utf-8")
            return

        if path == "/og/card.png":
            try:
                bar_a = float(params.get("a", ["16.4"])[0])
            except ValueError:
                bar_a = 16.4
            try:
                bar_b = float(params.get("b", ["8.4"])[0])
            except ValueError:
                bar_b = 8.4
            png_bytes = render_og_card_png(
                label=params.get("label", ["BLIND BUY CHECK"])[0],
                headline=params.get("headline", ["SALKKA-MALKKA"])[0],
                metric_line=params.get("metric", ["GENRANK.COM LIVE DATA"])[0],
                week_label=params.get("week", ["WEEK LIVE"])[0],
                bar_a_pct=bar_a,
                bar_b_pct=bar_b,
            )
            self._send_bytes(
                png_bytes,
                "image/png",
                extra_headers={"Cache-Control": "public, max-age=3600"},
            )
            return

        if path == "/calendar/cooling-off.ics":
            cat_id = params.get("category", [None])[0]
            brand_a_slug = params.get("brand_a", [""])[0]
            brand_b_slug = params.get("brand_b", [""])[0]
            price_krw = self._parse_int(params.get("price", ["89000"])[0], 89000, 1000, 50_000_000)
            dataset, cat, analysis, _ = self._load_category_context(cat_id, override_key)
            week_start = str(params.get("week", [dataset.get("meta", {}).get("week_start", "")])[0])
            cat_name = cat.get("name_ko", "쇼핑") if cat else "쇼핑"
            eff_cat_id = cat.get("id", cat_id or "products-fashion") if cat else (cat_id or "products-fashion")

            def _name_for(sl: str, fallback: str) -> str:
                if analysis:
                    low = urllib.parse.unquote(sl).strip().lower()
                    for d in analysis.get("divergences", []):
                        if str(d.get("domain", "")).lower() == low or str(d.get("brand_id", "")).lower() == low:
                            return str(d["brand_name"])
                return urllib.parse.unquote(sl) or fallback

            name_a = _name_for(brand_a_slug, "후보 A")
            name_b = _name_for(brand_b_slug, "후보 B")
            share_url = f"{base_url}/vs/{urllib.parse.quote(eff_cat_id, safe='-_')}/{urllib.parse.quote(brand_a_slug or 'a', safe='-_')}/{urllib.parse.quote(brand_b_slug or 'b', safe='-_')}?price={price_krw}"
            ics_text = build_cooling_off_ics(
                brand_a_name=name_a,
                brand_b_name=name_b,
                category_name=cat_name,
                price_krw=price_krw,
                share_url=share_url,
                genrank_url=genrank_category_url(eff_cat_id, week_start),
                week_start=week_start,
            )
            self._send_bytes(
                ics_text.encode("utf-8"),
                "text/calendar; charset=utf-8",
                extra_headers={
                    "Content-Disposition": 'attachment; filename="salkka-malkka-7day-recheck.ics"'
                },
            )
            return

        # --- JSON & Export APIs (100% preserved + week-aware cache diagnostics) ---
        if path == "/api/health":
            self._send_json(
                {
                    "status": "ok",
                    "service": "salkka-malkka-genrank",
                    "auth_configured": bool(self.server.client.resolve_api_key(override_key)),
                    "base_url": self.server.client.config.get("base_url"),
                    "week_refreshes": self.server.client._week_refreshes,
                }
            )
            return

        if path == "/api/schema":
            self._send_json(
                {
                    "config": self.server.client.config,
                    "auth_configured": bool(self.server.client.resolve_api_key(override_key)),
                }
            )
            return

        if path == "/api/overview":
            live_param = params.get("live", [None])[0]
            prefer_live = None if live_param is None else (live_param == "1")
            category_id = params.get("category", [None])[0]
            language = params.get("language", [None])[0]
            dataset, cat, analysis, diag = self._load_category_context(
                category_id, override_key, prefer_live=prefer_live, language=language
            )
            if cat is None or analysis is None:
                self._send_json({"error": f"Category not found: {category_id}"}, status=HTTPStatus.NOT_FOUND)
                return
            cat_summaries = [
                {
                    "id": c["id"],
                    "region": c["region"],
                    "name_ko": c["name_ko"],
                    "name_en": c["name_en"],
                    "prompt_count": c["prompt_count"],
                    "brand_count": len(c.get("brands", [])) or int(c.get("brand_count_hint", 0)),
                }
                for c in dataset.get("categories", [])
            ]
            self._send_json(
                {
                    "meta": dataset["meta"],
                    "connection": diag,
                    "categories": cat_summaries,
                    "active_category": analysis,
                }
            )
            return

        if path == "/api/export":
            category_id = params.get("category", [None])[0]
            brand_id = params.get("brand", [None])[0]
            fmt = params.get("format", ["md"])[0].lower()
            live_param = params.get("live", [None])[0]
            prefer_live = None if live_param is None else (live_param == "1")
            dataset, cat, analysis, _ = self._load_category_context(
                category_id, override_key, prefer_live=prefer_live
            )
            if cat is None or analysis is None or not brand_id:
                self._send_json(
                    {"error": "Both valid category and brand query parameters are required."},
                    status=HTTPStatus.BAD_REQUEST,
                )
                return
            try:
                if fmt == "csv":
                    csv_text = export_brand_benchmark_csv(dataset["meta"], analysis, brand_id)
                    self._send_bytes(
                        csv_text.encode("utf-8"),
                        "text/csv; charset=utf-8",
                        extra_headers={"Content-Disposition": f'attachment; filename="genrank-{brand_id}.csv"'},
                    )
                else:
                    md_text = export_brand_benchmark_markdown(dataset["meta"], analysis, brand_id)
                    self._send_bytes(
                        md_text.encode("utf-8"),
                        "text/markdown; charset=utf-8",
                        extra_headers={"Content-Disposition": f'attachment; filename="genrank-{brand_id}.md"'},
                    )
            except KeyError as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.NOT_FOUND)
            return

        if path == "/data/demo_snapshot.json":
            self._serve_file(DATA_DIR / "demo_snapshot.json")
            return

        # --- 100% SSR HTML Pages (Dedicated URLs for Home, Category, Brand, Question, VS Share) ---
        if path in ("/", ""):
            dataset, cat, analysis, diag = self._load_category_context(None, override_key)
            if cat is None or analysis is None:
                self._send_html("<h1>데이터를 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.</h1>", status=HTTPStatus.SERVICE_UNAVAILABLE)
                return
            html_out = render_main_or_category_page(
                base_url=base_url,
                dataset=dataset,
                analysis=analysis,
                diag=diag,
                selected_a=params.get("a", [""])[0],
                selected_b=params.get("b", [""])[0],
                price_krw=self._parse_int(params.get("price", ["89000"])[0], 89000, 1000, 50_000_000),
                months=self._parse_int(params.get("months", ["12"])[0], 12, 1, 120),
                goal=params.get("goal", ["value"])[0],
                is_home=True,
            )
            self._send_html(html_out)
            return

        parts = [urllib.parse.unquote(p) for p in path.strip("/").split("/") if p]

        # /c/{category_key}
        if len(parts) == 2 and parts[0] == "c":
            cat_key = parts[1]
            dataset, cat, analysis, diag = self._load_category_context(cat_key, override_key)
            if cat is None or analysis is None:
                self._send_html("<h1>요청하신 카테고리를 찾지 못했습니다. <a href='/'>첫 화면으로 이동</a></h1>", status=HTTPStatus.NOT_FOUND)
                return
            html_out = render_main_or_category_page(
                base_url=base_url,
                dataset=dataset,
                analysis=analysis,
                diag=diag,
                selected_a=params.get("a", [""])[0],
                selected_b=params.get("b", [""])[0],
                price_krw=self._parse_int(params.get("price", ["89000"])[0], 89000, 1000, 50_000_000),
                months=self._parse_int(params.get("months", ["12"])[0], 12, 1, 120),
                goal=params.get("goal", ["value"])[0],
                is_home=False,
            )
            self._send_html(html_out)
            return

        # /e/{category_key}/{brand_slug}
        if len(parts) == 3 and parts[0] == "e":
            cat_key, brand_slug = parts[1], parts[2]
            dataset, cat, analysis, diag = self._load_category_context(cat_key, override_key)
            if cat is None or analysis is None:
                self._send_html("<h1>요청하신 카테고리를 찾지 못했습니다. <a href='/'>첫 화면으로 이동</a></h1>", status=HTTPStatus.NOT_FOUND)
                return
            html_out = render_brand_page(
                base_url=base_url,
                dataset=dataset,
                analysis=analysis,
                diag=diag,
                brand_slug=brand_slug,
            )
            if html_out is None:
                self._send_html(f"<h1>브랜드를 찾지 못했습니다. <a href='/c/{urllib.parse.quote(cat_key, safe='-_')}'>분야로 돌아가기</a></h1>", status=HTTPStatus.NOT_FOUND)
                return
            self._send_html(html_out)
            return

        # /q/{category_key}/{question_slug}
        if len(parts) == 3 and parts[0] == "q":
            cat_key, q_slug = parts[1], parts[2]
            dataset, cat, analysis, diag = self._load_category_context(cat_key, override_key)
            if cat is None or analysis is None:
                self._send_html("<h1>요청하신 카테고리를 찾지 못했습니다. <a href='/'>첫 화면으로 이동</a></h1>", status=HTTPStatus.NOT_FOUND)
                return
            q_res = self.server.client.load_question_results(q_slug, override_key=override_key)
            html_out = render_question_page(
                base_url=base_url,
                dataset=dataset,
                analysis=analysis,
                diag=diag,
                question_slug=q_slug,
                q_results=q_res,
            )
            self._send_html(html_out)
            return

        # /vs/{category_key}/{slug_a}/{slug_b}
        if len(parts) == 4 and parts[0] == "vs":
            cat_key, slug_a, slug_b = parts[1], parts[2], parts[3]
            dataset, cat, analysis, diag = self._load_category_context(cat_key, override_key)
            if cat is None or analysis is None:
                self._send_html("<h1>요청하신 비교 페이지를 찾지 못했습니다. <a href='/'>첫 화면으로 이동</a></h1>", status=HTTPStatus.NOT_FOUND)
                return
            html_out = render_vs_share_page(
                base_url=base_url,
                dataset=dataset,
                analysis=analysis,
                diag=diag,
                slug_a=slug_a,
                slug_b=slug_b,
                price_krw=self._parse_int(params.get("price", ["89000"])[0], 89000, 1000, 50_000_000),
                months=self._parse_int(params.get("months", ["12"])[0], 12, 1, 120),
                goal=params.get("goal", ["value"])[0],
            )
            self._send_html(html_out)
            return

        # Static assets (/static/styles.css, /static/app.js)
        if path == "/static/styles.css":
            self._send_bytes(
                EDITORIAL_CSS.encode("utf-8"),
                "text/css; charset=utf-8",
                extra_headers={"Cache-Control": "public, max-age=3600"},
            )
            return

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
            self._serve_file(candidate)
        else:
            self._send_html("<h1>페이지를 찾을 수 없습니다. <a href='/'>살까 말까 첫 화면으로 돌아가기</a></h1>", status=HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path != "/api/connection-test":
            self._send_json({"error": "Not found"}, status=HTTPStatus.NOT_FOUND)
            return

        body = self._read_json_body()
        override_key = self.headers.get("X-GenRank-Api-Key") or body.get("api_key")
        endpoint_key = str(body.get("endpoint_key", "categories"))
        override_base_url = body.get("base_url")
        override_path = body.get("path")
        query = body.get("query") if isinstance(body.get("query"), dict) else None

        result = self.server.client.probe_live_endpoint(
            endpoint_key=endpoint_key,
            override_key=override_key,
            override_base_url=override_base_url,
            override_path=override_path,
            query=query,
        )
        self._send_json(result)

    def _serve_file(self, file_path: Path) -> None:
        ctype, _ = mimetypes.guess_type(str(file_path))
        if not ctype:
            ctype = "application/octet-stream"
        if ctype.startswith(("text/", "application/javascript", "application/json")):
            ctype = f"{ctype}; charset=utf-8"
        self._send_bytes(file_path.read_bytes(), ctype)


def run_server(host: str | None = None, port: int | None = None) -> None:
    bind_host = host or os.environ.get("GENRANK_RADAR_HOST", "127.0.0.1")
    bind_port = port or int(
        os.environ.get("PORT", os.environ.get("GENRANK_RADAR_PORT", "8787"))
    )
    client = GenRankClient()
    httpd = GenRankRadarServer((bind_host, bind_port), client=client)
    print(f"살까 말까 (GenRank API v2 SSR) listening on http://{bind_host}:{bind_port}", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


if __name__ == "__main__":
    run_server()
