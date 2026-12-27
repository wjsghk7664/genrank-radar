"""GenRank.com API v2 client with configurable endpoint schema & demo snapshot fallback.

Security notes:
- API keys are read exclusively from the GENRANK_API_KEY environment variable or
  an explicit per-request header passed from the Schema Inspector UI.
- Keys are NEVER hardcoded, logged, or persisted to disk.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any


APP_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = APP_ROOT / "config" / "endpoints.json"
DEFAULT_DEMO_PATH = APP_ROOT / "data" / "demo_snapshot.json"


class GenRankClient:
    """Connects to https://www.genrank.com/api/v2 or serves labeled demo snapshots."""

    def __init__(
        self,
        config_path: Path | None = None,
        demo_path: Path | None = None,
        api_key: str | None = None,
    ) -> None:
        self.config_path = config_path or DEFAULT_CONFIG_PATH
        self.demo_path = demo_path or DEFAULT_DEMO_PATH
        self.config = self._load_json(self.config_path)
        self._explicit_api_key = api_key

    @staticmethod
    def _load_json(path: Path) -> dict[str, Any]:
        with path.open("r", encoding="utf-8") as fh:
            return json.load(fh)

    def resolve_api_key(self, override_key: str | None = None) -> str:
        if override_key and override_key.strip():
            return override_key.strip()
        if self._explicit_api_key and self._explicit_api_key.strip():
            return self._explicit_api_key.strip()
        env_var = self.config.get("auth", {}).get("env_var", "GENRANK_API_KEY")
        return os.environ.get(env_var, "").strip()

    def get_demo_dataset(self) -> dict[str, Any]:
        dataset = self._load_json(self.demo_path)
        dataset.setdefault("meta", {})
        dataset["meta"]["source_mode"] = "DEMO_SNAPSHOT"
        dataset["meta"]["badge_label"] = "DEMO SNAPSHOT — LIVE API KEY 미연결"
        return dataset

    def build_url(
        self,
        endpoint_key: str,
        path_params: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
        override_base_url: str | None = None,
        override_path: str | None = None,
    ) -> str:
        base_url = (override_base_url or self.config.get("base_url", "https://www.genrank.com/api/v2")).rstrip("/")
        endpoints = self.config.get("endpoints", {})
        raw_path = override_path or endpoints.get(endpoint_key, f"/{endpoint_key}")
        if path_params:
            for key, val in path_params.items():
                raw_path = raw_path.replace("{" + key + "}", urllib.parse.quote(str(val), safe=""))
        if not raw_path.startswith("/"):
            raw_path = "/" + raw_path
        url = base_url + raw_path
        if query:
            filtered = {k: v for k, v in query.items() if v is not None and str(v) != ""}
            if filtered:
                url += "?" + urllib.parse.urlencode(filtered)
        return url

    def _build_headers(self, api_key: str) -> dict[str, str]:
        auth_cfg = self.config.get("auth", {})
        header_name = auth_cfg.get("header", "Authorization")
        prefix = auth_cfg.get("prefix", "Bearer ")
        alt_header = auth_cfg.get("alt_header", "X-API-Key")
        headers = {
            "Accept": "application/json",
            "User-Agent": "GenRank-Radar/1.0 (+https://www.genrank.com)",
        }
        if api_key:
            headers[header_name] = f"{prefix}{api_key}"
            if alt_header and alt_header != header_name:
                headers[alt_header] = api_key
        return headers

    def probe_live_endpoint(
        self,
        endpoint_key: str = "categories",
        override_key: str | None = None,
        override_base_url: str | None = None,
        override_path: str | None = None,
        query: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Execute a diagnostic live probe against GenRank.com API v2."""
        api_key = self.resolve_api_key(override_key)
        url = self.build_url(
            endpoint_key=endpoint_key,
            query=query,
            override_base_url=override_base_url,
            override_path=override_path,
        )

        # Restrict live outbound probes strictly to https://www.genrank.com or genrank.com
        parsed = urllib.parse.urlparse(url)
        allowed_hosts = {"www.genrank.com", "genrank.com", "api.genrank.com"}
        if parsed.scheme != "https" or (parsed.hostname or "").lower() not in allowed_hosts:
            return {
                "ok": False,
                "url": url,
                "status_code": 0,
                "latency_ms": 0.0,
                "error": "Blocked target host: live probes only allow https://www.genrank.com (or genrank.com / api.genrank.com).",
                "top_level_keys": [],
                "auth_configured": bool(api_key),
            }

        if not api_key:
            return {
                "ok": False,
                "url": url,
                "status_code": 0,
                "latency_ms": 0.0,
                "error": "No GENRANK_API_KEY configured. Register at https://www.genrank.com/ko-kr/contest and supply your key via environment variable or Schema Inspector.",
                "top_level_keys": [],
                "auth_configured": False,
            }

        req = urllib.request.Request(url, headers=self._build_headers(api_key), method="GET")
        timeout = float(self.config.get("timeout_seconds", 12))
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw_body = resp.read().decode("utf-8", errors="replace")
                latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
                status_code = getattr(resp, "status", 200)
                parsed_json: Any = None
                top_keys: list[str] = []
                try:
                    parsed_json = json.loads(raw_body)
                    if isinstance(parsed_json, dict):
                        top_keys = sorted(parsed_json.keys())[:20]
                    elif isinstance(parsed_json, list):
                        top_keys = [f"list[len={len(parsed_json)}]"]
                except json.JSONDecodeError:
                    top_keys = ["non_json_response"]
                return {
                    "ok": 200 <= status_code < 300,
                    "url": url,
                    "status_code": status_code,
                    "latency_ms": latency_ms,
                    "error": None,
                    "top_level_keys": top_keys,
                    "sample_bytes": len(raw_body.encode("utf-8")),
                    "auth_configured": True,
                }
        except urllib.error.HTTPError as exc:
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
            body_snippet = ""
            try:
                body_snippet = exc.read(300).decode("utf-8", errors="replace")
            except Exception:
                body_snippet = ""
            return {
                "ok": False,
                "url": url,
                "status_code": exc.code,
                "latency_ms": latency_ms,
                "error": f"HTTP {exc.code}: {exc.reason}" + (f" — {body_snippet}" if body_snippet else ""),
                "top_level_keys": [],
                "auth_configured": True,
            }
        except Exception as exc:
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
            return {
                "ok": False,
                "url": url,
                "status_code": 0,
                "latency_ms": latency_ms,
                "error": f"Network/transport error: {exc}",
                "top_level_keys": [],
                "auth_configured": True,
            }

    def normalize_live_payload(self, raw_payload: dict[str, Any]) -> dict[str, Any] | None:
        """Adapt a live GenRank v2 JSON response into Radar's canonical schema.

        Returns None if the live response uses a custom shape not yet mapped in
        config/endpoints.json, allowing safe explicit fallback with diagnostics.
        """
        fmap = self.config.get("field_mapping", {})
        cats_key = fmap.get("categories_key", "categories")
        raw_categories = raw_payload.get(cats_key)
        if not isinstance(raw_categories, list) or not raw_categories:
            return None

        demo_meta = self.get_demo_dataset()["meta"]
        normalized_categories: list[dict[str, Any]] = []
        for cat in raw_categories:
            if not isinstance(cat, dict):
                continue
            brands = cat.get(fmap.get("brands_key", "brands"), [])
            if not isinstance(brands, list) or not brands:
                continue
            normalized_categories.append(
                {
                    "id": str(cat.get("id", cat.get("slug", "category"))),
                    "region": str(cat.get("region", "GLOBAL")),
                    "name_ko": str(cat.get("name_ko", cat.get("name", "Category"))),
                    "name_en": str(cat.get("name_en", cat.get("name", "Category"))),
                    "prompt_count": int(cat.get("prompt_count", 0)),
                    "brands": brands,
                    "citations": cat.get(fmap.get("citations_key", "citations"), []),
                }
            )

        if not normalized_categories:
            return None

        return {
            "meta": {
                **demo_meta,
                "source_mode": "LIVE_API",
                "badge_label": "LIVE GENRANK API v2",
                "disclaimer": "Live telemetry retrieved directly from https://www.genrank.com/api/v2.",
            },
            "categories": normalized_categories,
        }

    def get_dataset(
        self,
        prefer_live: bool = False,
        override_key: str | None = None,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        """Return (dataset, connection_diagnostics)."""
        api_key = self.resolve_api_key(override_key)
        diag: dict[str, Any] = {
            "auth_configured": bool(api_key),
            "base_url": self.config.get("base_url"),
            "endpoints": self.config.get("endpoints", {}),
            "mode": "DEMO_SNAPSHOT",
            "live_error": None,
        }

        if prefer_live and api_key:
            url = self.build_url("rankings")
            req = urllib.request.Request(url, headers=self._build_headers(api_key), method="GET")
            try:
                with urllib.request.urlopen(
                    req, timeout=float(self.config.get("timeout_seconds", 12))
                ) as resp:
                    payload = json.loads(resp.read().decode("utf-8"))
                    adapted = self.normalize_live_payload(payload)
                    if adapted is not None:
                        diag["mode"] = "LIVE_API"
                        return adapted, diag
                    diag["live_error"] = (
                        "Live endpoint returned 200 OK, but JSON keys did not match "
                        "config/endpoints.json field_mapping. Update field_mapping in config/endpoints.json."
                    )
            except Exception as exc:
                diag["live_error"] = str(exc)

        return self.get_demo_dataset(), diag
