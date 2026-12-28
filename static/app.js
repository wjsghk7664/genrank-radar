/* ============================================================================
   GenRank Radar — Frontend Telemetry Controller & Tufte SVG Engine
   Works both backed by server.py (/api/*) AND in pure static hosting mode.
   ============================================================================ */

(() => {
  "use strict";

  const state = {
    meta: null,
    connection: null,
    categories: [],
    activeCategory: null,
    activeCategoryId: null,
    selectedBrandId: null,
    activeView: "divergence",
    filterText: "",
    significantOnly: false,
    momentumFilter: "ALL",
    simState: "NORMAL",
    staticFallbackMode: false,
    fullStaticDataset: null,
    schemaConfig: null,
    cmdkIndex: 0,
    cmdkItems: [],
  };

  const PLAT_COLORS = {
    chatgpt: "var(--plat-gpt)",
    claude: "var(--plat-cld)",
    gemini: "var(--plat-gem)",
    naver_ai: "var(--plat-nvr)",
  };
  const FALLBACK_PALETTE = [
    "var(--plat-gpt)",
    "var(--plat-cld)",
    "var(--plat-gem)",
    "var(--plat-nvr)",
    "var(--accent)",
    "var(--ok)",
  ];
  function getPlatColor(pid) {
    if (!pid) return "var(--ink-1)";
    const low = String(pid).toLowerCase();
    if (PLAT_COLORS[low]) return PLAT_COLORS[low];
    if (low.includes("gpt") || low.includes("openai")) return "var(--plat-gpt)";
    if (low.includes("claude") || low.includes("anthropic")) return "var(--plat-cld)";
    if (low.includes("gemini") || low.includes("google")) return "var(--plat-gem)";
    if (low.includes("naver")) return "var(--plat-nvr)";
    let hash = 0;
    for (let i = 0; i < low.length; i++) hash = (hash * 31 + low.charCodeAt(i)) >>> 0;
    return FALLBACK_PALETTE[hash % FALLBACK_PALETTE.length];
  }

  const $ = (sel) => document.querySelector(sel);
  const $$ = (sel) => Array.from(document.querySelectorAll(sel));

  function escHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  /* -------------------------------------------------------------------------
     Pure Client-Side Analytics Mirror (used only when deployed purely static)
     ------------------------------------------------------------------------- */
  function clientAnalyzeCategory(category, platforms) {
    const brands = category.brands || [];
    const divergences = brands.map((b) => {
      const entries = platforms
        .filter((p) => b.platform_scores && b.platform_scores[p.id])
        .map((p) => {
          const raw = b.platform_scores[p.id];
          const score = Number(raw.score || 0);
          const ci_low = Number(raw.ci_low ?? score);
          const ci_high = Number(raw.ci_high ?? score);
          return {
            platform_id: p.id,
            platform_label: p.label,
            platform_short: p.short,
            score: Number(score.toFixed(1)),
            ci_low: Number(ci_low.toFixed(1)),
            ci_high: Number(ci_high.toFixed(1)),
            ci_half: Number(((ci_high - ci_low) / 2).toFixed(2)),
            rank: Number(raw.rank || 0),
          };
        });
      const scores = entries.map((e) => e.score);
      const mean = scores.reduce((a, c) => a + c, 0) / (scores.length || 1);
      const variance =
        scores.reduce((a, c) => a + (c - mean) ** 2, 0) / (scores.length || 1);
      const best = entries.reduce((m, e) => (e.score > m.score ? e : m), entries[0]);
      const worst = entries.reduce((m, e) => (e.score < m.score ? e : m), entries[0]);
      const spread = best && worst ? best.score - worst.score : 0;
      const ci_gap = best && worst ? best.ci_low - worst.ci_high : 0;
      return {
        brand_id: b.id,
        brand_name: b.name,
        domain: b.domain || "",
        rank: Number(b.rank || 0),
        prev_rank: Number(b.prev_rank || 0),
        mean_score: Number(mean.toFixed(1)),
        spread: Number(spread.toFixed(1)),
        std_dev: Number(Math.sqrt(variance).toFixed(2)),
        significant_divergence: ci_gap > 0,
        ci_gap: Number(ci_gap.toFixed(1)),
        best_platform: best || null,
        worst_platform: worst || null,
        entries,
      };
    });

    const momenta = brands.map((b) => {
      const history = b.weekly_composite || [];
      const prev = history[history.length - 2] || history[0] || {};
      const curr = history[history.length - 1] || {};
      const wow_score_delta = Number(curr.score || 0) - Number(prev.score || 0);
      const wow_rank_delta = Number(prev.rank || 0) - Number(curr.rank || 0);
      const noise_floor = Math.hypot(
        Number(prev.ci_half || 2.5),
        Number(curr.ci_half || 2.5)
      );
      const snr = noise_floor > 0 ? Math.abs(wow_score_delta) / noise_floor : 0;
      const significant = Math.abs(wow_score_delta) > noise_floor;
      let status = "WITHIN_CI_NOISE";
      if (significant && wow_score_delta > 0) status = "BREAKOUT";
      else if (significant && wow_score_delta < 0) status = "SHOCK_DROP";
      const firstScore = Number((history[0] || {}).score || 0);
      return {
        brand_id: b.id,
        brand_name: b.name,
        domain: b.domain || "",
        latest_week: curr.week || "",
        latest_rank: Number(curr.rank || b.rank || 0),
        prev_rank: Number(prev.rank || b.prev_rank || 0),
        latest_score: Number(Number(curr.score || 0).toFixed(1)),
        prev_score: Number(Number(prev.score || 0).toFixed(1)),
        wow_score_delta: Number(wow_score_delta.toFixed(1)),
        period_delta: Number((Number(curr.score || 0) - firstScore).toFixed(1)),
        wow_rank_delta,
        noise_floor: Number(noise_floor.toFixed(2)),
        snr: Number(snr.toFixed(2)),
        status,
        significant,
        history,
      };
    });

    const analyzeCit = (list) => {
      const sorted = [...(list || [])].sort(
        (a, b) => Number(b.share_pct || 0) - Number(a.share_pct || 0)
      );
      const shares = sorted.map((s) => Math.max(0, Number(s.share_pct || 0)));
      const total = shares.reduce((a, c) => a + c, 0);
      const norm = total > 100 ? shares.map((s) => (s * 100) / total) : shares;
      const hhi = Math.round(norm.reduce((a, c) => a + c * c, 0));
      const top = sorted[0] || { domain: "", share_pct: 0 };
      const topShare = Number(Number(top.share_pct || 0).toFixed(1));
      const risk_tier =
        topShare >= 35 || hhi >= 2500
          ? "CRITICAL"
          : topShare >= 24 || hhi >= 1600
          ? "ELEVATED"
          : "LOW";
      return {
        hhi,
        top_source_domain: top.domain || "",
        top_source_share_pct: topShare,
        risk_tier,
        source_count: sorted.length,
        sources: sorted,
      };
    };

    const citations = analyzeCit(category.citations || []);
    const brand_citation_risks = {};
    brands.forEach((b) => {
      brand_citation_risks[b.id] = analyzeCit(b.top_citations || []);
    });

    const platform_benchmarks = {};
    platforms.forEach((p) => {
      const vals = brands
        .map((b) => b.platform_scores?.[p.id]?.score)
        .filter((v) => typeof v === "number")
        .sort((a, b) => a - b);
      if (!vals.length) {
        platform_benchmarks[p.id] = { median: 0, p75: 0, leader: 0 };
        return;
      }
      const mid = Math.floor(vals.length / 2);
      const med = vals.length % 2 ? vals[mid] : (vals[mid - 1] + vals[mid]) / 2;
      const p75 = vals[Math.min(vals.length - 1, Math.ceil(0.75 * vals.length) - 1)];
      platform_benchmarks[p.id] = {
        median: Number(med.toFixed(1)),
        p75: Number(p75.toFixed(1)),
        leader: Number(vals[vals.length - 1].toFixed(1)),
      };
    });

    return {
      category_id: category.id,
      region: category.region,
      name_ko: category.name_ko,
      name_en: category.name_en,
      prompt_count: category.prompt_count,
      brand_count: brands.length,
      kpis: {
        significant_divergence_brands: divergences.filter((d) => d.significant_divergence).length,
        significant_shock_brands: momenta.filter((m) => m.significant).length,
        max_cross_llm_spread: Number(
          Math.max(0, ...divergences.map((d) => d.spread)).toFixed(1)
        ),
        category_hhi: citations.hhi,
        category_citation_risk: citations.risk_tier,
      },
      platform_benchmarks,
      divergences: divergences.sort((a, b) => b.spread - a.spread),
      momenta: momenta.sort((a, b) => Math.abs(b.wow_score_delta) - Math.abs(a.wow_score_delta)),
      citations,
      brand_citation_risks,
    };
  }

  /* -------------------------------------------------------------------------
     Data Loading (Server Proxy First, Seamless Static Fallback)
     ------------------------------------------------------------------------- */
  async function loadOverview(categoryId = null, preferLive = null) {
    renderOperationalState("LOADING");
    const qs = new URLSearchParams();
    if (categoryId) qs.set("category", categoryId);
    if (preferLive === true) qs.set("live", "1");
    else if (preferLive === false) qs.set("live", "0");

    const headers = {};
    const keyVal = ($("#api-key-input")?.value || "").trim();
    if (keyVal) headers["X-GenRank-Api-Key"] = keyVal;

    try {
      const resp = await fetch(`/api/overview?${qs.toString()}`, { headers });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const data = await resp.json();
      state.staticFallbackMode = false;
      applyOverviewData(data);
      return;
    } catch (_serverErr) {
      // Pure static deployment fallback (e.g. GitHub Pages / Cloudflare Pages)
      try {
        if (!state.fullStaticDataset) {
          const fallbackResp = await fetch("../data/demo_snapshot.json");
          if (!fallbackResp.ok) throw new Error("Demo snapshot unavailable");
          state.fullStaticDataset = await fallbackResp.json();
        }
        state.staticFallbackMode = true;
        const ds = state.fullStaticDataset;
        const cat =
          ds.categories.find((c) => c.id === categoryId) || ds.categories[0];
        applyOverviewData({
          meta: ds.meta,
          connection: {
            auth_configured: false,
            base_url: "https://www.genrank.com/api/v2",
            mode: "DEMO_SNAPSHOT",
            live_error: "Static preview hosting detected (start server.py for live API proxy).",
          },
          categories: ds.categories.map((c) => ({
            id: c.id,
            region: c.region,
            name_ko: c.name_ko,
            name_en: c.name_en,
            prompt_count: c.prompt_count,
            brand_count: c.brands.length,
          })),
          active_category: clientAnalyzeCategory(cat, ds.meta.platforms),
        });
      } catch (err) {
        renderOperationalState("ERROR", `데이터를 불러올 수 없습니다: ${err.message}`);
      }
    }
  }

  async function loadSchemaConfig() {
    try {
      const resp = await fetch("/api/schema");
      if (!resp.ok) throw new Error("no backend");
      const data = await resp.json();
      state.schemaConfig = data.config;
      $("#schema-config-view").textContent = JSON.stringify(data.config, null, 2);
      if (data.config?.base_url) $("#api-base-input").value = data.config.base_url;
    } catch (_e) {
      $("#schema-config-view").textContent =
        "Static hosting mode active. Run `python server.py` to inspect and test config/endpoints.json against https://www.genrank.com/api/v2.";
    }
  }

  function applyOverviewData(data) {
    state.meta = data.meta;
    state.connection = data.connection;
    state.categories = data.categories;
    state.activeCategory = data.active_category;
    state.activeCategoryId = data.active_category.category_id;

    const brands = data.active_category.divergences;
    if (!brands.some((b) => b.brand_id === state.selectedBrandId)) {
      state.selectedBrandId = brands[0]?.brand_id || null;
    }

    state.simState = "NORMAL";
    syncSimButtons();
    renderAll();
  }

  /* -------------------------------------------------------------------------
     Renderers
     ------------------------------------------------------------------------- */
  function renderOperationalState(mode, customMsg = "") {
    const overlay = $("#state-overlay");
    const main = $("#workspace-main");

    if (mode === "NORMAL") {
      overlay.classList.add("hidden");
      main.classList.remove("hidden");
      return;
    }

    main.classList.add("hidden");
    overlay.classList.remove("hidden");

    if (mode === "LOADING") {
      overlay.innerHTML = `
        <div class="panel-kicker">TELEMETRY SYNC // LOADING</div>
        <h3 class="state-title">GenRank 주간 신뢰구간 · 인용 매트릭스 집계 중...</h3>
        <div class="skeleton-line" style="width: 78%"></div>
        <div class="skeleton-line" style="width: 94%"></div>
        <div class="skeleton-line" style="width: 62%"></div>
      `;
    } else if (mode === "EMPTY") {
      overlay.innerHTML = `
        <div class="panel-kicker">FILTER RESULT // EMPTY STATE</div>
        <h3 class="state-title">현재 필터 조건에 해당하는 브랜드가 없습니다.</h3>
        <p class="state-copy">검색어 또는 95% CI 유의미 필터 조건을 초기화하면 전체 카테고리 브랜드를 다시 확인할 수 있습니다.</p>
        <button id="btn-reset-empty" class="tactile-btn is-primary" type="button">필터 초기화 (RESET)</button>
      `;
      $("#btn-reset-empty")?.addEventListener("click", () => {
        state.filterText = "";
        state.significantOnly = false;
        state.momentumFilter = "ALL";
        state.simState = "NORMAL";
        $("#brand-filter-input").value = "";
        $("#sig-only-checkbox").checked = false;
        syncSimButtons();
        renderAll();
      });
    } else if (mode === "ERROR") {
      overlay.innerHTML = `
        <div class="panel-kicker" style="color: var(--crit)">DIAGNOSTIC FAULT // ERROR STATE</div>
        <h3 class="state-title">GenRank API 연결 또는 응답 파싱 중 오류가 발생했습니다.</h3>
        <p class="state-copy">${escHtml(customMsg || "Upstream endpoint unreachable or returned unexpected schema.")}</p>
        <div style="display:flex; gap:8px; flex-wrap:wrap;">
          <button id="btn-retry-load" class="tactile-btn is-primary" type="button">RETRY CONNECTION</button>
          <button id="btn-fallback-demo" class="tactile-btn" type="button">DEMO SNAPSHOT으로 복구</button>
        </div>
      `;
      $("#btn-retry-load")?.addEventListener("click", () => loadOverview(state.activeCategoryId, null));
      $("#btn-fallback-demo")?.addEventListener("click", () => {
        state.simState = "NORMAL";
        syncSimButtons();
        if (state.activeCategory) renderAll();
        else loadOverview(null, false);
      });
    }
  }

  function renderAll() {
    if (!state.activeCategory) return;
    if (state.simState !== "NORMAL") {
      renderOperationalState(state.simState);
      return;
    }

    renderHeaderAndKpis();
    const filteredDiv = getFilteredDivergences();
    const filteredMom = getFilteredMomenta();

    if (
      (state.activeView === "divergence" && filteredDiv.length === 0) ||
      (state.activeView === "momentum" && filteredMom.length === 0)
    ) {
      renderOperationalState("EMPTY");
      return;
    }

    renderOperationalState("NORMAL");
    renderDivergenceView(filteredDiv);
    renderMomentumView(filteredMom);
    renderCitationsView();
    renderExportView();
    renderDetailInspector();
  }

  function renderHeaderAndKpis() {
    const badge = $("#source-badge");
    const isLive = state.meta?.source_mode === "LIVE_API";
    badge.textContent = state.meta?.badge_label || "DEMO SNAPSHOT — LIVE API KEY 미연결";
    badge.className = `source-badge ${isLive ? "is-live" : "is-demo"}`;

    const desc = $("#provenance-desc");
    if (state.connection?.live_error) {
      desc.textContent = `LIVE 폴백 알림: ${state.connection.live_error}`;
    } else if (isLive) {
      desc.textContent = `LIVE 연결됨 · ${state.activeCategory.prompt_count}개 객관 프롬프트 · 95% 신뢰구간 기반 주간 실측`;
    } else {
      desc.textContent = `오프라인 스냅샷 미리보기 (${state.activeCategory.region} · ${state.activeCategory.prompt_count} prompts/wk) — GENRANK_API_KEY 연결 시 실시간 /api/v2 데이터로 자동 전환됩니다.`;
    }

    // Category selector
    const sel = $("#category-select");
    if (sel.options.length !== state.categories.length) {
      sel.innerHTML = state.categories
        .map(
          (c) =>
            `<option value="${escHtml(c.id)}">[${escHtml(c.region)}] ${escHtml(c.name_ko)}</option>`
        )
        .join("");
    }
    sel.value = state.activeCategoryId;

    const k = state.activeCategory.kpis;
    $("#kpi-div-brands").textContent = `${k.significant_divergence_brands} / ${state.activeCategory.brand_count}`;
    $("#kpi-max-spread").textContent = `${k.max_cross_llm_spread.toFixed(1)} pt`;
    $("#kpi-shocks").textContent = `${k.significant_shock_brands} / ${state.activeCategory.brand_count}`;
    $("#kpi-hhi").textContent = `${k.category_hhi.toLocaleString()} (${k.category_citation_risk})`;
  }

  function getFilteredDivergences() {
    const q = state.filterText.trim().toLowerCase();
    return state.activeCategory.divergences.filter((d) => {
      if (state.significantOnly && !d.significant_divergence) return false;
      if (!q) return true;
      return (
        d.brand_name.toLowerCase().includes(q) ||
        d.domain.toLowerCase().includes(q) ||
        d.brand_id.toLowerCase().includes(q)
      );
    });
  }

  function getFilteredMomenta() {
    const q = state.filterText.trim().toLowerCase();
    return state.activeCategory.momenta.filter((m) => {
      if (state.significantOnly && !m.significant) return false;
      if (state.momentumFilter !== "ALL" && m.status !== state.momentumFilter) return false;
      if (!q) return true;
      return (
        m.brand_name.toLowerCase().includes(q) ||
        m.domain.toLowerCase().includes(q) ||
        m.brand_id.toLowerCase().includes(q)
      );
    });
  }

  /* -------------------------------------------------------------------------
     View 01: Tufte Cross-LLM Error-Bar Divergence Matrix
     ------------------------------------------------------------------------- */
  function renderDivergenceView(rows) {
    const platforms = state.meta?.platforms || [];
    const legendEl = $("#divergence-legend");
    if (legendEl && platforms.length) {
      legendEl.innerHTML =
        platforms
          .map(
            (p) =>
              `<span class="legend-item"><i class="dot-plat" style="background:${getPlatColor(p.id)};"></i>${escHtml(p.label)}</span>`
          )
          .join("") +
        `<span class="legend-item"><i class="dot-plat plat-gap"></i>비중첩 격차</span>`;
    }

    const well = $("#divergence-chart-well");
    const rowH = Math.max(54, 18 + platforms.length * 7);
    const padL = 178;
    const padR = 72;
    const padT = 26;
    const padB = 22;
    const width = 760;
    const plotW = width - padL - padR;
    const height = padT + rows.length * rowH + padB;

    const maxCiHigh = rows.reduce((mx, d) => {
      const m = (d.entries || []).reduce((a, e) => Math.max(a, Number(e.ci_high || 0)), 0);
      return Math.max(mx, m);
    }, 0);
    const xMax =
      maxCiHigh <= 12 ? 15 :
      maxCiHigh <= 22 ? 25 :
      maxCiHigh <= 45 ? 50 :
      maxCiHigh <= 75 ? 80 : 100;
    const xOf = (score) => padL + (Math.max(0, Math.min(xMax, score)) / xMax) * plotW;

    const tickVals = [0, xMax * 0.25, xMax * 0.5, xMax * 0.75, xMax];
    const ticks = tickVals
      .map(
        (v, ti) => `
      <line x1="${xOf(v).toFixed(1)}" y1="${padT - 6}" x2="${xOf(v).toFixed(1)}" y2="${height - padB}" stroke="var(--hairline)" stroke-dasharray="${ti === 2 ? "3 3" : "none"}" />
      <text x="${xOf(v).toFixed(1)}" y="${padT - 11}" text-anchor="middle" fill="var(--ink-3)" font-family="var(--font-mono)" font-size="10">${Number.isInteger(v) ? v : v.toFixed(1)}%</text>
    `
      )
      .join("");

    const offsets = {};
    const nPlat = Math.max(1, platforms.length);
    const spanY = Math.min(34, (nPlat - 1) * 6.5);
    platforms.forEach((p, idx) => {
      offsets[p.id] = nPlat === 1 ? 0 : -spanY / 2 + (idx / (nPlat - 1)) * spanY;
    });
    const svgRows = rows
      .map((d, idx) => {
        const cy = padT + idx * rowH + rowH / 2;
        const isSel = d.brand_id === state.selectedBrandId;
        const gapBridge =
          d.significant_divergence && d.best_platform && d.worst_platform
            ? `<rect x="${xOf(d.worst_platform.ci_high).toFixed(1)}" y="${cy - 17}" width="${Math.max(2, xOf(d.best_platform.ci_low) - xOf(d.worst_platform.ci_high)).toFixed(1)}" height="34" fill="var(--accent-soft)" stroke="var(--accent)" stroke-width="1" stroke-dasharray="2 2" />`
            : "";

        const whiskers = d.entries
          .map((e) => {
            const y = cy + (offsets[e.platform_id] || 0);
            const c = getPlatColor(e.platform_id);
            return `
              <line x1="${xOf(e.ci_low).toFixed(1)}" y1="${y}" x2="${xOf(e.ci_high).toFixed(1)}" y2="${y}" stroke="${c}" stroke-width="1.6" opacity="0.85" />
              <line x1="${xOf(e.ci_low).toFixed(1)}" y1="${y - 2.5}" x2="${xOf(e.ci_low).toFixed(1)}" y2="${y + 2.5}" stroke="${c}" stroke-width="1.2" />
              <line x1="${xOf(e.ci_high).toFixed(1)}" y1="${y - 2.5}" x2="${xOf(e.ci_high).toFixed(1)}" y2="${y + 2.5}" stroke="${c}" stroke-width="1.2" />
              <circle cx="${xOf(e.score).toFixed(1)}" cy="${y}" r="3.4" fill="${c}">
                <title>${escHtml(d.brand_name)} · ${escHtml(e.platform_label)}: ${e.score.toFixed(1)} (95% CI [${e.ci_low.toFixed(1)}, ${e.ci_high.toFixed(1)}])</title>
              </circle>
            `;
          })
          .join("");

        return `
          <g class="svg-brand-row" data-brand="${escHtml(d.brand_id)}" style="cursor:pointer;">
            <rect x="0" y="${padT + idx * rowH}" width="${width}" height="${rowH}" fill="${isSel ? "var(--accent-soft)" : "transparent"}" />
            <line x1="0" y1="${padT + (idx + 1) * rowH}" x2="${width}" y2="${padT + (idx + 1) * rowH}" stroke="var(--hairline)" />
            <text x="8" y="${cy - 3}" fill="var(--ink-1)" font-family="var(--font-body)" font-size="12" font-weight="600">${escHtml(d.brand_name.split(" (")[0])}</text>
            <text x="8" y="${cy + 13}" fill="var(--ink-3)" font-family="var(--font-mono)" font-size="10">#${d.rank} · ${escHtml(d.domain)}</text>
            ${gapBridge}
            ${whiskers}
            <text x="${width - 8}" y="${cy + 4}" text-anchor="end" fill="${d.significant_divergence ? "var(--accent)" : "var(--ink-2)"}" font-family="var(--font-mono)" font-size="11" font-weight="600">Δ${d.spread.toFixed(1)}</text>
          </g>
        `;
      })
      .join("");

    well.innerHTML = `<svg viewBox="0 0 ${width} ${height}" role="img" aria-label="Cross-LLM 95% CI divergence plot">${ticks}${svgRows}</svg>`;
    well.querySelectorAll(".svg-brand-row").forEach((g) => {
      g.addEventListener("click", () => selectBrand(g.getAttribute("data-brand")));
    });

    const tbody = $("#divergence-tbody");
    tbody.innerHTML = rows
      .map((d) => {
        const isSel = d.brand_id === state.selectedBrandId;
        const best = d.best_platform;
        const worst = d.worst_platform;
        const statusHtml = d.significant_divergence
          ? `<span class="status-pill is-sig">CI NON-OVERLAP</span>`
          : `<span class="status-pill">OVERLAPPING</span>`;
        return `
          <tr data-brand="${escHtml(d.brand_id)}" class="${isSel ? "is-selected" : ""}">
            <td>
              <div class="brand-cell-name">${escHtml(d.brand_name)}</div>
              <div class="brand-cell-domain">${escHtml(d.domain)}</div>
            </td>
            <td class="num">${d.mean_score.toFixed(1)}</td>
            <td class="num" style="color:${d.significant_divergence ? "var(--accent)" : "var(--ink-1)"}; font-weight:600;">${d.spread.toFixed(1)} pt</td>
            <td class="num">${d.ci_gap >= 0 ? "+" : ""}${d.ci_gap.toFixed(1)} pt</td>
            <td class="atelier-tabular" style="font-size:12px;">${best ? `${best.platform_short} ${best.score.toFixed(1)}` : "—"} → ${worst ? `${worst.platform_short} ${worst.score.toFixed(1)}` : "—"}</td>
            <td>${statusHtml}</td>
          </tr>
        `;
      })
      .join("");

    tbody.querySelectorAll("tr").forEach((tr) => {
      tr.addEventListener("click", () => selectBrand(tr.getAttribute("data-brand")));
    });
  }

  /* -------------------------------------------------------------------------
     View 02: Weekly Rank Shock & 6-Week CI Ribbon Trajectory
     ------------------------------------------------------------------------- */
  function renderMomentumView(rows) {
    const well = $("#momentum-chart-well");
    const activeBrand =
      rows.find((r) => r.brand_id === state.selectedBrandId) || rows[0];

    if (activeBrand && activeBrand.history.length >= 2) {
      const hist = activeBrand.history;
      const width = 760;
      const height = 220;
      const padL = 48;
      const padR = 74;
      const padT = 26;
      const padB = 30;
      const plotW = width - padL - padR;
      const plotH = height - padT - padB;

      const vals = hist.flatMap((h) => [h.score - h.ci_half, h.score + h.ci_half]);
      const rawMin = Math.min(...vals);
      const rawMax = Math.max(...vals);
      const span = Math.max(10, rawMax - rawMin);
      const pad = span * 0.12;
      const minY = Math.max(0, Math.floor(rawMin - pad));
      const maxY = rawMax <= 100 ? Math.min(100, Math.ceil((rawMax + 4) / 5) * 5) : Math.ceil(rawMax + pad);
      const xOf = (i) => padL + (i / (hist.length - 1)) * plotW;
      const yOf = (v) => padT + (1 - (v - minY) / Math.max(1, maxY - minY)) * plotH;

      const upperPts = hist.map((h, i) => `${xOf(i).toFixed(1)},${yOf(h.score + h.ci_half).toFixed(1)}`).join(" ");
      const lowerPts = [...hist]
        .reverse()
        .map((h, revIdx) => {
          const i = hist.length - 1 - revIdx;
          return `${xOf(i).toFixed(1)},${yOf(h.score - h.ci_half).toFixed(1)}`;
        })
        .join(" ");
      const linePts = hist.map((h, i) => `${xOf(i).toFixed(1)},${yOf(h.score).toFixed(1)}`).join(" ");

      const strokeCol =
        activeBrand.status === "BREAKOUT"
          ? "var(--ok)"
          : activeBrand.status === "SHOCK_DROP"
          ? "var(--crit)"
          : "var(--accent)";

      const dotsAndLabels = hist
        .map((h, i) => {
          const x = xOf(i);
          const y = yOf(h.score);
          return `
            <circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${i === hist.length - 1 ? 4.5 : 3}" fill="${strokeCol}" />
            <text x="${x.toFixed(1)}" y="${(y - 9).toFixed(1)}" text-anchor="middle" fill="var(--ink-1)" font-family="var(--font-mono)" font-size="10">${h.score.toFixed(1)}</text>
            <text x="${x.toFixed(1)}" y="${height - 10}" text-anchor="middle" fill="var(--ink-3)" font-family="var(--font-mono)" font-size="10">${escHtml(h.week.replace("2026-", ""))}</text>
          `;
        })
        .join("");

      well.innerHTML = `
        <svg viewBox="0 0 ${width} ${height}" role="img" aria-label="6-week score trajectory with 95% CI ribbon">
          <text x="${padL}" y="14" fill="var(--ink-2)" font-family="var(--font-mono)" font-size="11" font-weight="600">
            ${escHtml(activeBrand.brand_name)} · ${hist.length}-WEEK COMPOSITE SCORE + 95% CI BAND (NOISE FLOOR ±${activeBrand.noise_floor.toFixed(2)} pt · SNR ${activeBrand.snr.toFixed(2)}x)
          </text>
          <line x1="${padL}" y1="${padT}" x2="${width - padR}" y2="${padT}" stroke="var(--hairline)" />
          <line x1="${padL}" y1="${padT + plotH}" x2="${width - padR}" y2="${padT + plotH}" stroke="var(--hairline)" />
          <text x="${padL - 8}" y="${padT + 4}" text-anchor="end" fill="var(--ink-3)" font-family="var(--font-mono)" font-size="10">${maxY}</text>
          <text x="${padL - 8}" y="${padT + plotH + 4}" text-anchor="end" fill="var(--ink-3)" font-family="var(--font-mono)" font-size="10">${minY}</text>
          <polygon points="${upperPts} ${lowerPts}" fill="${strokeCol}" opacity="0.16" />
          <polyline points="${linePts}" fill="none" stroke="${strokeCol}" stroke-width="2.4" />
          ${dotsAndLabels}
          <text x="${width - 8}" y="${yOf(hist[hist.length - 1].score).toFixed(1)}" text-anchor="end" fill="${strokeCol}" font-family="var(--font-mono)" font-size="11" font-weight="700">
            ${activeBrand.wow_score_delta >= 0 ? "+" : ""}${activeBrand.wow_score_delta.toFixed(1)} pt
          </text>
        </svg>
      `;
    }

    const tbody = $("#momentum-tbody");
    tbody.innerHTML = rows
      .map((m) => {
        const isSel = m.brand_id === state.selectedBrandId;
        const pillCls =
          m.status === "BREAKOUT"
            ? "is-breakout"
            : m.status === "SHOCK_DROP"
            ? "is-crit"
            : "";
        const rankDeltaStr =
          m.wow_rank_delta > 0
            ? `▲${m.wow_rank_delta}`
            : m.wow_rank_delta < 0
            ? `▼${Math.abs(m.wow_rank_delta)}`
            : "0";
        return `
          <tr data-brand="${escHtml(m.brand_id)}" class="${isSel ? "is-selected" : ""}">
            <td>
              <div class="brand-cell-name">${escHtml(m.brand_name)}</div>
              <div class="brand-cell-domain">${escHtml(m.latest_week)}</div>
            </td>
            <td class="num">#${m.latest_rank} (${rankDeltaStr})</td>
            <td class="num">${m.latest_score.toFixed(1)}</td>
            <td class="num" style="color:${m.wow_score_delta > 0 ? "var(--ok)" : m.wow_score_delta < 0 ? "var(--crit)" : "var(--ink-2)"}; font-weight:600;">
              ${m.wow_score_delta >= 0 ? "+" : ""}${m.wow_score_delta.toFixed(1)}
            </td>
            <td class="num">±${m.noise_floor.toFixed(2)}</td>
            <td class="num">${m.snr.toFixed(2)}x</td>
            <td><span class="status-pill ${pillCls}">${escHtml(m.status)}</span></td>
          </tr>
        `;
      })
      .join("");

    tbody.querySelectorAll("tr").forEach((tr) => {
      tr.addEventListener("click", () => selectBrand(tr.getAttribute("data-brand")));
    });
  }

  /* -------------------------------------------------------------------------
     View 03: Citation Source Dependency Bipartite SVG Flow Graph
     ------------------------------------------------------------------------- */
  function renderCitationsView() {
    const cit = state.activeCategory.citations;
    const sources = cit.sources || [];
    const platforms = state.meta.platforms;

    const pill = $("#citation-risk-pill");
    pill.textContent = `HHI ${cit.hhi.toLocaleString()} · ${cit.risk_tier} RISK`;
    pill.className = `status-pill ${
      cit.risk_tier === "CRITICAL"
        ? "is-crit"
        : cit.risk_tier === "ELEVATED"
        ? "is-elevated"
        : "is-ok"
    }`;

    const well = $("#citation-flow-well");
    const width = 760;
    const height = Math.max(250, sources.length * 42 + 42);
    const leftX = 215;
    const rightX = 565;

    const srcPositions = sources.map((s, idx) => ({
      ...s,
      y: 36 + idx * ((height - 62) / Math.max(1, sources.length - 1 || 1)),
    }));
    const platPositions = platforms.map((p, idx) => ({
      ...p,
      y: 44 + idx * ((height - 88) / Math.max(1, platforms.length - 1 || 1)),
    }));

    const flows = [];
    srcPositions.forEach((s) => {
      const weights = s.platform_weights || s.by_platform || {};
      platPositions.forEach((p) => {
        const w = Number(weights[p.id] || 0);
        if (w < 3) return;
        const strokeW = Math.max(1.2, (w / 60) * 10);
        const col = getPlatColor(p.id);
        const c1x = leftX + 125;
        const c2x = rightX - 125;
        flows.push(
          `<path d="M ${leftX} ${s.y.toFixed(1)} C ${c1x} ${s.y.toFixed(1)}, ${c2x} ${p.y.toFixed(1)}, ${rightX} ${p.y.toFixed(1)}" fill="none" stroke="${col}" stroke-width="${strokeW.toFixed(1)}" opacity="${w >= 25 ? "0.62" : "0.24"}">
            <title>${escHtml(s.domain)} → ${escHtml(p.label)}: ${w.toFixed(1)}% platform attribution</title>
          </path>`
        );
      });
    });

    const leftNodes = srcPositions
      .map(
        (s) => `
      <rect x="8" y="${(s.y - 12).toFixed(1)}" width="${leftX - 14}" height="24" rx="2" fill="var(--surface-1)" stroke="var(--hairline-strong)" />
      <text x="16" y="${(s.y + 4).toFixed(1)}" fill="var(--ink-1)" font-family="var(--font-mono)" font-size="11">${escHtml(s.domain)}</text>
      <text x="${leftX - 12}" y="${(s.y + 4).toFixed(1)}" text-anchor="end" fill="${s.share_pct >= 24 ? "var(--accent)" : "var(--ink-2)"}" font-family="var(--font-mono)" font-size="11" font-weight="600">${Number(s.share_pct).toFixed(1)}%</text>
    `
      )
      .join("");

    const rightNodes = platPositions
      .map(
        (p) => `
      <rect x="${rightX + 6}" y="${(p.y - 14).toFixed(1)}" width="${width - rightX - 14}" height="28" rx="2" fill="var(--surface-1)" stroke="${getPlatColor(p.id)}" stroke-width="1.3" />
      <circle cx="${rightX + 20}" cy="${p.y.toFixed(1)}" r="4" fill="${getPlatColor(p.id)}" />
      <text x="${rightX + 32}" y="${(p.y + 4).toFixed(1)}" fill="var(--ink-1)" font-family="var(--font-body)" font-size="12" font-weight="600">${escHtml(p.label)}</text>
    `
      )
      .join("");

    well.innerHTML = `<svg viewBox="0 0 ${width} ${height}" role="img" aria-label="Source domain to AI platform citation flow graph">${flows.join("")}${leftNodes}${rightNodes}</svg>`;

    const theadRow = $("#citation-thead-row");
    if (theadRow) {
      theadRow.innerHTML =
        `<th>CITATION DOMAIN</th><th>TYPE</th><th class="num">SHARE %</th>` +
        platforms.map((p) => `<th class="num" title="${escHtml(p.label)}">${escHtml(p.short)}</th>`).join("");
    }

    const tbody = $("#citation-tbody");
    tbody.innerHTML = sources
      .map((s) => {
        const w = s.platform_weights || s.by_platform || {};
        const platCells = platforms
          .map((p) => `<td class="num">${Number(w[p.id] || 0).toFixed(1)}%</td>`)
          .join("");
        return `
          <tr>
            <td class="atelier-tabular" style="font-weight:600;">${escHtml(s.domain)}</td>
            <td><span class="status-pill">${escHtml(s.source_type || s.category_type || "web")}</span></td>
            <td class="num" style="font-weight:600;">${Number(s.share_pct || 0).toFixed(1)}%</td>
            ${platCells}
          </tr>
        `;
      })
      .join("");
  }

  /* -------------------------------------------------------------------------
     View 04: Brand vs Category Benchmark Card Exporter
     ------------------------------------------------------------------------- */
  function buildBrandMarkdown(brandId) {
    const cat = state.activeCategory;
    const div = cat.divergences.find((d) => d.brand_id === brandId);
    const mom = cat.momenta.find((m) => m.brand_id === brandId);
    const cit = cat.brand_citation_risks[brandId] || {};
    if (!div || !mom) return "";

    const lines = [
      `# GenRank Radar Benchmark Card — ${div.brand_name}`,
      "",
      `- **Category**: ${cat.name_ko} (${cat.name_en}) · Region \`${cat.region}\``,
      `- **Measurement Week**: \`${mom.latest_week}\` · Overall Rank \`#${div.rank}\` (Prev \`#${div.prev_rank}\`)`,
      `- **Data Provenance**: \`${state.meta?.badge_label || "DEMO_SNAPSHOT"}\``,
      `- **Cross-LLM Spread**: \`${div.spread.toFixed(1)} pt\` · Non-Overlapping 95% CI Gap: \`${div.ci_gap >= 0 ? "+" : ""}${div.ci_gap.toFixed(1)} pt\` (${div.significant_divergence ? "SIGNIFICANT" : "OVERLAPPING"})`,
      `- **Weekly Momentum**: \`${mom.wow_score_delta >= 0 ? "+" : ""}${mom.wow_score_delta.toFixed(1)} pt\` vs CI Noise Floor \`±${mom.noise_floor.toFixed(2)} pt\` · SNR \`${mom.snr.toFixed(2)}x\` → **\`${mom.status}\`**`,
      `- **Citation Concentration**: HHI \`${cit.hhi || 0}\` · Top Source \`${cit.top_source_domain || "-"}\` (\`${Number(cit.top_source_share_pct || 0).toFixed(1)}%\`) · Risk **\`${cit.risk_tier || "LOW"}\`**`,
      "",
      "## Cross-LLM Visibility vs Category Benchmark",
      "",
      "| Platform | Brand Score | 95% CI | Platform Rank | Category Median | Category Leader | Delta vs Median |",
      "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
    ];
    div.entries.forEach((e) => {
      const bm = cat.platform_benchmarks[e.platform_id] || { median: 0, leader: 0 };
      const delta = e.score - bm.median;
      lines.push(
        `| ${e.platform_label} | ${e.score.toFixed(1)} | [${e.ci_low.toFixed(1)}, ${e.ci_high.toFixed(1)}] | #${e.rank} | ${bm.median.toFixed(1)} | ${bm.leader.toFixed(1)} | ${delta >= 0 ? "+" : ""}${delta.toFixed(1)} |`
      );
    });
    lines.push("", "## Top Citation Dependencies", "", "| Domain | Attribution Share (%) |", "| :--- | :---: |");
    (cit.sources || []).forEach((s) => {
      lines.push(`| \`${s.domain}\` | ${Number(s.share_pct || 0).toFixed(1)}% |`);
    });
    lines.push("", "---", "_Generated by GenRank Radar (built on GenRank.com weekly multi-LLM measurement schema)._");
    return lines.join("\n") + "\n";
  }

  function buildBrandCsv(brandId) {
    const cat = state.activeCategory;
    const div = cat.divergences.find((d) => d.brand_id === brandId);
    const mom = cat.momenta.find((m) => m.brand_id === brandId);
    if (!div || !mom) return "";
    const esc = (v) => `"${String(v ?? "").replace(/"/g, '""')}"`;
    const rows = [
      [
        "source_mode", "category_id", "region", "week", "brand_id", "brand_name",
        "platform_id", "platform_label", "brand_score", "ci_low", "ci_high",
        "platform_rank", "category_median", "category_leader", "delta_vs_median",
        "wow_score_delta", "wow_snr", "momentum_status",
      ],
    ];
    div.entries.forEach((e) => {
      const bm = cat.platform_benchmarks[e.platform_id] || { median: 0, leader: 0 };
      rows.push([
        state.meta?.source_mode || "DEMO_SNAPSHOT",
        cat.category_id,
        cat.region,
        mom.latest_week,
        div.brand_id,
        div.brand_name,
        e.platform_id,
        e.platform_label,
        e.score.toFixed(1),
        e.ci_low.toFixed(1),
        e.ci_high.toFixed(1),
        e.rank,
        bm.median.toFixed(1),
        bm.leader.toFixed(1),
        (e.score - bm.median >= 0 ? "+" : "") + (e.score - bm.median).toFixed(1),
        (mom.wow_score_delta >= 0 ? "+" : "") + mom.wow_score_delta.toFixed(1),
        mom.snr.toFixed(2),
        mom.status,
      ]);
    });
    return "\ufeff" + rows.map((r) => r.map(esc).join(",")).join("\n") + "\n";
  }

  function renderExportView() {
    const brandId = state.selectedBrandId;
    if (!brandId) return;
    const cat = state.activeCategory;
    const div = cat.divergences.find((d) => d.brand_id === brandId);
    const mom = cat.momenta.find((m) => m.brand_id === brandId);
    const cit = cat.brand_citation_risks[brandId] || {};
    if (!div || !mom) return;

    $("#export-summary-cards").innerHTML = `
      <div class="mini-well">
        <span class="mini-label">SELECTED BRAND</span>
        <strong class="mini-val">${escHtml(div.brand_name)}</strong>
      </div>
      <div class="mini-well">
        <span class="mini-label">DIVERGENCE / MOMENTUM</span>
        <strong class="mini-val atelier-tabular">Δ${div.spread.toFixed(1)} pt · ${escHtml(mom.status)}</strong>
      </div>
      <div class="mini-well">
        <span class="mini-label">CITATION RISK</span>
        <strong class="mini-val atelier-tabular">HHI ${cit.hhi || 0} (${escHtml(cit.risk_tier || "LOW")})</strong>
      </div>
    `;
    $("#export-markdown-preview").textContent = buildBrandMarkdown(brandId);
  }

  function triggerDownload(filename, content, mime) {
    const blob = new Blob([content], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }

  /* -------------------------------------------------------------------------
     Right Detail Inspector
     ------------------------------------------------------------------------- */
  function renderDetailInspector() {
    const brandId = state.selectedBrandId;
    if (!brandId) return;
    const cat = state.activeCategory;
    const div = cat.divergences.find((d) => d.brand_id === brandId);
    const mom = cat.momenta.find((m) => m.brand_id === brandId);
    const cit = cat.brand_citation_risks[brandId] || {};
    if (!div || !mom) return;

    $("#detail-brand-name").textContent = div.brand_name;
    $("#detail-brand-domain").textContent = `${div.domain} · ${mom.latest_week}`;
    $("#detail-brand-rank").textContent = `#${div.rank}`;
    $("#detail-spread").textContent = `${div.spread.toFixed(1)} pt`;
    $("#detail-snr").textContent = `${mom.snr.toFixed(2)}x`;
    $("#detail-hhi").textContent = `${cit.hhi || 0}`;

    const maxEntry = Math.max(
      ...div.entries.map((e) => Math.max(e.score, (cat.platform_benchmarks[e.platform_id] || {}).median || 0)),
      1
    );
    const barMax = maxEntry <= 12 ? 15 : maxEntry <= 22 ? 25 : maxEntry <= 45 ? 50 : maxEntry <= 75 ? 80 : 100;

    $("#detail-platform-bars").innerHTML = div.entries
      .map((e) => {
        const bm = cat.platform_benchmarks[e.platform_id] || { median: 0 };
        const col = getPlatColor(e.platform_id);
        const scorePct = Math.min(100, (e.score / barMax) * 100);
        const medPct = Math.min(100, (bm.median / barMax) * 100);
        return `
          <div class="pbar-row">
            <div class="pbar-meta">
              <span>${escHtml(e.platform_label)}</span>
              <span class="atelier-tabular">${e.score.toFixed(1)}% <span style="color:var(--ink-3)">[CI ${e.ci_low.toFixed(1)}–${e.ci_high.toFixed(1)} · Med ${bm.median.toFixed(1)}]</span></span>
            </div>
            <div class="pbar-track">
              <div class="pbar-fill" style="width:${scorePct.toFixed(1)}%; background:${col};"></div>
              <div class="pbar-median-tick" style="left:${medPct.toFixed(1)}%;" title="Category Median: ${bm.median.toFixed(1)}%"></div>
            </div>
          </div>
        `;
      })
      .join("");

    $("#detail-citations").innerHTML = (cit.sources || [])
      .map(
        (s) => `
        <div class="cit-row">
          <span class="atelier-tabular">${escHtml(s.domain)}</span>
          <span class="atelier-tabular" style="font-weight:600; color:${Number(s.share_pct) >= 35 ? "var(--crit)" : "var(--ink-1)"};">${Number(s.share_pct).toFixed(1)}%</span>
        </div>
      `
      )
      .join("");

    // Grounded factual diagnosis (purely derived from computed GenRank metrics)
    const parts = [];
    if (div.significant_divergence && div.best_platform && div.worst_platform) {
      parts.push(
        `${div.best_platform.platform_label}(${div.best_platform.score.toFixed(1)})와 ${div.worst_platform.platform_label}(${div.worst_platform.score.toFixed(1)}) 사이에 95% 신뢰구간이 겹치지 않는 +${div.ci_gap.toFixed(1)}pt 격차가 확인됩니다.`
      );
    } else {
      parts.push(
        `${div.entries.length || (state.meta?.platforms || []).length}개 AI 플랫폼 간 점수 분포가 95% 신뢰구간 범위 내에서 비교적 균형(격차 ${div.spread.toFixed(1)}pt)을 유지하고 있습니다.`
      );
    }
    if (mom.status === "BREAKOUT") {
      parts.push(`최근 1주간 +${mom.wow_score_delta.toFixed(1)}pt 상승은 CI 노이즈(±${mom.noise_floor.toFixed(2)}pt)를 ${mom.snr.toFixed(2)}배 초과한 유의미한 도약입니다.`);
    } else if (mom.status === "SHOCK_DROP") {
      parts.push(`최근 1주간 ${mom.wow_score_delta.toFixed(1)}pt 하락은 CI 노이즈를 ${mom.snr.toFixed(2)}배 초과한 유의미한 급락이므로 인용 출처 변화를 점검해야 합니다.`);
    } else {
      parts.push(`주간 점수 변동(${mom.wow_score_delta >= 0 ? "+" : ""}${mom.wow_score_delta.toFixed(1)}pt)은 95% CI 노이즈(±${mom.noise_floor.toFixed(2)}pt) 이내입니다.`);
    }
    if (cit.risk_tier === "CRITICAL") {
      parts.push(`상위 1개 도메인(${cit.top_source_domain}, ${Number(cit.top_source_share_pct).toFixed(1)}%) 의존도가 높아 단일 출처 리스크(HHI ${cit.hhi})가 큽니다.`);
    }
    $("#detail-diagnosis").textContent = parts.join(" ");
  }

  function selectBrand(brandId) {
    if (!brandId) return;
    state.selectedBrandId = brandId;
    renderAll();
  }

  function switchView(viewName) {
    state.activeView = viewName;
    $$(".tab-btn").forEach((btn) => {
      const active = btn.dataset.view === viewName;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-selected", active ? "true" : "false");
    });
    $$(".view-panel").forEach((panel) => {
      panel.classList.toggle("hidden", panel.id !== `view-${viewName}`);
    });
    renderAll();
  }

  /* -------------------------------------------------------------------------
     API Connection & Schema Inspector Drawer
     ------------------------------------------------------------------------- */
  function openInspector() {
    $("#inspector-backdrop").classList.remove("hidden");
    $("#inspector-drawer").classList.remove("hidden");
    $("#inspector-backdrop").setAttribute("aria-hidden", "false");
  }

  function closeInspector() {
    $("#inspector-backdrop").classList.add("hidden");
    $("#inspector-drawer").classList.add("hidden");
    $("#inspector-backdrop").setAttribute("aria-hidden", "true");
  }

  async function runLiveProbe() {
    const out = $("#probe-output");
    out.textContent = "Probing https://www.genrank.com/api/v2 ...";
    const apiKey = $("#api-key-input").value.trim();
    const baseUrl = $("#api-base-input").value.trim();
    const path = $("#api-path-input").value.trim();

    if (state.staticFallbackMode) {
      out.textContent = JSON.stringify(
        {
          ok: false,
          mode: "static_hosting",
          message:
            "Live API key proxying requires server.py (`python server.py`) so credentials stay off public client bundles and CORS is handled cleanly.",
        },
        null,
        2
      );
      return;
    }

    try {
      const resp = await fetch("/api/connection-test", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(apiKey ? { "X-GenRank-Api-Key": apiKey } : {}),
        },
        body: JSON.stringify({
          base_url: baseUrl,
          path,
          endpoint_key: "categories",
        }),
      });
      const result = await resp.json();
      out.textContent = JSON.stringify(result, null, 2);
    } catch (err) {
      out.textContent = JSON.stringify({ ok: false, error: err.message }, null, 2);
    }
  }

  function syncSimButtons() {
    $$("[data-sim-state]").forEach((btn) => {
      btn.classList.toggle("is-active", btn.dataset.simState === state.simState);
    });
  }

  /* -------------------------------------------------------------------------
     ⌘K Command Palette
     ------------------------------------------------------------------------- */
  function buildCommandCatalog() {
    const items = [];
    if (state.activeCategory) {
      state.activeCategory.divergences.forEach((d) => {
        items.push({
          label: `${d.brand_name} (${d.domain})`,
          type: "BRAND",
          run: () => {
            selectBrand(d.brand_id);
          },
        });
      });
      (state.activeCategory.citations?.sources || []).forEach((s) => {
        items.push({
          label: `${s.domain} (${Number(s.share_pct).toFixed(1)}% share)`,
          type: "CITATION",
          run: () => {
            switchView("citations");
          },
        });
      });
    }
    state.categories.forEach((c) => {
      items.push({
        label: `[${c.region}] ${c.name_ko} (${c.name_en})`,
        type: "CATEGORY",
        run: () => loadOverview(c.id, null),
      });
    });
    items.push(
      { label: "View 01: 교차 AI 격차 매트릭스", type: "VIEW", run: () => switchView("divergence") },
      { label: "View 02: 주간 순위 쇼크 · SNR", type: "VIEW", run: () => switchView("momentum") },
      { label: "View 03: 인용 출처 의존성 그래프", type: "VIEW", run: () => switchView("citations") },
      { label: "View 04: 벤치마크 카드 내보내기", type: "VIEW", run: () => switchView("export") },
      { label: "Open API Connection & Schema Inspector", type: "ACTION", run: openInspector },
      { label: "Toggle Light / Dark Polarity (ATELIER SILICON)", type: "ACTION", run: togglePolarity }
    );
    return items;
  }

  function openCmdk() {
    $("#cmdk-backdrop").classList.remove("hidden");
    $("#cmdk-modal").classList.remove("hidden");
    const input = $("#cmdk-input");
    input.value = "";
    state.cmdkIndex = 0;
    renderCmdkList("");
    input.focus();
  }

  function closeCmdk() {
    $("#cmdk-backdrop").classList.add("hidden");
    $("#cmdk-modal").classList.add("hidden");
  }

  function renderCmdkList(query) {
    const q = query.trim().toLowerCase();
    const all = buildCommandCatalog();
    state.cmdkItems = q
      ? all.filter(
          (i) =>
            i.label.toLowerCase().includes(q) || i.type.toLowerCase().includes(q)
        )
      : all;
    if (state.cmdkIndex >= state.cmdkItems.length) state.cmdkIndex = 0;

    const ul = $("#cmdk-list");
    if (!state.cmdkItems.length) {
      ul.innerHTML = `<li class="cmdk-item"><span>일치하는 명령이나 브랜드가 없습니다.</span></li>`;
      return;
    }
    ul.innerHTML = state.cmdkItems
      .map(
        (item, idx) => `
        <li class="cmdk-item ${idx === state.cmdkIndex ? "is-active" : ""}" data-idx="${idx}" role="option">
          <span>${escHtml(item.label)}</span>
          <span class="cmdk-item-type">${escHtml(item.type)}</span>
        </li>
      `
      )
      .join("");
    ul.querySelectorAll(".cmdk-item").forEach((li) => {
      li.addEventListener("click", () => {
        const idx = Number(li.dataset.idx);
        const chosen = state.cmdkItems[idx];
        closeCmdk();
        chosen?.run();
      });
    });
  }

  /* -------------------------------------------------------------------------
     Polarity & Event Wiring
     ------------------------------------------------------------------------- */
  function togglePolarity() {
    const html = document.documentElement;
    const next = html.getAttribute("data-mode") === "dark" ? "light" : "dark";
    html.setAttribute("data-mode", next);
    $("#mode-toggle-label").textContent = next === "dark" ? "LIGHT" : "DARK";
  }

  function wireEvents() {
    $("#category-select").addEventListener("change", (e) => {
      loadOverview(e.target.value, null);
    });

    $("#mode-toggle").addEventListener("click", togglePolarity);
    $("#inspector-trigger").addEventListener("click", openInspector);
    $("#open-inspector-inline").addEventListener("click", openInspector);
    $("#inspector-close").addEventListener("click", closeInspector);
    $("#inspector-backdrop").addEventListener("click", closeInspector);

    $("#btn-run-probe").addEventListener("click", runLiveProbe);
    $("#btn-try-live-load").addEventListener("click", () => {
      closeInspector();
      loadOverview(state.activeCategoryId, true);
    });

    $$("[data-sim-state]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.simState = btn.dataset.simState;
        syncSimButtons();
        closeInspector();
        renderAll();
      });
    });

    $$(".tab-btn").forEach((btn) => {
      btn.addEventListener("click", () => switchView(btn.dataset.view));
    });

    $("#brand-filter-input").addEventListener("input", (e) => {
      state.filterText = e.target.value;
      renderAll();
    });

    $("#sig-only-checkbox").addEventListener("change", (e) => {
      state.significantOnly = e.target.checked;
      renderAll();
    });

    $$("[data-mom-filter]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.momentumFilter = btn.dataset.momFilter;
        $$("[data-mom-filter]").forEach((b) =>
          b.classList.toggle("is-active", b === btn)
        );
        renderAll();
      });
    });

    $("#detail-open-export").addEventListener("click", () => switchView("export"));

    $("#btn-copy-md").addEventListener("click", async () => {
      const md = buildBrandMarkdown(state.selectedBrandId);
      try {
        await navigator.clipboard.writeText(md);
        $("#export-feedback").textContent = "COPIED TO CLIPBOARD";
      } catch (_e) {
        $("#export-feedback").textContent = "CLIPBOARD UNAVAILABLE — USE DOWNLOAD .MD";
      }
      setTimeout(() => {
        $("#export-feedback").textContent = "";
      }, 2400);
    });

    $("#btn-dl-md").addEventListener("click", () => {
      const bid = state.selectedBrandId;
      if (!bid) return;
      if (!state.staticFallbackMode) {
        window.location.href = `/api/export?category=${encodeURIComponent(state.activeCategoryId)}&brand=${encodeURIComponent(bid)}&format=md`;
      } else {
        triggerDownload(`genrank-${bid}.md`, buildBrandMarkdown(bid), "text/markdown;charset=utf-8");
      }
      $("#export-feedback").textContent = `EXPORTED genrank-${bid}.md`;
    });

    $("#btn-dl-csv").addEventListener("click", () => {
      const bid = state.selectedBrandId;
      if (!bid) return;
      if (!state.staticFallbackMode) {
        window.location.href = `/api/export?category=${encodeURIComponent(state.activeCategoryId)}&brand=${encodeURIComponent(bid)}&format=csv`;
      } else {
        triggerDownload(`genrank-${bid}.csv`, buildBrandCsv(bid), "text/csv;charset=utf-8");
      }
      $("#export-feedback").textContent = `EXPORTED genrank-${bid}.csv`;
    });

    // Command palette events
    $("#cmdk-trigger").addEventListener("click", openCmdk);
    $("#cmdk-backdrop").addEventListener("click", closeCmdk);
    $("#cmdk-input").addEventListener("input", (e) => {
      state.cmdkIndex = 0;
      renderCmdkList(e.target.value);
    });

    document.addEventListener("keydown", (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        if ($("#cmdk-modal").classList.contains("hidden")) openCmdk();
        else closeCmdk();
        return;
      }
      if (e.key === "Escape") {
        closeCmdk();
        closeInspector();
        return;
      }
      if (!$("#cmdk-modal").classList.contains("hidden")) {
        if (e.key === "ArrowDown") {
          e.preventDefault();
          state.cmdkIndex = (state.cmdkIndex + 1) % Math.max(1, state.cmdkItems.length);
          renderCmdkList($("#cmdk-input").value);
        } else if (e.key === "ArrowUp") {
          e.preventDefault();
          state.cmdkIndex =
            (state.cmdkIndex - 1 + Math.max(1, state.cmdkItems.length)) %
            Math.max(1, state.cmdkItems.length);
          renderCmdkList($("#cmdk-input").value);
        } else if (e.key === "Enter" && state.cmdkItems[state.cmdkIndex]) {
          e.preventDefault();
          const chosen = state.cmdkItems[state.cmdkIndex];
          closeCmdk();
          chosen.run();
        }
      }
    });
  }

  wireEvents();
  loadSchemaConfig();
  loadOverview(null, null);
})();
