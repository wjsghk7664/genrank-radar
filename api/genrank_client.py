"""GenRank.com API v2 client with serialized week-change cache invalidation, unique temp writes,
response-schema validation before cache replacement, and strict fault classification.

Endpoints called server-side with Authorization: Bearer <GENRANK_API_KEY>:
- GET /api/v2/runs?language=ko&weeks=4
- GET /api/v2/questions/services-health-checkup--{region}/results?language=ko
"""

from __future__ import annotations

import concurrent.futures
import hashlib
import http.client
import json
import os
import socket
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any


APP_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = APP_ROOT / "config" / "endpoints.json"
DEFAULT_DEMO_CHECKUP_PATH = APP_ROOT / "data" / "demo_health_checkup.json"
MAX_STALE_AGE_SECONDS = 14 * 24 * 3600


class GenRankAPIError(RuntimeError):
    """Structured error carrying exact failure kind for transparent UI reporting."""

    def __init__(self, kind: str, message: str, status_code: int = 0) -> None:
        super().__init__(message)
        self.kind = kind  # timeout | rate_limit | server_error | bad_json | network | empty
        self.status_code = status_code


class GenRankClient:
    """Thread-safe GenRank API v2 client with monotonic week tracking and fault isolation."""

    def __init__(
        self,
        config_path: Path | None = None,
        demo_checkup_path: Path | None = None,
        api_key: str | None = None,
        fetcher: Any | None = None,
        cache_dir: Path | None = None,
    ) -> None:
        self.config_path = config_path or DEFAULT_CONFIG_PATH
        self.demo_checkup_path = demo_checkup_path or DEFAULT_DEMO_CHECKUP_PATH
        self.config = self._load_json(self.config_path)
        self._explicit_api_key = api_key
        self._fetcher = fetcher
        self._cache_lock = threading.Lock()
        self._week_sync_lock = threading.Lock()
        self._cache: dict[str, dict[str, Any]] = {}
        self._active_week_by_lang: dict[str, str] = {}
        self._last_week_check_ts: dict[str, float] = {}
        self._week_refresh_history_by_key: dict[str, list[dict[str, str]]] = {}

        if cache_dir is not None:
            self.cache_dir: Path | None = Path(cache_dir)
        else:
            env_cache = os.environ.get("GENRANK_CACHE_DIR", "").strip()
            if env_cache:
                self.cache_dir = Path(env_cache)
            else:
                try:
                    self.cache_dir = Path(tempfile.gettempdir()) / "genrank_last_sip_cache"
                except Exception:
                    self.cache_dir = None
        if self.cache_dir is not None:
            try:
                self.cache_dir.mkdir(parents=True, exist_ok=True)
            except OSError:
                self.cache_dir = None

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

    def get_demo_checkup_results(self) -> dict[str, Any]:
        return self._load_json(self.demo_checkup_path)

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
                raw_path = raw_path.replace("{" + key + "}", urllib.parse.quote(str(val), safe="-_"))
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
        headers = {
            "Accept": "application/json",
            "User-Agent": "LastSip-GenRank/3.1 (+https://www.genrank.com)",
        }
        if api_key:
            headers[header_name] = f"{prefix}{api_key}"
        if etag:
            headers["If-None-Match"] = etag
        return headers

    @staticmethod
    def _validate_target_url(url: str) -> str | None:
        parsed = urllib.parse.urlparse(url)
        allowed_hosts = {"www.genrank.com", "genrank.com", "api.genrank.com"}
        if parsed.scheme != "https" or (parsed.hostname or "").lower() not in allowed_hosts:
            return "Blocked target host: only https://www.genrank.com (or genrank.com / api.genrank.com) is permitted."
        return None

    @staticmethod
    def _key_scope_id(api_key: str) -> str:
        return hashlib.sha256((api_key or "").encode("utf-8")).hexdigest()[:12]

    @classmethod
    def _cache_scope_key(cls, url: str, api_key: str) -> str:
        return f"{cls._key_scope_id(api_key)}|{url}"

    @classmethod
    def _week_scope_key(cls, api_key: str, language: str = "ko") -> str:
        return f"{cls._key_scope_id(api_key)}:{language}"

    def get_week_refresh_history(self, override_key: str | None = None) -> list[dict[str, str]]:
        key_id = self._key_scope_id(self.resolve_api_key(override_key))
        with self._cache_lock:
            return list(self._week_refresh_history_by_key.get(key_id, []))

    def _disk_cache_path(self, cache_key: str) -> Path | None:
        if not self.cache_dir:
            return None
        digest = hashlib.sha256(cache_key.encode("utf-8")).hexdigest()[:24]
        return self.cache_dir / f"{digest}.json"

    def _read_disk_cache(self, cache_key: str) -> dict[str, Any] | None:
        path = self._disk_cache_path(cache_key)
        if not path or not path.is_file():
            return None
        try:
            stored = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(stored, dict) and isinstance(stored.get("data"), dict):
                return stored
        except Exception:
            return None
        return None

    def _write_disk_cache_atomic(
        self, cache_key: str, url: str, data: dict[str, Any], etag: str | None, week_start: str
    ) -> None:
        path = self._disk_cache_path(cache_key)
        if not path:
            return
        tmp_path = path.with_name(f"{path.stem}.{uuid.uuid4().hex[:10]}.tmp")
        try:
            payload = {
                "url": url,
                "saved_at": time.time(),
                "etag": etag,
                "week_start": week_start,
                "data": data,
            }
            tmp_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            os.replace(str(tmp_path), str(path))
        except OSError:
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                pass

    @staticmethod
    def _extract_week(data: Any) -> str:
        if not isinstance(data, dict):
            return ""
        if data.get("week_start") and isinstance(data["week_start"], str):
            return data["week_start"].strip()
        meta = data.get("meta")
        if isinstance(meta, dict) and isinstance(meta.get("week_start"), str):
            return meta["week_start"].strip()
        runs = data.get("runs")
        if isinstance(runs, list):
            wks = [
                r["week_start"].strip()
                for r in runs
                if isinstance(r, dict) and isinstance(r.get("week_start"), str) and r["week_start"].strip()
            ]
            if wks:
                return sorted(wks)[-1]
        return ""

    @staticmethod
    def _validate_question_payload(data: Any) -> None:
        """Validate live /questions/{slug}/results structure BEFORE replacing valid cache."""
        if not isinstance(data, dict):
            raise GenRankAPIError("bad_json", "API 응답이 올바른 JSON 객체가 아닙니다.")
        responses = data.get("responses")
        if not isinstance(responses, list):
            raise GenRankAPIError("bad_json", "API 응답에 responses 배열이 누락되었습니다.")
        if len(responses) == 0:
            raise GenRankAPIError("empty", "이 지역은 이번 주 확인 가능한 답변이 없습니다.")

    def _get_cached_entry(self, cache_key: str) -> dict[str, Any] | None:
        with self._cache_lock:
            entry = self._cache.get(cache_key)
            if entry is not None:
                return entry
        disk = self._read_disk_cache(cache_key)
        if disk is not None:
            with self._cache_lock:
                # Re-check inside lock so disk never overwrites fresher memory entry
                existing = self._cache.get(cache_key)
                if existing is not None and float(existing.get("ts") or 0.0) >= float(disk.get("saved_at") or 0.0):
                    return existing
                self._cache[cache_key] = {
                    "ts": float(disk.get("saved_at") or 0.0),
                    "etag": disk.get("etag"),
                    "week_start": str(disk.get("week_start") or ""),
                    "data": disk["data"],
                }
                return self._cache[cache_key]
        return None

    def _http_fetch_json(
        self,
        url: str,
        api_key: str,
        etag: str | None = None,
        timeout_override: float | None = None,
    ) -> tuple[dict[str, Any] | None, str | None, bool]:
        if self._fetcher is not None:
            try:
                raw = self._fetcher(url, self._build_headers(api_key, etag))
            except TimeoutError as exc:
                raise GenRankAPIError("timeout", f"응답 시간 초과: {exc}") from exc
            except GenRankAPIError:
                raise
            except Exception as exc:
                raise GenRankAPIError("network", str(exc)) from exc
            if not isinstance(raw, dict):
                raise GenRankAPIError("bad_json", "API 응답이 올바른 JSON 객체 형식이 아닙니다.")
            return raw, None, False

        err = self._validate_target_url(url)
        if err:
            raise GenRankAPIError("network", err)

        timeout = float(timeout_override or self.config.get("ssr_timeout_seconds", 8))
        req = urllib.request.Request(url, headers=self._build_headers(api_key, etag), method="GET")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = resp.read().decode("utf-8", errors="replace")
                try:
                    parsed = json.loads(body)
                except json.JSONDecodeError as exc:
                    raise GenRankAPIError("bad_json", f"JSON 파싱 실패: {exc}") from exc
                if not isinstance(parsed, dict):
                    raise GenRankAPIError("bad_json", "API 응답이 JSON 객체가 아닙니다.")
                return parsed, resp.headers.get("ETag"), False
        except urllib.error.HTTPError as exc:
            if exc.code == 304:
                return None, etag, True
            if exc.code == 429:
                raise GenRankAPIError("rate_limit", "요청 한도 초과(HTTP 429)", status_code=429) from exc
            if exc.code == 404:
                raise GenRankAPIError("not_found", "해당 지역/질문 데이터가 존재하지 않습니다(HTTP 404)", status_code=404) from exc
            raise GenRankAPIError("server_error", f"GenRank API 오류(HTTP {exc.code})", status_code=exc.code) from exc
        except (TimeoutError, socket.timeout) as exc:
            raise GenRankAPIError("timeout", f"GenRank 응답 시간 초과({timeout:.0f}초)", status_code=0) from exc
        except urllib.error.URLError as exc:
            if isinstance(exc.reason, (TimeoutError, socket.timeout)):
                raise GenRankAPIError("timeout", "GenRank 네트워크 시간 초과") from exc
            raise GenRankAPIError("network", f"네트워크 연결 실패: {exc.reason}") from exc
        except (http.client.HTTPException, OSError) as exc:
            raise GenRankAPIError("network", f"응답 수신 중 연결이 중단되었습니다: {exc}") from exc

    def sync_latest_week(self, api_key: str, language: str = "ko", force: bool = False) -> tuple[str, bool]:
        """Serialized, monotonic check against GET /api/v2/runs scoped by credential so distinct keys never leak."""
        interval = float(self.config.get("week_check_interval_seconds", 1800))
        key_id = self._key_scope_id(api_key)
        scope = self._week_scope_key(api_key, language)
        with self._week_sync_lock:
            now = time.monotonic()
            with self._cache_lock:
                last_ts = self._last_week_check_ts.get(scope, 0.0)
                known = self._active_week_by_lang.get(scope, "")
            if not force and known and (now - last_ts) < interval:
                return known, False

            runs_url = self.build_url("runs", query={"language": language, "weeks": 4})
            latest = known
            try:
                data, _, _ = self._http_fetch_json(runs_url, api_key, timeout_override=5.0)
                if data:
                    detected = self._extract_week(data)
                    # Monotonic guard: never allow a delayed older week to overwrite a newer week!
                    if detected and (not known or detected >= known):
                        latest = detected
            except GenRankAPIError:
                pass

            changed = False
            with self._cache_lock:
                self._last_week_check_ts[scope] = time.monotonic()
                prev = self._active_week_by_lang.get(scope, "")
                if latest and latest > prev:
                    if prev:
                        changed = True
                        hist = self._week_refresh_history_by_key.setdefault(key_id, [])
                        hist.append(
                            {
                                "from_week": prev,
                                "to_week": latest,
                                "detected_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                            }
                        )
                        self._week_refresh_history_by_key[key_id] = hist[-10:]
                    self._active_week_by_lang[scope] = latest
                elif latest and not prev:
                    self._active_week_by_lang[scope] = latest
            return latest, changed

    def fetch_with_stale_fallback(
        self,
        url: str,
        api_key: str,
        expected_week: str = "",
        validate_question: bool = False,
        timeout_override: float | None = None,
    ) -> tuple[dict[str, Any] | None, dict[str, Any]]:
        """Fetch live JSON; validate before replacing cache; preserve valid cache on empty/fault."""
        ttl = float(self.config.get("cache_ttl_seconds", 3600))
        now_wall = time.time()
        cache_key = self._cache_scope_key(url, api_key)
        prior = self._get_cached_entry(cache_key)

        if prior is not None:
            age = now_wall - float(prior.get("ts") or 0.0)
            prior_wk = str(prior.get("week_start") or "")
            # If expected_week is known, require exact match; never treat untagged cache as current!
            week_ok = (not expected_week) or (bool(prior_wk) and prior_wk == expected_week)
            if week_ok and age < ttl:
                return prior["data"], {
                    "state": "live",
                    "from_cache": True,
                    "week_start": prior_wk,
                    "error_kind": None,
                    "error_message": None,
                }

        etag = prior.get("etag") if prior else None
        try:
            fresh, new_etag, not_mod = self._http_fetch_json(
                url, api_key, etag=etag, timeout_override=timeout_override
            )
            if not_mod and prior is not None:
                prior_wk = str(prior.get("week_start") or "")
                # If a newer week is expected but upstream returned 304 for an older week, mark stale honestly
                if expected_week and prior_wk and prior_wk != expected_week:
                    return prior["data"], {
                        "state": "stale",
                        "from_cache": True,
                        "week_start": prior_wk,
                        "stale_week_start": prior_wk,
                        "error_kind": "week_lag",
                        "error_message": f"새 측정 주({expected_week})가 아직 반영되지 않아 이전 주차({prior_wk}) 데이터를 표시합니다.",
                    }
                with self._cache_lock:
                    self._cache[cache_key] = {"ts": now_wall, "etag": new_etag, "week_start": prior_wk, "data": prior["data"]}
                return prior["data"], {
                    "state": "live",
                    "from_cache": True,
                    "week_start": prior_wk,
                    "error_kind": None,
                    "error_message": None,
                }

            if validate_question:
                self._validate_question_payload(fresh)
            assert fresh is not None
            actual_wk = self._extract_week(fresh)
            prior_wk = str(prior.get("week_start") or "") if prior is not None else ""

            # If a newer week is expected from /runs, never label an older/untagged HTTP 200 response as 'live'
            # and never regress a fresher cached entry.
            if expected_week and (not actual_wk or actual_wk < expected_week):
                if prior is not None and prior_wk >= expected_week:
                    return prior["data"], {
                        "state": "live",
                        "from_cache": True,
                        "week_start": prior_wk,
                        "error_kind": None,
                        "error_message": None,
                    }
                if actual_wk and (not prior_wk or actual_wk >= prior_wk):
                    with self._cache_lock:
                        self._cache[cache_key] = {"ts": now_wall, "etag": new_etag, "week_start": actual_wk, "data": fresh}
                    self._write_disk_cache_atomic(cache_key, url, fresh, new_etag, actual_wk)
                return fresh, {
                    "state": "stale",
                    "from_cache": False,
                    "week_start": actual_wk,
                    "stale_week_start": actual_wk or "미확인",
                    "error_kind": "week_lag",
                    "error_message": (
                        f"새 측정 주({expected_week})가 아직 질문 응답에 반영되지 않아 "
                        f"이전 주차({actual_wk or '미확인'}) 데이터를 표시합니다."
                    ),
                }

            with self._cache_lock:
                self._cache[cache_key] = {"ts": now_wall, "etag": new_etag, "week_start": actual_wk, "data": fresh}
            self._write_disk_cache_atomic(cache_key, url, fresh, new_etag, actual_wk)
            return fresh, {
                "state": "live",
                "from_cache": False,
                "week_start": actual_wk,
                "error_kind": None,
                "error_message": None,
            }
        except GenRankAPIError as exc:
            if exc.kind != "not_found" and prior is not None:
                stale_age = now_wall - float(prior.get("ts") or 0.0)
                if stale_age <= MAX_STALE_AGE_SECONDS:
                    return prior["data"], {
                        "state": "stale",
                        "from_cache": True,
                        "week_start": str(prior.get("week_start") or ""),
                        "stale_week_start": str(prior.get("week_start") or ""),
                        "stale_age_minutes": int(round(stale_age / 60.0)),
                        "error_kind": exc.kind,
                        "error_message": str(exc),
                    }
            return None, {
                "state": exc.kind,
                "from_cache": False,
                "week_start": expected_week if exc.kind != "not_found" else "",
                "error_kind": exc.kind,
                "error_message": str(exc),
            }

    def get_regional_checkup_results(
        self,
        region_slug: str = "seoul-gangnam",
        override_key: str | None = None,
        language: str = "ko",
        allow_demo_without_key: bool = True,
    ) -> tuple[dict[str, Any] | None, dict[str, Any]]:
        """Load live GET /api/v2/questions/services-health-checkup--{region}/results with honest diagnostics."""
        api_key = self.resolve_api_key(override_key)
        q_slug = f"services-health-checkup--{region_slug}"
        if not api_key:
            if allow_demo_without_key and region_slug == "seoul-gangnam":
                demo = self.get_demo_checkup_results()
                return demo, {
                    "state": "demo",
                    "auth_configured": False,
                    "week_start": str(demo.get("week_start") or ""),
                    "week_refresh_history": self.get_week_refresh_history(override_key),
                    "error_kind": "no_key",
                    "error_message": "GENRANK_API_KEY가 연결되지 않아 강남 오프라인 데모 예시를 표시하고 있습니다.",
                }
            return None, {
                "state": "no_key",
                "auth_configured": False,
                "week_start": "",
                "week_refresh_history": self.get_week_refresh_history(override_key),
                "error_kind": "no_key",
                "error_message": "GENRANK_API_KEY 환경 변수가 설정되지 않아 실시간 지역 데이터를 조회할 수 없습니다.",
            }

        latest_week, week_changed = self.sync_latest_week(api_key, language=language)
        url = self.build_url("question_results", path_params={"slug": q_slug}, query={"language": language})
        data, diag = self.fetch_with_stale_fallback(
            url, api_key, expected_week=latest_week, validate_question=True
        )
        diag["auth_configured"] = True
        diag["week_changed"] = week_changed
        diag["week_refresh_history"] = self.get_week_refresh_history(override_key)
        diag["api_url"] = url
        return data, diag

    def get_nationwide_checkup_results(
        self,
        region_slugs: list[str],
        override_key: str | None = None,
        language: str = "ko",
    ) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
        """Fetch/cache all featured Korean regions concurrently for live nationwide AI audit.

        When GENRANK_API_KEY is absent, honestly returns only the offline Gangnam demo
        without fabricating other regions.
        """
        api_key = self.resolve_api_key(override_key)
        if not api_key:
            demo = self.get_demo_checkup_results()
            return {"seoul-gangnam": demo}, {
                "state": "demo",
                "auth_configured": False,
                "regions_requested": len(region_slugs),
                "regions_loaded": 1,
                "regions_failed": max(0, len(region_slugs) - 1),
                "week_start": str(demo.get("week_start") or ""),
                "week_refresh_history": self.get_week_refresh_history(override_key),
                "error_kind": "no_key",
                "error_message": "GENRANK_API_KEY가 연결되지 않아 강남 오프라인 데모 1개 지역만 집계했습니다.",
            }

        latest_week, week_changed = self.sync_latest_week(api_key, language=language)
        loaded: dict[str, dict[str, Any]] = {}
        failed_regions: list[str] = []
        any_stale = False
        observed_week = latest_week

        def _load_one(rslug: str) -> tuple[str, dict[str, Any] | None, dict[str, Any]]:
            q_slug = f"services-health-checkup--{rslug}"
            url = self.build_url("question_results", path_params={"slug": q_slug}, query={"language": language})
            data, d = self.fetch_with_stale_fallback(
                url, api_key, expected_week=latest_week, validate_question=True, timeout_override=5.5
            )
            return rslug, data, d

        max_w = min(8, max(1, len(region_slugs)))
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_w) as pool:
            futs = [pool.submit(_load_one, rs) for rs in region_slugs]
            for fut in concurrent.futures.as_completed(futs):
                try:
                    rslug, data, d = fut.result()
                except Exception:
                    continue
                if data is not None:
                    loaded[rslug] = data
                    if d.get("state") == "stale":
                        any_stale = True
                    wk = str(d.get("week_start") or "")
                    if wk and (not observed_week or wk > observed_week):
                        observed_week = wk
                else:
                    failed_regions.append(rslug)

        if not loaded:
            return {}, {
                "state": "network",
                "auth_configured": True,
                "regions_requested": len(region_slugs),
                "regions_loaded": 0,
                "regions_failed": len(region_slugs),
                "week_start": observed_week,
                "week_changed": week_changed,
                "week_refresh_history": self.get_week_refresh_history(override_key),
                "error_kind": "network",
                "error_message": "전국 지역 GenRank 응답을 불러오지 못했습니다.",
            }

        raw_weeks = [self._extract_week(d) for d in loaded.values()]
        observed_weeks = {w for w in raw_weeks if w}
        has_missing_week = any(not w for w in raw_weeks)
        if (
            len(observed_weeks) > 1
            or (latest_week and observed_weeks and observed_weeks != {latest_week})
            or (has_missing_week and (bool(latest_week) or bool(observed_weeks)))
        ):
            any_stale = True

        state = "stale" if any_stale else "live"
        return loaded, {
            "state": state,
            "auth_configured": True,
            "expected_week": latest_week,
            "regions_requested": len(region_slugs),
            "regions_loaded": len(loaded),
            "regions_failed": len(failed_regions),
            "failed_regions": sorted(failed_regions),
            "week_start": observed_week,
            "week_changed": week_changed,
            "week_refresh_history": self.get_week_refresh_history(override_key),
            "error_kind": "week_lag" if any_stale else ("partial" if failed_regions else None),
            "error_message": (
                "일부 지역의 측정 주가 달라 최신 동일 주차 지역만 합산했습니다."
                if any_stale
                else (f"{len(failed_regions)}개 지역 응답 지연" if failed_regions else None)
            ),
        }

    def list_cached_center_urls(self, override_key: str | None = None) -> list[str]:
        """Return verified /e/{region}/{slug} paths discovered from healthy cached regional responses for the active key."""
        urls: list[str] = []
        seen: set[str] = set()
        prefix = f"{self._key_scope_id(self.resolve_api_key(override_key))}|"
        with self._cache_lock:
            entries = list(self._cache.items())
        for cache_key, entry in entries:
            if not cache_key.startswith(prefix):
                continue
            url = cache_key[len(prefix):]
            if "services-health-checkup--" not in url:
                continue
            try:
                part = url.split("services-health-checkup--", 1)[1]
                region_slug = part.split("/", 1)[0]
                data = entry.get("data") or {}
                for resp in data.get("responses", []) or []:
                    if not isinstance(resp, dict) or resp.get("status") != "ok":
                        continue
                    for ent in resp.get("entities", []) or []:
                        if isinstance(ent, dict) and ent.get("slug"):
                            p = f"/e/{urllib.parse.quote(region_slug, safe='-_')}/{urllib.parse.quote(str(ent['slug']), safe='-_')}"
                            if p not in seen:
                                seen.add(p)
                                urls.append(p)
            except Exception:
                continue
        return urls
