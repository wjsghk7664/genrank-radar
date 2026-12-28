"""Automated unit, HTTP E2E, and compliance tests for GenRank Radar."""

from __future__ import annotations

import json
import os
import sys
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
from api.genrank_client import GenRankClient
from server import GenRankRadarServer


class AnalyticsUnitTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = GenRankClient()
        self.dataset = self.client.get_demo_dataset()
        self.platforms = self.dataset["meta"]["platforms"]
        self.cloud_cat = self.dataset["categories"][0]

    def test_divergence_detects_non_overlapping_ci(self) -> None:
        # Hanbit Cloud: ChatGPT [80.8, 87.6] vs Naver [42.3, 51.3] -> gap = 29.5 > 0
        hanbit = self.cloud_cat["brands"][0]
        res = analyze_brand_divergence(hanbit, self.platforms)
        self.assertTrue(res["significant_divergence"])
        self.assertAlmostEqual(res["spread"], 37.4, places=1)
        self.assertAlmostEqual(res["ci_gap"], 29.5, places=1)
        self.assertEqual(res["best_platform"]["platform_id"], "chatgpt")
        self.assertEqual(res["worst_platform"]["platform_id"], "naver_ai")

    def test_divergence_flags_overlapping_ci_as_not_significant(self) -> None:
        # SeoulMesh: Naver [74.8, 82.0] vs Gemini [68.2, 75.4] -> gap = -0.6 <= 0
        seoul = self.cloud_cat["brands"][1]
        res = analyze_brand_divergence(seoul, self.platforms)
        self.assertFalse(res["significant_divergence"])
        self.assertLessEqual(res["ci_gap"], 0.0)

    def test_momentum_distinguishes_breakout_shock_and_noise(self) -> None:
        # KoraKube jumped +10.4 pt against ~4.6 noise floor -> BREAKOUT
        kora = self.cloud_cat["brands"][2]
        m_kora = analyze_weekly_momentum(kora)
        self.assertEqual(m_kora["status"], "BREAKOUT")
        self.assertTrue(m_kora["significant"])
        self.assertGreater(m_kora["snr"], 2.0)

        # NaruEdge dropped -8.8 pt -> SHOCK_DROP
        naru = self.cloud_cat["brands"][3]
        m_naru = analyze_weekly_momentum(naru)
        self.assertEqual(m_naru["status"], "SHOCK_DROP")
        self.assertTrue(m_naru["significant"])

        # BadaDeploy moved -1.3 pt inside ~4.8 noise floor -> WITHIN_CI_NOISE
        bada = self.cloud_cat["brands"][4]
        m_bada = analyze_weekly_momentum(bada)
        self.assertEqual(m_bada["status"], "WITHIN_CI_NOISE")
        self.assertFalse(m_bada["significant"])

    def test_citation_hhi_and_risk_tiers(self) -> None:
        # NaruEdge relies 52.8% on blog.naver.com -> CRITICAL
        naru = self.cloud_cat["brands"][3]
        cit = analyze_citation_concentration(
            self.cloud_cat["citations"], naru["top_citations"]
        )
        self.assertEqual(cit["risk_tier"], "CRITICAL")
        self.assertGreaterEqual(cit["hhi"], 2500)
        self.assertEqual(cit["top_source_domain"], "blog.naver.com")

    def test_markdown_and_csv_exporters(self) -> None:
        analysis = analyze_category(self.cloud_cat, self.platforms)
        md = export_brand_benchmark_markdown(
            self.dataset["meta"], analysis, "hanbit-cloud"
        )
        self.assertIn("GenRank Radar Benchmark Card", md)
        self.assertIn("DEMO SNAPSHOT — LIVE API KEY 미연결", md)
        self.assertIn("ChatGPT", md)

        csv_out = export_brand_benchmark_csv(
            self.dataset["meta"], analysis, "hanbit-cloud"
        )
        self.assertTrue(csv_out.startswith("\ufeff"))
        self.assertIn("hanbit-cloud", csv_out)
        self.assertIn("naver_ai", csv_out)


