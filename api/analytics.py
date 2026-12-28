"""Pure statistical analytics engines for GenRank Radar.

Every calculation depends directly on GenRank.com's weekly multi-LLM
visibility scores, 95% confidence intervals, rank histories, and citation
source breakdowns.
"""

from __future__ import annotations

import csv
import io
import math
from statistics import median
from typing import Any


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def analyze_brand_divergence(
    brand: dict[str, Any], platforms: list[dict[str, str]]
) -> dict[str, Any]:
    """Compute cross-LLM visibility divergence with strict 95% CI overlap tests."""
    platform_scores = brand.get("platform_scores", {})
    entries: list[dict[str, Any]] = []

    for plat in platforms:
        pid = plat["id"]
        raw = platform_scores.get(pid)
        if not raw:
            continue
        score = _safe_float(raw.get("score"))
        ci_low = _safe_float(raw.get("ci_low", score))
        ci_high = _safe_float(raw.get("ci_high", score))
        entries.append(
            {
                "platform_id": pid,
                "platform_label": plat["label"],
                "platform_short": plat["short"],
                "score": round(score, 1),
                "ci_low": round(ci_low, 1),
                "ci_high": round(ci_high, 1),
                "ci_half": round((ci_high - ci_low) / 2.0, 2),
                "rank": int(raw.get("rank", 0)),
            }
        )

    if not entries:
        return {
            "brand_id": brand.get("id", ""),
            "brand_name": brand.get("name", ""),
            "domain": brand.get("domain", ""),
            "rank": int(brand.get("rank", 0)),
            "prev_rank": int(brand.get("prev_rank", 0)),
            "mean_score": 0.0,
            "spread": 0.0,
            "std_dev": 0.0,
            "significant_divergence": False,
            "ci_gap": 0.0,
            "best_platform": None,
            "worst_platform": None,
            "entries": [],
        }

    scores = [e["score"] for e in entries]
    mean_score = sum(scores) / len(scores)
    variance = sum((s - mean_score) ** 2 for s in scores) / len(scores)
    std_dev = math.sqrt(variance)

    best = max(entries, key=lambda e: e["score"])
    worst = min(entries, key=lambda e: e["score"])
    spread = best["score"] - worst["score"]
    # Non-overlapping 95% CI gap: positive means statistically distinct platforms
    ci_gap = best["ci_low"] - worst["ci_high"]
    significant = ci_gap > 0.0

    return {
        "brand_id": brand.get("id", ""),
        "brand_name": brand.get("name", ""),
        "domain": brand.get("domain", ""),
        "rank": int(brand.get("rank", 0)),
        "prev_rank": int(brand.get("prev_rank", 0)),
        "mean_score": round(mean_score, 1),
        "spread": round(spread, 1),
        "std_dev": round(std_dev, 2),
        "significant_divergence": significant,
        "ci_gap": round(ci_gap, 1),
        "best_platform": best,
        "worst_platform": worst,
        "entries": entries,
    }


def analyze_weekly_momentum(brand: dict[str, Any]) -> dict[str, Any]:
    """Detect statistically significant WoW rank shocks vs CI sampling noise."""
    history = brand.get("weekly_composite", [])
    if len(history) < 2:
        latest = history[-1] if history else {}
        return {
            "brand_id": brand.get("id", ""),
            "brand_name": brand.get("name", ""),
            "domain": brand.get("domain", ""),
            "latest_week": latest.get("week", ""),
            "latest_rank": int(latest.get("rank", brand.get("rank", 0))),
            "prev_rank": int(brand.get("prev_rank", brand.get("rank", 0))),
            "latest_score": round(_safe_float(latest.get("score")), 1),
            "prev_score": round(_safe_float(latest.get("score")), 1),
            "wow_score_delta": 0.0,
            "period_delta": 0.0,
            "wow_rank_delta": 0,
            "noise_floor": 0.0,
            "snr": 0.0,
            "status": "INSUFFICIENT_HISTORY",
            "significant": False,
            "history": history,
        }

    prev = history[-2]
    curr = history[-1]
    prev_score = _safe_float(prev.get("score"))
    curr_score = _safe_float(curr.get("score"))
    prev_half = _safe_float(prev.get("ci_half"), 2.5)
    curr_half = _safe_float(curr.get("ci_half"), 2.5)

    wow_score_delta = curr_score - prev_score
    wow_rank_delta = int(prev.get("rank", 0)) - int(curr.get("rank", 0))

    # Combined 95% confidence noise floor under independent weekly samples
    noise_floor = math.sqrt(prev_half**2 + curr_half**2)
    snr = abs(wow_score_delta) / noise_floor if noise_floor > 0 else 0.0
    significant = abs(wow_score_delta) > noise_floor

    if significant and wow_score_delta > 0:
        status = "BREAKOUT"
    elif significant and wow_score_delta < 0:
        status = "SHOCK_DROP"
    else:
        status = "WITHIN_CI_NOISE"

    # Compute 6-week cumulative trajectory
    first_score = _safe_float(history[0].get("score"))
    period_delta = curr_score - first_score

    return {
        "brand_id": brand.get("id", ""),
        "brand_name": brand.get("name", ""),
        "domain": brand.get("domain", ""),
        "latest_week": curr.get("week", ""),
        "latest_rank": int(curr.get("rank", brand.get("rank", 0))),
        "prev_rank": int(prev.get("rank", brand.get("prev_rank", 0))),
        "latest_score": round(curr_score, 1),
        "prev_score": round(prev_score, 1),
        "wow_score_delta": round(wow_score_delta, 1),
        "period_delta": round(period_delta, 1),
        "wow_rank_delta": wow_rank_delta,
        "noise_floor": round(noise_floor, 2),
        "snr": round(snr, 2),
        "status": status,
        "significant": significant,
        "history": history,
    }


