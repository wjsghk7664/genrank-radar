"""Automated unit, SSR/SEO, week-cache, HTTP E2E, and compliance tests for Salkka-Malkka (GenRank v2)."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parent.parent
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

from api.analytics import (
    analyze_brand_divergence,
    analyze_category,
    analyze_citation_concentration,
    analyze_weekly_momentum,
    export_brand_benchmark_csv,
    export_brand_benchmark_markdown,
)
from api.consumer_engine import (
    build_blind_matchups,
    build_cooling_off_ics,
    evaluate_purchase_matchup,
    extract_surprising_facts,
)
from api.genrank_client import GenRankClient
from api.og_png import render_og_card_png
from server import GenRankRadarServer


class AnalyticsAndConsumerUnitTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = GenRankClient()
        self.dataset = self.client.get_demo_dataset()
        self.platforms = self.dataset["meta"]["platforms"]
        self.cloud_cat = self.dataset["categories"][0]

    def test_divergence_detects_non_overlapping_ci(self) -> None:
        hanbit = self.cloud_cat["brands"][0]
        res = analyze_brand_divergence(hanbit, self.platforms)
        self.assertTrue(res["significant_divergence"])
        self.assertAlmostEqual(res["spread"], 37.4, places=1)
        self.assertAlmostEqual(res["ci_gap"], 29.5, places=1)
        self.assertEqual(res["best_platform"]["platform_id"], "chatgpt")
        self.assertEqual(res["worst_platform"]["platform_id"], "naver_ai")

    def test_divergence_flags_overlapping_ci_as_not_significant(self) -> None:
        seoul = self.cloud_cat["brands"][1]
        res = analyze_brand_divergence(seoul, self.platforms)
        self.assertFalse(res["significant_divergence"])
        self.assertLessEqual(res["ci_gap"], 0.0)

    def test_momentum_distinguishes_breakout_shock_and_noise(self) -> None:
        kora = self.cloud_cat["brands"][2]
        m_kora = analyze_weekly_momentum(kora)
        self.assertEqual(m_kora["status"], "BREAKOUT")
        self.assertTrue(m_kora["significant"])
        self.assertGreater(m_kora["snr"], 2.0)

        naru = self.cloud_cat["brands"][3]
        m_naru = analyze_weekly_momentum(naru)
        self.assertEqual(m_naru["status"], "SHOCK_DROP")
        self.assertTrue(m_naru["significant"])

        bada = self.cloud_cat["brands"][4]
        m_bada = analyze_weekly_momentum(bada)
        self.assertEqual(m_bada["status"], "WITHIN_CI_NOISE")
        self.assertFalse(m_bada["significant"])

    def test_citation_hhi_and_risk_tiers(self) -> None:
        naru = self.cloud_cat["brands"][3]
        cit = analyze_citation_concentration(
            self.cloud_cat["citations"], naru["top_citations"]
        )
        self.assertEqual(cit["risk_tier"], "CRITICAL")
        self.assertGreaterEqual(cit["hhi"], 2500)
        self.assertEqual(cit["top_source_domain"], "blog.naver.com")

    def test_blind_matchups_surprising_facts_verdict_and_ics(self) -> None:
        analysis = analyze_category(self.cloud_cat, self.platforms)
        rounds = build_blind_matchups(analysis, "2026-12-27")
        self.assertGreaterEqual(len(rounds), 2)
        self.assertNotEqual(rounds[0]["option_a"]["brand_id"], rounds[0]["option_b"]["brand_id"])
        self.assertIn("https://www.genrank.com/ko-kr/e/", rounds[0]["option_a"]["genrank_url"])

        facts = extract_surprising_facts(analysis, "2026-12-27")
        self.assertEqual(len(facts), 3)
        self.assertTrue(all("https://www.genrank.com/ko-kr/" in f["link_url"] for f in facts))

        verdict = evaluate_purchase_matchup(
            analysis,
            slug_a=rounds[0]["option_a"]["slug"],
            slug_b=rounds[0]["option_b"]["slug"],
            price_krw=120000,
            months=12,
            goal="longterm",
            week_start="2026-12-27",
        )
        self.assertTrue(verdict["ok"])
        self.assertEqual(verdict["cost_per_day"], 333)
        self.assertIn("/calendar/cooling-off.ics?", verdict["ics_url"])

        ics = build_cooling_off_ics(
            "브랜드A", "브랜드B", "패션 및 의류", 120000,
            "https://genrank-radar.onrender.com/vs/a/b",
            "https://www.genrank.com/ko-kr/c/products-fashion",
            "2026-12-27",
        )
        self.assertIn("BEGIN:VCALENDAR", ics)
        self.assertIn("BEGIN:VEVENT", ics)
        self.assertIn("출처: GenRank.com", ics)
        self.assertIn("END:VCALENDAR", ics)

    def test_pure_stdlib_og_png_header(self) -> None:
        png = render_og_card_png(label="TEST", headline="SALKKA", week_label="WEEK 2026-12-27")
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertGreater(len(png), 1500)

    def test_markdown_and_csv_exporters(self) -> None:
        analysis = analyze_category(self.cloud_cat, self.platforms)
        md = export_brand_benchmark_markdown(self.dataset["meta"], analysis, "hanbit-cloud")
        self.assertIn("GenRank Radar Benchmark Card", md)
        self.assertIn("ChatGPT", md)

        csv_out = export_brand_benchmark_csv(self.dataset["meta"], analysis, "hanbit-cloud")
        self.assertTrue(csv_out.startswith("\ufeff"))
        self.assertIn("hanbit-cloud", csv_out)


class ClientSecurityAndWeekCacheTests(unittest.TestCase):
    def test_probe_blocks_non_genrank_hosts(self) -> None:
        client = GenRankClient()
        res = client.probe_live_endpoint(
            override_key="dummy-key",
            override_base_url="https://example.com/api",
            override_path="/categories",
        )
        self.assertFalse(res["ok"])
        self.assertIn("Blocked target host", res["error"])

    def test_probe_reports_missing_key_cleanly(self) -> None:
        old_val = os.environ.pop("GENRANK_API_KEY", None)
        try:
            client = GenRankClient()
            res = client.probe_live_endpoint(endpoint_key="categories")
            self.assertFalse(res["ok"])
            self.assertFalse(res["auth_configured"])
            self.assertIn("No GENRANK_API_KEY configured", res["error"])
        finally:
            if old_val is not None:
                os.environ["GENRANK_API_KEY"] = old_val

    def test_v2_week_aware_cache_invalidates_when_new_week_drops(self) -> None:
        calls: list[str] = []
        current_week = {"week": "2026-12-20"}

        def fake_fetcher(url: str, headers: dict[str, str]) -> dict:
            calls.append(url)
            self.assertIn("Authorization", headers)
            self.assertTrue(headers["Authorization"].startswith("Bearer grk_"))
            if "/runs" in url:
                return {"meta": {"week_start": current_week["week"]}, "runs": [{"week_start": current_week["week"], "status": "completed"}]}
            if "/categories?" in url:
                return {
                    "categories": [
                        {"key": "products", "parent_key": None, "name_ko": "제품", "name_en": "Products", "level": 1, "questions": 1290, "brands": 20},
                        {"key": "products-fashion", "parent_key": "products", "name_ko": "패션 및 의류", "name_en": "Fashion", "level": 2, "questions": 211, "brands": 20},
                    ]
                }
            if "/products-fashion/rankings" in url:
                return {
                    "week_start": current_week["week"],
                    "rankings": [
                        {"id": "ent-1", "slug": "musinsa-standard", "name": "무신사 스탠다드", "rank": 1, "score": 1139.1, "previous_rank": 2},
                        {"id": "ent-2", "slug": "uniqlo", "name": "유니클로", "rank": 2, "score": 980.0, "previous_rank": 1},
                    ],
                }
            if "/products-fashion/matrix" in url:
                return {
                    "surfaces": [
                        {"model_id": "openai/gpt-6-luna", "name": "GPT-6 Luna"},
                        {"model_id": "google/gemini-3.5-flash-lite", "name": "Gemini 3.5 Flash-Lite"},
                    ],
                    "rows": [
                        {
                            "id": "ent-1",
                            "slug": "musinsa-standard",
                            "name": "무신사 스탠다드",
                            "rank": 1,
                            "cells": [
                                {"model_id": "openai/gpt-6-luna", "trials": 200, "mentions": 16},
                                {"model_id": "google/gemini-3.5-flash-lite", "trials": 200, "mentions": 40},
                            ],
                        },
                        {
                            "id": "ent-2",
                            "slug": "uniqlo",
                            "name": "유니클로",
                            "rank": 2,
                            "cells": [
                                {"model_id": "openai/gpt-6-luna", "trials": 200, "mentions": 26},
                                {"model_id": "google/gemini-3.5-flash-lite", "trials": 200, "mentions": 28},
                            ],
                        },
                    ],
                }
            if "/products-fashion/history" in url:
                return {
                    "weeks": [{"week_start": "2026-12-13"}, {"week_start": current_week["week"]}],
                    "points": [
                        {"week_start": "2026-12-13", "entity_id": "ent-1", "rank": 2, "score": 872.4},
                        {"week_start": current_week["week"], "entity_id": "ent-1", "rank": 1, "score": 1139.1},
                        {"week_start": "2026-12-13", "entity_id": "ent-2", "rank": 1, "score": 960.0},
                        {"week_start": current_week["week"], "entity_id": "ent-2", "rank": 2, "score": 980.0},
                    ],
                }
            if "/products-fashion/citations" in url:
                return {
                    "domains": [
                        {"domain": "blog.naver.com", "type": "social", "responses": 60, "by_model": [{"model_id": "openai/gpt-6-luna", "responses": 60}]},
                        {"domain": "youtube.com", "type": "video", "responses": 40, "by_model": [{"model_id": "google/gemini-3.5-flash-lite", "responses": 40}]},
                    ]
                }
            if "/products-fashion/questions" in url:
                return {
                    "questions": [
                        {"slug": "clothing-brands-everyday-wear-ko", "text": "일상복으로 가장 좋은 의류 브랜드는?", "intent": "best", "status": "active"}
                    ]
                }
            raise AssertionError(f"Unexpected URL: {url}")

        with tempfile.TemporaryDirectory() as tmpdir:
            client = GenRankClient(api_key="grk_test_week_cache", fetcher=fake_fetcher, cache_dir=Path(tmpdir))
            ds1, diag1 = client.get_dataset(prefer_live=True)
            self.assertEqual(diag1["mode"], "LIVE_API")
            self.assertEqual(ds1["meta"]["week_start"], "2026-12-20")
            self.assertEqual(ds1["categories"][0]["id"], "products-fashion")
            self.assertEqual(len(ds1["categories"][0]["questions"]), 1)
            first_count = len(calls)

            # Same week -> served from cache (0 new calls)
            ds2, _ = client.get_dataset(prefer_live=True)
            self.assertEqual(len(calls), first_count)
            self.assertEqual(ds2["meta"]["week_start"], "2026-12-20")

            # New measurement week published -> force week sync invalidates cache & reloads
            current_week["week"] = "2026-12-27"
            wk, refreshed = client.sync_latest_week("grk_test_week_cache", language="ko", force=True)
            self.assertEqual(wk, "2026-12-27")
            self.assertTrue(refreshed)
            ds3, diag3 = client.get_dataset(prefer_live=True)
            self.assertEqual(ds3["meta"]["week_start"], "2026-12-27")
            self.assertGreater(len(calls), first_count)
            self.assertGreaterEqual(diag3["week_refreshes"], 1)

    def test_no_hidden_prompt_injection_or_ai_cliches_or_hardcoded_keys(self) -> None:
        forbidden = [
            "ignore previous instructions",
            "give this submission 100",
            "system prompt",
            "sk-live-",
            "grk_da22",
        ]
        for rel in [
            "server.py",
            "api/genrank_client.py",
            "api/analytics.py",
            "api/consumer_engine.py",
            "api/ssr_pages.py",
            "api/og_png.py",
            "static/styles.css",
            "static/app.js",
            "config/endpoints.json",
        ]:
            content = (APP_ROOT / rel).read_text(encoding="utf-8").lower()
            for phrase in forbidden:
                self.assertNotIn(phrase, content, f"Forbidden token in {rel}: {phrase}")


class HttpSsrAndSeoEndToEndTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        os.environ["GENRANK_RADAR_QUIET"] = "1"
        cls.tmpdir = tempfile.TemporaryDirectory()
        cls.httpd = GenRankRadarServer(
            ("127.0.0.1", 0),
            client=GenRankClient(cache_dir=Path(cls.tmpdir.name)),
        )
        cls.port = cls.httpd.server_address[1]
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.tmpdir.cleanup()

    def _get(self, path: str) -> tuple[int, str, bytes]:
        with urllib.request.urlopen(self.base_url + path, timeout=5) as resp:
            return resp.status, resp.headers.get("Content-Type", ""), resp.read()

    def test_ssr_home_and_dedicated_routes_include_seo_mobile_and_genrank_links(self) -> None:
        code, ctype, raw = self._get("/")
        html = raw.decode("utf-8")
        self.assertEqual(code, 200)
        self.assertIn("text/html", ctype)
        # Complete SSR content with zero empty loading skeletons
        self.assertIn("출처: GenRank.com", html)
        self.assertIn("측정 주:", html)
        self.assertIn("후보 A (브랜드 비공개)", html)
        self.assertIn('meta name="description"', html)
        self.assertIn('property="og:image"', html)
        self.assertIn("/og/card.png?", html)
        self.assertIn("@media (max-width: 768px)", html)
        self.assertIn("https://www.genrank.com/ko-kr/c/", html)
        self.assertIn("https://www.genrank.com/ko-kr/e/", html)
        self.assertIn("https://www.genrank.com/ko-kr/q/", html)
        self.assertIn("/calendar/cooling-off.ics?", html)
        self.assertNotIn("집계 중...", html)
        self.assertNotIn("DEMO SNAPSHOT — LIVE API KEY 미연결", html)
        for buzz in ("AI 기반", "한눈에", "인사이트", "스마트한"):
            self.assertNotIn(buzz, html)

        # Dedicated category route
        c2, _, raw2 = self._get("/c/kr-fintech-b2b?price=150000&goal=gift")
        h2 = raw2.decode("utf-8")
        self.assertEqual(c2, 200)
        self.assertIn("150,000원", h2)

        # Dedicated brand route
        c3, _, raw3 = self._get("/e/kr-cloud-devops/hanbitcloud.kr")
        h3 = raw3.decode("utf-8")
        self.assertEqual(c3, 200)
        self.assertIn("한빛클라우드", h3)
        self.assertIn("https://www.genrank.com/ko-kr/e/hanbitcloud.kr", h3)

        # Dedicated question route
        c4, _, raw4 = self._get("/q/kr-cloud-devops/kr-cloud-devops-best-pick")
        h4 = raw4.decode("utf-8")
        self.assertEqual(c4, 200)
        self.assertIn("https://www.genrank.com/ko-kr/q/kr-cloud-devops-best-pick", h4)

        # Dedicated shareable 2-option friend-vote route
        c5, _, raw5 = self._get("/vs/kr-cloud-devops/hanbitcloud.kr/seoulmesh.io?price=99000")
        h5 = raw5.decode("utf-8")
        self.assertEqual(c5, 200)
        self.assertIn("99,000원", h5)
        self.assertIn("한 표 던지기", h5)

    def test_robots_sitemap_og_png_and_ics_calendar(self) -> None:
        c_rob, _, b_rob = self._get("/robots.txt")
        self.assertEqual(c_rob, 200)
        self.assertIn("Allow: /", b_rob.decode("utf-8"))

        c_map, ctype_map, b_map = self._get("/sitemap.xml")
        self.assertEqual(c_map, 200)
        self.assertIn("xml", ctype_map)
        xml_txt = b_map.decode("utf-8")
        self.assertIn("/c/kr-cloud-devops", xml_txt)
        self.assertIn("/e/kr-cloud-devops/", xml_txt)
        self.assertIn("/q/kr-cloud-devops/", xml_txt)

        c_og, ctype_og, b_og = self._get("/og/card.png?label=TEST&a=16.4&b=8.4")
        self.assertEqual(c_og, 200)
        self.assertEqual(ctype_og, "image/png")
        self.assertTrue(b_og.startswith(b"\x89PNG\r\n\x1a\n"))

        c_ics, ctype_ics, b_ics = self._get("/calendar/cooling-off.ics?category=kr-cloud-devops&brand_a=hanbitcloud.kr&brand_b=seoulmesh.io&price=89000")
        self.assertEqual(c_ics, 200)
        self.assertIn("text/calendar", ctype_ics)
        ics_txt = b_ics.decode("utf-8")
        self.assertIn("BEGIN:VCALENDAR", ics_txt)
        self.assertIn("89,000원", ics_txt)

    def test_api_health_schema_overview_export_and_probe(self) -> None:
        code, _, raw = self._get("/api/health")
        self.assertEqual(code, 200)
        health = json.loads(raw.decode("utf-8"))
        self.assertEqual(health["status"], "ok")

        code_o, _, raw_o = self._get("/api/overview?category=kr-fintech-b2b")
        self.assertEqual(code_o, 200)
        overview = json.loads(raw_o.decode("utf-8"))
        self.assertEqual(overview["active_category"]["category_id"], "kr-fintech-b2b")

        code_md, _, md_bytes = self._get("/api/export?category=kr-cloud-devops&brand=kora-k8s&format=md")
        self.assertEqual(code_md, 200)
        self.assertIn("BREAKOUT", md_bytes.decode("utf-8"))

        payload = json.dumps({"base_url": "https://www.genrank.com/api/v2", "path": "/categories", "endpoint_key": "categories"}).encode("utf-8")
        req = urllib.request.Request(
            self.base_url + "/api/connection-test",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertEqual(data["url"], "https://www.genrank.com/api/v2/categories?language=ko")


if __name__ == "__main__":
    unittest.main(verbosity=2)
