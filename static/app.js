/* 살까 말까 — 결제 직전 블라인드 판독기 클라이언트 스크립트 */
(function () {
  "use strict";

  const HOLD_KEY = "salkka_malkka_hold_basket_v1";
  const STREAK_KEY = "salkka_malkka_blind_history_v1";

  function readBoot() {
    const el = document.getElementById("boot-data");
    if (!el) return {};
    try {
      return JSON.parse(el.textContent || "{}");
    } catch {
      return {};
    }
  }

  function esc(str) {
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function loadJson(key, fallback) {
    try {
      const raw = window.localStorage.getItem(key);
      return raw ? JSON.parse(raw) : fallback;
    } catch {
      return fallback;
    }
  }

  function saveJson(key, val) {
    try {
      window.localStorage.setItem(key, JSON.stringify(val));
    } catch {
      /* ignore private-mode quota errors */
    }
  }

  function showNotice(msg) {
    const bar = document.getElementById("live-notice");
    const txt = document.getElementById("live-notice-text");
    if (!bar || !txt) return;
    txt.textContent = msg;
    bar.classList.remove("hidden");
  }

  // -------------------------------------------------------------------------
  // 1. Blind 2-Choice Battle (Rounds 1..3 + instant reveal + weekly record)
  // -------------------------------------------------------------------------
  function initBlindGame(boot) {
    const rounds = Array.isArray(boot.rounds) ? boot.rounds : [];
    if (!rounds.length) return;

    let activeIdx = 0;
    const revealedByRound = {};

    const promptEl = document.getElementById("blind-prompt");
    const titleA = document.getElementById("title-a");
    const subA = document.getElementById("sub-a");
    const cluesA = document.getElementById("clues-a");
    const titleB = document.getElementById("title-b");
    const subB = document.getElementById("sub-b");
    const cluesB = document.getElementById("clues-b");
    const cardA = document.getElementById("card-a");
    const cardB = document.getElementById("card-b");
    const revealPanel = document.getElementById("reveal-panel");
    const streakEl = document.getElementById("blind-streak");

    function updateStreakBanner() {
      if (!streakEl) return;
      const hist = loadJson(STREAK_KEY, {});
      const wk = boot.week_start || "latest";
      const solved = Object.keys(hist[wk] || {}).length;
      if (solved > 0) {
        streakEl.textContent =
          "이번 주(" + wk + ") 블라인드 " + solved + "개 라운드 완료 · 다음 측정 주에 새 대결이 열립니다";
      }
    }

    function renderRound(idx) {
      activeIdx = idx;
      const r = rounds[idx];
      if (!r) return;
      const oa = r.option_a;
      const ob = r.option_b;
      const mix = r.citation_context || { blog_comm_pct: 0, video_pct: 0, shopping_pct: 0 };

      document.querySelectorAll(".round-tab").forEach((btn, i) => {
        btn.classList.toggle("active", i === idx);
      });

      if (promptEl) promptEl.textContent = r.prompt;
      if (cardA) cardA.className = "blind-option";
      if (cardB) cardB.className = "blind-option";

      if (titleA) titleA.textContent = "후보 A (브랜드 비공개)";
      if (subA) subA.textContent = oa.total_models + "개 AI 중 " + oa.active_models + "곳 언급";
      if (cluesA) {
        cluesA.innerHTML =
          "<li><small>AI 추천 격차와 신뢰구간</small>" + esc(oa.gap_note) + "</li>" +
          "<li><small>최근 11주 추천 흐름</small>" + esc(oa.momentum_note) + "</li>" +
          "<li><small>이 분야 AI가 주로 읽은 후기 출처</small>블로그·커뮤니티 " +
          mix.blog_comm_pct.toFixed(1) + "% · 영상 " + mix.video_pct.toFixed(1) + "% · 쇼핑몰 " + mix.shopping_pct.toFixed(1) + "%</li>";
      }

      if (titleB) titleB.textContent = "후보 B (브랜드 비공개)";
      if (subB) subB.textContent = ob.total_models + "개 AI 중 " + ob.active_models + "곳 언급";
      if (cluesB) {
        cluesB.innerHTML =
          "<li><small>AI 추천 격차와 신뢰구간</small>" + esc(ob.gap_note) + "</li>" +
          "<li><small>최근 11주 추천 흐름</small>" + esc(ob.momentum_note) + "</li>" +
          "<li><small>이 분야 AI가 주로 읽은 후기 출처</small>블로그·커뮤니티 " +
          mix.blog_comm_pct.toFixed(1) + "% · 영상 " + mix.video_pct.toFixed(1) + "% · 쇼핑몰 " + mix.shopping_pct.toFixed(1) + "%</li>";
      }

      if (revealedByRound[idx]) {
        applyReveal(idx, revealedByRound[idx]);
      } else if (revealPanel) {
        revealPanel.classList.add("hidden");
        revealPanel.innerHTML = "";
      }
      updateStreakBanner();
    }

    function applyReveal(idx, pick) {
      const r = rounds[idx];
      if (!r || !revealPanel) return;
      revealedByRound[idx] = pick;
      const chosen = pick === "a" ? r.option_a : r.option_b;
      const other = pick === "a" ? r.option_b : r.option_a;

      if (titleA) titleA.textContent = "후보 A = " + r.option_a.brand_name + " (#" + r.option_a.rank + ")";
      if (titleB) titleB.textContent = "후보 B = " + r.option_b.brand_name + " (#" + r.option_b.rank + ")";
      if (cardA) cardA.className = "blind-option " + (pick === "a" ? "picked" : "revealed-other");
      if (cardB) cardB.className = "blind-option " + (pick === "b" ? "picked" : "revealed-other");

      const hist = loadJson(STREAK_KEY, {});
      const wk = boot.week_start || "latest";
      hist[wk] = hist[wk] || {};
      hist[wk][boot.category_id + ":" + r.round_no] = chosen.brand_name;
      saveJson(STREAK_KEY, hist);
      updateStreakBanner();

      let insight = "";
      if (chosen.significant_divergence) {
        insight =
          "고르신 '" + chosen.brand_name + "'은(는) " + chosen.best_label + "에서 " +
          chosen.best_score.toFixed(1) + "%로 높지만 " + chosen.worst_label + "에서는 " +
          chosen.worst_score.toFixed(1) + "%로 플랫폼 간 95% 신뢰구간이 갈립니다. " +
          "결제 전 유튜브 내돈내산 단점 후기를 한 번 더 확인하시는 편이 안전합니다.";
      } else if (chosen.rank > other.rank) {
        insight =
          "흥미로운 선택입니다! 순위는 " + other.brand_name + "(#" + other.rank + ")보다 낮은 #" +
          chosen.rank + "이지만, AI 간 편차가 덜하거나 최근 추세가 탄탄한 후보를 직접 골라내셨습니다.";
      } else {
        insight =
          "고르신 '" + chosen.brand_name + "'은(는) 전체 #" + chosen.rank +
          "이며 6개 AI 평균 추천률 " + chosen.mean_score.toFixed(1) + "%입니다. " +
          "상대 후보 '" + other.brand_name + "'(#" + other.rank + ")와 예산·1일 사용 단가까지 바로 견줘 보세요.";
      }

      const nextIdx = (idx + 1) % rounds.length;
      revealPanel.classList.remove("hidden");
      revealPanel.innerHTML =
        "<h3>블라인드 해제 · 고르신 브랜드는 '" + esc(chosen.brand_name) + "' (#" + chosen.rank + ")입니다</h3>" +
        "<p style='margin:0 0 8px;color:var(--ink-2);'>" + esc(insight) + "</p>" +
        "<p style='margin:0;font-size:0.86rem;color:var(--ink-3);'>측정 주: " + esc(r.week_start) +
        " · 출처: <a href='" + esc(chosen.genrank_url) + "' target='_blank' rel='noopener'>GenRank.com " +
        esc(chosen.brand_name) + " 원본</a> / <a href='" + esc(other.genrank_url) +
        "' target='_blank' rel='noopener'>" + esc(other.brand_name) + " 원본</a></p>" +
        "<div class='reveal-actions'>" +
        "<a class='btn-primary' href='" + esc(r.vs_url) + "'>이 두 브랜드로 1분 결제 판정 · 친구 투표 열기</a>" +
        "<a class='btn-outline' href='" + esc(chosen.shopping_links.naver_shopping) + "' target='_blank' rel='noopener'>" + esc(chosen.brand_name) + " 네이버 쇼핑 최저가</a>" +
        "<a class='btn-outline' href='" + esc(chosen.shopping_links.youtube_review) + "' target='_blank' rel='noopener'>내돈내산 단점 후기</a>" +
        (rounds.length > 1
          ? "<button type='button' class='btn-outline' id='next-round-btn'>다음 블라인드 라운드 도전하기</button>"
          : "") +
        "</div>";

      const nextBtn = document.getElementById("next-round-btn");
      if (nextBtn) {
        nextBtn.addEventListener("click", function () {
          renderRound(nextIdx);
        });
      }
    }

    document.querySelectorAll(".round-tab").forEach((btn, i) => {
      btn.addEventListener("click", function () {
        renderRound(i);
      });
    });

    document.querySelectorAll(".pick-btn[data-pick]").forEach((btn) => {
      btn.addEventListener("click", function () {
        const pick = btn.getAttribute("data-pick");
        if (pick === "a" || pick === "b") {
          applyReveal(activeIdx, pick);
        }
      });
    });

    updateStreakBanner();
  }

  // -------------------------------------------------------------------------
  // 2. 7-Day Cooling-Off Hold Basket (Auto-diff against latest GenRank week!)
  // -------------------------------------------------------------------------
  function renderHoldBasket(boot) {
    const box = document.getElementById("hold-list");
    if (!box) return;
    const items = loadJson(HOLD_KEY, []);
    if (!items.length) {
      box.innerHTML =
        "<div class='hold-empty'>아직 보류함에 담은 상품이 없습니다. 위에서 두 제품을 비교한 뒤 <strong>보류함에 담아 다음 주 순위 변화 보기</strong>를 눌러 두시면 다음 주 월요일에 변화 폭을 바로 비교할 수 있습니다.</div>";
      return;
    }

    const liveMap = boot.live_brands || {};
    const curWeek = boot.week_start || "";

    box.innerHTML = items
      .map(function (it, idx) {
        const liveA = it.cat === boot.category_id ? liveMap[it.a_slug] : null;
        let diffText = "저장 당시 측정 주: " + esc(it.week);
        if (liveA && curWeek && curWeek !== it.week) {
          const rankDiff = Number(it.a_rank) - Number(liveA.rank);
          const scDiff = (Number(liveA.mean_score) - Number(it.a_score)).toFixed(1);
          diffText =
            "저장(" + esc(it.week) + " #" + it.a_rank + ") → 최신(" + esc(curWeek) + " #" +
            liveA.rank + ", 순위 " + (rankDiff >= 0 ? "+" + rankDiff : rankDiff) + ", 추천률 " +
            (Number(scDiff) >= 0 ? "+" + scDiff : scDiff) + "p)";
        } else if (liveA) {
          diffText = "저장 주(" + esc(it.week) + ") 유지 중 · #" + liveA.rank + " (평균 " + liveA.mean_score + "%) · 다음 월요일 자동 비교";
        }
        const vsHref =
          "/vs/" + encodeURIComponent(it.cat) + "/" + encodeURIComponent(it.a_slug) + "/" +
          encodeURIComponent(it.b_slug) + "?price=" + encodeURIComponent(it.price);
        return (
          "<div class='hold-item'>" +
          "<div><strong>" + esc(it.a_name) + " vs " + esc(it.b_name) + "</strong> " +
          "<span style='color:var(--ink-3);font-size:0.86rem;'>(" + esc(it.cat_name) + " · " + Number(it.price).toLocaleString("ko-KR") + "원)</span>" +
          "<div style='font-size:0.86rem;color:var(--ink-2);margin-top:4px;'>" + diffText + "</div></div>" +
          "<div style='display:flex;gap:8px;flex-wrap:wrap;'>" +
          "<a class='btn-outline' href='" + vsHref + "'>다시 판정 보기</a>" +
          "<button type='button' class='btn-outline' data-del-hold='" + idx + "'>삭제</button>" +
          "</div></div>"
        );
      })
      .join("");

    box.querySelectorAll("[data-del-hold]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        const i = Number(btn.getAttribute("data-del-hold"));
        const cur = loadJson(HOLD_KEY, []);
        cur.splice(i, 1);
        saveJson(HOLD_KEY, cur);
        renderHoldBasket(boot);
      });
    });
  }

  function initHoldAndShare(boot) {
    const saveBtn = document.getElementById("save-hold-btn");
    if (saveBtn) {
      saveBtn.addEventListener("click", function () {
        const entry = {
          cat: saveBtn.getAttribute("data-cat") || "",
          cat_name: saveBtn.getAttribute("data-cat-name") || "",
          a_slug: saveBtn.getAttribute("data-a-slug") || "",
          a_name: saveBtn.getAttribute("data-a-name") || "",
          a_rank: Number(saveBtn.getAttribute("data-a-rank") || "0"),
          a_score: Number(saveBtn.getAttribute("data-a-score") || "0"),
          b_slug: saveBtn.getAttribute("data-b-slug") || "",
          b_name: saveBtn.getAttribute("data-b-name") || "",
          b_rank: Number(saveBtn.getAttribute("data-b-rank") || "0"),
          b_score: Number(saveBtn.getAttribute("data-b-score") || "0"),
          price: Number(saveBtn.getAttribute("data-price") || "89000"),
          week: saveBtn.getAttribute("data-week") || "",
        };
        const items = loadJson(HOLD_KEY, []);
        const filtered = items.filter(
          (x) => !(x.cat === entry.cat && x.a_slug === entry.a_slug && x.b_slug === entry.b_slug)
        );
        filtered.unshift(entry);
        saveJson(HOLD_KEY, filtered.slice(0, 12));
        renderHoldBasket(boot);
        saveBtn.textContent = "보류함에 저장했습니다 — 아래 목록 확인";
        const basket = document.getElementById("hold-basket");
        if (basket) basket.scrollIntoView({ behavior: "smooth" });
      });
    }

    const shareBtn = document.getElementById("share-vs-btn");
    if (shareBtn) {
      shareBtn.addEventListener("click", async function () {
        const url = shareBtn.getAttribute("data-share-url") || window.location.href;
        const title = shareBtn.getAttribute("data-share-title") || document.title;
        if (navigator.share) {
          try {
            await navigator.share({ title: title, text: "결제 전 2지선다 투표 부탁해요 (출처: GenRank.com)", url: url });
            return;
          } catch {
            /* fall through to clipboard */
          }
        }
        try {
          await navigator.clipboard.writeText(url);
          shareBtn.textContent = "공유 링크를 복사했습니다";
        } catch {
          showNotice("링크 복사 권한이 없어 주소창 URL을 복사해 공유해 주세요: " + url);
        }
      });
    }

    // 2-option friend vote on /vs/ page
    document.querySelectorAll("[data-vote]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        const picked = btn.getAttribute("data-vote") || "";
        const resEl = document.getElementById("vote-result");
        if (!resEl) return;
        resEl.classList.remove("hidden");
        resEl.innerHTML =
          "<h3>'" + esc(picked) + "' 쪽에 투표했습니다</h3>" +
          "<p style='margin:0;color:var(--ink-2);'>이 의견을 링크를 보낸 분에게 바로 전달하거나, 7일 보류 캘린더를 저장해 다음 주 월요일 순위 유지 여부를 함께 확인해 보세요.</p>";
      });
    });

    // Slow navigation notice if user submits form and server takes > 3s
    document.querySelectorAll("form.decision-form").forEach(function (form) {
      form.addEventListener("submit", function () {
        window.setTimeout(function () {
          showNotice("GenRank.com 실시간 데이터를 불러오고 있습니다. 응답이 느리면 잠시만 기다려 주세요.");
        }, 3000);
      });
    });

    renderHoldBasket(boot);
  }

  document.addEventListener("DOMContentLoaded", function () {
    const boot = readBoot();
    initBlindGame(boot);
    initHoldAndShare(boot);
  });
})();