def analyze_citation_concentration(
    citations: list[dict[str, Any]], brand_top_citations: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    """Compute Herfindahl-Hirschman Index (HHI) and single-source risk."""
    active = brand_top_citations if brand_top_citations else citations
    shares = [max(0.0, _safe_float(c.get("share_pct"))) for c in active]
    total_share = sum(shares)

    if total_share <= 0:
        return {
            "hhi": 0,
            "top_source_domain": "",
            "top_source_share_pct": 0.0,
            "risk_tier": "LOW",
            "source_count": 0,
            "sources": [],
        }

    # Normalize only if sum exceeds 100; otherwise treat remaining share as fragmented tail
    norm_shares = (
        [s * (100.0 / total_share) for s in shares] if total_share > 100.0 else shares
    )
    hhi = int(round(sum(s**2 for s in norm_shares)))
    sorted_sources = sorted(
        active, key=lambda c: _safe_float(c.get("share_pct")), reverse=True
    )
    top_domain = sorted_sources[0].get("domain", "")
    top_share = round(_safe_float(sorted_sources[0].get("share_pct")), 1)

    if top_share >= 35.0 or hhi >= 2500:
        risk_tier = "CRITICAL"
    elif top_share >= 24.0 or hhi >= 1600:
        risk_tier = "ELEVATED"
    else:
        risk_tier = "LOW"

    return {
        "hhi": hhi,
        "top_source_domain": top_domain,
        "top_source_share_pct": top_share,
        "risk_tier": risk_tier,
        "source_count": len(sorted_sources),
        "sources": sorted_sources,
    }


def analyze_category(
    category: dict[str, Any], platforms: list[dict[str, str]]
) -> dict[str, Any]:
    """Build complete analytical summary for one GenRank category."""
    brands = category.get("brands", [])
    divergences = [analyze_brand_divergence(b, platforms) for b in brands]
    momenta = [analyze_weekly_momentum(b) for b in brands]
    category_citations = analyze_citation_concentration(category.get("citations", []))

    brand_citation_risks = {
        b["id"]: analyze_citation_concentration(
            category.get("citations", []), b.get("top_citations", [])
        )
        for b in brands
    }

    # Category-level benchmarks per platform
    platform_benchmarks: dict[str, dict[str, float]] = {}
    for plat in platforms:
        pid = plat["id"]
        vals = [
            _safe_float(b.get("platform_scores", {}).get(pid, {}).get("score"))
            for b in brands
            if pid in b.get("platform_scores", {})
        ]
        if vals:
            sorted_vals = sorted(vals)
            p75_idx = min(len(sorted_vals) - 1, int(math.ceil(0.75 * len(sorted_vals))) - 1)
            platform_benchmarks[pid] = {
                "median": round(float(median(sorted_vals)), 1),
                "p75": round(float(sorted_vals[p75_idx]), 1),
                "leader": round(float(sorted_vals[-1]), 1),
            }
        else:
            platform_benchmarks[pid] = {"median": 0.0, "p75": 0.0, "leader": 0.0}

    sig_div_count = sum(1 for d in divergences if d["significant_divergence"])
    sig_shock_count = sum(1 for m in momenta if m["significant"])
    max_spread = max((d["spread"] for d in divergences), default=0.0)

    return {
        "category_id": category.get("id", ""),
        "region": category.get("region", ""),
        "name_ko": category.get("name_ko", ""),
        "name_en": category.get("name_en", ""),
        "prompt_count": int(category.get("prompt_count", 0)),
        "brand_count": len(brands),
        "kpis": {
            "significant_divergence_brands": sig_div_count,
            "significant_shock_brands": sig_shock_count,
            "max_cross_llm_spread": round(max_spread, 1),
            "category_hhi": category_citations["hhi"],
            "category_citation_risk": category_citations["risk_tier"],
        },
        "platform_benchmarks": platform_benchmarks,
        "divergences": sorted(divergences, key=lambda d: d["spread"], reverse=True),
        "momenta": sorted(momenta, key=lambda m: abs(m["wow_score_delta"]), reverse=True),
        "citations": category_citations,
        "brand_citation_risks": brand_citation_risks,
    }


def export_brand_benchmark_markdown(
    dataset_meta: dict[str, Any],
    category_analysis: dict[str, Any],
    brand_id: str,
) -> str:
    """Render a publication-grade Markdown Brand vs Category Benchmark Card."""
    div = next(
        (d for d in category_analysis["divergences"] if d["brand_id"] == brand_id),
        None,
    )
    mom = next(
        (m for m in category_analysis["momenta"] if m["brand_id"] == brand_id),
        None,
    )
    cit = category_analysis["brand_citation_risks"].get(brand_id, {})
    if not div or not mom:
        raise KeyError(f"Unknown brand_id: {brand_id}")

    benchmarks = category_analysis["platform_benchmarks"]
    source_badge = dataset_meta.get("badge_label", dataset_meta.get("source_mode", "UNKNOWN"))

    lines = [
        f"# GenRank Radar Benchmark Card — {div['brand_name']}",
        "",
        f"- **Category**: {category_analysis['name_ko']} ({category_analysis['name_en']}) · Region `{category_analysis['region']}`",
        f"- **Measurement Week**: `{mom['latest_week']}` · Overall Rank `#{div['rank']}` (Prev `#{div['prev_rank']}`)",
        f"- **Data Provenance**: `{source_badge}`",
        f"- **Cross-LLM Spread**: `{div['spread']:.1f} pt` · Non-Overlapping 95% CI Gap: `{div['ci_gap']:+.1f} pt` ({'SIGNIFICANT' if div['significant_divergence'] else 'OVERLAPPING'})",
        f"- **Weekly Momentum**: `{mom['wow_score_delta']:+.1f} pt` vs CI Noise Floor `±{mom['noise_floor']:.2f} pt` · SNR `{mom['snr']:.2f}x` → **`{mom['status']}`**",
        f"- **Citation Concentration**: HHI `{cit.get('hhi', 0)}` · Top Source `{cit.get('top_source_domain', '-')}` (`{cit.get('top_source_share_pct', 0.0):.1f}%`) · Risk **`{cit.get('risk_tier', 'LOW')}`**",
        "",
        "## Cross-LLM Visibility vs Category Benchmark",
        "",
        "| Platform | Brand Score | 95% CI | Platform Rank | Category Median | Category Leader | Delta vs Median |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]

    for entry in div["entries"]:
        pid = entry["platform_id"]
        bm = benchmarks.get(pid, {"median": 0.0, "leader": 0.0})
        delta = entry["score"] - bm["median"]
        lines.append(
            f"| {entry['platform_label']} | {entry['score']:.1f} | [{entry['ci_low']:.1f}, {entry['ci_high']:.1f}] "
            f"| #{entry['rank']} | {bm['median']:.1f} | {bm['leader']:.1f} | {delta:+.1f} |"
        )

    lines.extend(
        [
            "",
            "## Top Citation Dependencies",
            "",
            "| Domain | Attribution Share (%) |",
            "| :--- | :---: |",
        ]
    )
    for src in cit.get("sources", []):
        lines.append(f"| `{src.get('domain', '-')}` | {float(src.get('share_pct', 0.0)):.1f}% |")

    lines.extend(
        [
            "",
            "---",
            "_Generated by GenRank Radar (built on GenRank.com weekly multi-LLM measurement schema)._",
        ]
    )
    return "\n".join(lines) + "\n"


def export_brand_benchmark_csv(
    dataset_meta: dict[str, Any],
    category_analysis: dict[str, Any],
    brand_id: str,
) -> str:
    """Render UTF-8 CSV benchmark export (Excel-friendly with BOM)."""
    div = next(
        (d for d in category_analysis["divergences"] if d["brand_id"] == brand_id),
        None,
    )
    mom = next(
        (m for m in category_analysis["momenta"] if m["brand_id"] == brand_id),
        None,
    )
    if not div or not mom:
        raise KeyError(f"Unknown brand_id: {brand_id}")

    benchmarks = category_analysis["platform_benchmarks"]
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "source_mode",
            "category_id",
            "region",
            "week",
            "brand_id",
            "brand_name",
            "platform_id",
            "platform_label",
            "brand_score",
            "ci_low",
            "ci_high",
            "platform_rank",
            "category_median",
            "category_leader",
            "delta_vs_median",
            "wow_score_delta",
            "wow_snr",
            "momentum_status",
        ]
    )
    for entry in div["entries"]:
        bm = benchmarks.get(entry["platform_id"], {"median": 0.0, "leader": 0.0})
        writer.writerow(
            [
                dataset_meta.get("source_mode", "UNKNOWN"),
                category_analysis["category_id"],
                category_analysis["region"],
                mom["latest_week"],
                div["brand_id"],
                div["brand_name"],
                entry["platform_id"],
                entry["platform_label"],
                f"{entry['score']:.1f}",
                f"{entry['ci_low']:.1f}",
                f"{entry['ci_high']:.1f}",
                entry["rank"],
                f"{bm['median']:.1f}",
                f"{bm['leader']:.1f}",
                f"{entry['score'] - bm['median']:+.1f}",
                f"{mom['wow_score_delta']:+.1f}",
                f"{mom['snr']:.2f}",
                mom["status"],
            ]
        )
    return "\ufeff" + buf.getvalue()
