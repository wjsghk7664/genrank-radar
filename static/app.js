/* 마지막 한 모금 (The Last Sip) — Tactile Draggable Water Glass + Exact KST Date/Time + Haptics
 *
 * Guarantees:
 * - Zero innerHTML assembly (strict DOM createElement / textContent / setAttribute only).
 * - Identical data-driven timing math (`rule_spec`) as Python `compute_water_cutoff_for_exam`.
 * - Unified `axisMinToSvgY` mapping so drag pointer, water surface, and amber cutoff line
 *   intersect at the exact same pixel.
 * - Real KST absolute datetime arithmetic (examDateIso + examTimeHhmm); never fakes 19:30 daytime.
 * - Full re-render of chips, hero spread, detail panel, buttons, comparison list, and links on change.
 * - Per-appointment scoped localStorage checklist & booking recall with null-safe JSON guards.
 */
(function () {
  "use strict";

  const SVG_TOP_Y = 56;
  const SVG_BOT_Y = 246;
  const AXIS_START_MIN = 1080; // Previous day 18:00
  const BOOKING_KEY_PREFIX = "last_sip_booking_v2:";
  const CHECKLIST_KEY_PREFIX = "last_sip_checklist_v2:";

  function readBoot() {
    const el = document.getElementById("boot-data");
    if (!el) return {};
    try {
      const parsed = JSON.parse(el.textContent || "{}");
      return parsed && typeof parsed === "object" && !Array.isArray(parsed) ? parsed : {};
    } catch {
      return {};
    }
  }

  function safeReadStorageObject(key) {
    try {
      const raw = window.localStorage.getItem(key);
      if (!raw) return {};
      const parsed = JSON.parse(raw);
      return parsed && typeof parsed === "object" && !Array.isArray(parsed) ? parsed : {};
    } catch {
      return {};
    }
  }

  function safeWriteStorageObject(key, obj) {
    try {
      window.localStorage.setItem(key, JSON.stringify(obj));
    } catch {
      /* ignore quota / private mode errors */
    }
  }

  function clearNode(el) {
    if (!el) return;
    while (el.firstChild) el.removeChild(el.firstChild);
  }

  function makeLink(text, href, openNewTab) {
    const a = document.createElement("a");
    a.textContent = text;
    a.setAttribute("href", href);
    if (openNewTab) {
      a.setAttribute("target", "_blank");
      a.setAttribute("rel", "noopener");
    }
    return a;
  }

  function parseHhmm(hhmm) {
    const m = /^(\d{1,2}):(\d{2})$/.exec(String(hhmm || "09:00").trim());
    if (!m) return { h: 9, m: 0, text: "09:00" };
    const h = Number(m[1]);
    const mm = Number(m[2]);
    return {
      h: h,
      m: mm,
      text: String(h).padStart(2, "0") + ":" + String(mm).padStart(2, "0"),
    };
  }

  function formatKoreanClock(hh, mm) {
    const ampm = hh < 12 ? "오전" : "오후";
    const h12 = hh === 0 || hh === 12 ? 12 : hh > 12 ? hh - 12 : hh;
    return ampm + " " + h12 + ":" + String(mm).padStart(2, "0");
  }

  function formatAxisMinutesKo(axisMin) {
    const rounded = Math.round(axisMin);
    if (rounded === 1440) return "전날 자정 00:00";
    const dayLbl = rounded >= 1440 ? "검진 당일" : "검진 전날";
    const rem = ((rounded % 1440) + 1440) % 1440;
    return dayLbl + " " + formatKoreanClock(Math.floor(rem / 60), rem % 60);
  }

  function shortClock(label) {
    return String(label || "")
      .replace("검진 전날 ", "")
      .replace("검진 당일 ", "당일 ")
      .replace("전날 자정 ", "자정 ");
  }

  function formatHoursClean(hours) {
    const rounded = Math.round(hours * 10) / 10;
    return Number.isInteger(rounded) ? String(rounded) : rounded.toFixed(1);
  }

  function axisMinToSvgY(axisMin, examAxisMin) {
    const span = Math.max(240, examAxisMin - AXIS_START_MIN);
    const ratio = Math.max(0, Math.min(1, (axisMin - AXIS_START_MIN) / span));
    return Math.round((SVG_TOP_Y + ratio * (SVG_BOT_Y - SVG_TOP_Y)) * 10) / 10;
  }

  function svgYToAxisMin(svgY, examAxisMin) {
    const span = Math.max(240, examAxisMin - AXIS_START_MIN);
    const ratio = Math.max(0, Math.min(1, (svgY - SVG_TOP_Y) / (SVG_BOT_Y - SVG_TOP_Y)));
    return Math.round((AXIS_START_MIN + ratio * span) / 5) * 5;
  }

  function vibrateBrief() {
    if (typeof navigator !== "undefined" && typeof navigator.vibrate === "function") {
      try {
        navigator.vibrate(25);
      } catch {
        /* ignore */
      }
    }
  }

  /**
   * Mirrors api/protocol_audit.py::compute_water_cutoff_for_exam 1:1 using center.rule_spec.
   * Never fabricates numeric times for conditional or unverified periods.
   */
  function computeTimingForCenter(center, examHhmm) {
    const t = parseHhmm(examHhmm);
    const isPm = t.h >= 12;
    const examAxisMin = 1440 + t.h * 60 + t.m;
    const spec = center && center.rule_spec ? center.rule_spec : null;
    if (!center || !center.identity_verified || !spec) {
      return {
        hasNumeric: false,
        ruleType: center && center.identity_verified ? "conditional" : "unverified",
        summary: (center && center.period_summary) || "물 마감 시각 확인 필요",
        timing: null,
      };
    }

    const ruleType = String((isPm ? spec.pm_rule_type : spec.am_rule_type) || "conditional");
    const summary = String((isPm ? spec.pm_summary : spec.am_summary) || "");
    let waterAxisMin = null;
    let dinnerAxisMin = null;

    if (ruleType === "exact_clock") {
      const wVal = isPm ? spec.pm_water_min : spec.am_water_min;
      const dVal = isPm ? spec.pm_dinner_min : spec.am_dinner_min;
      if (wVal != null) {
        waterAxisMin = Number(wVal);
        dinnerAxisMin = dVal != null ? Number(dVal) : waterAxisMin;
      }
    } else if (ruleType === "hours_before") {
      const wH = isPm ? spec.pm_water_hours_before : spec.am_water_hours_before;
      const dH = isPm ? spec.pm_dinner_hours_before : spec.am_dinner_hours_before;
      if (wH != null) {
        waterAxisMin = examAxisMin - Math.round(Number(wH) * 60);
        dinnerAxisMin = examAxisMin - Math.round(Number(dH != null ? dH : wH) * 60);
      }
    } else if (ruleType === "min_clock_and_hours" && !isPm) {
      if (spec.am_water_clock_min != null && spec.am_min_fast_hours != null) {
        waterAxisMin = Math.min(
          Number(spec.am_water_clock_min),
          examAxisMin - Math.round(Number(spec.am_min_fast_hours) * 60)
        );
        dinnerAxisMin = spec.am_dinner_min != null ? Number(spec.am_dinner_min) : waterAxisMin;
      }
    }

    if (waterAxisMin == null) {
      return {
        hasNumeric: false,
        ruleType: "conditional",
        summary: summary || "예약 안내문 직접 확인 필요",
        timing: null,
      };
    }

    const fastHours = Math.round(((examAxisMin - waterAxisMin) / 60) * 10) / 10;
    return {
      hasNumeric: true,
      ruleType: ruleType,
      summary: summary,
      timing: {
        dinner_axis_min: dinnerAxisMin,
        water_axis_min: waterAxisMin,
        exam_axis_min: examAxisMin,
        dinner_label_ko: formatAxisMinutesKo(dinnerAxisMin),
        water_label_ko: formatAxisMinutesKo(waterAxisMin),
        exam_label_ko: formatAxisMinutesKo(examAxisMin),
        water_fast_hours: fastHours,
        is_pm_exam: isPm,
      },
    };
  }

  /**
   * Compute absolute KST UTC millisecond timestamp for (examDateIso, axisMin).
   * axisMin 0..1439 -> previous calendar day; 1440..2879 -> examDateIso.
   */
  function kstAxisToUtcMs(examDateIso, axisMin) {
    const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(examDateIso || ""));
    if (!m) return null;
    const baseUtc = Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3]), 0, 0, 0) - 9 * 3600000;
    const prevDayStartMs = baseUtc - 24 * 3600000;
    return prevDayStartMs + axisMin * 60000;
  }

  function formatMentionSummary(c) {
    if (c.mentions == null) {
      return "이번 질문 언급 순 #" + c.list_order + " (언급 횟수 미제공)";
    }
    return "이번 질문 유효 답변 " + c.eligible_models + "건 중 " + c.mentions + "곳 언급 (#" + c.list_order + ")";
  }

  function initReloadButtons() {
    document.querySelectorAll("[data-reload-btn]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        window.location.reload();
      });
    });
  }

  function initGlassApp(boot) {
    const centers = Array.isArray(boot.centers) ? boot.centers : [];
    if (!centers.length) return;

    const bookingKey = BOOKING_KEY_PREFIX + String(boot.region_slug || "default");
    let activeSlug = boot.active_slug || centers[0].slug;
    let examTimeHhmm = parseHhmm(boot.exam_time_hhmm || "09:00").text;
    let examDateIso = String(boot.exam_date_iso || "");
    let examDateExplicit = Boolean(boot.exam_date_explicit);
    let restoredBooking = false;

    // Restore saved appointment ATOMICALLY ONLY when no explicit URL query overrode it
    // AND the saved hospital still exists in this week's live regional list!
    // Never copy a vanished hospital's date/time onto a different default hospital.
    const urlParams = new URLSearchParams(window.location.search);
    let droppedSavedCenterName = "";
    if (!boot.has_explicit_query_center && !urlParams.has("time") && !urlParams.has("date")) {
      const savedBooking = safeReadStorageObject(bookingKey);
      if (typeof savedBooking.centerSlug === "string" && savedBooking.centerSlug.length > 0) {
        const matched = centers.find(function (c) { return c.slug === savedBooking.centerSlug; });
        const validTime = typeof savedBooking.examTimeHhmm === "string" && /^\d{2}:\d{2}$/.test(savedBooking.examTimeHhmm);
        const validDate = typeof savedBooking.examDateIso === "string" && /^\d{4}-\d{2}-\d{2}$/.test(savedBooking.examDateIso);
        if (matched && validTime && validDate) {
          activeSlug = matched.slug;
          examTimeHhmm = savedBooking.examTimeHhmm;
          examDateIso = savedBooking.examDateIso;
          examDateExplicit = true;
          restoredBooking = true;
        } else {
          if (!matched) {
            droppedSavedCenterName = typeof savedBooking.centerName === "string" ? savedBooking.centerName : savedBooking.centerSlug;
          }
          try {
            window.localStorage.removeItem(bookingKey);
          } catch {
            /* ignore */
          }
        }
      }
    }

    let scrubMin = 1200;
    let isScrubbing = false;
    let wasPastCutoff = false;

    const touchZone = document.getElementById("glass-touch-zone");
    const glassSvg = document.getElementById("last-sip-glass");
    const slider = document.getElementById("glass-scrub-range");
    const dateInput = document.getElementById("exam-date");
    const bookingNote = document.getElementById("booking-status-note");
    const bigClock = document.getElementById("glass-big-clock");
    const subClock = document.getElementById("glass-sub-clock");
    const hintEl = document.getElementById("glass-hint");
    const waterFill = document.getElementById("glass-water-fill");
    const waterSurface = document.getElementById("glass-water-surface");
    const fastingZone = document.getElementById("glass-fasting-zone");
    const cutoffLine = document.getElementById("glass-cutoff-line");
    const cursorLine = document.getElementById("glass-cursor-line");
    const insideTime = document.getElementById("glass-inside-time");
    const insideNote = document.getElementById("glass-inside-note");

    if (dateInput && examDateIso) {
      dateInput.value = examDateIso;
    }

    function persistBooking() {
      const c = getActiveCenter();
      safeWriteStorageObject(bookingKey, {
        centerSlug: activeSlug,
        centerName: c ? c.name : activeSlug,
        examTimeHhmm: examTimeHhmm,
        examDateIso: examDateIso,
        updatedAt: new Date().toISOString(),
      });
    }

    function getActiveCenter() {
      return centers.find(function (c) { return c.slug === activeSlug; }) || centers[0];
    }

    function syncChecklistForCurrentAppointment() {
      const boxes = document.querySelectorAll("#prep-checklist input[data-check-id]");
      if (!boxes.length) return;
      const scopeKey = CHECKLIST_KEY_PREFIX + boot.region_slug + ":" + activeSlug + ":" + examDateIso;
      const scopeLabel = document.getElementById("checklist-scope-label");
      const active = getActiveCenter();
      if (scopeLabel) {
        scopeLabel.textContent = active.name + " · " + examDateIso + " 예약 기준으로 이 기기에 저장됩니다";
      }
      const saved = safeReadStorageObject(scopeKey);
      boxes.forEach(function (cb) {
        const id = cb.getAttribute("data-check-id");
        cb.checked = Boolean(id && saved[id]);
      });
    }

    function bindChecklistOnce() {
      const boxes = document.querySelectorAll("#prep-checklist input[data-check-id]");
      boxes.forEach(function (cb) {
        cb.addEventListener("change", function () {
          const scopeKey = CHECKLIST_KEY_PREFIX + boot.region_slug + ":" + activeSlug + ":" + examDateIso;
          const saved = safeReadStorageObject(scopeKey);
          const id = cb.getAttribute("data-check-id");
          if (!id) return;
          saved[id] = cb.checked;
          safeWriteStorageObject(scopeKey, saved);
        });
      });
    }

    function updateGlassVisuals(dragging, customAxisMin) {
      const center = getActiveCenter();
      const res = computeTimingForCenter(center, examTimeHhmm);
      const t = parseHhmm(examTimeHhmm);
      const examAxisMin = 1440 + t.h * 60 + t.m;

      if (slider) {
        slider.min = String(AXIS_START_MIN);
        slider.max = String(examAxisMin);
      }

      if (!res.hasNumeric || !res.timing) {
        if (waterFill) {
          waterFill.setAttribute("y", "154");
          waterFill.setAttribute("height", "0");
        }
        if (waterSurface) waterSurface.setAttribute("opacity", "0");
        if (fastingZone) {
          fastingZone.setAttribute("y", "154");
          fastingZone.setAttribute("height", "0");
        }
        if (cursorLine) cursorLine.setAttribute("opacity", "0");
        if (cutoffLine) {
          cutoffLine.setAttribute("y1", "154");
          cutoffLine.setAttribute("y2", "154");
          cutoffLine.setAttribute("opacity", "0.65");
        }
        if (insideTime) {
          insideTime.textContent = center.identity_verified ? "조건형 안내 확인" : "물 마감 시각 확인 필요";
          insideTime.setAttribute("fill", "#E39A3C");
          insideTime.setAttribute("font-size", "15");
        }
        if (insideNote) {
          insideNote.textContent = center.identity_verified ? "공식 안내문 원문 참조" : "공식 안내문 직접 확인";
        }
        if (bigClock) {
          bigClock.textContent = center.identity_verified ? "조건형 안내 · 원문 확인 필요" : "물 마감 시각 확인 필요";
          bigClock.classList.add("past");
        }
        if (subClock) {
          subClock.textContent = res.summary || "정확한 마감 시각은 예약 병원의 안내문을 직접 확인하세요";
        }
        if (slider) {
          slider.setAttribute("aria-valuetext", "물 마감 시각 확인 필요");
        }
        return;
      }

      const tm = res.timing;
      const waterCut = tm.water_axis_min;
      const cutY = axisMinToSvgY(waterCut, examAxisMin);
      const fastH = Math.max(0, Math.round((SVG_BOT_Y - cutY) * 10) / 10);

      if (fastingZone) {
        fastingZone.setAttribute("y", String(cutY));
        fastingZone.setAttribute("height", String(fastH));
      }
      if (cutoffLine) {
        cutoffLine.setAttribute("y1", String(cutY));
        cutoffLine.setAttribute("y2", String(cutY));
        cutoffLine.setAttribute("opacity", "1");
      }

      // Determine exact position: dragging mode OR live KST absolute datetime comparison
      let activeAxisMin = AXIS_START_MIN;
      let mode = "preview"; // preview | future_days | live_before | live_fasting | ended | dragging
      let liveDiffMin = 0;
      let daysAhead = 0;

      if (dragging) {
        mode = "dragging";
        activeAxisMin = Math.max(AXIS_START_MIN, Math.min(examAxisMin, customAxisMin));
      } else {
        const nowMs = Date.now();
        const startMs = kstAxisToUtcMs(examDateIso, AXIS_START_MIN);
        const cutMs = kstAxisToUtcMs(examDateIso, waterCut);
        const examMs = kstAxisToUtcMs(examDateIso, examAxisMin);

        if (startMs != null && cutMs != null && examMs != null) {
          if (nowMs >= examMs) {
            mode = "ended";
            activeAxisMin = examAxisMin;
          } else if (nowMs >= cutMs) {
            mode = "live_fasting";
            activeAxisMin = Math.min(examAxisMin, AXIS_START_MIN + (nowMs - startMs) / 60000);
          } else if (nowMs >= startMs) {
            mode = "live_before";
            activeAxisMin = AXIS_START_MIN + (nowMs - startMs) / 60000;
            liveDiffMin = Math.max(0, Math.round((cutMs - nowMs) / 60000));
          } else {
            // Before previous evening 18:00 KST -> show full drinkable window cleanly (NEVER fake 19:30!)
            const remMs = cutMs - nowMs;
            daysAhead = Math.floor(remMs / (24 * 3600000));
            mode = examDateExplicit ? "future_days" : "preview";
            activeAxisMin = AXIS_START_MIN;
            liveDiffMin = Math.round(remMs / 60000);
          }
        }
      }

      const pastCutoff = activeAxisMin >= waterCut;
      if (dragging && pastCutoff !== wasPastCutoff) {
        vibrateBrief();
      }
      wasPastCutoff = pastCutoff;

      const curY = axisMinToSvgY(activeAxisMin, examAxisMin);
      const fillH = pastCutoff ? 0 : Math.max(0, Math.round((cutY - curY) * 10) / 10);
      const totalDrinkH = Math.max(1, cutY - SVG_TOP_Y);
      const remainRatio = Math.max(0, Math.min(1, fillH / totalDrinkH));

      if (waterFill) {
        waterFill.setAttribute("y", String(pastCutoff ? cutY : curY));
        waterFill.setAttribute("height", String(fillH));
        waterFill.setAttribute("fill", pastCutoff ? "#2B3948" : remainRatio < 0.25 ? "#E39A3C" : "#4AB3C8");
      }
      if (waterSurface) {
        waterSurface.setAttribute("opacity", pastCutoff || fillH <= 0 ? "0" : "1");
        waterSurface.setAttribute("y1", String(curY));
        waterSurface.setAttribute("y2", String(curY));
        waterSurface.setAttribute("stroke", remainRatio < 0.25 ? "#F6C278" : "#9AE2F0");
      }
      if (cursorLine) {
        cursorLine.setAttribute("opacity", pastCutoff && mode !== "preview" && mode !== "future_days" ? "0.9" : "0");
        cursorLine.setAttribute("y1", String(curY));
        cursorLine.setAttribute("y2", String(curY));
      }

      if (insideTime) {
        insideTime.setAttribute("font-size", "20");
        insideTime.setAttribute("fill", pastCutoff ? "#E39A3C" : "#EDF2F6");
        if (mode === "ended") {
          insideTime.textContent = "검진 종료";
        } else if (pastCutoff) {
          insideTime.textContent = "금식 구간";
        } else if (mode === "dragging") {
          const dMin = Math.max(0, Math.round(waterCut - activeAxisMin));
          insideTime.textContent = Math.floor(dMin / 60) + "시간 " + String(dMin % 60).padStart(2, "0") + "분";
        } else if (mode === "live_before") {
          insideTime.textContent = Math.floor(liveDiffMin / 60) + "시간 " + String(liveDiffMin % 60).padStart(2, "0") + "분";
        } else {
          insideTime.textContent = shortClock(tm.water_label_ko);
        }
      }
      if (insideNote) {
        if (mode === "ended") {
          insideNote.textContent = examDateIso + " 예약 경과";
        } else if (pastCutoff) {
          insideNote.textContent = "물·껌·담배 금지 구간";
        } else if (mode === "dragging" || mode === "live_before") {
          insideNote.textContent = "물 마감(" + shortClock(tm.water_label_ko) + ")까지";
        } else {
          insideNote.textContent = "공식 물 마감 · " + formatHoursClean(tm.water_fast_hours) + "시간 공복";
        }
      }

      if (bigClock) {
        bigClock.classList.toggle("past", pastCutoff || mode === "ended");
        if (mode === "dragging") {
          bigClock.textContent = formatAxisMinutesKo(activeAxisMin) + (pastCutoff ? " · 금식" : " · 물 가능");
        } else if (mode === "ended") {
          bigClock.textContent = "검진 예약 시각 경과 (" + examDateIso + ")";
        } else if (mode === "live_fasting") {
          bigClock.textContent = "물 마감 경과 · 금식 구간 (" + shortClock(tm.water_label_ko) + ")";
        } else if (mode === "live_before") {
          bigClock.textContent =
            "물 마감까지 " + Math.floor(liveDiffMin / 60) + "시간 " + String(liveDiffMin % 60).padStart(2, "0") + "분";
        } else if (mode === "future_days") {
          const dLbl = daysAhead > 0 ? "D-" + daysAhead + " · " : "";
          bigClock.textContent = dLbl + "물 마감 " + shortClock(tm.water_label_ko);
        } else {
          bigClock.textContent = "물 마감 · " + tm.water_label_ko;
        }
      }
      if (subClock) {
        subClock.textContent =
          examDateIso + " " + formatKoreanClock(t.h, t.m) + " 검진 · 저녁 " + shortClock(tm.dinner_label_ko) + " · 물 " + shortClock(tm.water_label_ko);
      }
      if (hintEl) {
        hintEl.textContent = dragging
          ? "손을 떼면 현재 시각·예약일 기준으로 돌아옵니다"
          : "유리컵 수면을 위아래로 밀어 시간별 마감 경계를 확인하세요";
      }
      if (slider) {
        if (!dragging) slider.value = String(Math.round(activeAxisMin));
        const valKo = formatAxisMinutesKo(activeAxisMin) + (pastCutoff ? " (금식 구간)" : " (물 허용 구간)");
        slider.setAttribute("aria-valuetext", valKo);
      }
    }

    function updateHeroSpreadAndComparison() {
      const t = parseHhmm(examTimeHhmm);
      const timeKo = formatKoreanClock(t.h, t.m);
      const timed = [];

      // 1) Update all hospital chips + aria-pressed + cutoff labels
      document.querySelectorAll(".chip-btn[data-center-slug]").forEach(function (btn) {
        const slug = btn.getAttribute("data-center-slug");
        const c = centers.find(function (item) { return item.slug === slug; });
        if (!c) return;
        const r = computeTimingForCenter(c, examTimeHhmm);
        const isAct = c.slug === activeSlug;
        btn.classList.toggle("active", isAct);
        btn.classList.toggle("unverified", !r.hasNumeric);
        btn.setAttribute("aria-pressed", isAct ? "true" : "false");
        if (r.hasNumeric && r.timing) {
          btn.textContent = c.name + " · " + shortClock(r.timing.water_label_ko);
          timed.push({ center: c, timing: r.timing });
        } else if (c.identity_verified) {
          btn.textContent = c.name + " · 조건형 확인";
        } else {
          btn.textContent = c.name + " · 확인 필요";
        }
      });

      // 2) Update time pills aria-pressed
      document.querySelectorAll(".time-pill[data-exam-time]").forEach(function (btn) {
        const isSel = btn.getAttribute("data-exam-time") === examTimeHhmm;
        btn.classList.toggle("active", isSel);
        btn.setAttribute("aria-pressed", isSel ? "true" : "false");
      });

      // 3) Update hero spread headline dynamically
      const heroEl = document.getElementById("hero-spread-subline");
      if (heroEl) {
        clearNode(heroEl);
        if (timed.length >= 2) {
          timed.sort(function (a, b) { return a.timing.water_axis_min - b.timing.water_axis_min; });
          const earliest = timed[0];
          const latest = timed[timed.length - 1];
          const spreadH = (latest.timing.water_axis_min - earliest.timing.water_axis_min) / 60;
          if (spreadH > 0) {
            heroEl.appendChild(document.createTextNode("AI가 추천한 " + boot.region_name_ko + " 검진센터, 같은 " + timeKo + " 검진이라도 "));
            const s1 = document.createElement("strong");
            s1.textContent = earliest.center.name + "(" + shortClock(earliest.timing.water_label_ko) + ")";
            heroEl.appendChild(s1);
            heroEl.appendChild(document.createTextNode("과 "));
            const s2 = document.createElement("strong");
            s2.textContent = latest.center.name + "(" + shortClock(latest.timing.water_label_ko) + ")";
            heroEl.appendChild(s2);
            heroEl.appendChild(document.createTextNode("은 공식 물 마감 시각이 "));
            const s3 = document.createElement("strong");
            s3.textContent = formatHoursClean(spreadH) + "시간";
            heroEl.appendChild(s3);
            heroEl.appendChild(document.createTextNode(" 다릅니다."));
          } else {
            heroEl.textContent = boot.region_name_ko + " 추천 병원 중 " + timeKo + " 기준 공식 시각 확인 기관을 유리컵으로 확인하세요.";
          }
        } else if (timed.length === 1) {
          heroEl.textContent =
            boot.region_name_ko + " 추천 병원 중 " + timeKo + " 기준 공식 시각 확인 기관: " +
            timed[0].center.name + " (" + timed[0].timing.water_label_ko + ").";
        } else {
          heroEl.textContent =
            timeKo + " 검진은 대부분 기관에서 개별 안내 확인이 필요합니다. 예약 병원의 공식 안내문을 직접 확인해 주세요.";
        }
      }

      // 4) Update bottom hospital comparison list + propagate time/date into /e/ and topbar links
      const qs = "?time=" + encodeURIComponent(examTimeHhmm) + "&date=" + encodeURIComponent(examDateIso);
      const topQs = "?center=" + encodeURIComponent(activeSlug) + "&time=" + encodeURIComponent(examTimeHhmm) + "&date=" + encodeURIComponent(examDateIso);
      document.querySelectorAll(".topbar-links a[href*='#']").forEach(function (a) {
        const href = a.getAttribute("href") || "";
        const hashIdx = href.indexOf("#");
        if (hashIdx >= 0) {
          a.setAttribute("href", "/r/" + encodeURIComponent(boot.region_slug) + topQs + href.slice(hashIdx));
        }
      });
      document.querySelectorAll("#hospital-comparison-list li[data-compare-slug]").forEach(function (li) {
        const slug = li.getAttribute("data-compare-slug");
        const c = centers.find(function (item) { return item.slug === slug; });
        if (!c) return;
        const r = computeTimingForCenter(c, examTimeHhmm);
        const nameA = li.querySelector("a.center-name");
        const subSp = li.querySelector("span.center-sub");
        if (nameA) nameA.setAttribute("href", c.local_url + qs);
        if (subSp) {
          let cutTxt = "공식 물 마감: 확인 필요 (미등록)";
          if (r.hasNumeric && r.timing) {
            cutTxt = "공식 물 마감(" + timeKo + " 기준): " + r.timing.water_label_ko;
          } else if (c.identity_verified) {
            cutTxt = "조건형 안내: " + r.summary;
          }
          subSp.textContent = cutTxt + " · " + formatMentionSummary(c) + " · " + (boot.week_label_ko || "");
        }
      });
    }

    function renderAll() {
      const c = getActiveCenter();
      const res = computeTimingForCenter(c, examTimeHhmm);
      const t = parseHhmm(examTimeHhmm);
      const timeKo = formatKoreanClock(t.h, t.m);

      updateHeroSpreadAndComparison();

      const nameEl = document.getElementById("active-center-name");
      const badgesEl = document.getElementById("active-center-badges");
      const quoteText = document.getElementById("active-quote-text");
      const quoteFooter = document.getElementById("active-quote-footer");
      const timelineEl = document.getElementById("active-timeline");
      const medNoticeEl = document.getElementById("active-med-notice");
      const actionStrip = document.getElementById("active-action-strip");

      if (nameEl) nameEl.textContent = c.name;

      if (badgesEl) {
        clearNode(badgesEl);
        const badge = document.createElement("span");
        if (res.hasNumeric) {
          badge.className = "badge-verified";
          badge.textContent = "공식 안내문 시각 확인됨";
        } else if (c.identity_verified) {
          badge.className = "badge-conditional";
          badge.textContent = "공식 안내문 확인 · 조건형 지침";
        } else {
          badge.className = "badge-unverified";
          badge.textContent = "공식 안내문 미확인";
        }
        badgesEl.appendChild(badge);
        const dot1 = document.createElement("span");
        dot1.textContent = "·";
        badgesEl.appendChild(dot1);
        const rankSp = document.createElement("span");
        rankSp.textContent = formatMentionSummary(c);
        badgesEl.appendChild(rankSp);
        const dot2 = document.createElement("span");
        dot2.textContent = "·";
        badgesEl.appendChild(dot2);
        badgesEl.appendChild(makeLink("GenRank 센터 원본 ↗", c.genrank_url, true));
      }

      if (quoteText) quoteText.textContent = c.official_quote;
      if (quoteFooter) {
        clearNode(quoteFooter);
        if (c.official_url) {
          quoteFooter.appendChild(document.createTextNode("1차 출처: "));
          quoteFooter.appendChild(makeLink(c.official_url, c.official_url, true));
        } else {
          quoteFooter.appendChild(document.createTextNode("예약 병원 안내문 검색: "));
          quoteFooter.appendChild(makeLink(c.name + " 유의사항 찾기 ↗", c.official_search_url, true));
        }
      }

      if (timelineEl) {
        clearNode(timelineEl);
        const addRow = function (strongTxt, descTxt, isWater) {
          const li = document.createElement("li");
          if (isWater) li.className = "is-water";
          const st = document.createElement("strong");
          st.textContent = strongTxt;
          const sp = document.createElement("span");
          sp.textContent = descTxt;
          li.appendChild(st);
          li.appendChild(sp);
          timelineEl.appendChild(li);
        };
        if (res.hasNumeric && res.timing) {
          const tm = res.timing;
          addRow(tm.dinner_label_ko, "저녁 식사 마감 — 기름진 음식·술·과식을 피하고 가볍게 마무리", false);
          addRow(
            tm.water_label_ko,
            "마지막 물 한 모금 마감 — 이후 물·껌·사탕·담배 포함 금식 (" + formatHoursClean(tm.water_fast_hours) + "시간 공복)",
            true
          );
          addRow("당일 아침", "복용 중인 약물은 임의 중단·변경 금지, 처방 의료진 및 예약 병원 안내문 기준 확인", false);
          addRow(
            tm.exam_label_ko,
            "검진 예약 (" + examDateIso + ") — 신분증·문진표·안경 지참 (수면내시경 시 자가운전 금지)",
            false
          );
        } else if (c.identity_verified) {
          addRow(
            "조건형 지침",
            res.summary + " — 정확한 물 마감 시각은 예약 병원에서 받은 문자·안내문을 확인하세요.",
            true
          );
          addRow("당일 아침", "혈압약·당뇨약·인슐린·항혈전제는 임의로 변경하지 말고 처방 의료진과 예약 병원에 확인하세요.", false);
          addRow(timeKo, "검진 예약 (" + examDateIso + ") — 신분증·문진표 지참, 수면내시경 시 대중교통 이용", false);
        } else {
          addRow(
            "시각 확인 필요",
            "이 기관의 공식 물 마감 시각은 아직 1차 검증 전입니다. 예약 문자·안내문에서 금식 시작 시각을 확인하세요.",
            true
          );
          addRow("당일 아침", "혈압약·당뇨약·인슐린·항혈전제는 임의로 변경하지 말고 예약 병원에 확인하세요.", false);
          addRow(timeKo, "검진 예약 (" + examDateIso + ") — 신분증·문진표 지참, 수면내시경 시 대중교통 이용", false);
        }
      }

      if (medNoticeEl && c.med_notice) {
        medNoticeEl.textContent = c.med_notice;
      }

      // Rebuild action buttons cleanly so text, class, priority, AND href always match the active center!
      const icsUrl =
        "/calendar/last-sip.ics?region=" + encodeURIComponent(boot.region_slug) +
        "&center=" + encodeURIComponent(c.slug) +
        "&time=" + encodeURIComponent(examTimeHhmm) +
        "&date=" + encodeURIComponent(examDateIso);
      const shareUrl =
        window.location.origin + "/card?region=" + encodeURIComponent(boot.region_slug) +
        "&center=" + encodeURIComponent(c.slug) +
        "&time=" + encodeURIComponent(examTimeHhmm) +
        "&date=" + encodeURIComponent(examDateIso);

      if (actionStrip) {
        clearNode(actionStrip);
        const icsA = document.createElement("a");
        icsA.id = "ics-download-link";
        icsA.setAttribute("href", icsUrl);

        const offA = document.createElement("a");
        offA.id = "official-guide-link";
        offA.setAttribute("href", c.official_url || c.official_search_url);
        offA.setAttribute("target", "_blank");
        offA.setAttribute("rel", "noopener");

        if (res.hasNumeric) {
          icsA.className = "btn-primary";
          icsA.textContent = "물 마감·예약 캘린더(.ics) 저장";
          offA.className = "btn-outline";
          offA.textContent = "병원 공식 안내문 원문 ↗";
          actionStrip.appendChild(icsA);
          actionStrip.appendChild(offA);
        } else {
          offA.className = "btn-primary";
          offA.textContent = c.identity_verified ? "병원 공식 안내문 직접 확인 ↗" : "이 병원 공식 금식 안내문 찾기 ↗";
          icsA.className = "btn-outline";
          icsA.textContent = "검진 예약 일정(.ics) 저장";
          actionStrip.appendChild(offA);
          actionStrip.appendChild(icsA);
        }

        const shareBtn = document.createElement("button");
        shareBtn.type = "button";
        shareBtn.id = "share-card-btn";
        shareBtn.className = "btn-outline";
        shareBtn.textContent = "부모님·가족에게 시간표 공유";
        shareBtn.setAttribute("data-share-url", shareUrl);
        shareBtn.setAttribute("data-share-title", c.name + " 건강검진 물 마감 시간표");
        shareBtn.addEventListener("click", function () {
          handleShare(shareBtn);
        });
        actionStrip.appendChild(shareBtn);
      }

      if (bookingNote) {
        if (restoredBooking) {
          bookingNote.textContent = "저장된 예약 복원됨 (" + examDateIso + ")";
        } else if (examDateExplicit) {
          bookingNote.textContent = examDateIso + " 예약일 설정됨";
        } else {
          bookingNote.textContent = "날짜 선택 시 실시간 카운트다운";
        }
      }

      syncChecklistForCurrentAppointment();
      updateGlassVisuals(isScrubbing, scrubMin);
    }

    async function handleShare(shareBtn) {
      const url = shareBtn.getAttribute("data-share-url") || window.location.href;
      const title = shareBtn.getAttribute("data-share-title") || document.title;
      if (navigator.share) {
        try {
          await navigator.share({
            title: title,
            text: "건강검진 물 마감 시간표 (예약 병원 안내문 우선)",
            url: url,
          });
          return;
        } catch {
          /* fall through to clipboard */
        }
      }
      try {
        await navigator.clipboard.writeText(url);
        shareBtn.textContent = "시간표 링크를 복사했습니다";
      } catch {
        const banner = document.getElementById("status-banner");
        const btxt = document.getElementById("status-banner-text");
        if (banner && btxt) {
          btxt.textContent = "복사 권한이 없어 아래 링크를 직접 공유해 주세요: " + url;
          banner.className = "status-banner";
        }
      }
    }

    // Bind hospital chips, exam time pills, and exam date picker
    document.querySelectorAll(".chip-btn[data-center-slug]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        activeSlug = btn.getAttribute("data-center-slug") || activeSlug;
        restoredBooking = false;
        vibrateBrief();
        persistBooking();
        renderAll();
      });
    });

    document.querySelectorAll(".time-pill[data-exam-time]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        examTimeHhmm = btn.getAttribute("data-exam-time") || "09:00";
        restoredBooking = false;
        persistBooking();
        renderAll();
      });
    });

    if (dateInput) {
      dateInput.addEventListener("change", function () {
        if (/^\d{4}-\d{2}-\d{2}$/.test(dateInput.value)) {
          examDateIso = dateInput.value;
          examDateExplicit = true;
          restoredBooking = false;
          persistBooking();
          renderAll();
        }
      });
    }

    // Unified SVG-coordinate pointer drag directly on the water glass
    if (touchZone && glassSvg) {
      function clientYToAxisMin(clientY) {
        const rect = glassSvg.getBoundingClientRect();
        const svgY = ((clientY - rect.top) / Math.max(1, rect.height)) * 284;
        const t = parseHhmm(examTimeHhmm);
        const examAxisMin = 1440 + t.h * 60 + t.m;
        return svgYToAxisMin(svgY, examAxisMin);
      }

      touchZone.addEventListener("pointerdown", function (ev) {
        isScrubbing = true;
        touchZone.setPointerCapture(ev.pointerId);
        scrubMin = clientYToAxisMin(ev.clientY);
        if (slider) slider.value = String(scrubMin);
        updateGlassVisuals(true, scrubMin);
      });

      touchZone.addEventListener("pointermove", function (ev) {
        if (!isScrubbing) return;
        scrubMin = clientYToAxisMin(ev.clientY);
        if (slider) slider.value = String(scrubMin);
        updateGlassVisuals(true, scrubMin);
      });

      function endDrag() {
        if (!isScrubbing) return;
        isScrubbing = false;
        updateGlassVisuals(false, scrubMin);
      }
      touchZone.addEventListener("pointerup", endDrag);
      touchZone.addEventListener("pointercancel", endDrag);
    }

    // Accessible range slider synced 1:1 with glass axis minutes
    if (slider) {
      slider.addEventListener("input", function () {
        isScrubbing = true;
        scrubMin = Number(slider.value);
        updateGlassVisuals(true, scrubMin);
      });
      slider.addEventListener("change", function () {
        isScrubbing = false;
        window.setTimeout(function () {
          if (!isScrubbing) updateGlassVisuals(false, scrubMin);
        }, 1200);
      });
    }

    bindChecklistOnce();
    renderAll();

    if (droppedSavedCenterName) {
      const banner = document.getElementById("status-banner");
      const btxt = document.getElementById("status-banner-text");
      if (banner && btxt) {
        btxt.textContent =
          "이전에 선택한 병원(" + droppedSavedCenterName + ")이 이번 주 목록에 없어 예약 일시 자동 복원을 중단했습니다. 예약 병원을 다시 선택해 주세요.";
        banner.className = "status-banner is-warn";
      }
    }

    // Live 30s KST clock tick
    window.setInterval(function () {
      if (!isScrubbing) updateGlassVisuals(false, scrubMin);
    }, 30000);
  }

  function initSlowNavigationGuard() {
    document.querySelectorAll("a.region-link, a.center-name").forEach(function (link) {
      link.addEventListener("click", function () {
        window.setTimeout(function () {
          const banner = document.getElementById("status-banner");
          const txt = document.getElementById("status-banner-text");
          if (banner && txt) {
            txt.textContent = "최신 측정 결과를 불러오고 있습니다.";
            banner.className = "status-banner is-warn";
          }
        }, 2500);
      });
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    initReloadButtons();
    const boot = readBoot();
    initGlassApp(boot);
    initSlowNavigationGuard();
  });
})();
