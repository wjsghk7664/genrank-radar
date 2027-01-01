"""Comprehensive unit, medical-safety, regression (all 14 audit cases), fault-injection,
week-cache concurrency, RFC 5545 ICS, Python 3.10 syntax, and SSR/SEO tests for 《마지막 한 모금》."""

from __future__ import annotations

import ast
import datetime as dt
import http.client
import json
import os
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from unittest import mock

APP_ROOT = Path(__file__).resolve().parent.parent
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

from api.genrank_client import GenRankAPIError, GenRankClient
from api.last_sip_pages import _render_glass_svg
from api.og_png import render_glass_og_png
from api.protocol_audit import (
    FEATURED_REGIONS,
    KST,
    audit_question_responses,
    build_last_sip_ics,
    compute_water_cutoff_for_exam,
    load_protocol_registry,
    match_official_protocol,
    parse_exam_date_iso,
)
from server import GenRankRadarServer


def _make_cache_dir() -> tuple[tempfile.TemporaryDirectory | None, Path | None]:
    try:
        td = tempfile.TemporaryDirectory()
        return td, Path(td.name)
    except OSError:
        return None, None


class MedicalSafetyAndProtocolRegressionTests(unittest.TestCase):
    def test_reject_wrong_hospital_branch(self) -> None:
        """P0-1: Wrong branches or out-of-region hospitals MUST NEVER match another branch's protocol."""
        reg = load_protocol_registry()
        protocols = reg["hospitals"]

        wrong_pairs = [
            ("분당서울대학교병원", "gg-bundang"),
            ("분당서울대학교병원", "seoul-gangnam"),
            ("인제대학교 부산백병원", "busan"),
            ("인제대학교 해운대백병원 일반(공단)검진", "busan-haeundae"),
            ("인제대학교 해운대백병원", "busan-haeundae"),
            ("충남대학교병원", "daejeon"),
            ("분당차병원", "gg-bundang"),
            ("칠곡경북대학교병원", "daegu"),
            ("용인세브란스병원", "seoul-gangnam"),
            ("하나로의료재단 종로센터", "seoul-gangnam"),
            ("창원삼성병원", "seoul-gangnam"),
            ("강남하트스캔", "seoul-gangnam"),
        ]
        for name, region in wrong_pairs:
            self.assertIsNone(
                match_official_protocol(name, region, protocols),
                f"Wrongly matched {name} in {region}!",
            )

        # Positive verified matches in exact allowed regions
        kmi = match_official_protocol("KMI 한국의학연구소 강남검진센터", "seoul-gangnam", protocols)
        gsev = match_official_protocol("강남세브란스병원 헬스체크업(건강증진센터)", "seoul-gangnam", protocols)
        snuh = match_official_protocol("서울대학교병원 헬스케어시스템 강남센터", "seoul-gangnam", protocols)
        smc = match_official_protocol("삼성서울병원 건강의학센터", "seoul-gangnam", protocols)
        h_hpc = match_official_protocol("해운대백병원 건강증진센터", "busan-haeundae", protocols)
        self.assertIsNotNone(kmi)
        self.assertIsNotNone(gsev)
        self.assertIsNotNone(snuh)
        self.assertIsNotNone(smc)
        self.assertIsNotNone(h_hpc)
        assert kmi is not None and gsev is not None and snuh is not None and smc is not None

        # Verify Samsung min(24:00, exam - 10h) -> 09:00 exam requires 23:00 (10h fast), NOT 24:00 (9h)!
        t_smc_09 = compute_water_cutoff_for_exam(smc, 9, 0)
        assert t_smc_09 is not None
        self.assertEqual(t_smc_09["water_axis_min"], 23 * 60)
        self.assertEqual(t_smc_09["water_fast_hours"], 10.0)

        # Verify Gangnam Severance (21:00 explicit water cutoff) vs SNUH Gangnam (01:00, 8h before) exact 4.0h spread at 09:00
        t_gsev = compute_water_cutoff_for_exam(gsev, 9, 0)
        t_snuh = compute_water_cutoff_for_exam(snuh, 9, 0)
        assert t_gsev is not None and t_snuh is not None
        self.assertEqual((t_snuh["water_axis_min"] - t_gsev["water_axis_min"]) / 60.0, 4.0)

        # Conditional hospitals (KMI, Hanaro, Intercare, GCiMED) MUST NEVER fabricate numeric AM water cutoff
        for cname in ("KMI 한국의학연구소 강남검진센터", "하나로의료재단 강남센터", "인터케어 건강검진센터", "GC녹십자아이메드 강남"):
            p = match_official_protocol(cname, "seoul-gangnam", protocols)
            self.assertIsNotNone(p)
            assert p is not None
            self.assertIsNone(compute_water_cutoff_for_exam(p, 9, 0), f"Conditional {cname} fabricated cutoff!")

    def test_pm_without_official_rule_returns_unknown(self) -> None:
        """P0-2: Afternoon checkups MUST return timing=None for hospitals lacking an official PM cutoff."""
        protocols = load_protocol_registry()["hospitals"]
        for cname in ("KMI 한국의학연구소 강남검진센터", "강남세브란스병원 헬스체크업", "삼성서울병원 건강의학센터", "GC녹십자아이메드 강남", "인터케어 건강검진센터"):
            p = match_official_protocol(cname, "seoul-gangnam", protocols)
            self.assertIsNotNone(p)
            assert p is not None
            self.assertIsNone(compute_water_cutoff_for_exam(p, 13, 30), f"{cname} wrongly applied AM rule to PM!")

        # Hospitals WITH verified PM rules compute exact PM timing
        snuh = match_official_protocol("서울대학교병원 헬스케어시스템 강남센터", "seoul-gangnam", protocols)
        kbsmc = match_official_protocol("강북삼성병원 건강의학부", "seoul-gangnam", protocols)
        assert snuh is not None and kbsmc is not None
        t_snuh_pm = compute_water_cutoff_for_exam(snuh, 13, 30)
        t_kbsmc_pm = compute_water_cutoff_for_exam(kbsmc, 13, 30)
        assert t_snuh_pm is not None and t_kbsmc_pm is not None
        # 13:30 - 8h = 05:30 (1440 + 330 = 1770), dinner 13:30 - 12h = 01:30 (1440 + 90 = 1530)
        self.assertEqual(t_snuh_pm["water_axis_min"], 1440 + 5 * 60 + 30)
        self.assertEqual(t_snuh_pm["dinner_axis_min"], 1440 + 1 * 60 + 30)
        self.assertEqual(t_kbsmc_pm["water_axis_min"], 1440)

    def test_unverified_to_verified_glass_transition(self) -> None:
        """P1: SVG MUST always render #glass-water-fill & #glass-water-surface even on unverified initial SSR."""
        unverified_center = {"identity_verified": False, "has_numeric_cutoff": False, "timing": None}
        svg_html = _render_glass_svg(unverified_center)
        self.assertIn('id="glass-water-fill"', svg_html)
        self.assertIn('id="glass-water-surface"', svg_html)
        self.assertIn('id="glass-cutoff-line"', svg_html)
        self.assertIn('id="glass-fasting-zone"', svg_html)
        self.assertIn('height="0.0"', svg_html)

    def test_missing_status_is_excluded(self) -> None:
        """3-2 & 3-3: Exclude missing/non-string responses and classify all 4 fasting/water categories accurately."""
        raw = {
            "question": {"slug": "services-health-checkup--seoul-gangnam", "text": "강남 건강검진"},
            "models": [
                {"model_id": "m1", "name": "M1"},
                {"model_id": "m2", "name": "M2"},
                {"model_id": "m3", "name": "M3"},
                {"model_id": "m4", "name": "M4"},
                {"model_id": "m5", "name": "M5"},
                {"model_id": "m6", "name": "M6"},
                {"model_id": "m7", "name": "M7"},
            ],
            "responses": [
                {"model_id": "m1", "status": "ok", "response_text": "KMI 추천합니다. 물은 21:00부터 금지됩니다.", "entities": []},
                {"model_id": "m2", "status": "ok", "response_text": "오전 9시 예약, 금식 여부는 문의하세요.", "entities": []},
                {"model_id": "m3", "status": "ok", "response_text": "물은 당일 아침부터 삼가세요.", "entities": []},
                {"model_id": "m4", "status": "ok", "response_text": "12시간 공복 유지가 필요합니다.", "entities": []},
                {"model_id": "m5", "status": "ok", "response_text": "물은 마시지 마세요.", "entities": []},
                {"model_id": "m6", "response_text": "상태 누락 응답", "entities": []},
                {"model_id": "m7", "status": "ok", "response_text": {"nested": "not a string"}, "entities": []},
            ],
        }
        audit = audit_question_responses(raw, "seoul-gangnam", "강남", exam_hour=9, exam_minute=0)
        st = audit["stats"]
        self.assertEqual(st["total_responses"], 7)
        self.assertEqual(st["eligible_responses"], 5)
        self.assertEqual(st["excluded_responses"], 2)
        self.assertEqual(st["water_specific_count"], 1)   # m1 only
        self.assertEqual(st["fasting_specific_count"], 1) # m4 only
        self.assertEqual(st["generic_count"], 3)          # m2, m3, m5
        self.assertEqual(st["none_count"], 0)
        # Missing week_start MUST remain "" (never fabricated as 2026-12-27!)
        self.assertEqual(audit["week_start"], "")

    def test_no_fabricated_entity_mentions(self) -> None:
        """3-1: Top-level entities without per-response mentions MUST set mentions=None (never 6, 5, 4...)."""
        raw = {
            "question": {"slug": "services-health-checkup--seoul-gangnam", "text": "강남"},
            "responses": [{"model_id": "m1", "status": "ok", "response_text": "강남 센터 안내입니다."}],
            "entities": [
                {"id": "a", "slug": "center-a", "name": "센터A"},
                {"id": "b", "slug": "center-b", "name": "센터B"},
            ],
        }
        audit = audit_question_responses(raw, "seoul-gangnam", "강남")
        self.assertEqual(len(audit["centers"]), 2)
        for c in audit["centers"]:
            self.assertIsNone(c["mentions"])

    def test_null_models_and_responses(self) -> None:
        """P1: models:null, responses:null, meta:null, question:null MUST NOT crash."""
        raw = {"question": None, "meta": None, "models": None, "responses": None, "entities": None}
        audit = audit_question_responses(raw, "seoul-gangnam", "강남")
        self.assertEqual(audit["stats"]["eligible_responses"], 0)
        self.assertEqual(audit["centers"], [])

    def test_midnight_and_year_boundary_kst(self) -> None:
        """P0-5: Year boundary (2027-01-01 exam -> 2026-12-31 evening cutoff) and midnight KST UTC conversion."""
        # KST 2026-12-31 23:30 -> defaults to tomorrow 2027-01-01
        d_eve, exp_eve = parse_exam_date_iso(None, now_kst=dt.datetime(2026, 12, 31, 23, 30, tzinfo=KST))
        self.assertEqual(d_eve, dt.date(2027, 1, 1))
        self.assertFalse(exp_eve)
        # KST 2027-01-01 00:30 -> defaults to today 2027-01-01
        d_after, _ = parse_exam_date_iso(None, now_kst=dt.datetime(2027, 1, 1, 0, 30, tzinfo=KST))
        self.assertEqual(d_after, dt.date(2027, 1, 1))

        # Build ICS for 2027-01-01 09:00 exam with dinner 2026-12-31 19:00 KST (10:00Z) and water 2027-01-01 01:00 KST (2026-12-31 16:00Z)
        ics = build_last_sip_ics(
            center_name="서울대학교병원 헬스케어시스템 강남센터",
            region_name_ko="강남",
            exam_date=dt.date(2027, 1, 1),
            exam_hour=9,
            exam_minute=0,
            dinner_axis_min=19 * 60,
            water_axis_min=25 * 60,
            official_url="https://healthcare.snuh.org/snuh/web/main/contents/SNUH-01-03-01",
            genrank_url="https://www.genrank.com/ko-kr/q/services-health-checkup--seoul-gangnam",
            week_start="2026-12-27",
        )
        self.assertIn("DTSTART:20261231T100000Z", ics)  # 2026-12-31 19:00 KST
        self.assertIn("DTSTART:20261231T160000Z", ics)  # 2027-01-01 01:00 KST
        self.assertIn("DTSTART:20270101T000000Z", ics)  # 2027-01-01 09:00 KST
        self.assertNotIn("TZID=", ics)

    def test_calendar_utf8_line_folding(self) -> None:
        """6: RFC 5545 Section 3.1 — every CRLF-delimited line MUST be <= 75 UTF-8 octets & merge equal cutoffs."""
        ics = build_last_sip_ics(
            center_name="KMI 한국의학연구소 강남검진센터, 종합건강검진; 특별안내",
            region_name_ko="강남",
            exam_date=dt.date(2026, 12, 30),
            exam_hour=9,
            exam_minute=0,
            dinner_axis_min=20 * 60,
            water_axis_min=20 * 60,  # identical -> MUST merge into 1 cutoff + 1 exam = 2 VEVENTs!
            official_url="https://www.kmi.or.kr/CHKINFO/NOTE",
            genrank_url="https://www.genrank.com/ko-kr/q/services-health-checkup--seoul-gangnam",
            week_start="2026-12-27",
        )
        self.assertEqual(ics.count("BEGIN:VEVENT"), 2)
        self.assertIn("검진 예약", ics)
        self.assertNotIn("검진 출발", ics)
        self.assertIn("\\,", ics)
        self.assertIn("\\;", ics)
        for line in ics.split("\r\n"):
            self.assertLessEqual(
                len(line.encode("utf-8")),
                75,
                f"ICS line exceeded 75 UTF-8 octets ({len(line.encode('utf-8'))}): {line!r}",
            )


