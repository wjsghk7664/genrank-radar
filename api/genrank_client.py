"""GenRank.com API v2 client with week-aware persistent cache, ETag revalidation, and question/run adapters.

Aligned 1:1 with the official GenRank.com API v2 specification (/api/v2/openapi.json):
- GET /api/v2/runs?language=ko&weeks=4              (detects newly published measurement weeks)
- GET /api/v2/categories?language=ko&limit=200
- GET /api/v2/categories/{key}/rankings?language=ko&limit=25
- GET /api/v2/categories/{key}/matrix?language=ko&limit=20
- GET /api/v2/categories/{key}/history?language=ko&weeks=12&top=20
- GET /api/v2/categories/{key}/citations?language=ko&limit=25&urls=3
- GET /api/v2/categories/{key}/questions?language=ko&limit=15
- GET /api/v2/questions/{slug}/results?language=ko

Security & caching notes:
- API keys are read exclusively from the GENRANK_API_KEY environment variable or an explicit
  per-request header passed from the diagnostics endpoint. Never hardcoded or logged.
- Responses are stored in memory + disk cache tagged by `week_start`. Whenever /runs reports a
  newer `week_start`, stale week entries are invalidated immediately and fresh data is fetched.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any


APP_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = APP_ROOT / "config" / "endpoints.json"
DEFAULT_DEMO_PATH = APP_ROOT / "data" / "demo_snapshot.json"


def wilson_95_ci_pct(mentions: int, trials: int, z: float = 1.96) -> tuple[float, float, float]:
    """Return (rate_pct, ci_low_pct, ci_high_pct) using the Wilson score 95% interval."""
    if trials <= 0:
        return 0.0, 0.0, 0.0
    p = max(0.0, min(1.0, mentions / float(trials)))
    z2 = z * z
    denom = 1.0 + z2 / trials
    center = (p + z2 / (2.0 * trials)) / denom
    margin = (z * math.sqrt((p * (1.0 - p) + z2 / (4.0 * trials)) / trials)) / denom
    lo = max(0.0, center - margin) * 100.0
    hi = min(1.0, center + margin) * 100.0
    return round(p * 100.0, 1), round(lo, 1), round(hi, 1)


def _short_label(name: str, model_id: str) -> str:
    low = (name + " " + model_id).lower()
    if "chatgpt" in low or "gpt" in low or "openai" in low:
        return "GPT"
    if "claude" in low or "anthropic" in low:
        return "CLD"
    if "gemini" in low or "google" in low:
        return "GEM"
    if "naver" in low or "네이버" in low:
        return "NVR"
    if "perplexity" in low:
        return "PPX"
    if "grok" in low:
        return "GRK"
    cleaned = "".join(ch for ch in (name or model_id) if ch.isalnum()).upper()
    return (cleaned[:3] or "AI")


class GenRankClient:
    """Connects to https://www.genrank.com/api/v2 with week-aware cache invalidation."""

    def __init__(
        self,
        config_path: Path | None = None,
        demo_path: Path | None = None,
        api_key: str | None = None,
        fetcher: Any | None = None,
        cache_dir: Path | None = None,
    ) -> None:
        self.config_path = config_path or DEFAULT_CONFIG_PATH
        self.demo_path = demo_path or DEFAULT_DEMO_PATH
        self.config = self._load_json(self.config_path)
        self._explicit_api_key = api_key
        self._fetcher = fetcher
        self._cache_lock = threading.Lock()
        self._cache: dict[str, dict[str, Any]] = {}
        self._active_week_by_lang: dict[str, str] = {}
        self._last_week_check_ts: dict[str, float] = {}
        self._week_refreshes = 0

        if cache_dir is not None:
            self.cache_dir = Path(cache_dir)
        else:
            env_cache = os.environ.get("GENRANK_CACHE_DIR", "").strip()
            self.cache_dir = (
                Path(env_cache)
                if env_cache
                else Path(tempfile.gettempdir()) / "genrank_salkkamalkka_cache"
            )
        try:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            self.cache_dir = None  # type: ignore[assignment]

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
        dataset["meta"]["attribution"] = "출처: GenRank.com"
        weeks = dataset["meta"].get("week_labels") or []
        dataset["meta"].setdefault("week_start", weeks[-1] if weeks else "2026-12-27")
        for cat in dataset.get("categories", []):
            cat.setdefault(
                "questions",
                [
                    {
                        "slug": f"{cat.get('id', 'general')}-best-pick",
                        "text": f"{cat.get('name_ko', '이 분야')}에서 지금 가장 믿고 살 만한 브랜드는?",
                        "intent": "best",
                        "topic": cat.get("name_ko", ""),
                    }
                ],
            )
        return dataset

    def build_url(
        self,
        endpoint_key: str,
        path_params: dict[str, str] | None = None,
        query: dict[str, Any] | None = None,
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
            filtered = {k: str(v) for k, v in query.items() if v is not None and str(v) != ""}
            if filtered:
                url += "?" + urllib.parse.urlencode(filtered)
        return url

    def _build_headers(self, api_key: str, etag: str | None = None) -> dict[str, str]:
        auth_cfg = self.config.get("auth", {})
        header_name = auth_cfg.get("header", "Authorization")
        prefix = auth_cfg.get("prefix", "Bearer ")
        alt_header = auth_cfg.get("alt_header", "")
        headers = {
            "Accept": "application/json",
            "User-Agent": "SalkkaMalkka-GenRank/2.1 (+https://www.genrank.com)",
        }
        if api_key:
            headers[header_name] = f"{prefix}{api_key}"
            if alt_header and alt_header != header_name:
                headers[alt_header] = api_key
        if etag:
            headers["If-None-Match"] = etag
        return headers

    def _validate_target_url(self, url: str) -> str | None:
        parsed = urllib.parse.urlparse(url)
        allowed_hosts = {"www.genrank.com", "genrank.com", "api.genrank.com"}
        if parsed.scheme != "https" or (parsed.hostname or "").lower() not in allowed_hosts:
            return "Blocked target host: live probes only allow https://www.genrank.com (or genrank.com / api.genrank.com)."
        return None

    def _disk_cache_path(self, url: str) -> Path | None:
        if not self.cache_dir:
            return None
        digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:24]
        return self.cache_dir / f"{digest}.json"

    def _read_disk_cache(self, url: str, expected_week: str | None) -> dict[str, Any] | None:
        path = self._disk_cache_path(url)
        if not path or not path.is_file():
            return None
        try:
            stored = json.loads(path.read_text(encoding="utf-8"))
            if expected_week and stored.get("week_start") and stored.get("week_start") != expected_week:
                return None
            return stored
        except Exception:
            return None

    def _write_disk_cache(self, url: str, data: dict[str, Any], etag: str | None, week_start: str | None) -> None:
        path = self._disk_cache_path(url)
        if not path:
            return
        try:
            payload = {
                "url": url,
                "saved_at": time.time(),
                "etag": etag,
                "week_start": week_start or self._extract_week_from_payload(data),
                "data": data,
            }
            tmp_path = path.with_suffix(".tmp")
            tmp_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            tmp_path.replace(path)
        except OSError:
            pass

    @staticmethod
    def _extract_week_from_payload(data: Any) -> str:
        if not isinstance(data, dict):
            return ""
        meta = data.get("meta")
        if isinstance(meta, dict) and meta.get("week_start"):
            return str(meta["week_start"])
        if data.get("week_start"):
            return str(data["week_start"])
        weeks = data.get("weeks")
        if isinstance(weeks, list) and weeks:
            last = weeks[-1]
            if isinstance(last, dict) and last.get("week_start"):
                return str(last["week_start"])
        runs = data.get("runs")
        if isinstance(runs, list) and runs:
            for r in runs:
                if isinstance(r, dict) and r.get("week_start"):
                    return str(r["week_start"])
        return ""

    def invalidate_for_new_week(self, language: str, new_week_start: str) -> None:
        """Purge cached category/question payloads whenever GenRank publishes a new measurement week."""
        with self._cache_lock:
            stale_keys = [k for k in self._cache if "/runs" not in k]
            for k in stale_keys:
                self._cache.pop(k, None)
            self._active_week_by_lang[language] = new_week_start
            self._week_refreshes += 1

        if self.cache_dir and self.cache_dir.is_dir():
            for fp in self.cache_dir.glob("*.json"):
                try:
                    fp.unlink()
                except OSError:
                    pass

    def sync_latest_week(self, api_key: str, language: str = "ko", force: bool = False) -> tuple[str, bool]:
        """Check GET /api/v2/runs to detect newly published GenRank measurement weeks.

        Returns (latest_week_start, was_invalidated).
        """
        interval = float(self.config.get("week_check_interval_seconds", 300))
        now = time.monotonic()
        with self._cache_lock:
            last_ts = self._last_week_check_ts.get(language, 0.0)
            known_week = self._active_week_by_lang.get(language, "")
            if not force and known_week and (now - last_ts) < interval:
                return known_week, False

        runs_url = self.build_url("runs", query={"language": language, "weeks": 4})
        latest_week = known_week
        try:
            runs_resp = self._fetch_json_cached(runs_url, api_key, ttl_override=0.0, bypass_week_tag=True)
            latest_week = self._extract_week_from_payload(runs_resp)
            if not latest_week and isinstance(runs_resp.get("runs"), list):
                completed = [
                    str(r.get("week_start"))
                    for r in runs_resp["runs"]
                    if isinstance(r, dict) and r.get("week_start")
                ]
                if completed:
                    latest_week = sorted(completed)[-1]
        except Exception:
            latest_week = known_week

        was_invalidated = False
        with self._cache_lock:
            self._last_week_check_ts[language] = time.monotonic()
            prev_week = self._active_week_by_lang.get(language, "")
            if latest_week:
                if prev_week and latest_week != prev_week:
                    was_invalidated = True
                else:
                    self._active_week_by_lang[language] = latest_week

        if was_invalidated and latest_week:
            self.invalidate_for_new_week(language, latest_week)
        return latest_week, was_invalidated

    def _fetch_json_cached(
        self,
        url: str,
        api_key: str,
        ttl_override: float | None = None,
        expected_week: str | None = None,
        bypass_week_tag: bool = False,
    ) -> dict[str, Any]:
        """Fetch JSON from GenRank v2 with week-tagged memory+disk cache and ETag revalidation."""
        ttl = float(ttl_override if ttl_override is not None else self.config.get("cache_ttl_seconds", 600))
        now = time.monotonic()
        cached_etag: str | None = None
        cached_data: dict[str, Any] | None = None

        with self._cache_lock:
            entry = self._cache.get(url)
            if entry is not None:
                week_ok = bypass_week_tag or not expected_week or not entry.get("week_start") or entry.get("week_start") == expected_week
                if week_ok and (now - entry["ts"] < ttl):
                    return entry["data"]
                if week_ok:
                    cached_etag = entry.get("etag")
                    cached_data = entry.get("data")

        if cached_data is None and not bypass_week_tag:
            disk_entry = self._read_disk_cache(url, expected_week)
            if disk_entry and isinstance(disk_entry.get("data"), dict):
                age = time.time() - float(disk_entry.get("saved_at") or 0.0)
                if age < ttl:
                    with self._cache_lock:
                        self._cache[url] = {
                            "ts": now,
                            "etag": disk_entry.get("etag"),
                            "week_start": disk_entry.get("week_start", ""),
                            "data": disk_entry["data"],
                        }
                    return disk_entry["data"]
                cached_etag = disk_entry.get("etag")
                cached_data = disk_entry["data"]

        if self._fetcher is not None:
            payload = self._fetcher(url, self._build_headers(api_key, cached_etag))
            wk = expected_week or self._extract_week_from_payload(payload)
            with self._cache_lock:
                self._cache[url] = {"ts": now, "etag": None, "week_start": wk, "data": payload}
            if not bypass_week_tag:
                self._write_disk_cache(url, payload, None, wk)
            return payload

        err = self._validate_target_url(url)
        if err:
            raise ValueError(err)

        req = urllib.request.Request(url, headers=self._build_headers(api_key, cached_etag), method="GET")
        timeout = float(self.config.get("timeout_seconds", 15))
        for attempt in range(2):
            try:
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    raw_body = resp.read().decode("utf-8", errors="replace")
                    data = json.loads(raw_body)
                    etag = resp.headers.get("ETag")
                    wk = expected_week or self._extract_week_from_payload(data)
                    with self._cache_lock:
                        self._cache[url] = {"ts": time.monotonic(), "etag": etag, "week_start": wk, "data": data}
                    if not bypass_week_tag:
                        self._write_disk_cache(url, data, etag, wk)
                    return data
            except urllib.error.HTTPError as exc:
                if exc.code == 304 and cached_data is not None:
                    with self._cache_lock:
                        self._cache[url] = {
                            "ts": time.monotonic(),
                            "etag": cached_etag,
                            "week_start": expected_week or "",
                            "data": cached_data,
                        }
                    return cached_data
                if exc.code == 503 and attempt == 0:
                    time.sleep(0.8)
                    continue
                raise
        raise RuntimeError(f"Failed to fetch {url}")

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
        default_lang = self.config.get("default_language", "ko")
        eff_query: dict[str, Any] = {"language": default_lang}
        if endpoint_key == "categories" and not override_path:
            eff_query["limit"] = "20"
        if query:
            eff_query.update(query)

        url = self.build_url(
            endpoint_key=endpoint_key,
            query=eff_query,
            override_base_url=override_base_url,
            override_path=override_path,
        )

        host_err = self._validate_target_url(url)
        if host_err:
            return {
                "ok": False,
                "url": url,
                "status_code": 0,
                "latency_ms": 0.0,
                "error": host_err,
                "top_level_keys": [],
                "auth_configured": bool(api_key),
            }

        if not api_key:
            return {
                "ok": False,
                "url": url,
                "status_code": 0,
                "latency_ms": 0.0,
                "error": "No GENRANK_API_KEY configured. Register at https://www.genrank.com/ko-kr/contest and supply your key via environment variable.",
                "top_level_keys": [],
                "auth_configured": False,
            }

        req = urllib.request.Request(url, headers=self._build_headers(api_key), method="GET")
        timeout = float(self.config.get("timeout_seconds", 15))
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw_body = resp.read().decode("utf-8", errors="replace")
                latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
                status_code = getattr(resp, "status", 200)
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
                    "quota_remaining": resp.headers.get("X-Quota-Remaining"),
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

    def adapt_v2_category(
        self,
        category_meta: dict[str, Any],
        rankings_resp: dict[str, Any],
        matrix_resp: dict[str, Any],
        history_resp: dict[str, Any],
        citations_resp: dict[str, Any],
        questions_resp: dict[str, Any] | None = None,
        language: str = "ko",
    ) -> tuple[dict[str, Any], list[dict[str, str]], list[str]]:
        """Convert official GenRank API v2 category responses into canonical structure."""
        surfaces_raw = matrix_resp.get("surfaces", [])
        platforms: list[dict[str, str]] = []
        for s in surfaces_raw:
            mid = str(s.get("model_id", "")).strip()
            if not mid:
                continue
            label = str(s.get("name", mid))
            platforms.append({"id": mid, "label": label, "short": _short_label(label, mid)})

        if not platforms:
            platforms = self.get_demo_dataset()["meta"]["platforms"]

        rank_by_id: dict[str, dict[str, Any]] = {}
        for r in rankings_resp.get("rankings", []):
            eid = str(r.get("id", r.get("slug", "")))
            if eid:
                rank_by_id[eid] = r

        matrix_by_id: dict[str, dict[str, Any]] = {}
        for row in matrix_resp.get("rows", []):
            eid = str(row.get("id", row.get("slug", "")))
            if eid:
                matrix_by_id[eid] = row

        weeks_raw = [str(w.get("week_start", "")) for w in history_resp.get("weeks", []) if w.get("week_start")]
        hist_by_id: dict[str, list[dict[str, Any]]] = {}
        for pt in history_resp.get("points", []):
            eid = str(pt.get("entity_id", ""))
            if not eid:
                continue
            raw_score = float(pt.get("score") or 0.0)
            score_pct = raw_score * 100.0 if 0.0 <= raw_score <= 1.0 else raw_score
            hist_by_id.setdefault(eid, []).append(
                {
                    "week": str(pt.get("week_start", "")),
                    "score": round(score_pct, 1),
                    "ci_half": 2.8,
                    "rank": int(pt.get("rank") or 0),
                }
            )
        for pts in hist_by_id.values():
            pts.sort(key=lambda x: x["week"])

        domains_raw = citations_resp.get("domains", [])
        total_domain_resp = sum(int(d.get("responses") or 0) for d in domains_raw) or 1
        citations_list: list[dict[str, Any]] = []
        for d in domains_raw[:20]:
            resp_cnt = int(d.get("responses") or 0)
            share_pct = round(resp_cnt * 100.0 / total_domain_resp, 1)
            by_plat: dict[str, float] = {}
            by_model_list = d.get("by_model", [])
            dom_model_total = sum(int(bm.get("responses") or 0) for bm in by_model_list) or 1
            for bm in by_model_list:
                mid = str(bm.get("model_id", ""))
                if mid:
                    by_plat[mid] = round(int(bm.get("responses") or 0) * 100.0 / dom_model_total, 1)
            citations_list.append(
                {
                    "domain": str(d.get("domain", "")),
                    "source_type": str(d.get("type", "other")),
                    "category_type": str(d.get("type", "other")),
                    "share_pct": share_pct,
                    "platform_weights": by_plat,
                    "by_platform": by_plat,
                }
            )

        top_cat_cits = [{"domain": c["domain"], "share_pct": c["share_pct"]} for c in citations_list[:4]]

        ordered_ids: list[str] = []
        for row in matrix_resp.get("rows", []):
            eid = str(row.get("id", row.get("slug", "")))
            if eid and eid not in ordered_ids:
                ordered_ids.append(eid)
        for r in rankings_resp.get("rankings", [])[:20]:
            eid = str(r.get("id", r.get("slug", "")))
            if eid and eid not in ordered_ids:
                ordered_ids.append(eid)

        per_model_scores: dict[str, list[tuple[str, float]]] = {}
        for eid in ordered_ids:
            row = matrix_by_id.get(eid, {})
            for cell in row.get("cells", []):
                mid = str(cell.get("model_id", ""))
                trials = int(cell.get("trials") or 0)
                mentions = int(cell.get("mentions") or 0)
                rate = (mentions / float(trials)) if trials > 0 else 0.0
                per_model_scores.setdefault(mid, []).append((eid, rate))
        model_rank_map: dict[tuple[str, str], int] = {}
        for mid, pairs in per_model_scores.items():
            pairs.sort(key=lambda x: x[1], reverse=True)
            for idx, (eid, _rate) in enumerate(pairs, start=1):
                model_rank_map[(mid, eid)] = idx

        brands: list[dict[str, Any]] = []
        for idx, eid in enumerate(ordered_ids, start=1):
            r_info = rank_by_id.get(eid, {})
            m_info = matrix_by_id.get(eid, {})
            name = str(m_info.get("name") or r_info.get("name") or eid)
            slug = str(m_info.get("slug") or r_info.get("slug") or eid)
            cur_rank = int(r_info.get("rank") or m_info.get("rank") or idx)
            prev_rank = int(r_info.get("previous_rank") or cur_rank)

            platform_scores: dict[str, dict[str, Any]] = {}
            ci_halves: list[float] = []
            for cell in m_info.get("cells", []):
                mid = str(cell.get("model_id", ""))
                if not mid:
                    continue
                trials = int(cell.get("trials") or 0)
                mentions = int(cell.get("mentions") or 0)
                score_pct, ci_lo, ci_hi = wilson_95_ci_pct(mentions, trials)
                ci_halves.append((ci_hi - ci_lo) / 2.0)
                platform_scores[mid] = {
                    "score": score_pct,
                    "ci_low": ci_lo,
                    "ci_high": ci_hi,
                    "rank": model_rank_map.get((mid, eid), cur_rank),
                    "trials": trials,
                    "mentions": mentions,
                }

            avg_half = round(sum(ci_halves) / len(ci_halves), 2) if ci_halves else 2.8
            rel_halves = [
                ((ps["ci_high"] - ps["ci_low"]) / (2.0 * max(ps["score"], 1.0)))
                for ps in platform_scores.values()
                if ps["score"] > 0
            ]
            avg_rel_half = max(0.06, min(0.25, sum(rel_halves) / len(rel_halves))) if rel_halves else 0.12
            weekly = hist_by_id.get(eid, [])
            if weekly:
                max_wk_score = max(float(pt.get("score") or 0.0) for pt in weekly)
                if max_wk_score > 100.0:
                    weekly = [
                        {**pt, "ci_half": max(round(float(pt["score"]) * avg_rel_half, 2), 1.0)}
                        for pt in weekly
                    ]
                else:
                    weekly = [{**pt, "ci_half": avg_half} for pt in weekly]
            elif r_info.get("score") is not None:
                rs = float(r_info["score"])
                sp = round(rs * 100.0 if 0.0 <= rs <= 1.0 else rs, 1)
                eff_half = max(round(sp * avg_rel_half, 2), 1.0) if sp > 100.0 else avg_half
                wk = str(rankings_resp.get("week_start") or "latest")
                weekly = [{"week": wk, "score": sp, "ci_half": eff_half, "rank": cur_rank}]

            brands.append(
                {
                    "id": eid,
                    "name": name,
                    "domain": slug,
                    "rank": cur_rank,
                    "prev_rank": prev_rank,
                    "platform_scores": platform_scores,
                    "weekly_composite": weekly,
                    "top_citations": top_cat_cits,
                }
            )

        questions_clean: list[dict[str, Any]] = []
        if isinstance(questions_resp, dict):
            for q in questions_resp.get("questions", [])[:15]:
                if isinstance(q, dict) and q.get("slug") and q.get("text"):
                    if q.get("status", "active") != "retired":
                        questions_clean.append(
                            {
                                "slug": str(q["slug"]),
                                "text": str(q["text"]),
                                "intent": str(q.get("intent") or "best"),
                                "topic": str(q.get("topic") or ""),
                            }
                        )

        cat_key = str(category_meta.get("key") or category_meta.get("id") or "category")
        cat_obj = {
            "id": cat_key,
            "region": language.upper(),
            "name_ko": str(category_meta.get("name_ko") or category_meta.get("name_en") or cat_key),
            "name_en": str(category_meta.get("name_en") or category_meta.get("name_ko") or cat_key),
            "prompt_count": int(category_meta.get("questions") or 0),
            "brands": brands,
            "citations": citations_list,
            "questions": questions_clean,
        }
        return cat_obj, platforms, weeks_raw

    def load_question_results(
        self,
        question_slug: str,
        override_key: str | None = None,
        language: str | None = None,
    ) -> dict[str, Any] | None:
        """Fetch live per-question results from GET /api/v2/questions/{slug}/results."""
        api_key = self.resolve_api_key(override_key)
        if not api_key:
            return None
        lang = language or self.config.get("default_language", "ko")
        latest_week, _ = self.sync_latest_week(api_key, language=lang)
        url = self.build_url("question_results", path_params={"slug": question_slug}, query={"language": lang})
        try:
            return self._fetch_json_cached(url, api_key, expected_week=latest_week or None)
        except Exception:
            return None

    def normalize_live_payload(self, raw_payload: dict[str, Any]) -> dict[str, Any] | None:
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
                    "id": str(cat.get("id", cat.get("key", cat.get("slug", "category")))),
                    "region": str(cat.get("region", "KO")),
                    "name_ko": str(cat.get("name_ko", cat.get("name", "Category"))),
                    "name_en": str(cat.get("name_en", cat.get("name", "Category"))),
                    "prompt_count": int(cat.get("prompt_count", cat.get("questions", 0))),
                    "brands": brands,
                    "citations": cat.get(fmap.get("citations_key", "citations"), []),
                    "questions": cat.get("questions", []),
                }
            )

        if not normalized_categories:
            return None

        return {
            "meta": {
                **demo_meta,
                "source_mode": "LIVE_API",
                "badge_label": "LIVE GENRANK API v2 · 출처: GenRank.com",
                "attribution": "출처: GenRank.com",
                "disclaimer": "Live telemetry retrieved directly from https://www.genrank.com/api/v2 (출처: GenRank.com).",
            },
            "categories": normalized_categories,
        }

    def load_live_dataset(
        self,
        api_key: str,
        category_id: str | None = None,
        language: str | None = None,
    ) -> dict[str, Any]:
        """Fetch live category index + active category telemetry & questions with week-aware cache."""
        lang = language or self.config.get("default_language", "ko")
        latest_week, week_refreshed = self.sync_latest_week(api_key, language=lang)

        cats_url = self.build_url("categories", query={"language": lang, "limit": 200})
        cats_resp = self._fetch_json_cached(cats_url, api_key, expected_week=latest_week or None)
        raw_cats = [
            c for c in cats_resp.get("categories", [])
            if isinstance(c, dict) and c.get("key") and int(c.get("brands") or 0) > 0
        ]
        if not raw_cats:
            raise ValueError("Live /api/v2/categories returned no populated categories.")

        sub_cats = [c for c in raw_cats if c.get("parent_key") or int(c.get("level") or 0) >= 2]
        if sub_cats:
            raw_cats = sub_cats

        raw_cats.sort(key=lambda c: (int(c.get("questions") or 0), int(c.get("brands") or 0)), reverse=True)
        raw_cats = raw_cats[:60]

        active_meta = None
        if category_id:
            for c in raw_cats:
                if str(c.get("key")) == category_id:
                    active_meta = c
                    break
        if active_meta is None:
            # Prefer shopping-friendly fashion or beauty categories by default for immediate consumer clarity
            for pref in ("products-fashion", "products-beauty"):
                found = next((c for c in raw_cats if str(c.get("key")) == pref), None)
                if found is not None:
                    active_meta = found
                    break
        if active_meta is None:
            active_meta = raw_cats[0]

        active_key = str(active_meta["key"])
        rankings_url = self.build_url("rankings", path_params={"key": active_key}, query={"language": lang, "limit": 25})
        matrix_url = self.build_url("matrix", path_params={"key": active_key}, query={"language": lang, "limit": 20})
        history_url = self.build_url("history", path_params={"key": active_key}, query={"language": lang, "weeks": 12, "top": 20})
        citations_url = self.build_url("citations", path_params={"key": active_key}, query={"language": lang, "limit": 25, "urls": 3})
        questions_url = self.build_url("questions", path_params={"key": active_key}, query={"language": lang, "limit": 15})

        rankings_resp = self._fetch_json_cached(rankings_url, api_key, expected_week=latest_week or None)
        matrix_resp = self._fetch_json_cached(matrix_url, api_key, expected_week=latest_week or None)
        history_resp = self._fetch_json_cached(history_url, api_key, expected_week=latest_week or None)
        citations_resp = self._fetch_json_cached(citations_url, api_key, expected_week=latest_week or None)
        try:
            questions_resp = self._fetch_json_cached(questions_url, api_key, expected_week=latest_week or None)
        except Exception:
            questions_resp = None

        active_cat, platforms, weeks_raw = self.adapt_v2_category(
            active_meta,
            rankings_resp,
            matrix_resp,
            history_resp,
            citations_resp,
            questions_resp=questions_resp,
            language=lang,
        )

        eff_week = (
            latest_week
            or self._extract_week_from_payload(rankings_resp)
            or self._extract_week_from_payload(matrix_resp)
            or (weeks_raw[-1] if weeks_raw else "")
        )

        cat_list: list[dict[str, Any]] = []
        for c in raw_cats:
            ck = str(c["key"])
            if ck == active_key:
                cat_list.append(active_cat)
            else:
                cat_list.append(
                    {
                        "id": ck,
                        "region": lang.upper(),
                        "name_ko": str(c.get("name_ko") or c.get("name_en") or ck),
                        "name_en": str(c.get("name_en") or c.get("name_ko") or ck),
                        "prompt_count": int(c.get("questions") or 0),
                        "brand_count_hint": int(c.get("brands") or 0),
                        "brands": [],
                        "citations": [],
                        "questions": [],
                    }
                )

        demo_meta = self.get_demo_dataset()["meta"]
        return {
            "meta": {
                **demo_meta,
                "source_mode": "LIVE_API",
                "badge_label": "LIVE GENRANK API v2 · 출처: GenRank.com",
                "attribution": "출처: GenRank.com",
                "disclaimer": "Live weekly data retrieved directly from https://www.genrank.com/api/v2 (출처: GenRank.com).",
                "week_start": eff_week or (demo_meta.get("week_labels") or ["2026-12-27"])[-1],
                "week_refreshed": week_refreshed,
                "week_labels": weeks_raw or demo_meta["week_labels"],
                "platforms": platforms,
            },
            "categories": cat_list,
        }

    def get_dataset(
        self,
        prefer_live: bool | None = None,
        override_key: str | None = None,
        category_id: str | None = None,
        language: str | None = None,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        """Return (dataset, connection_diagnostics). Auto-enables live mode when key is present."""
        api_key = self.resolve_api_key(override_key)
        use_live = bool(api_key) if prefer_live is None else (prefer_live and bool(api_key))
        diag: dict[str, Any] = {
            "auth_configured": bool(api_key),
            "base_url": self.config.get("base_url"),
            "endpoints": self.config.get("endpoints", {}),
            "mode": "DEMO_SNAPSHOT",
            "live_error": None,
            "week_refreshes": self._week_refreshes,
        }

        if use_live:
            try:
                live_ds = self.load_live_dataset(api_key, category_id=category_id, language=language)
                diag["mode"] = "LIVE_API"
                diag["week_start"] = live_ds["meta"].get("week_start", "")
                diag["week_refreshes"] = self._week_refreshes
                return live_ds, diag
            except Exception as exc:
                diag["live_error"] = str(exc)

        demo_ds = self.get_demo_dataset()
        diag["week_start"] = demo_ds["meta"].get("week_start", "")
        return demo_ds, diag