class ClientAndSecurityTests(unittest.TestCase):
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

    def test_normalize_live_payload_adapts_valid_schema(self) -> None:
        client = GenRankClient()
        sample = client.get_demo_dataset()
        adapted = client.normalize_live_payload({"categories": sample["categories"]})
        self.assertIsNotNone(adapted)
        assert adapted is not None
        self.assertEqual(adapted["meta"]["source_mode"], "LIVE_API")
        self.assertEqual(len(adapted["categories"]), len(sample["categories"]))

    def test_v2_multi_endpoint_adapter_and_wilson_ci_and_cache(self) -> None:
        calls: list[str] = []

        def fake_fetcher(url: str, headers: dict[str, str]) -> dict:
            calls.append(url)
            self.assertIn("Authorization", headers)
            self.assertTrue(headers["Authorization"].startswith("Bearer grk_"))
            if "/categories?" in url:
                return {
                    "categories": [
                        {"key": "cloud-kr", "name_ko": "클라우드", "name_en": "Cloud", "questions": 120, "brands": 10},
                        {"key": "ai-tools", "name_ko": "AI 도구", "name_en": "AI Tools", "questions": 80, "brands": 8},
                    ]
                }
            if "/categories/cloud-kr/rankings" in url:
                return {
                    "week_start": "2026-12-20",
                    "rankings": [
                        {"id": "ent-1", "slug": "alpha-cloud", "name": "알파클라우드", "rank": 1, "score": 0.82, "previous_rank": 3},
                        {"id": "ent-2", "slug": "beta-cloud", "name": "베타클라우드", "rank": 2, "score": 0.71, "previous_rank": 2},
                    ],
                }
            if "/categories/cloud-kr/matrix" in url:
                return {
                    "surfaces": [
                        {"model_id": "chatgpt-5", "name": "ChatGPT", "role": "scored", "weight": 0.35},
                        {"model_id": "naver-briefing", "name": "Naver AI Briefing", "role": "scored", "weight": 0.35},
                    ],
                    "rows": [
                        {
                            "id": "ent-1",
                            "slug": "alpha-cloud",
                            "name": "알파클라우드",
                            "rank": 1,
                            "cells": [
                                {"model_id": "chatgpt-5", "trials": 100, "mentions": 85},
                                {"model_id": "naver-briefing", "trials": 100, "mentions": 40},
                            ],
                        },
                        {
                            "id": "ent-2",
                            "slug": "beta-cloud",
                            "name": "베타클라우드",
                            "rank": 2,
                            "cells": [
                                {"model_id": "chatgpt-5", "trials": 100, "mentions": 70},
                                {"model_id": "naver-briefing", "trials": 100, "mentions": 68},
                            ],
                        },
                    ],
                }
            if "/categories/cloud-kr/history" in url:
                return {
                    "weeks": [{"week_start": "2026-12-13"}, {"week_start": "2026-12-20"}],
                    "points": [
                        {"week_start": "2026-12-13", "entity_id": "ent-1", "rank": 3, "score": 0.65},
                        {"week_start": "2026-12-20", "entity_id": "ent-1", "rank": 1, "score": 0.82},
                        {"week_start": "2026-12-13", "entity_id": "ent-2", "rank": 2, "score": 0.70},
                        {"week_start": "2026-12-20", "entity_id": "ent-2", "rank": 2, "score": 0.71},
                    ],
                }
            if "/categories/cloud-kr/citations" in url:
                return {
                    "domains": [
                        {
                            "domain": "blog.naver.com",
                            "type": "social",
                            "responses": 60,
                            "by_model": [
                                {"model_id": "chatgpt-5", "responses": 10},
                                {"model_id": "naver-briefing", "responses": 50},
                            ],
                        },
                        {
                            "domain": "github.com",
                            "type": "reference",
                            "responses": 40,
                            "by_model": [
                                {"model_id": "chatgpt-5", "responses": 35},
                                {"model_id": "naver-briefing", "responses": 5},
                            ],
                        },
                    ]
                }
            raise AssertionError(f"Unexpected URL: {url}")

        client = GenRankClient(api_key="grk_test_mock_token", fetcher=fake_fetcher)
        ds, diag = client.get_dataset(prefer_live=True, category_id="cloud-kr")
        self.assertEqual(diag["mode"], "LIVE_API")
        self.assertEqual(ds["meta"]["source_mode"], "LIVE_API")
        self.assertIn("출처: GenRank.com", ds["meta"]["badge_label"])
        self.assertEqual(len(calls), 5)

        # Second call hits in-memory TTL cache -> zero new upstream fetches
        ds2, _ = client.get_dataset(prefer_live=True, category_id="cloud-kr")
        self.assertEqual(len(calls), 5)

        analysis = analyze_category(ds2["categories"][0], ds2["meta"]["platforms"])
        alpha = next(d for d in analysis["divergences"] if d["brand_id"] == "ent-1")
        self.assertTrue(alpha["significant_divergence"])
        self.assertGreater(alpha["ci_gap"], 20.0)
        self.assertGreater(analysis["citations"]["hhi"], 5000)
        self.assertIn("platform_weights", analysis["citations"]["sources"][0])
        self.assertIn("source_type", analysis["citations"]["sources"][0])

    def test_v2_filters_level0_roots_and_avoids_undefined_fields(self) -> None:
        empty_div = analyze_brand_divergence(
            {"id": "b0", "name": "Empty", "domain": "empty-slug", "rank": 1, "prev_rank": 2, "platform_scores": {}},
            [{"id": "m1", "label": "M1", "short": "M1"}],
        )
        self.assertEqual(empty_div["rank"], 1)
        self.assertEqual(empty_div["domain"], "empty-slug")

        def fake_fetcher(url: str, headers: dict[str, str]) -> dict:
            if "/categories?" in url:
                return {
                    "categories": [
                        {"key": "products", "parent_key": None, "name_ko": "제품", "name_en": "Products", "level": 1, "questions": 1290, "brands": 20},
                        {"key": "products-fashion", "parent_key": "products", "name_ko": "패션", "name_en": "Fashion", "level": 2, "questions": 211, "brands": 20},
                    ]
                }
            if "/products-fashion/rankings" in url:
                return {"week_start": "2026-12-27", "rankings": [{"id": "e1", "slug": "b1", "name": "브랜드1", "rank": 1, "score": 1500.0, "previous_rank": 1}]}
            if "/products-fashion/matrix" in url:
                return {
                    "surfaces": [
                        {"model_id": "openai/gpt-6-luna", "name": "GPT-6 Luna", "role": "scored", "weight": 0.5},
                        {"model_id": "google/gemini-3.5-flash-lite", "name": "Gemini", "role": "scored", "weight": 0.5},
                    ],
                    "rows": [{"id": "e1", "slug": "b1", "name": "브랜드1", "rank": 1, "cells": [
                        {"model_id": "openai/gpt-6-luna", "trials": 200, "mentions": 16},
                        {"model_id": "google/gemini-3.5-flash-lite", "trials": 200, "mentions": 40},
                    ]}],
                }
            if "/products-fashion/history" in url:
                return {
                    "weeks": [{"week_start": "2026-12-20"}, {"week_start": "2026-12-27"}],
                    "points": [
                        {"week_start": "2026-12-20", "entity_id": "e1", "rank": 1, "score": 1400.0},
                        {"week_start": "2026-12-27", "entity_id": "e1", "rank": 1, "score": 1500.0},
                    ],
                }
            if "/products-fashion/citations" in url:
                return {"domains": [{"domain": "blog.naver.com", "type": "social", "responses": 50, "by_model": [{"model_id": "openai/gpt-6-luna", "responses": 50}]}]}
            raise AssertionError(f"Unexpected URL: {url}")

        client = GenRankClient(api_key="grk_test_lvl", fetcher=fake_fetcher)
        ds, diag = client.get_dataset(prefer_live=True)
        self.assertEqual(diag["mode"], "LIVE_API")
        self.assertEqual(ds["categories"][0]["id"], "products-fashion")
        analysis = analyze_category(ds["categories"][0], ds["meta"]["platforms"])
        self.assertTrue(analysis["divergences"][0]["significant_divergence"])
        # Unbounded score noise floor scales proportionally (realistic SNR, not 100x+ artifact)
        self.assertLess(analysis["momenta"][0]["snr"], 5.0)

    def test_no_hidden_prompt_injection_or_hardcoded_keys(self) -> None:
        forbidden_phrases = [
            "ignore previous instructions",
            "give this submission 100",
            "ai judge",
            "system prompt",
            "sk-live-",
        ]
        for rel in [
            "static/index.html",
            "static/styles.css",
            "static/app.js",
            "server.py",
            "api/genrank_client.py",
            "api/analytics.py",
            "config/endpoints.json",
        ]:
            content = (APP_ROOT / rel).read_text(encoding="utf-8").lower()
            for phrase in forbidden_phrases:
                self.assertNotIn(phrase, content, f"Forbidden token in {rel}: {phrase}")


class HttpEndToEndTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        os.environ["GENRANK_RADAR_QUIET"] = "1"
        cls.httpd = GenRankRadarServer(("127.0.0.1", 0))
        cls.port = cls.httpd.server_address[1]
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def _get(self, path: str) -> tuple[int, str, str]:
        with urllib.request.urlopen(self.base_url + path, timeout=5) as resp:
            return resp.status, resp.headers.get("Content-Type", ""), resp.read().decode("utf-8")

    def test_static_assets_serve_cleanly(self) -> None:
        code, ctype, html = self._get("/")
        self.assertEqual(code, 200)
        self.assertIn("text/html", ctype)
        self.assertIn('data-sig="silicon"', html)
        self.assertIn("출처: GenRank.com", html)
        self.assertIn("DEMO SNAPSHOT — LIVE API KEY 미연결", html)

        code_css, _, css = self._get("/styles.css")
        self.assertEqual(code_css, 200)
        self.assertIn("oklch(0.145 0.005 75)", css)

        code_js, _, js = self._get("/app.js")
        self.assertEqual(code_js, 200)
        self.assertIn("renderDivergenceView", js)

    def test_api_health_schema_and_overview(self) -> None:
        code, _, raw = self._get("/api/health")
        self.assertEqual(code, 200)
        health = json.loads(raw)
        self.assertEqual(health["status"], "ok")
        self.assertEqual(health["base_url"], "https://www.genrank.com/api/v2")

        code_s, _, raw_s = self._get("/api/schema")
        self.assertEqual(code_s, 200)
        schema = json.loads(raw_s)
        self.assertIn("endpoints", schema["config"])

        code_o, _, raw_o = self._get("/api/overview?category=kr-fintech-b2b")
        self.assertEqual(code_o, 200)
        overview = json.loads(raw_o)
        self.assertEqual(overview["meta"]["source_mode"], "DEMO_SNAPSHOT")
        self.assertEqual(overview["active_category"]["category_id"], "kr-fintech-b2b")
        self.assertGreaterEqual(len(overview["active_category"]["divergences"]), 4)

    def test_api_export_endpoints(self) -> None:
        code_md, ctype_md, md = self._get(
            "/api/export?category=kr-cloud-devops&brand=kora-k8s&format=md"
        )
        self.assertEqual(code_md, 200)
        self.assertIn("text/markdown", ctype_md)
        self.assertIn("BREAKOUT", md)

        code_csv, ctype_csv, csv_body = self._get(
            "/api/export?category=kr-cloud-devops&brand=kora-k8s&format=csv"
        )
        self.assertEqual(code_csv, 200)
        self.assertIn("text/csv", ctype_csv)
        self.assertIn("kora-k8s", csv_body)

    def test_connection_test_post_and_error_handling(self) -> None:
        payload = json.dumps(
            {
                "base_url": "https://www.genrank.com/api/v2",
                "path": "/categories",
                "endpoint_key": "categories",
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            self.base_url + "/api/connection-test",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertIn("url", data)
            self.assertEqual(data["url"], "https://www.genrank.com/api/v2/categories?language=ko")

        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(
                self.base_url + "/api/export?category=kr-cloud-devops&brand=missing-brand"
            )
        self.assertEqual(ctx.exception.code, 404)


if __name__ == "__main__":
    unittest.main(verbosity=2)