class FaultInjectionAndWeekCacheTests(unittest.TestCase):
    def test_empty_payload_preserves_valid_cache(self) -> None:
        """4: Empty or malformed payload MUST NOT evict or overwrite a previously validated cache entry."""
        mode = {"step": "ok_w1"}

        def fake_fetcher(url: str, headers: dict[str, str]) -> dict:
            if "/runs" in url:
                return {"runs": [{"week_start": "2026-12-27"}]}
            if mode["step"] == "ok_w1":
                return {
                    "question": {"slug": "services-health-checkup--seoul-gangnam", "text": "강남"},
                    "week_start": "2026-12-27",
                    "responses": [{"model_id": "m1", "status": "ok", "response_text": "KMI 추천", "entities": [{"id": "1", "slug": "kmi", "name": "KMI 한국의학연구소", "rank": 1}]}],
                }
            if mode["step"] == "empty":
                return {"question": {"slug": "services-health-checkup--seoul-gangnam"}, "week_start": "2026-12-27", "responses": []}
            if mode["step"] == "429":
                raise GenRankAPIError("rate_limit", "HTTP 429", status_code=429)
            if mode["step"] == "500":
                raise GenRankAPIError("server_error", "HTTP 500", status_code=500)
            if mode["step"] == "timeout":
                raise TimeoutError("simulated timeout")
            return "bad-json"  # type: ignore[return-value]

        td, cdir = _make_cache_dir()
        try:
            c = GenRankClient(api_key="grk_test", fetcher=fake_fetcher, cache_dir=cdir)
            d1, diag1 = c.get_regional_checkup_results("seoul-gangnam")
            self.assertIsNotNone(d1)
            self.assertEqual(diag1["state"], "live")

            # Expire TTL (2h ago — past 1h TTL, well inside 14-day MAX_STALE_AGE_SECONDS)
            # and return empty array -> MUST preserve prior valid W1 cache with state='stale'!
            for entry in c._cache.values():
                entry["ts"] = time.time() - 7200.0
            mode["step"] = "empty"
            d2, diag2 = c.get_regional_checkup_results("seoul-gangnam")
            self.assertIsNotNone(d2)
            self.assertEqual(diag2["state"], "stale")
            self.assertEqual(len(d2["responses"]), 1)

            # Stale cache older than MAX_STALE_AGE_SECONDS (20 days) MUST NOT be served
            for entry in c._cache.values():
                entry["ts"] = time.time() - (20 * 24 * 3600)
            mode["step"] = "timeout"
            d_expired, diag_expired = c.get_regional_checkup_results("seoul-gangnam")
            self.assertIsNone(d_expired)
            self.assertEqual(diag_expired["state"], "timeout")

            # Cold-start faults on another region MUST report exact error state without faking live data
            for step, exp_state in (("429", "rate_limit"), ("500", "server_error"), ("timeout", "timeout"), ("bad", "bad_json")):
                mode["step"] = step
                df, diagf = c.get_regional_checkup_results("busan")
                self.assertIsNone(df)
                self.assertEqual(diagf["state"], exp_state)
        finally:
            if td is not None:
                td.cleanup()

    def test_concurrent_refresh_cannot_regress_week(self) -> None:
        """4: Out-of-order delayed week responses across concurrent threads MUST NEVER regress active week."""
        calls = {"n": 0}
        lock = threading.Lock()

        def racy_fetcher(url: str, headers: dict[str, str]) -> dict:
            with lock:
                calls["n"] += 1
                idx = calls["n"]
            if idx == 1:
                time.sleep(0.05)
                return {"runs": [{"week_start": "2026-12-20"}]}
            return {"runs": [{"week_start": "2026-12-27"}]}

        td, cdir = _make_cache_dir()
        try:
            c = GenRankClient(api_key="grk_race", fetcher=racy_fetcher, cache_dir=cdir)
            scope = c._week_scope_key("grk_race", "ko")
            c._active_week_by_lang[scope] = "2026-12-27"
            results: list[str] = []

            def worker() -> None:
                wk, _ = c.sync_latest_week("grk_race", force=True)
                results.append(wk)

            threads = [threading.Thread(target=worker) for _ in range(4)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()

            self.assertEqual(c._active_week_by_lang[scope], "2026-12-27")
            self.assertTrue(all(w == "2026-12-27" for w in results))
        finally:
            if td is not None:
                td.cleanup()

    def test_distinct_api_keys_do_not_leak_cache_or_week(self) -> None:
        """P1-6: Distinct X-GenRank-Api-Key credentials MUST NEVER share memory/disk cache or active weeks."""
        def scoped_fetcher(url: str, headers: dict[str, str]) -> dict:
            auth = headers.get("Authorization", "")
            if "/runs" in url:
                return {"runs": [{"week_start": "2026-12-27" if "key_A" in auth else "2026-12-20"}]}
            if "key_A" in auth:
                return {
                    "question": {"slug": "services-health-checkup--seoul-gangnam", "text": "강남"},
                    "week_start": "2026-12-27",
                    "responses": [
                        {
                            "model_id": "m1",
                            "status": "ok",
                            "response_text": "강남세브란스병원 추천",
                            "entities": [{"id": "1", "slug": "gangnam-severance", "name": "강남세브란스병원", "rank": 1}],
                        }
                    ],
                }
            return {
                "question": {"slug": "services-health-checkup--seoul-gangnam", "text": "강남"},
                "week_start": "2026-12-20",
                "responses": [
                    {
                        "model_id": "m1",
                        "status": "ok",
                        "response_text": "서울아산병원 추천",
                        "entities": [{"id": "2", "slug": "asan-hospital", "name": "서울아산병원", "rank": 1}],
                    }
                ],
            }

        td, cdir = _make_cache_dir()
        try:
            c = GenRankClient(api_key="key_A", fetcher=scoped_fetcher, cache_dir=cdir)
            d_a, diag_a = c.get_regional_checkup_results("seoul-gangnam", override_key="key_A")
            d_b, diag_b = c.get_regional_checkup_results("seoul-gangnam", override_key="key_B")
            self.assertIsNotNone(d_a)
            self.assertIsNotNone(d_b)
            self.assertEqual(diag_a["week_start"], "2026-12-27")
            self.assertEqual(diag_b["week_start"], "2026-12-20")
            self.assertEqual(d_a["responses"][0]["entities"][0]["slug"], "gangnam-severance")
            self.assertEqual(d_b["responses"][0]["entities"][0]["slug"], "asan-hospital")
            # Disk cache reload on a fresh client must also stay isolated per key
            c2 = GenRankClient(api_key="key_B", fetcher=scoped_fetcher, cache_dir=cdir)
            d_b2, _ = c2.get_regional_checkup_results("seoul-gangnam", override_key="key_B")
            self.assertEqual(d_b2["responses"][0]["entities"][0]["slug"], "asan-hospital")
            # Cached center URLs stay isolated per credential
            urls_a = c.list_cached_center_urls(override_key="key_A")
            urls_b = c.list_cached_center_urls(override_key="key_B")
            self.assertIn("/e/seoul-gangnam/gangnam-severance", urls_a)
            self.assertNotIn("/e/seoul-gangnam/asan-hospital", urls_a)
            self.assertIn("/e/seoul-gangnam/asan-hospital", urls_b)
            self.assertNotIn("/e/seoul-gangnam/gangnam-severance", urls_b)
        finally:
            if td is not None:
                td.cleanup()

    def test_nationwide_progressive_rollover_not_pinned(self) -> None:
        """P1-6: Progressive weekly rollover (1/16 -> all regions updated) MUST reflect immediately without 5-min stale pinning."""
        phase = {"rolled": 1}

        def rollover_fetcher(url: str, headers: dict[str, str]) -> dict:
            if "/runs" in url:
                return {"runs": [{"week_start": "2026-12-27"}]}
            is_first = "seoul-gangnam" in url
            wk = "2026-12-27" if (phase["rolled"] >= 2 or is_first) else "2026-12-20"
            return {
                "question": {"slug": "services-health-checkup--region", "text": "건강검진"},
                "week_start": wk,
                "responses": [
                    {
                        "model_id": "m1",
                        "status": "ok",
                        "response_text": "서울대학교병원 강남센터 추천",
                        "entities": [{"id": "1", "slug": "snuh-gangnam", "name": "서울대학교병원 헬스케어시스템 강남센터", "rank": 1}],
                    }
                ],
            }

        td, cdir = _make_cache_dir()
        try:
            c = GenRankClient(api_key="grk_rollover", fetcher=rollover_fetcher, cache_dir=cdir)
            httpd = GenRankRadarServer(("127.0.0.1", 0), client=c)
            port = httpd.server_address[1]
            t = threading.Thread(target=httpd.serve_forever, daemon=True)
            t.start()
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/nationwide", timeout=5) as r1:
                    body1 = json.loads(r1.read().decode("utf-8"))
                self.assertEqual(body1["nationwide"]["regions_count"], 1)
                self.assertEqual(body1["diag"]["state"], "stale")

                # Now remaining regions finish rolling over to 2026-12-27 — must update immediately!
                phase["rolled"] = 2
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/nationwide", timeout=5) as r2:
                    body2 = json.loads(r2.read().decode("utf-8"))
                self.assertEqual(body2["nationwide"]["regions_count"], len(FEATURED_REGIONS))
                self.assertEqual(body2["diag"]["state"], "live")
            finally:
                httpd.shutdown()
                httpd.server_close()
        finally:
            if td is not None:
                td.cleanup()

    def test_upstream_404_vs_empty_and_http_200_week_lag(self) -> None:
        """P1-10 & Cache: Upstream 404 returns HTTP 404 (not 200/503), while HTTP 200 old week is marked stale."""
        def fake_fetcher(url: str, headers: dict[str, str]) -> dict:
            if "/runs" in url:
                return {"runs": [{"week_start": "2026-12-27"}]}
            if "busan" in url:
                raise GenRankAPIError("not_found", "HTTP 404", status_code=404)
            # Older week returned with HTTP 200 when /runs already says 2026-12-27
            return {
                "question": {"slug": "services-health-checkup--seoul-gangnam", "text": "강남"},
                "week_start": "2026-12-20",
                "responses": [
                    {
                        "model_id": "m1",
                        "status": "ok",
                        "response_text": "KMI 추천",
                        "entities": [{"id": "1", "slug": "kmi", "name": "KMI 한국의학연구소", "rank": 1}],
                    }
                ],
            }

        td, cdir = _make_cache_dir()
        try:
            c = GenRankClient(api_key="grk_404_test", fetcher=fake_fetcher, cache_dir=cdir)
            d_lag, diag_lag = c.get_regional_checkup_results("seoul-gangnam")
            self.assertIsNotNone(d_lag)
            self.assertEqual(diag_lag["state"], "stale")
            self.assertEqual(diag_lag["error_kind"], "week_lag")
            self.assertEqual(diag_lag["week_start"], "2026-12-20")

            httpd = GenRankRadarServer(("127.0.0.1", 0), client=c)
            th = threading.Thread(target=httpd.serve_forever, daemon=True)
            th.start()
            try:
                base = f"http://127.0.0.1:{httpd.server_address[1]}"
                for u in ("/r/busan", "/q/services-health-checkup--busan", "/evidence/busan", "/calendar/last-sip.ics?region=busan"):
                    try:
                        urllib.request.urlopen(base + u, timeout=5)
                        self.fail(f"Expected HTTP 404 for {u}")
                    except urllib.error.HTTPError as exc:
                        self.assertEqual(exc.code, 404, f"Expected 404 for {u}, got {exc.code}")
            finally:
                httpd.shutdown()
                httpd.server_close()
        finally:
            if td is not None:
                td.cleanup()

    def test_incomplete_read_handled_as_network_503_not_crash(self) -> None:
        """Round 3 P1-2: Mid-stream http.client.IncompleteRead MUST be converted into GenRankAPIError('network') -> HTTP 503."""
        class TruncatedResp:
            headers: dict[str, str] = {}

            def __enter__(self) -> "TruncatedResp":
                return self

            def __exit__(self, exc_type, exc, tb) -> None:
                return None

            def read(self) -> bytes:
                raise http.client.IncompleteRead(b'{"runs":', 64)

        td, cdir = _make_cache_dir()
        try:
            c = GenRankClient(api_key="grk_trunc_test", cache_dir=cdir)
            with mock.patch("urllib.request.urlopen", return_value=TruncatedResp()):
                data, diag = c.get_regional_checkup_results("busan")
                self.assertIsNone(data)
                self.assertEqual(diag["state"], "network")
        finally:
            if td is not None:
                td.cleanup()

    def test_demo_cannot_masquerade_as_other_region(self) -> None:
        """3-4: Without API key, only seoul-gangnam returns state='demo'; busan MUST return state='no_key'."""
        old_key = os.environ.pop("GENRANK_API_KEY", None)
        try:
            td, cdir = _make_cache_dir()
            try:
                c = GenRankClient(api_key="", cache_dir=cdir)
                d_gn, diag_gn = c.get_regional_checkup_results("seoul-gangnam")
                self.assertIsNotNone(d_gn)
                self.assertEqual(diag_gn["state"], "demo")

                d_bs, diag_bs = c.get_regional_checkup_results("busan")
                self.assertIsNone(d_bs)
                self.assertEqual(diag_bs["state"], "no_key")
            finally:
                if td is not None:
                    td.cleanup()
        finally:
            if old_key is not None:
                os.environ["GENRANK_API_KEY"] = old_key


class HttpSsrRegressionAndSecurityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        os.environ["GENRANK_RADAR_QUIET"] = "1"
        cls.old_key = os.environ.pop("GENRANK_API_KEY", None)
        cls.td, cls.cdir = _make_cache_dir()
        cls.httpd = GenRankRadarServer(("127.0.0.1", 0), client=GenRankClient(api_key="", cache_dir=cls.cdir))
        cls.base_url = f"http://127.0.0.1:{cls.httpd.server_address[1]}"
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.httpd.shutdown()
        cls.httpd.server_close()
        if cls.td is not None:
            cls.td.cleanup()
        if cls.old_key is not None:
            os.environ["GENRANK_API_KEY"] = cls.old_key

    def _get(self, path: str) -> tuple[int, dict[str, str], bytes]:
        try:
            with urllib.request.urlopen(self.base_url + path, timeout=5) as resp:
                return resp.status, dict(resp.headers.items()), resp.read()
        except urllib.error.HTTPError as exc:
            return exc.code, dict(exc.headers.items()), exc.read()

    def test_1330_exam_consistent_across_ssr_js_ics(self) -> None:
        """P0-3: 13:30 afternoon appointment MUST yield 05:30 water cutoff consistently across SSR, card, and ICS."""
        snuh_slug = urllib.parse.quote("서울대학교병원-헬스케어시스템-강남센터-seoul-gangnam")
        qs = f"region=seoul-gangnam&center={snuh_slug}&time=13:30&date=2026-12-30"

        code_r, _, raw_r = self._get(f"/?center={snuh_slug}&time=13:30&date=2026-12-30")
        html_r = raw_r.decode("utf-8")
        self.assertEqual(code_r, 200)
        self.assertIn("오전 5:30", html_r)
        self.assertIn("오후 1:30", html_r)
        self.assertNotIn("오전 13시", html_r)

        code_c, h_c, raw_c = self._get(f"/card?{qs}")
        html_c = raw_c.decode("utf-8")
        self.assertEqual(code_c, 200)
        self.assertIn("오전 5:30", html_c)
        self.assertIn("오후 1:30", html_c)
        self.assertIn("noindex, nofollow", html_c)
        self.assertIn("no-store", h_c.get("Cache-Control", "").lower())
        # Round 3 P1-1: Topbar links on /card MUST preserve center, time, and date!
        self.assertIn("time=13%3A30&amp;date=2026-12-30#hospital-spread", html_c)

        code_i, h_i, raw_i = self._get(f"/calendar/last-sip.ics?{qs}")
        ics_txt = raw_i.decode("utf-8")
        self.assertEqual(code_i, 200)
        self.assertIn("no-store", h_i.get("Cache-Control", "").lower())
        # 2026-12-30 01:30 KST = 2026-12-29 16:30Z; 05:30 KST = 20:30Z; 13:30 KST = 04:30Z
        self.assertIn("DTSTART:20261229T163000Z", ics_txt)
        self.assertIn("DTSTART:20261229T203000Z", ics_txt)
        self.assertIn("DTSTART:20261230T043000Z", ics_txt)

    def test_expired_shared_center_never_falls_back(self) -> None:
        """P0-4: Missing/expired center on /, /r/, /card, /e/, and /calendar/last-sip.ics MUST return 404."""
        for url in (
            "/?center=nonexistent-hospital-slug&time=13:30&date=2026-12-30",
            "/r/seoul-gangnam?center=nonexistent-hospital-slug&time=13:30&date=2026-12-30",
            "/card?region=seoul-gangnam&center=nonexistent-hospital-slug&time=09:00",
            "/calendar/last-sip.ics?region=seoul-gangnam&center=nonexistent-hospital-slug&time=09:00",
            "/e/seoul-gangnam/nonexistent-hospital-slug",
        ):
            code, _, body = self._get(url)
            self.assertEqual(code, 404, f"Expected 404 for {url}, got {code}")
            self.assertNotIn("KMI 한국의학연구소", body.decode("utf-8", errors="ignore"))

    def test_missing_saved_center_does_not_restore_appointment_on_default_center(self) -> None:
        """Round 2 P0 regression: Saved booking restoration in app.js MUST atomically require center + time + date."""
        js_txt = (APP_ROOT / "static" / "app.js").read_text(encoding="utf-8")
        idx_matched = js_txt.index("if (matched && validTime && validDate) {")
        idx_else = js_txt.index("} else {", idx_matched)
        matched_block = js_txt[idx_matched:idx_else]
        self.assertIn("activeSlug = matched.slug;", matched_block)
        self.assertIn("examTimeHhmm = savedBooking.examTimeHhmm;", matched_block)
        self.assertIn("examDateIso = savedBooking.examDateIso;", matched_block)
        self.assertIn("window.localStorage.removeItem(bookingKey);", js_txt[idx_else : idx_else + 350])

    def test_ssr_routes_seo_status_codes_and_csp(self) -> None:
        """Verify HTTP 200/400/404/503, CSP header, demo banner, mobile details excerpts, OG PNG, sitemap."""
        code, headers, raw = self._get("/")
        html = raw.decode("utf-8")
        self.assertEqual(code, 200)
        self.assertIn("Content-Security-Policy", headers)
        self.assertIn("오프라인 데모 모드", html)
        self.assertIn("예약 병원의 안내문이 우선합니다. 약 복용은 임의로 변경하지 마세요.", html)
        self.assertIn("출처: GenRank.com", html)
        self.assertIn('class="mobile-excerpt"', html)
        self.assertNotIn("onclick=", html)
        self.assertNotIn("GenRank 강남 #1", html)

        # Invalid exam time or date -> HTTP 400
        c400_t, _, _ = self._get("/?time=25:99")
        self.assertEqual(c400_t, 400)
        c400_d, _, _ = self._get("/?date=not-a-date")
        self.assertEqual(c400_d, 400)
        c400_ics, _, _ = self._get("/calendar/last-sip.ics?region=seoul-gangnam&time=03:00")
        self.assertEqual(c400_ics, 400)

        # Invalid /q/ slug -> HTTP 404 (NEVER maps to Gangnam!)
        c404_q, _, _ = self._get("/q/invalid-question-slug")
        self.assertEqual(c404_q, 404)

        # Non-Gangnam region without API key -> HTTP 503 (never masquerades as Gangnam demo!)
        c503_r, _, _ = self._get("/r/busan")
        self.assertEqual(c503_r, 503)
        c503_ics, _, _ = self._get("/calendar/last-sip.ics?region=busan&time=09:00")
        self.assertEqual(c503_ics, 503)

        # Sitemap XML valid & excludes /card; OG PNG valid
        c_map, _, b_map = self._get("/sitemap.xml")
        self.assertEqual(c_map, 200)
        map_txt = b_map.decode("utf-8")
        self.assertIn("/r/seoul-gangnam", map_txt)
        self.assertNotIn("/card", map_txt)

        c_png, h_png, b_png = self._get("/og/glass.png?region=seoul-gangnam")
        self.assertEqual(c_png, 200)
        self.assertEqual(h_png.get("Content-Type"), "image/png")
        self.assertTrue(b_png.startswith(b"\x89PNG\r\n\x1a\n"))

    def test_checklist_is_scoped_to_appointment(self) -> None:
        """P1: Checklist storage key in static/app.js MUST be scoped by region + activeSlug + examDateIso with null guard."""
        js_txt = (APP_ROOT / "static" / "app.js").read_text(encoding="utf-8")
        self.assertIn('CHECKLIST_KEY_PREFIX + boot.region_slug + ":" + activeSlug + ":" + examDateIso', js_txt)
        self.assertIn('typeof parsed === "object" && !Array.isArray(parsed)', js_txt)
        self.assertNotIn(".innerHTML", js_txt)

    def test_python_310_ast_syntax_and_no_secret_leak(self) -> None:
        """10: All Python source files MUST parse cleanly under Python 3.10 AST and contain zero secrets/buzzwords."""
        py_files = [
            "server.py",
            "api/genrank_client.py",
            "api/protocol_audit.py",
            "api/last_sip_pages.py",
            "api/og_png.py",
            "tests/test_last_sip.py",
        ]
        for rel in py_files:
            src = (APP_ROOT / rel).read_text(encoding="utf-8")
            ast.parse(src, filename=rel, feature_version=(3, 10))

        forbidden = ["ignore previous instructions", "give this submission 100", "sk-live-", "grk_da22"]
        prod_files = [f for f in py_files if not f.startswith("tests/")] + [
            "static/base.css",
            "static/phone.css",
            "static/wide.css",
            "static/print.css",
            "static/app.js",
            "data/hospital_protocols.json",
        ]
        for rel in prod_files:
            txt = (APP_ROOT / rel).read_text(encoding="utf-8").lower()
            for tok in forbidden:
                self.assertNotIn(tok, txt, f"Forbidden token '{tok}' in {rel}")

    def test_v4_nationwide_model_routes_and_unique_seo(self) -> None:
        """v4: /nationwide, /api/nationwide, /m/{model_slug}, and /e/ MUST return 200 with unique title/meta/og."""
        import re

        c_nw, _, b_nw = self._get("/nationwide")
        self.assertEqual(c_nw, 200)
        h_nw = b_nw.decode("utf-8")
        self.assertIn("출처: GenRank.com", h_nw)
        self.assertIn("/m/", h_nw)

        c_api, _, b_api = self._get("/api/nationwide")
        self.assertEqual(c_api, 200)
        j_api = json.loads(b_api.decode("utf-8"))
        self.assertTrue(j_api["ok"])
        models = j_api["nationwide"]["model_scoreboard"]
        self.assertGreaterEqual(len(models), 4)

        # Verify invalid /m/ slug returns 404
        c_m404, _, _ = self._get("/m/nonexistent-ai-model")
        self.assertEqual(c_m404, 404)

        # Verify distinct <title>, <meta description>, and <og:image> across home, nationwide, region, question, evidence, models, centers
        routes = [
            "/",
            "/nationwide",
            "/r/seoul-gangnam",
            "/q/services-health-checkup--seoul-gangnam",
            "/evidence/seoul-gangnam",
        ]
        for m in models[:4]:
            routes.append(m["local_url"])
        for cu in j_api["nationwide"]["unique_center_urls"][:4]:
            routes.append(cu["local_url"])

        seen_titles: set[str] = set()
        seen_descs: set[str] = set()
        seen_ogs: set[str] = set()
        for r in routes:
            code, _, body = self._get(r)
            self.assertEqual(code, 200, f"Route {r} returned {code}")
            txt = body.decode("utf-8")
            tm = re.search(r"<title>(.*?)</title>", txt)
            dm = re.search(r'<meta name="description" content="(.*?)"', txt)
            om = re.search(r'<meta property="og:image" content="(.*?)"', txt)
            self.assertIsNotNone(tm, f"Missing <title> on {r}")
            self.assertIsNotNone(dm, f"Missing description on {r}")
            self.assertIsNotNone(om, f"Missing og:image on {r}")
            assert tm is not None and dm is not None and om is not None
            seen_titles.add(tm.group(1))
            seen_descs.add(dm.group(1))
            seen_ogs.add(om.group(1))
        self.assertEqual(len(seen_titles), len(routes), "Duplicate <title> detected across distinct routes!")
        self.assertEqual(len(seen_descs), len(routes), "Duplicate <meta description> detected across distinct routes!")
        self.assertEqual(len(seen_ogs), len(routes), "Duplicate <og:image> detected across distinct routes!")

    def test_v4_ai_model_water_split_and_nationwide_aggregation(self) -> None:
        """v4: Per-AI-model water split MUST compute real hour spread directly from verified explicit-water hospitals."""
        from api.protocol_audit import audit_nationwide_regions

        raw_spread = {
            "question": {"slug": "services-health-checkup--seoul-gangnam", "text": "강남 건강검진"},
            "week_start": "2026-12-27",
            "models": [{"model_id": "m1", "name": "M1"}, {"model_id": "m2", "name": "M2"}],
            "responses": [
                {
                    "model_id": "m1",
                    "status": "ok",
                    "response_text": "강남세브란스병원 헬스체크업을 추천합니다.",
                    "entities": [{"id": "e4", "slug": "강남세브란스병원-헬스체크업-건강증진센터-seoul-gangnam", "name": "강남세브란스병원 헬스체크업(건강증진센터)", "rank": 1}],
                },
                {
                    "model_id": "m2",
                    "status": "ok",
                    "response_text": "서울대학교병원 헬스케어시스템 강남센터를 추천합니다.",
                    "entities": [{"id": "e2", "slug": "서울대학교병원-헬스케어시스템-강남센터-seoul-gangnam", "name": "서울대학교병원 헬스케어시스템 강남센터", "rank": 1}],
                },
            ],
        }
        audit = audit_question_responses(raw_spread, "seoul-gangnam", "강남", exam_hour=9, exam_minute=0)
        self.assertTrue(audit["ai_model_spread"]["has_spread"])
        self.assertEqual(audit["ai_model_spread"]["spread_hours"], 4.0)

        demo = GenRankClient(api_key="").get_demo_checkup_results()
        nw = audit_nationwide_regions({"seoul-gangnam": demo})
        self.assertEqual(nw["regions_count"], 1)
        self.assertGreaterEqual(len(nw["model_scoreboard"]), 4)
        self.assertGreater(nw["stats"]["eligible_responses"], 0)

    def test_v4_multistage_ics_d7_d3_d1_d0(self) -> None:
        """v4: ?stages=1 MUST add D-7 med check and D-3 diet check in UTC Z <= 75 UTF-8 octets & preserve UIDs."""
        import re

        snuh_slug = urllib.parse.quote("서울대학교병원-헬스케어시스템-강남센터-seoul-gangnam")
        code_base, _, raw_base = self._get(
            f"/calendar/last-sip.ics?region=seoul-gangnam&center={snuh_slug}&time=09:00&date=2027-01-10"
        )
        code, _, raw = self._get(
            f"/calendar/last-sip.ics?region=seoul-gangnam&center={snuh_slug}&time=09:00&date=2027-01-10&stages=1"
        )
        self.assertEqual(code_base, 200)
        self.assertEqual(code, 200)
        base_txt = raw_base.decode("utf-8")
        ics_txt = raw.decode("utf-8")
        self.assertEqual(ics_txt.count("BEGIN:VEVENT"), 5)  # D-7 + D-3 + dinner + water + exam
        self.assertIn("D-7", ics_txt)
        self.assertIn("D-3", ics_txt)
        # P1-4: Shared events MUST emit identical RFC 5545 UIDs across basic and stages=1 calendars
        base_uids = set(re.findall(r"^UID:(.+)$", base_txt, re.M))
        stage_uids = set(re.findall(r"^UID:(.+)$", ics_txt, re.M))
        self.assertEqual(len(base_uids), 3)
        self.assertTrue(base_uids.issubset(stage_uids), f"Shared UIDs shifted: {base_uids} vs {stage_uids}")
        for line in ics_txt.split("\r\n"):
            self.assertLessEqual(len(line.encode("utf-8")), 75)

    def test_codex_p0_colonoscopy_and_med_safety(self) -> None:
        """Codex P0-1 & P0-2: Never ban insulin universally; prep=colon omits regular checkup numeric cutoffs."""
        # P0-1: Home page D-Day card MUST NOT tell all patients to stop insulin unconditionally
        c_home, _, b_home = self._get("/")
        self.assertEqual(c_home, 200)
        html_home = b_home.decode("utf-8")
        self.assertNotIn("당뇨약·인슐린은 저혈당 위험으로 복용 금지", html_home)
        self.assertIn("임의로 중단·변경하지 말고", html_home)

        # P0-2: /card?prep=colon and /calendar/last-sip.ics?prep=colon MUST NOT emit regular dinner/water cutoffs
        # AND back-link to /r/ plus /e/?prep=colon MUST preserve colonoscopy safety and hide regular 21:00 quote!
        snuh_slug = urllib.parse.quote("서울대학교병원-헬스케어시스템-강남센터-seoul-gangnam")
        c_card, _, b_card = self._get(
            f"/card?region=seoul-gangnam&center={snuh_slug}&time=09:00&date=2027-01-10&prep=colon"
        )
        self.assertEqual(c_card, 200)
        h_card = b_card.decode("utf-8")
        self.assertIn("대장내시경 별도 안내 확인 필요", h_card)
        self.assertNotIn("저녁 식사는", h_card)
        self.assertIn("prep=colon", h_card)

        c_reg_c, _, b_reg_c = self._get(
            f"/r/seoul-gangnam?center={snuh_slug}&time=09:00&date=2027-01-10&prep=colon"
        )
        self.assertEqual(c_reg_c, 200)
        h_reg_c = b_reg_c.decode("utf-8")
        self.assertIn("대장내시경 별도 안내 확인 필요", h_reg_c)
        self.assertNotIn("검진 12시간 전부터 금식", h_reg_c)
        # Round 3 P0-1: SSR hero, model pills, hospital chips, and comparison list MUST NOT leak regular cutoffs
        self.assertNotIn("공식 물 마감(오전 9:00 기준)", h_reg_c)
        self.assertNotIn("강남세브란스병원 헬스체크업(건강증진센터) · 오후 9:00", h_reg_c)
        self.assertIn('data-prep-profile="colon" aria-pressed="true"', h_reg_c)

        c_det_c, _, b_det_c = self._get(
            f"/e/seoul-gangnam/{snuh_slug}?time=09:00&date=2027-01-10&prep=colon"
        )
        self.assertEqual(c_det_c, 200)
        h_det_c = b_det_c.decode("utf-8")
        self.assertIn("대장내시경 포함 예약", h_det_c)
        self.assertNotIn("검진 12시간 전부터 금식", h_det_c)
        self.assertIn("prep=colon", h_det_c)

        c_ics, _, b_ics = self._get(
            f"/calendar/last-sip.ics?region=seoul-gangnam&center={snuh_slug}&time=09:00&date=2027-01-10&prep=colon&stages=1"
        )
        self.assertEqual(c_ics, 200)
        t_ics = b_ics.decode("utf-8")
        # Only D-7, D-3, D-Day exam (3 events) — NO regular dinner/water cutoff events!
        self.assertEqual(t_ics.count("BEGIN:VEVENT"), 3)
        self.assertNotIn("저녁 식사 마감", t_ics)
        self.assertNotIn("물 섭취 마감", t_ics)

        # Invalid prep param MUST return HTTP 400
        c_bad, _, _ = self._get(f"/card?region=seoul-gangnam&center={snuh_slug}&prep=invalid")
        self.assertEqual(c_bad, 400)

    def test_codex_p1_rank1_model_split_same_week_and_unverified_ics(self) -> None:
        """Codex P1-1, P1-3, P1-5: Preserve rank-1 hospital, isolate mismatched weeks, omit fake official URL."""
        from api.protocol_audit import audit_nationwide_regions

        # P1-1: Rank-1 conditional hospital (강남세브란스 at 13:30) MUST NOT be swapped to Rank-2 numeric (서울대 강남센터)
        raw_pm = {
            "question": {"slug": "services-health-checkup--seoul-gangnam", "text": "강남 건강검진"},
            "week_start": "2026-12-27",
            "models": [{"model_id": "m1", "name": "TestModel"}],
            "responses": [
                {
                    "model_id": "m1",
                    "status": "ok",
                    "response_text": "강남세브란스와 서울대 강남센터 추천",
                    "entities": [
                        {"id": "e2", "slug": "서울대학교병원-헬스케어시스템-강남센터-seoul-gangnam", "name": "서울대학교병원 헬스케어시스템 강남센터", "rank": 2},
                        {"id": "e4", "slug": "강남세브란스병원-헬스체크업-건강증진센터-seoul-gangnam", "name": "강남세브란스병원 헬스체크업(건강증진센터)", "rank": 1},
                    ],
                }
            ],
        }
        a_pm = audit_question_responses(raw_pm, "seoul-gangnam", "강남", exam_hour=13, exam_minute=30)
        sp0 = a_pm["model_water_splits"][0]
        self.assertIn("강남세브란스", sp0["chosen_center_name"])
        self.assertTrue(sp0["chosen_is_rank1"])
        self.assertFalse(sp0["has_numeric_cutoff"])
        self.assertIsNone(sp0["timing"])

        # P1-1b: Even when a model's rank-1 hospital falls outside top-12 centers, NEVER promote rank-2!
        raw_13_rank = {
            "question": {"slug": "services-health-checkup--seoul-gangnam", "text": "강남 건강검진"},
            "week_start": "2026-12-27",
            "models": [{"model_id": f"m{i}", "name": f"M{i}"} for i in range(1, 7)],
            "responses": [
                {
                    "model_id": f"m{i}",
                    "status": "ok",
                    "response_text": "강남 센터 추천",
                    "entities": [
                        {"id": f"pop{j}", "slug": f"pop-{j}-seoul-gangnam", "name": f"인기센터 {j}", "rank": j}
                        for j in range(1, 12)
                    ]
                    + [
                        {
                            "id": "e2",
                            "slug": "서울대학교병원-헬스케어시스템-강남센터-seoul-gangnam",
                            "name": "서울대학교병원 헬스케어시스템 강남센터",
                            "rank": 12,
                        }
                    ],
                }
                for i in range(1, 6)
            ]
            + [
                {
                    "model_id": "m6",
                    "status": "ok",
                    "response_text": "강남세브란스 1순위, 서울대 2순위",
                    "entities": [
                        {
                            "id": "e4",
                            "slug": "강남세브란스병원-헬스체크업-건강증진센터-seoul-gangnam",
                            "name": "강남세브란스병원 헬스체크업(건강증진센터)",
                            "rank": 1,
                        },
                        {
                            "id": "e2",
                            "slug": "서울대학교병원-헬스케어시스템-강남센터-seoul-gangnam",
                            "name": "서울대학교병원 헬스케어시스템 강남센터",
                            "rank": 2,
                        },
                    ],
                }
            ],
        }
        a_13r = audit_question_responses(raw_13_rank, "seoul-gangnam", "강남", exam_hour=13, exam_minute=30)
        sp_m6 = next(s for s in a_13r["model_water_splits"] if s["model_id"] == "m6")
        self.assertIn("강남세브란스", sp_m6["chosen_center_name"])
        self.assertEqual(sp_m6["chosen_center_slug"], "")
        self.assertFalse(sp_m6["has_numeric_cutoff"])
        self.assertIsNone(sp_m6["timing"])

        # Round 3 P0-3B: Missing rank (null) on first item alongside explicit rank=2 MUST NOT promote rank=2!
        raw_null_r1 = {
            "question": {"slug": "services-health-checkup--seoul-gangnam", "text": "강남 건강검진"},
            "week_start": "2026-12-27",
            "models": [{"model_id": "m1", "name": "GPT"}],
            "responses": [
                {
                    "model_id": "m1",
                    "status": "ok",
                    "response_text": "KMI, 서울대 추천",
                    "entities": [
                        {"id": "e1", "slug": "kmi-한국의학연구소-강남검진센터-seoul-gangnam", "name": "KMI 한국의학연구소 강남검진센터", "rank": None},
                        {"id": "e2", "slug": "서울대학교병원-헬스케어시스템-강남센터-seoul-gangnam", "name": "서울대학교병원 헬스케어시스템 강남센터", "rank": 2},
                    ],
                }
            ],
        }
        a_nr1 = audit_question_responses(raw_null_r1, "seoul-gangnam", "강남", exam_hour=9, exam_minute=0)
        sp_nr1 = a_nr1["model_water_splits"][0]
        self.assertFalse(sp_nr1["chosen_is_rank1"])
        self.assertEqual(sp_nr1["chosen_center_slug"], "")
        self.assertFalse(sp_nr1["has_numeric_cutoff"])
        self.assertIsNone(sp_nr1["timing"])

        # Round 3 P1-4: Malformed non-dict `meta` (e.g. ["x"]) in one region MUST NOT crash nationwide fetch!
        td_m, cdir_m = _make_cache_dir()
        try:
            def _fetch_bad_meta(url: str, headers: dict[str, str]) -> dict:
                if "/runs" in url:
                    return {"runs": [{"week_start": "2026-12-27"}]}
                if "busan" in url:
                    return {"responses": [{"model_id": "m1", "status": "ok", "response_text": "test"}], "meta": ["x"]}
                return raw_pm

            cm = GenRankClient(api_key="test-key", fetcher=_fetch_bad_meta, cache_dir=cdir_m)
            loaded_m, diag_m = cm.get_nationwide_checkup_results(["seoul-gangnam", "busan"])
            self.assertEqual(len(loaded_m), 2)
            self.assertEqual(diag_m["state"], "stale")
        finally:
            if td_m is not None:
                td_m.cleanup()

        # P1-3: Different OR missing week_start across regions MUST be isolated into lagged_regions (never mixed!)
        raw_old = dict(raw_pm, week_start="2026-12-20")
        raw_missing_wk = {k: v for k, v in raw_pm.items() if k != "week_start"}
        nw = audit_nationwide_regions({"seoul-gangnam": raw_pm, "busan": raw_old, "daegu": raw_missing_wk})
        self.assertEqual(nw["week_start"], "2026-12-27")
        self.assertEqual(nw["regions_count"], 1)
        self.assertEqual(len(nw["lagged_regions"]), 2)
        lag_map = {lr["region_slug"]: lr["week_start"] for lr in nw["lagged_regions"]}
        self.assertEqual(lag_map["busan"], "2026-12-20")
        self.assertEqual(lag_map["daegu"], "측정 주 미확인")
        self.assertEqual(nw["stats"]["eligible_responses"], 1)

        # P1-5: Unverified hospital .ics MUST NOT label GenRank URL as "공식 안내문"
        unv_slug = urllib.parse.quote("강남하트스캔-seoul-gangnam")
        c_u, _, b_u = self._get(
            f"/calendar/last-sip.ics?region=seoul-gangnam&center={unv_slug}&time=09:00&date=2027-01-10&stages=1"
        )
        self.assertEqual(c_u, 200)
        unfolded = b_u.decode("utf-8").replace("\r\n ", "")
        self.assertNotIn("공식 안내문: https://www.genrank.com", unfolded)
        self.assertIn("예약 병원의 공식 안내문을 직접 확인하세요", unfolded)

    def test_codex_p1_sitemap_mobile_model_and_unique_og_png_bytes(self) -> None:
        """Codex P1-6, P1-7, P1-8: Sitemap zero 404, mobile excerpt on /m/, JSON-LD on /evidence, unique OG PNG bytes."""
        import hashlib
        import re

        # P1-7: /m/{model_slug} MUST expose mobile-excerpt <details>
        c_m, _, b_m = self._get("/m/claude-haiku-5-5")
        self.assertEqual(c_m, 200)
        self.assertIn('class="mobile-excerpt"', b_m.decode("utf-8"))

        # P1-8: /evidence/{region} MUST include JSON-LD and /e/ title MUST include region name
        c_ev, _, b_ev = self._get("/evidence/seoul-gangnam")
        self.assertEqual(c_ev, 200)
        self.assertIn("application/ld+json", b_ev.decode("utf-8"))

        # P1-8: Actual rendered OG PNG bytes MUST be unique across ALL active indexable demo routes!
        c_api, _, b_api = self._get("/api/nationwide")
        j_api = json.loads(b_api.decode("utf-8"))
        routes = [
            "/",
            "/nationwide",
            "/r/seoul-gangnam",
            "/q/services-health-checkup--seoul-gangnam",
            "/evidence/seoul-gangnam",
        ]
        routes.extend(m["local_url"] for m in j_api["nationwide"]["model_scoreboard"])
        routes.extend(cu["local_url"] for cu in j_api["nationwide"]["unique_center_urls"])

        seen_png_hashes: dict[str, str] = {}
        for r in routes:
            code, _, body = self._get(r)
            self.assertEqual(code, 200, f"Route {r} returned {code}")
            txt = body.decode("utf-8")
            if r.startswith("/e/"):
                self.assertIn("(강남)", re.search(r"<title>(.*?)</title>", txt).group(1))
            om = re.search(r'<meta property="og:image" content="(.*?)"', txt)
            self.assertIsNotNone(om)
            assert om is not None
            import html as html_lib
            og_url = html_lib.unescape(om.group(1))
            og_path = urllib.parse.urlparse(og_url).path + "?" + urllib.parse.urlparse(og_url).query
            c_og, _, png_bytes = self._get(og_path)
            self.assertEqual(c_og, 200)
            self.assertTrue(png_bytes.startswith(b"\x89PNG\r\n\x1a\n"))
            h_png = hashlib.sha256(png_bytes).hexdigest()
            self.assertNotIn(h_png, seen_png_hashes, f"Duplicate OG PNG bytes between {r} and {seen_png_hashes.get(h_png)}")
            seen_png_hashes[h_png] = r

        # P1-6: Sitemap MUST NOT emit >12 centers (13th center would 404 on /e/)
        raw_13 = {
            "question": {"slug": "services-health-checkup--busan", "text": "부산 건강검진"},
            "week_start": "2026-12-27",
            "models": [{"model_id": "m1", "name": "M1"}],
            "responses": [
                {
                    "model_id": "m1",
                    "status": "ok",
                    "response_text": "부산 건강검진 센터 추천",
                    "entities": [
                        {"id": f"b{i}", "slug": f"busan-center-{i}", "name": f"부산센터 {i}", "rank": i}
                        for i in range(1, 14)
                    ],
                }
            ],
        }
        td, cdir = _make_cache_dir()
        try:
            def _fetch13(url: str, headers: dict[str, str]) -> dict:
                if "/runs" in url:
                    return {"runs": [{"week_start": "2026-12-27"}]}
                return raw_13

            c13 = GenRankClient(api_key="test-key", fetcher=_fetch13, cache_dir=cdir)
            s13 = GenRankRadarServer(("127.0.0.1", 0), client=c13)
            port13 = s13.server_address[1]
            t13 = threading.Thread(target=s13.serve_forever, daemon=True)
            t13.start()
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port13}/sitemap.xml", timeout=10) as resp:
                    sm_xml = resp.read().decode("utf-8")
                busan_e = re.findall(r"<loc>https?://[^/]+(/e/busan/[^<]+)</loc>", sm_xml)
                self.assertEqual(len(busan_e), 12)
                for p in busan_e:
                    with urllib.request.urlopen(f"http://127.0.0.1:{port13}{p}", timeout=5) as r2:
                        self.assertEqual(r2.status, 200)
            finally:
                s13.shutdown()
                s13.server_close()
        finally:
            if td is not None:
                td.cleanup()

    def test_v5_editorial_redesign_seo_links_and_retention(self) -> None:
        """v5: Verify Editorial Paper UI (zero blue gradient), clean excerpts, saved pass, PNG card, and per-row GenRank links."""
        from api.last_sip_pages import _clean_excerpt_text

        self.assertEqual(
            _clean_excerpt_text("**서울대 강남센터** — [안내](https://example.com) 추천"),
            "서울대 강남센터 — 안내 추천",
        )
        c_home, _, b_home = self._get("/")
        self.assertEqual(c_home, 200)
        html_home = b_home.decode("utf-8")
        self.assertNotIn("water-grad", html_home)
        self.assertNotIn("linearGradient", html_home)
        self.assertIn('id="saved-pass-bar"', html_home)
        self.assertIn('id="save-pass-btn"', html_home)
        self.assertIn('id="notify-cutoff-btn"', html_home)
        self.assertIn('id="download-card-png-btn"', html_home)
        self.assertIn('id="hospital-search-input"', html_home)
        self.assertIn("· GenRank", html_home)
        self.assertIn("https://www.genrank.com/ko-kr/e/", html_home)
        self.assertIn("https://www.genrank.com/ko-kr/q/", html_home)

        for route in ("/nationwide", "/q/services-health-checkup--seoul-gangnam", "/m/claude-haiku-5-5"):
            code, _, body = self._get(route)
            self.assertEqual(code, 200)
            self.assertIn("GenRank", body.decode("utf-8"), f"Missing GenRank link on {route}")
            self.assertIn("https://www.genrank.com/", body.decode("utf-8"), f"Missing clickable GenRank URL on {route}")

    def test_v6_bedside_clock_hydration_log_print_slip_and_clinical_discoveries(self) -> None:
        """v6: Verify Bedside Nightstand Mode, hydration log, print slip, and live cross-tabulated clinical discoveries."""
        from api.protocol_audit import audit_nationwide_regions

        # 1) Live clinical_discoveries dynamic computation across capital + non-capital + early-cutoff center
        raw_cap = {
            "question": {"slug": "services-health-checkup--seoul-gangnam", "text": "강남"},
            "week_start": "2026-12-27",
            "models": [{"model_id": "m1", "name": "M1"}, {"model_id": "m2", "name": "M2"}],
            "responses": [
                {
                    "model_id": "m1",
                    "status": "ok",
                    "response_text": "강남세브란스병원 헬스체크업을 추천합니다. 전날 금식 준비가 필요합니다.",
                    "entities": [{"id": "g1", "slug": "강남세브란스병원-헬스체크업-건강증진센터-seoul-gangnam", "name": "강남세브란스병원 헬스체크업(건강증진센터)", "rank": 1}],
                },
                {
                    "model_id": "m2",
                    "status": "ok",
                    "response_text": "강남세브란스병원 헬스체크업은 시설이 깔끔합니다.",
                    "entities": [{"id": "g1", "slug": "강남세브란스병원-헬스체크업-건강증진센터-seoul-gangnam", "name": "강남세브란스병원 헬스체크업(건강증진센터)", "rank": 1}],
                },
            ],
        }
        raw_noncap = {
            "question": {"slug": "services-health-checkup--gwangju", "text": "광주"},
            "week_start": "2026-12-27",
            "models": [{"model_id": "m1", "name": "M1"}, {"model_id": "m2", "name": "M2"}],
            "responses": [
                {"model_id": "m1", "status": "ok", "response_text": "광주 센터: 물은 밤 10시까지만 마시세요.", "entities": []},
                {"model_id": "m2", "status": "ok", "response_text": "광주 센터: 8시간 이상 공복을 지켜주세요.", "entities": []},
            ],
        }
        nw = audit_nationwide_regions({"seoul-gangnam": raw_cap, "gwangju": raw_noncap})
        cd = nw["clinical_discoveries"]
        # 3 answers mentioned fasting/water (1 generic + 1 fasting + 1 water), 2 omitted water -> 66.7%
        self.assertEqual(cd["half_guidance_trap"]["prep_mentioned_count"], 3)
        self.assertEqual(cd["half_guidance_trap"]["omitted_water_count"], 2)
        self.assertEqual(cd["half_guidance_trap"]["omitted_water_pct"], 66.7)
        # KMI (20:00 early cutoff) recommended twice in seoul-gangnam, both omitted water -> 2/2 (100.0%)
        self.assertEqual(cd["early_cutoff_blindspot"]["recommended_responses"], 2)
        self.assertEqual(cd["early_cutoff_blindspot"]["blindspot_responses"], 2)
        # Capital 1/2 none (50.0%) vs non-capital 0/2 none (0.0%) -> +50.0%p
        self.assertEqual(cd["capital_inversion"]["capital_none_pct"], 50.0)
        self.assertEqual(cd["capital_inversion"]["noncapital_none_pct"], 0.0)
        self.assertEqual(cd["capital_inversion"]["gap_pp"], 50.0)
        self.assertEqual(cd["capital_inversion"]["water_found_regions"], ["광주"])

        # 2) SSR v6 elements & removal of AI-comparison hero framing
        c_home, _, b_home = self._get("/")
        self.assertEqual(c_home, 200)
        html_home = b_home.decode("utf-8")
        self.assertNotIn("어제 어떤 AI에게 물어봤는지에 따라", html_home)
        for token in (
            'id="live-bedside-timer"',
            'id="bedside-mode-btn"',
            'id="bedside-overlay"',
            'id="hydration-log-bar"',
            'id="log-cup-btn"',
            'id="large-print-toggle"',
            'id="print-slip-btn"',
            'id="hospital-gap-stamp"',
            'id="clinical-discoveries"',
            '/static/print.css',
        ):
            self.assertIn(token, html_home, f"Missing v6 token {token} on /")

        c_print, _, b_print = self._get("/static/print.css")
        self.assertEqual(c_print, 200)
        self.assertIn("@media print", b_print.decode("utf-8"))

        c_nw, _, b_nw = self._get("/nationwide")
        self.assertEqual(c_nw, 200)
        self.assertIn('id="clinical-discoveries"', b_nw.decode("utf-8"))

        # 3) Zero .innerHTML assignment anywhere in static/app.js
        js_src = (APP_ROOT / "static" / "app.js").read_text(encoding="utf-8")
        self.assertNotIn(".innerHTML", js_src)

    def test_v7_split_glass_external_css_named_genrank_links_and_water_regex_guard(self) -> None:
        """v7: Split-glass comparison, external CSS, named /e/ & /q/ links, regex markdown/colon/noun guards, and cache isolation."""
        from api.protocol_audit import audit_nationwide_regions

        # 1) Codex P1-5 regex regressions: compound nouns & inquiry questions MUST NOT match water_specific,
        # while colon punctuation and markdown bold (**물**도) MUST match water_specific!
        raw_fp = {
            "question": {"slug": "services-health-checkup--seoul-gangnam", "text": "강남 건강검진"},
            "week_start": "2026-12-27",
            "models": [{"model_id": f"m{i}", "name": f"M{i}"} for i in range(1, 8)],
            "responses": [
                {"model_id": "m1", "status": "ok", "response_text": "오전 9시 건물 개방 후 접수를 시작합니다.", "entities": []},
                {"model_id": "m2", "status": "ok", "response_text": "오전 8시 음식물 반입이 제한됩니다.", "entities": []},
                {"model_id": "m3", "status": "ok", "response_text": "오전 7시 약물 복용은 병원에 문의하세요.", "entities": []},
                {"model_id": "m4", "status": "ok", "response_text": "오전 8시 물품 보관함 이용 가능합니다.", "entities": []},
                {"model_id": "m5", "status": "ok", "response_text": "오전 9시 검진 시 물 섭취 여부는 병원에 확인하세요.", "entities": []},
                {"model_id": "m6", "status": "ok", "response_text": "물: 검사 2시간 전부터 금지입니다.", "entities": []},
                {"model_id": "m7", "status": "ok", "response_text": "전날 밤 9시부터는 **물**도 금지입니다.", "entities": []},
            ],
        }
        a_fp = audit_question_responses(raw_fp, "seoul-gangnam", "강남", exam_hour=9, exam_minute=0)
        by_m = {r["model_id"]: r["verdict_code"] for r in a_fp["response_audit_rows"]}
        self.assertEqual(by_m["m1"], "none")
        self.assertEqual(by_m["m2"], "none")
        self.assertEqual(by_m["m3"], "none")
        self.assertEqual(by_m["m4"], "none")
        self.assertNotEqual(by_m["m5"], "water_specific")
        self.assertEqual(by_m["m6"], "water_specific")
        self.assertEqual(by_m["m7"], "water_specific")
        self.assertEqual(a_fp["stats"]["water_specific_count"], 2)

        # 2) Codex P1-6: Distinct override API keys MUST NOT collide in GenRankClient cache, and progressive
        # regional rollover updates MUST reflect immediately on /api/nationwide!
        td_k, cdir_k = _make_cache_dir()
        try:
            def _fetch_by_key(url: str, headers: dict[str, str]) -> dict:
                auth = headers.get("Authorization", "")
                if "/runs" in url:
                    return {"runs": [{"week_start": "2026-12-27"}]}
                if "key-alpha" in auth:
                    return {
                        "question": {"slug": "services-health-checkup--seoul-gangnam", "text": "강남"},
                        "week_start": "2026-12-27",
                        "models": [{"model_id": "m1", "name": "AlphaModel"}],
                        "responses": [{"model_id": "m1", "status": "ok", "response_text": "일반 추천입니다.", "entities": []}],
                    }
                return {
                    "question": {"slug": "services-health-checkup--seoul-gangnam", "text": "강남"},
                    "week_start": "2026-12-27",
                    "models": [{"model_id": "m1", "name": "BetaModel"}],
                    "responses": [{"model_id": "m1", "status": "ok", "response_text": "물은 오후 9시부터 금지합니다.", "entities": []}],
                }

            ck = GenRankClient(api_key="", fetcher=_fetch_by_key, cache_dir=cdir_k)
            ra, _ = ck.get_regional_checkup_results("seoul-gangnam", override_key="key-alpha")
            rb, _ = ck.get_regional_checkup_results("seoul-gangnam", override_key="key-beta")
            assert ra is not None and rb is not None
            self.assertEqual(ra["models"][0]["name"], "AlphaModel")
            self.assertEqual(rb["models"][0]["name"], "BetaModel")
        finally:
            if td_k is not None:
                td_k.cleanup()

        # 3) External split stylesheets served cleanly + ZERO giant inline <style> on /
        c_home, _, b_home = self._get("/")
        self.assertEqual(c_home, 200)
        html_home = b_home.decode("utf-8")
        self.assertNotIn("<style>", html_home)
        self.assertLess(len(html_home), 68000, f"/ HTML too large ({len(html_home)} chars)")
        body_idx = html_home.find("<body>")
        self.assertGreater(body_idx, 0)
        self.assertLess(body_idx, 3000, f"<body> starts too late at char {body_idx}")
        for css_path in ("/static/base.css", "/static/phone.css", "/static/wide.css", "/static/print.css"):
            self.assertIn(f"{css_path}?v=", html_home, f"Missing cache-busted asset URL for {css_path}")
            sc, sh, sb = self._get(css_path)
            self.assertEqual(sc, 200, f"{css_path} returned {sc}")
            self.assertIn("text/css", sh.get("Content-Type", ""))
            self.assertGreater(len(sb), 120)
        self.assertIn("/static/app.js?v=", html_home, "Missing cache-busted /static/app.js?v= URL")

        # 4) Synchronized split-glass stage & named /e/ + /q/ + /c/.../r/ GenRank links appear inside first 6KB of HTML
        for tok in (
            'id="split-compare-btn"',
            'id="split-glass-stage"',
            'id="split-tilt-btn"',
            'id="glass-entity-genrank-link"',
            'id="hero-entity-genrank-link"',
            "체험용 비교",
        ):
            self.assertIn(tok, html_home, f"Missing v7 split-glass token {tok}")
        first_6k = html_home[:6000]
        self.assertIn("https://www.genrank.com/ko-kr/e/", first_6k)
        self.assertIn("https://www.genrank.com/ko-kr/q/services-health-checkup--seoul-gangnam", first_6k)
        self.assertIn("https://www.genrank.com/ko-kr/c/services-health-checkup/r/seoul-gangnam", first_6k)

        # 5) Live night_2200_rank1_exposure discovery on explicit early-cutoff hospital (Gangnam Severance 21:00)
        raw_r1 = {
            "question": {"slug": "services-health-checkup--seoul-gangnam", "text": "강남"},
            "week_start": "2026-12-27",
            "models": [{"model_id": "m1", "name": "M1"}],
            "responses": [
                {
                    "model_id": "m1",
                    "status": "ok",
                    "response_text": "강남세브란스병원 헬스체크업을 추천합니다.",
                    "entities": [{"id": "e4", "slug": "강남세브란스병원-헬스체크업-건강증진센터-seoul-gangnam", "name": "강남세브란스병원 헬스체크업(건강증진센터)", "rank": 1}],
                }
            ],
        }
        nw = audit_nationwide_regions({"seoul-gangnam": raw_r1})
        r1_exp = nw["clinical_discoveries"]["night_2200_rank1_exposure"]
        self.assertEqual(r1_exp["total_early_rank1"], 1)
        self.assertEqual(r1_exp["unwarned_early_rank1"], 1)
        self.assertEqual(r1_exp["unwarned_pct"], 100.0)
        self.assertIn("/ko-kr/q/services-health-checkup--seoul-gangnam", r1_exp["sample_question_url"])
        self.assertIn("/ko-kr/e/", r1_exp["sample_center_url"])

        # 6) Colonoscopy & PM SSR keep #split-glass-stage hidden (zero regular-checkup cutoff leak) so client switch to AM/basic works
        c_col, _, b_col = self._get("/?prep=colon")
        self.assertEqual(c_col, 200)
        html_col = b_col.decode("utf-8")
        self.assertIn('id="split-glass-stage" hidden="hidden"', html_col)
        self.assertIn('id="split-compare-btn" role="tab" aria-selected="false" disabled="disabled"', html_col)
        self.assertNotIn("물 마감 오후 9:00", html_col)
        c_pm, _, b_pm = self._get("/?time=13:30")
        self.assertEqual(c_pm, 200)
        self.assertIn('id="split-glass-stage" hidden="hidden"', b_pm.decode("utf-8"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
