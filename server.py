"""GenRank Radar — Zero-dependency Python HTTP server & API proxy.

Run locally with one command:
    python server.py

Optional environment variables:
    GENRANK_API_KEY       Live GenRank.com API v2 key (never hardcoded)
    GENRANK_RADAR_HOST    Bind host (default: 127.0.0.1)
    GENRANK_RADAR_PORT    Bind port (default: 8787)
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
from api.genrank_client import GenRankClient


APP_ROOT = Path(__file__).resolve().parent
STATIC_DIR = APP_ROOT / "static"
DATA_DIR = APP_ROOT / "data"


class GenRankRadarServer(ThreadingHTTPServer):
    """Threading HTTP server holding a shared GenRankClient instance."""

    def __init__(
        self,
        server_address: tuple[str, int],
        client: GenRankClient | None = None,
    ) -> None:
        self.client = client or GenRankClient()
        super().__init__(server_address, GenRankRadarHandler)


class GenRankRadarHandler(BaseHTTPRequestHandler):
    """Serves the ATELIER SILICON web UI and structured GenRank Radar APIs."""

    server: GenRankRadarServer

    def log_message(self, format: str, *args: Any) -> None:
        if os.environ.get("GENRANK_RADAR_QUIET") == "1":
            return
        super().log_message(format, *args)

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
        self.send_header("Referrer-Policy", "no-referrer")
        if extra_headers:
            for key, val in extra_headers.items():
                self.send_header(key, val)
        self.end_headers()
        self.wfile.write(payload)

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
            return categories[0]
        for cat in categories:
            if cat.get("id") == category_id:
                return cat
        return None

    def do_GET(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        params = urllib.parse.parse_qs(parsed.query)
        override_key = self.headers.get("X-GenRank-Api-Key")

        if path == "/api/health":
            self._send_json(
                {
                    "status": "ok",
                    "service": "genrank-radar",
                    "auth_configured": bool(self.server.client.resolve_api_key(override_key)),
                    "base_url": self.server.client.config.get("base_url"),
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
            dataset, diag = self.server.client.get_dataset(
                prefer_live=prefer_live,
                override_key=override_key,
                category_id=category_id,
                language=language,
            )
            cat = self._resolve_category(dataset, category_id)
            if cat is None:
                self._send_json(
                    {"error": f"Category not found: {category_id}"},
                    status=HTTPStatus.NOT_FOUND,
                )
                return

            analysis = analyze_category(cat, dataset["meta"]["platforms"])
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
            dataset, _ = self.server.client.get_dataset(
                prefer_live=prefer_live,
                override_key=override_key,
                category_id=category_id,
            )
            cat = self._resolve_category(dataset, category_id)
            if cat is None or not brand_id:
                self._send_json(
                    {"error": "Both valid category and brand query parameters are required."},
                    status=HTTPStatus.BAD_REQUEST,
                )
                return
            analysis = analyze_category(cat, dataset["meta"]["platforms"])
            try:
                if fmt == "csv":
                    csv_text = export_brand_benchmark_csv(dataset["meta"], analysis, brand_id)
                    self._send_bytes(
                        csv_text.encode("utf-8"),
                        "text/csv; charset=utf-8",
                        extra_headers={
                            "Content-Disposition": f'attachment; filename="genrank-{brand_id}.csv"'
                        },
                    )
                else:
                    md_text = export_brand_benchmark_markdown(dataset["meta"], analysis, brand_id)
                    self._send_bytes(
                        md_text.encode("utf-8"),
                        "text/markdown; charset=utf-8",
                        extra_headers={
                            "Content-Disposition": f'attachment; filename="genrank-{brand_id}.md"'
                        },
                    )
            except KeyError as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.NOT_FOUND)
            return

        if path == "/data/demo_snapshot.json":
            self._serve_file(DATA_DIR / "demo_snapshot.json")
            return

        # Serve static UI files safely
        rel = "index.html" if path in ("/", "") else path.lstrip("/")
        candidate = (STATIC_DIR / rel).resolve()
        try:
            candidate.relative_to(STATIC_DIR.resolve())
        except ValueError:
            self._send_json({"error": "Forbidden path"}, status=HTTPStatus.FORBIDDEN)
            return

        if candidate.is_file():
            self._serve_file(candidate)
        else:
            self._send_json({"error": f"Not found: {path}"}, status=HTTPStatus.NOT_FOUND)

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
        if not file_path.is_file():
            self._send_json({"error": "File not found"}, status=HTTPStatus.NOT_FOUND)
            return
        mime, _ = mimetypes.guess_type(str(file_path))
        content_type = mime or "application/octet-stream"
        if content_type.startswith("text/") or content_type in (
            "application/javascript",
            "application/json",
            "image/svg+xml",
        ):
            content_type += "; charset=utf-8"
        self._send_bytes(file_path.read_bytes(), content_type)


def run_server(host: str | None = None, port: int | None = None) -> None:
    env_port = os.environ.get("PORT") or os.environ.get("GENRANK_RADAR_PORT") or "8787"
    default_host = "0.0.0.0" if os.environ.get("PORT") else "127.0.0.1"
    bind_host = host or os.environ.get("GENRANK_RADAR_HOST", default_host)
    bind_port = port or int(env_port)
    httpd = GenRankRadarServer((bind_host, bind_port))
    print(f"GenRank Radar listening on http://{bind_host}:{bind_port}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


if __name__ == "__main__":
    run_server()
