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
  const HYDRATION_KEY_PREFIX = "last_sip_hydration_v1:";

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

  function shortHospitalLabel(name, maxLen) {
    const lim = maxLen || 15;
    const txt = String(name || "")
      .trim()
      .replace("서울대학교병원 헬스케어시스템 ", "서울대병원 ")
      .replace("KMI 한국의학연구소 ", "KMI ")
      .replace("인제대학교 ", "")
      .replace("헬스체크업(건강증진센터)", "헬스체크업");
    if (txt.length <= lim) return txt;
    return txt.slice(0, lim - 1).trim() + "…";
  }

  function formatHoursClean(hours) {
    const rounded = Math.round(hours * 10) / 10;
    return Number.isInteger(rounded) ? String(rounded) : rounded.toFixed(1);
  }

  function cleanExcerpt(raw) {
    return String(raw || "")
      .replace(/\[([^\]]+)\]\((https?:\/\/[^)]+)\)/g, "$1")
      .replace(/\*\*([^*]+)\*\*/g, "$1")
      .replace(/__([^_]+)__/g, "$1")
      .replace(/(?:^|\s)#{1,6}\s+/g, " ")
      .replace(/\*\*/g, "")
      .replace(/`/g, "")
      .replace(/\s+/g, " ")
      .trim();
  }

  function axisMinToSvgY(axisMin, examAxisMin) {
    // Unified bottom-up vertical axis: 18:00 (AXIS_START_MIN) -> SVG_BOT_Y, exam -> SVG_TOP_Y
    const span = Math.max(240, examAxisMin - AXIS_START_MIN);
    const ratio = Math.max(0, Math.min(1, (axisMin - AXIS_START_MIN) / span));
    return Math.round((SVG_BOT_Y - ratio * (SVG_BOT_Y - SVG_TOP_Y)) * 10) / 10;
  }

  function svgYToAxisMin(svgY, examAxisMin) {
    const span = Math.max(240, examAxisMin - AXIS_START_MIN);
    const ratio = Math.max(0, Math.min(1, (SVG_BOT_Y - svgY) / (SVG_BOT_Y - SVG_TOP_Y)));
    return Math.round((AXIS_START_MIN + ratio * span) / 5) * 5;
  }

  function vibrateBrief(pattern) {
    if (typeof navigator !== "undefined" && typeof navigator.vibrate === "function") {
      try {
        navigator.vibrate(pattern || 25);
      } catch {
        /* ignore */
      }
    }
  }

  let audioCtx = null;
  function playWaterTone(kind) {
    try {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return;
      if (!audioCtx) audioCtx = new AC();
      if (audioCtx.state === "suspended") audioCtx.resume();
      const now = audioCtx.currentTime;
      const osc = audioCtx.createOscillator();
      const gain = audioCtx.createGain();
      osc.connect(gain);
      gain.connect(audioCtx.destination);
      if (kind === "cutoff" || kind === "knock") {
        // Muted hollow glass knock for sealed/locked cutoff boundary
        osc.type = "triangle";
        osc.frequency.setValueAtTime(kind === "knock" ? 195 : 330, now);
        osc.frequency.exponentialRampToValueAtTime(kind === "knock" ? 112 : 220, now + 0.16);
        gain.gain.setValueAtTime(0.001, now);
        gain.gain.linearRampToValueAtTime(0.1, now + 0.012);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.19);
        osc.start(now);
        osc.stop(now + 0.21);
      } else if (kind === "split_splash") {
        // Dual acoustic cue: brief hollow knock (left sealed) followed immediately by crystalline pour (right open)
        osc.type = "triangle";
        osc.frequency.setValueAtTime(190, now);
        osc.frequency.exponentialRampToValueAtTime(115, now + 0.1);
        gain.gain.setValueAtTime(0.001, now);
        gain.gain.linearRampToValueAtTime(0.085, now + 0.01);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.12);
        osc.start(now);
        osc.stop(now + 0.13);

        const osc2 = audioCtx.createOscillator();
        const gain2 = audioCtx.createGain();
        osc2.connect(gain2);
        gain2.connect(audioCtx.destination);
        osc2.type = "sine";
        osc2.frequency.setValueAtTime(680, now + 0.11);
        osc2.frequency.exponentialRampToValueAtTime(410, now + 0.28);
        gain2.gain.setValueAtTime(0.001, now + 0.11);
        gain2.gain.linearRampToValueAtTime(0.08, now + 0.13);
        gain2.gain.exponentialRampToValueAtTime(0.001, now + 0.3);
        osc2.start(now + 0.11);
        osc2.stop(now + 0.32);
      } else {
        // Pure bedside water droplet sweep
        osc.type = "sine";
        osc.frequency.setValueAtTime(kind === "refill" ? 420 : 620, now);
        osc.frequency.exponentialRampToValueAtTime(kind === "refill" ? 760 : 380, now + 0.14);
        gain.gain.setValueAtTime(0.001, now);
        gain.gain.linearRampToValueAtTime(0.08, now + 0.015);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.17);
        osc.start(now);
        osc.stop(now + 0.19);
      }
    } catch {
      /* ignore Web Audio restrictions */
    }
  }

  /**
   * Mirrors api/protocol_audit.py::compute_water_cutoff_for_exam 1:1 using center.rule_spec.
   * Never fabricates numeric times for conditional or unverified periods.
   */
  function computeTimingForCenter(center, examHhmm, prepProfile) {
    if (String(prepProfile || "basic").toLowerCase() === "colon") {
      return {
        hasNumeric: false,
        ruleType: "colonoscopy",
        summary: "대장내시경 포함 시 장정결제·식이·물 마감은 일반 검진 기준과 다르므로 예약 병원의 대장내시경 안내문을 직접 확인하세요",
        timing: null,
      };
    }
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

    const modelSplits = Array.isArray(boot.model_water_splits) ? boot.model_water_splits : [];
    let activeModelId = modelSplits.length ? modelSplits[0].model_id : "";
    let comparingAiPreview = false;
    let previewUnlistedCenter = null;
    let savedWeekStart = "";
    let activePrepProfile = String(boot.prep_profile || "basic").toLowerCase();
    let medsAttention = activePrepProfile === "meds";
    if (activePrepProfile === "meds") activePrepProfile = "basic";
    let sipsTaken = 0;
    const MAX_SIPS = 10;
    let soundEnabled = false;
    let tiltEnabled = false;
    let tiltDegrees = 0;
    let wavePhase = 0;
    let currentWaterSurfaceY = SVG_TOP_Y;
    let currentWaterVisible = true;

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
          if (typeof savedBooking.savedWeekStart === "string") {
            savedWeekStart = savedBooking.savedWeekStart;
          }
          const urlPrep = (urlParams.get("prep") || "").trim().toLowerCase();
          if (typeof savedBooking.prepProfile === "string") {
            const savedPrep = savedBooking.prepProfile.toLowerCase();
            // ?prep=meds is an independent medication flag and MUST NOT overwrite saved colonoscopy protection!
            if (urlPrep !== "basic" && urlPrep !== "colon") {
              if (savedPrep === "colon") activePrepProfile = "colon";
              else activePrepProfile = "basic";
            }
            medsAttention = Boolean(medsAttention || savedBooking.medsAttention || savedPrep === "meds");
          }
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

    // Single coherent snapshot of the page's pre-comparison appointment so AI comparison
    // never mixes one appointment's hospital with another appointment's date/time/prep.
    let baseBooking = {
      centerSlug: activeSlug,
      examTimeHhmm: examTimeHhmm,
      examDateIso: examDateIso,
      examDateExplicit: examDateExplicit,
      prepProfile: activePrepProfile,
      medsAttention: medsAttention,
    };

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
    const wavePath = document.getElementById("glass-wave-path");
    const fastingZone = document.getElementById("glass-fasting-zone");
    const cutoffLine = document.getElementById("glass-cutoff-line");
    const cursorLine = document.getElementById("glass-cursor-line");
    const insideTime = document.getElementById("glass-inside-time");
    const insideNote = document.getElementById("glass-inside-note");
    const sipBtn = document.getElementById("sip-btn");
    const soundBtn = document.getElementById("sound-toggle-btn");
    const tiltBtn = document.getElementById("tilt-toggle-btn");
    const sipCounter = document.getElementById("sip-counter");
    const savedPassBar = document.getElementById("saved-pass-bar");
    const savedPassTitle = document.getElementById("saved-pass-title");
    const savedPassSummary = document.getElementById("saved-pass-summary");
    const savePassBtn = document.getElementById("save-pass-btn");
    const clearPassBtn = document.getElementById("clear-pass-btn");
    const notifyCutoffBtn = document.getElementById("notify-cutoff-btn");
    const hospitalSearchInput = document.getElementById("hospital-search-input");
    const liveTimerPill = document.getElementById("live-bedside-timer");
    const liveTimerLabel = document.getElementById("live-timer-label");
    const liveTimerClock = document.getElementById("live-timer-clock");
    const bedsideModeBtn = document.getElementById("bedside-mode-btn");
    const bedsideOverlay = document.getElementById("bedside-overlay");
    const bedsideCloseBtn = document.getElementById("bedside-close-btn");
    const bedsideTitle = document.getElementById("bedside-title");
    const bedsideStatusText = document.getElementById("bedside-status-text");
    const bedsideCountdown = document.getElementById("bedside-countdown");
    const bedsideBarFill = document.getElementById("bedside-bar-fill");
    const bedsideGuardMsg = document.getElementById("bedside-guard-msg");
    const bedsideCupBtn = document.getElementById("bedside-cup-btn");
    const bedsideCupStat = document.getElementById("bedside-cup-stat");
    const hydrationLogStatus = document.getElementById("hydration-log-status");
    const logCupBtn = document.getElementById("log-cup-btn");
    const resetCupBtn = document.getElementById("reset-cup-btn");
    const largePrintToggle = document.getElementById("large-print-toggle");
    const singleModeBtn = document.getElementById("single-mode-btn");
    const splitCompareBtn = document.getElementById("split-compare-btn");
    const singleGlassPanel = document.getElementById("single-glass-panel");
    const splitGlassStage = document.getElementById("split-glass-stage");
    const splitTiltBtn = document.getElementById("split-tilt-btn");
    const splitGyroBtn = document.getElementById("split-gyro-btn");
    const splitLeftCupWrap = document.getElementById("split-left-cup-wrap");
    const splitRightCupWrap = document.getElementById("split-right-cup-wrap");
    const splitRightWater = document.getElementById("split-right-water");
    const splitRightSurface = document.getElementById("split-right-surface");
    const splitPourStream = document.getElementById("split-pour-stream");
    const splitLeftName = document.getElementById("split-left-name");
    const splitRightName = document.getElementById("split-right-name");
    const splitLeftCutoff = document.getElementById("split-left-cutoff");
    const splitRightCutoff = document.getElementById("split-right-cutoff");
    const splitLeftVerdict = document.getElementById("split-left-verdict");
    const splitRightVerdict = document.getElementById("split-right-verdict");
    const splitLeftGenrank = document.getElementById("split-left-genrank");
    const splitRightGenrank = document.getElementById("split-right-genrank");
    const splitClockContext = document.getElementById("split-clock-context");
    const splitClockValue = document.getElementById("split-clock-value");
    const splitFactText = document.getElementById("split-fact-text");

    let hasSavedPass = restoredBooking;
    let notifyTimerIds = [];
    let activeNotifySummary = "";
    let bookingVersion = 0;
    let lastLivePastCutoff = null;
    let isSplitSimActive = Boolean(boot.start_in_split && !restoredBooking && boot.split_pair);
    let splitRightSips = 0;
    let splitCurrentPair = boot.split_pair || null;
    let lastGyroPourMs = 0;
    let splitAnimTimer = null;
    const reduceMotion = Boolean(
      window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches
    );

    function computeDynamicSplitPair() {
      if (activePrepProfile === "colon") return null;
      const timed = [];
      centers.forEach(function (c) {
        const r = computeTimingForCenter(c, examTimeHhmm, activePrepProfile);
        if (r.hasNumeric && r.timing) {
          timed.push({ center: c, timing: r.timing });
        }
      });
      if (timed.length < 2) return null;
      timed.sort(function (a, b) { return a.timing.water_axis_min - b.timing.water_axis_min; });
      const earliest = timed[0];
      const latest = timed[timed.length - 1];
      const spreadH = Math.round(((latest.timing.water_axis_min - earliest.timing.water_axis_min) / 60) * 10) / 10;
      if (spreadH <= 0) return null;
      const eMin = earliest.timing.water_axis_min;
      const lMin = latest.timing.water_axis_min;
      let testMin = 1320;
      if (!(eMin < 1320 && 1320 < lMin)) {
        const rawMid = Math.floor((eMin + lMin) / 2);
        const roundedMid = Math.round(rawMid / 30) * 30;
        testMin = roundedMid > eMin && roundedMid < lMin ? roundedMid : rawMid;
      }
      return {
        left_slug: earliest.center.slug,
        left_name: earliest.center.name,
        left_genrank_url: earliest.center.genrank_url,
        left_water_axis_min: eMin,
        left_water_label_ko: earliest.timing.water_label_ko,
        right_slug: latest.center.slug,
        right_name: latest.center.name,
        right_genrank_url: latest.center.genrank_url,
        right_water_axis_min: lMin,
        right_water_label_ko: latest.timing.water_label_ko,
        spread_hours: spreadH,
        test_axis_min: testMin,
        test_label_ko: formatAxisMinutesKo(testMin),
        left_elapsed_hours: Math.round(((testMin - eMin) / 60) * 10) / 10,
        right_remaining_hours: Math.round(((lMin - testMin) / 60) * 10) / 10,
      };
    }

    function updateSplitStageUi() {
      splitCurrentPair = computeDynamicSplitPair();
      if (!splitCompareBtn) return;
      if (!splitGlassStage || !splitCurrentPair) {
        splitCompareBtn.disabled = true;
        splitCompareBtn.textContent = activePrepProfile === "colon" ? "대장내시경 별도 안내" : "두 병원 동시 비교 (미지원)";
        if (isSplitSimActive) setGlassStageMode(false);
        return;
      }
      splitCompareBtn.disabled = false;
      splitCompareBtn.textContent = shortClock(splitCurrentPair.test_label_ko) + " 두 병원 동시 기울이기";
      const t = parseHhmm(examTimeHhmm);
      const timeKo = formatKoreanClock(t.h, t.m);
      const lShort = shortHospitalLabel(splitCurrentPair.left_name, 15);
      const rShort = shortHospitalLabel(splitCurrentPair.right_name, 15);
      if (splitClockContext) splitClockContext.textContent = "같은 " + boot.region_name_ko + " " + timeKo + " 검진 · 같은 시각";
      if (splitClockValue) splitClockValue.textContent = shortClock(splitCurrentPair.test_label_ko);
      if (splitLeftName) splitLeftName.textContent = lShort;
      if (splitRightName) splitRightName.textContent = rShort;
      if (splitLeftCutoff) splitLeftCutoff.textContent = "물 마감 " + shortClock(splitCurrentPair.left_water_label_ko);
      if (splitRightCutoff) splitRightCutoff.textContent = "물 마감 " + shortClock(splitCurrentPair.right_water_label_ko);
      if (splitLeftGenrank) {
        splitLeftGenrank.textContent = lShort + " · GenRank ↗";
        splitLeftGenrank.setAttribute("href", splitCurrentPair.left_genrank_url);
      }
      if (splitRightGenrank) {
        splitRightGenrank.textContent = rShort + " · GenRank ↗";
        splitRightGenrank.setAttribute("href", splitCurrentPair.right_genrank_url);
      }
      if (splitFactText) {
        clearNode(splitFactText);
        splitFactText.appendChild(document.createTextNode("같은 " + boot.region_name_ko + " " + timeKo + " 검진인데 두 병원의 물 마감은 "));
        const spStrong = document.createElement("strong");
        spStrong.textContent = formatHoursClean(splitCurrentPair.spread_hours) + "시간";
        splitFactText.appendChild(spStrong);
        splitFactText.appendChild(
          document.createTextNode(
            " 다릅니다. 이번 주 " + boot.region_name_ko + " AI 답변 " + (boot.eligible_responses || 0) + "건 중 물 마감 시각 안내는 "
          )
        );
        const wStrong = document.createElement("strong");
        wStrong.textContent = (boot.water_specific_count || 0) + "건";
        splitFactText.appendChild(wStrong);
        splitFactText.appendChild(document.createTextNode("뿐이었습니다."));
      }

      const leftSips = Math.max(0, MAX_SIPS - splitRightSips);
      const waterH = Math.round((leftSips / MAX_SIPS) * 74);
      const waterY = 130 - waterH;
      if (splitRightWater) {
        splitRightWater.setAttribute("y", String(waterY));
        splitRightWater.setAttribute("height", String(waterH));
      }
      if (splitRightSurface) {
        splitRightSurface.setAttribute("y1", String(waterY));
        splitRightSurface.setAttribute("y2", String(waterY));
        splitRightSurface.setAttribute("opacity", waterH > 0 ? "1" : "0");
      }
      if (splitLeftVerdict) {
        splitLeftVerdict.textContent =
          splitRightSips > 0
            ? "기울임 차단 · 0mL (" + formatHoursClean(splitCurrentPair.left_elapsed_hours) + "시간 전 마감)"
            : "기울여도 0mL (" + formatHoursClean(splitCurrentPair.left_elapsed_hours) + "시간 전 마감)";
      }
      if (splitRightVerdict) {
        splitRightVerdict.textContent =
          splitRightSips === 0
            ? "기울이면 -25mL 허용 (" + formatHoursClean(splitCurrentPair.right_remaining_hours) + "시간 남음)"
            : leftSips === 0
            ? "250mL 완음 완료 · 다시 채우기 가능"
            : "한 모금 허용 · 남은 " + leftSips + "모금 (" + (leftSips * 25) + "mL)";
      }
      if (splitTiltBtn) {
        splitTiltBtn.textContent =
          leftSips === 0 ? "오른쪽 잔 다시 채우기" : "두 컵 동시 기울이기 (-25mL vs 봉인)";
      }
    }

    function setGlassStageMode(showSplit) {
      if (showSplit && (!splitGlassStage || !splitCurrentPair)) return;
      isSplitSimActive = Boolean(showSplit && splitGlassStage);
      if (singleGlassPanel) {
        if (isSplitSimActive) singleGlassPanel.setAttribute("hidden", "hidden");
        else singleGlassPanel.removeAttribute("hidden");
      }
      if (splitGlassStage) {
        if (isSplitSimActive) splitGlassStage.removeAttribute("hidden");
        else splitGlassStage.setAttribute("hidden", "hidden");
      }
      if (singleModeBtn) {
        singleModeBtn.classList.toggle("active", !isSplitSimActive);
        singleModeBtn.setAttribute("aria-selected", !isSplitSimActive ? "true" : "false");
      }
      if (splitCompareBtn) {
        splitCompareBtn.classList.toggle("active", isSplitSimActive);
        splitCompareBtn.setAttribute("aria-selected", isSplitSimActive ? "true" : "false");
      }
      if (isSplitSimActive) updateSplitStageUi();
    }

    function triggerSynchronizedSplitTilt() {
      if (!splitCurrentPair) return;
      if (splitRightSips >= MAX_SIPS) {
        splitRightSips = 0;
        if (soundEnabled) playWaterTone("refill");
        vibrateBrief(16);
        updateSplitStageUi();
        return;
      }
      splitRightSips += 1;
      if (soundEnabled) playWaterTone("split_splash");
      vibrateBrief([70, 35, 70]);
      if (!reduceMotion) {
        if (splitLeftCupWrap) splitLeftCupWrap.classList.add("is-tilted");
        if (splitRightCupWrap) splitRightCupWrap.classList.add("is-tilted");
        if (splitPourStream) splitPourStream.setAttribute("opacity", "1");
        if (splitAnimTimer) window.clearTimeout(splitAnimTimer);
        splitAnimTimer = window.setTimeout(function () {
          if (splitLeftCupWrap) splitLeftCupWrap.classList.remove("is-tilted");
          if (splitRightCupWrap) splitRightCupWrap.classList.remove("is-tilted");
          if (splitPourStream) splitPourStream.setAttribute("opacity", "0");
        }, 420);
      }
      updateSplitStageUi();
    }

    function cancelScheduledNotifications(labelText) {
      bookingVersion += 1;
      notifyTimerIds.forEach(function (id) { window.clearTimeout(id); });
      notifyTimerIds = [];
      activeNotifySummary = "";
      if (notifyCutoffBtn) {
        notifyCutoffBtn.textContent = labelText || "마감 1시간 전 알림";
      }
    }

    function hydrationStorageKey() {
      const targetSlug = comparingAiPreview ? baseBooking.centerSlug : activeSlug;
      const targetDate = comparingAiPreview ? baseBooking.examDateIso : examDateIso;
      return HYDRATION_KEY_PREFIX + boot.region_slug + ":" + targetSlug + ":" + targetDate;
    }

    function readHydrationLog() {
      const obj = safeReadStorageObject(hydrationStorageKey());
      return {
        cups: Number(obj.cups) > 0 ? Math.min(20, Math.floor(Number(obj.cups))) : 0,
        lastTime: typeof obj.lastTime === "string" ? obj.lastTime : "",
      };
    }

    function updateHydrationUi(pastCutoffNow) {
      const h = readHydrationLog();
      const ml = h.cups * 150;
      const tail = h.lastTime ? " · 마지막 " + h.lastTime : "";
      if (comparingAiPreview) {
        const prevTxt = "AI 비교 미리보기 중 (내 수분 기록 " + h.cups + "컵 · " + ml + "mL 유지됨)";
        if (hydrationLogStatus) hydrationLogStatus.textContent = prevTxt;
        if (bedsideCupStat) bedsideCupStat.textContent = prevTxt;
        if (logCupBtn) {
          logCupBtn.disabled = true;
          logCupBtn.textContent = "비교 중 기록 잠금";
        }
        if (bedsideCupBtn) {
          bedsideCupBtn.disabled = true;
          bedsideCupBtn.textContent = "비교 중 기록 잠금";
        }
        if (resetCupBtn) resetCupBtn.disabled = true;
        return;
      }
      const txt = pastCutoffNow
        ? "금수 시작됨 (오늘 기록 " + h.cups + "컵 · " + ml + "mL" + tail + ")"
        : "오늘 밤 마신 물 기록: " + h.cups + "컵 (" + ml + "mL" + tail + ")";
      if (hydrationLogStatus) hydrationLogStatus.textContent = txt;
      if (bedsideCupStat) bedsideCupStat.textContent = txt;
      if (logCupBtn) {
        logCupBtn.disabled = Boolean(pastCutoffNow);
        logCupBtn.textContent = pastCutoffNow ? "금수 시작 (음용 금지)" : "+150mL 한 컵 기록";
      }
      if (bedsideCupBtn) {
        bedsideCupBtn.disabled = Boolean(pastCutoffNow);
        bedsideCupBtn.textContent = pastCutoffNow ? "금수 시작 · 물 마시기 금지" : "+150mL 지금 한 컵 기록";
      }
      if (resetCupBtn) resetCupBtn.disabled = false;
    }

    function recordHydrationCup() {
      if (comparingAiPreview) {
        updateHydrationUi(false);
        return;
      }
      const c = getActiveCenter();
      const res = computeTimingForCenter(c, examTimeHhmm, activePrepProfile);
      let pastNow = false;
      if (res.hasNumeric && res.timing) {
        const cutMs = kstAxisToUtcMs(examDateIso, res.timing.water_axis_min);
        if (cutMs && Date.now() >= cutMs) pastNow = true;
      }
      if (pastNow) {
        updateHydrationUi(true);
        return;
      }
      const cur = readHydrationLog();
      const now = new Date();
      const hh = String(now.getHours()).padStart(2, "0");
      const mm = String(now.getMinutes()).padStart(2, "0");
      safeWriteStorageObject(hydrationStorageKey(), {
        cups: cur.cups + 1,
        lastTime: hh + ":" + mm,
      });
      if (soundEnabled) playWaterTone("sip");
      vibrateBrief(16);
      updateHydrationUi(false);
      updateSavedPassBar();
    }

    function updateLiveBedsideClock() {
      const c = getActiveCenter();
      const res = computeTimingForCenter(c, examTimeHhmm, activePrepProfile);
      const t = parseHhmm(examTimeHhmm);
      const examAxisMin = 1440 + t.h * 60 + t.m;
      if (bedsideTitle) bedsideTitle.textContent = c.name + " (" + examDateIso + " " + formatKoreanClock(t.h, t.m) + ")";

      if (!res.hasNumeric || !res.timing) {
        const msg = res.ruleType === "colonoscopy" ? "대장내시경 별도 안내 확인" : "공식 안내문 시각 확인 필요";
        if (liveTimerPill) liveTimerPill.classList.add("is-fasting");
        if (liveTimerLabel) liveTimerLabel.textContent = msg;
        if (liveTimerClock) liveTimerClock.textContent = "원문 확인";
        if (bedsideStatusText) bedsideStatusText.textContent = msg;
        if (bedsideCountdown) bedsideCountdown.textContent = "공식 안내 확인";
        if (bedsideBarFill) bedsideBarFill.style.width = "0%";
        if (bedsideGuardMsg) bedsideGuardMsg.textContent = "예약 병원에서 받은 문자·공식 안내문의 금식 시각을 반드시 먼저 확인해 주세요.";
        updateHydrationUi(false);
        return;
      }

      const tm = res.timing;
      const cutMs = kstAxisToUtcMs(examDateIso, tm.water_axis_min);
      const startMs = kstAxisToUtcMs(examDateIso, AXIS_START_MIN);
      const examMs = kstAxisToUtcMs(examDateIso, examAxisMin);
      const nowMs = Date.now();
      let pastNow = false;

      if (cutMs && examMs && nowMs >= examMs) {
        pastNow = true;
        if (liveTimerPill) liveTimerPill.classList.add("is-fasting");
        if (liveTimerLabel) liveTimerLabel.textContent = "검진 예약 시각 경과";
        if (liveTimerClock) liveTimerClock.textContent = examDateIso;
        if (bedsideStatusText) bedsideStatusText.textContent = "예약 시각이 경과했습니다";
        if (bedsideCountdown) bedsideCountdown.textContent = "00:00:00";
        if (bedsideBarFill) bedsideBarFill.style.width = "0%";
      } else if (cutMs && nowMs >= cutMs) {
        pastNow = true;
        const examRemSec = examMs ? Math.max(0, Math.floor((examMs - nowMs) / 1000)) : 0;
        const eh = String(Math.floor(examRemSec / 3600)).padStart(2, "0");
        const em = String(Math.floor((examRemSec % 3600) / 60)).padStart(2, "0");
        const es = String(examRemSec % 60).padStart(2, "0");
        if (liveTimerPill) liveTimerPill.classList.add("is-fasting");
        if (liveTimerLabel) liveTimerLabel.textContent = "금수 시작됨 · 물·껌·사탕 금지";
        if (liveTimerClock) liveTimerClock.textContent = "검진 -" + eh + ":" + em + ":" + es;
        if (bedsideStatusText) bedsideStatusText.textContent = "지금부터 물 마시면 안 됩니다 (" + shortClock(tm.water_label_ko) + " 마감)";
        if (bedsideCountdown) bedsideCountdown.textContent = "금수 중 · -" + eh + ":" + em + ":" + es;
        if (bedsideBarFill) bedsideBarFill.style.width = "0%";
        if (bedsideGuardMsg) bedsideGuardMsg.textContent = "공식 물 마감 시각이 지났습니다. 잠결에 물컵을 들지 마시고, 복용 약물은 처방 의료진과 예약 병원 안내문을 따르세요.";
      } else if (cutMs) {
        const remSec = Math.max(0, Math.floor((cutMs - nowMs) / 1000));
        const days = Math.floor(remSec / 86400);
        const remH = Math.floor((remSec % 86400) / 3600);
        const remM = Math.floor((remSec % 3600) / 60);
        const remS = remSec % 60;
        const hhmmss = String(remH).padStart(2, "0") + ":" + String(remM).padStart(2, "0") + ":" + String(remS).padStart(2, "0");
        if (liveTimerPill) liveTimerPill.classList.remove("is-fasting");
        if (days > 0) {
          if (liveTimerLabel) liveTimerLabel.textContent = "D-" + days + " · " + shortClock(tm.water_label_ko) + " 마감까지";
          if (liveTimerClock) liveTimerClock.textContent = days + "일 " + hhmmss;
          if (bedsideCountdown) bedsideCountdown.textContent = "D-" + days + "  " + hhmmss;
        } else {
          if (liveTimerLabel) liveTimerLabel.textContent = "오늘 밤 " + shortClock(tm.water_label_ko) + " 물 마감까지";
          if (liveTimerClock) liveTimerClock.textContent = hhmmss;
          if (bedsideCountdown) bedsideCountdown.textContent = hhmmss;
        }
        if (bedsideStatusText) bedsideStatusText.textContent = "공식 물 마감 · " + tm.water_label_ko + " (" + formatHoursClean(tm.water_fast_hours) + "시간 공복)";
        if (bedsideBarFill) {
          const totalSpan = Math.max(1, cutMs - (startMs || (cutMs - 6 * 3600000)));
          const pct = Math.max(4, Math.min(100, Math.round(((cutMs - nowMs) / totalSpan) * 100)));
          bedsideBarFill.style.width = pct + "%";
        }
        if (bedsideGuardMsg) bedsideGuardMsg.textContent = "마감 시각 전까지만 물을 나누어 드시고, 마감 후에는 입 헹구기만 하세요. 예약 병원의 안내문이 최우선입니다.";
      }
      updateHydrationUi(pastNow);
      if (lastLivePastCutoff !== null && lastLivePastCutoff !== pastNow && !isScrubbing) {
        updateGlassVisuals(false, scrubMin);
      }
      lastLivePastCutoff = pastNow;
    }

    if (dateInput && examDateIso) {
      dateInput.value = examDateIso;
    }

    function persistBooking() {
      const c = getActiveCenter();
      if (!c || !c.slug) return;
      baseBooking = {
        centerSlug: activeSlug,
        examTimeHhmm: examTimeHhmm,
        examDateIso: examDateIso,
        examDateExplicit: examDateExplicit,
        prepProfile: activePrepProfile,
        medsAttention: medsAttention,
      };
      safeWriteStorageObject(bookingKey, {
        centerSlug: activeSlug,
        centerName: c.name,
        examTimeHhmm: examTimeHhmm,
        examDateIso: examDateIso,
        prepProfile: activePrepProfile,
        medsAttention: medsAttention,
        savedWeekStart: boot.week_start || "",
        updatedAt: new Date().toISOString(),
      });
      hasSavedPass = true;
      savedWeekStart = boot.week_start || savedWeekStart;
    }

    function updateSavedPassBar() {
      if (!savedPassBar) return;
      const savedCenter = comparingAiPreview
        ? (centers.find(function (item) { return item.slug === baseBooking.centerSlug; }) || centers[0])
        : getActiveCenter();
      const displayTime = comparingAiPreview ? baseBooking.examTimeHhmm : examTimeHhmm;
      const displayDate = comparingAiPreview ? baseBooking.examDateIso : examDateIso;
      const boxes = document.querySelectorAll("#prep-checklist input[data-check-id]");
      let doneCnt = 0;
      boxes.forEach(function (b) { if (b.checked) doneCnt += 1; });
      const totalCnt = boxes.length || 4;

      if (hasSavedPass && savedCenter && savedCenter.slug) {
        savedPassBar.classList.remove("is-unsaved");
        let dTag = "";
        const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(displayDate || ""));
        if (m) {
          const examDayMs = Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3]), 0, 0, 0) - 9 * 3600000;
          const diffDays = Math.ceil((examDayMs - Date.now()) / (24 * 3600000));
          dTag = diffDays > 0 ? "D-" + diffDays + " · " : diffDays === 0 ? "D-Day · " : "경과 · ";
        }
        const t = parseHhmm(displayTime);
        if (savedPassTitle) {
          const previewTag = comparingAiPreview ? " · AI 비교 미리보기 중" : "";
          savedPassTitle.textContent =
            "내 검진표 저장됨 · " + dTag + savedCenter.name + " (" + displayDate + " " + formatKoreanClock(t.h, t.m) + ")" + previewTag;
        }
        if (savedPassSummary) {
          const h = readHydrationLog();
          const hydroTxt = " · 오늘 수분 " + h.cups + "컵(" + (h.cups * 150) + "mL)";
          const driftTxt =
            savedWeekStart && boot.week_start && savedWeekStart !== boot.week_start
              ? " · GenRank 주차 갱신(" + savedWeekStart + " → " + boot.week_start + ")"
              : " · 재방문 시 자동 복원";
          savedPassSummary.textContent = "체크리스트 " + doneCnt + "/" + totalCnt + hydroTxt + driftTxt;
        }
        if (savePassBtn) savePassBtn.textContent = comparingAiPreview ? "내 저장 병원으로 복귀" : "현재 설정으로 갱신";
        if (clearPassBtn) clearPassBtn.style.display = "";
      } else {
        savedPassBar.classList.add("is-unsaved");
        if (savedPassTitle) {
          savedPassTitle.textContent = "이 병원을 내 검진표로 고정하면 D-7부터 당일 새벽까지 자동 복원됩니다";
        }
        if (savedPassSummary) {
          savedPassSummary.textContent = "저장 시 이 기기에 예약일·체크리스트(" + doneCnt + "/" + totalCnt + ")·GenRank 주차 변동을 기록합니다";
        }
        if (savePassBtn) savePassBtn.textContent = "내 검진표로 저장";
        if (clearPassBtn) clearPassBtn.style.display = "none";
      }
    }

    function downloadPrescriptionPng(center, res) {
      try {
        const isLarge = Boolean(largePrintToggle && largePrintToggle.checked);
        const canvas = document.createElement("canvas");
        canvas.width = 1080;
        canvas.height = 1350;
        const ctx = canvas.getContext("2d");
        if (!ctx) return;

        // Archival cotton paper background + Korean hospital pharmacy envelope print border
        ctx.fillStyle = "#F6F2EA";
        ctx.fillRect(0, 0, 1080, 1350);
        ctx.fillStyle = "#FCFBF8";
        ctx.fillRect(48, 48, 984, 1254);
        ctx.strokeStyle = "#181715";
        ctx.lineWidth = isLarge ? 5 : 4;
        ctx.strokeRect(48, 48, 984, 1254);
        ctx.fillStyle = "#181715";
        ctx.fillRect(48, 48, 984, 16);

        const t = parseHhmm(examTimeHhmm);
        const timeKo = formatKoreanClock(t.h, t.m);
        ctx.fillStyle = "#1F6F7E";
        ctx.font = "700 " + (isLarge ? "30" : "26") + "px 'Pretendard', 'Malgun Gothic', sans-serif";
        ctx.fillText(
          isLarge ? "검진 전날 금식 처방 봉투  |  부모님·가족 큰글씨용" : "마지막 한 모금  |  검진 전날 금식 처방표",
          96,
          132
        );

        ctx.fillStyle = "#181715";
        ctx.font = "700 " + (isLarge ? "48" : "44") + "px 'Noto Serif KR', 'Batang', serif";
        const nameTxt = String(center.name || "예약 검진센터");
        ctx.fillText(nameTxt.slice(0, 20), 96, 212);
        if (nameTxt.length > 20) {
          ctx.fillText(nameTxt.slice(20, 42), 96, 268);
        }

        ctx.fillStyle = "#49453E";
        ctx.font = "700 " + (isLarge ? "32" : "28") + "px 'Pretendard', 'Malgun Gothic', sans-serif";
        ctx.fillText("검진 예약: " + examDateIso + "  " + timeKo, 96, 330);

        ctx.strokeStyle = "#D6CFC1";
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(96, 362);
        ctx.lineTo(984, 362);
        ctx.stroke();

        // Highlight vermilion cutoff block
        ctx.fillStyle = "#FBECE8";
        ctx.fillRect(96, 392, 888, 246);
        ctx.fillStyle = "#B83820";
        ctx.fillRect(96, 392, 14, 246);
        ctx.font = "700 " + (isLarge ? "30" : "26") + "px 'Pretendard', 'Malgun Gothic', sans-serif";
        ctx.fillText("마지막 물 한 모금 마감 시각", 136, 448);

        ctx.fillStyle = "#181715";
        ctx.font = "700 " + (isLarge ? "78" : "64") + "px 'Noto Serif KR', 'Batang', serif";
        const mainCutoff =
          res.hasNumeric && res.timing
            ? shortClock(res.timing.water_label_ko)
            : res.ruleType === "colonoscopy"
            ? "대장내시경 별도 안내"
            : "공식 안내문 확인";
        ctx.fillText(mainCutoff, 136, 548);

        ctx.fillStyle = "#49453E";
        ctx.font = "600 " + (isLarge ? "28" : "25") + "px 'Pretendard', 'Malgun Gothic', sans-serif";
        const subLine =
          res.hasNumeric && res.timing
            ? "저녁 식사: " + shortClock(res.timing.dinner_label_ko) + "까지 · " + formatHoursClean(res.timing.water_fast_hours) + "시간 공복"
            : "예약 병원에서 받은 문자·안내문 시각이 최우선입니다";
        ctx.fillText(subLine.slice(0, 38), 136, 608);

        // Checklist rows
        const rows = [
          "1. 마감 이후 물·껌·사탕·담배 모두 금지",
          "2. 혈압약·당뇨약·항혈전제 임의 중단 금지",
          "3. 신분증·문진표·안경(렌즈 대신) 챙기기",
          "4. 수면내시경 당일 자가운전 금지 (대중교통)"
        ];
        ctx.fillStyle = "#181715";
        ctx.font = "700 " + (isLarge ? "32" : "28") + "px 'Pretendard', 'Malgun Gothic', sans-serif";
        ctx.fillText("전날 밤 · 당일 아침 꼭 확인할 것", 96, 712);

        ctx.font = "600 " + (isLarge ? "30" : "26") + "px 'Pretendard', 'Malgun Gothic', sans-serif";
        ctx.fillStyle = "#181715";
        rows.forEach(function (line, idx) {
          const y = 776 + idx * 72;
          ctx.fillText(line, 96, y);
          ctx.strokeStyle = "#E4DEC9";
          ctx.beginPath();
          ctx.moveTo(96, y + 24);
          ctx.lineTo(984, y + 24);
          ctx.stroke();
        });

        // Footer safety & GenRank attribution
        ctx.fillStyle = "#B83820";
        ctx.font = "700 " + (isLarge ? "27" : "24") + "px 'Pretendard', 'Malgun Gothic', sans-serif";
        ctx.fillText("예약 병원의 안내문이 최우선입니다. 복용 약은 임의로 끊지 마세요.", 96, 1110);

        ctx.fillStyle = "#6C665C";
        ctx.font = "500 22px 'Pretendard', 'Malgun Gothic', sans-serif";
        ctx.fillText("출처: GenRank.com (" + (boot.week_label_ko || "실시간 측정 주") + ")", 96, 1196);
        ctx.fillText("https://genrank-radar.onrender.com", 96, 1234);

        const a = document.createElement("a");
        a.download = "last-sip-" + (isLarge ? "family-" : "") + (examDateIso || "checkup") + ".png";
        a.href = canvas.toDataURL("image/png");
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
      } catch {
        /* ignore canvas errors */
      }
    }

    function renderWaveGeometry() {
      if (!wavePath) return;
      if (!currentWaterVisible) {
        wavePath.setAttribute("opacity", "0");
        return;
      }
      const clampedTilt = Math.max(-22, Math.min(22, tiltDegrees));
      const slope = clampedTilt * 0.48;
      const yL = Math.max(SVG_TOP_Y - 6, Math.min(SVG_BOT_Y, currentWaterSurfaceY - slope));
      const yR = Math.max(SVG_TOP_Y - 6, Math.min(SVG_BOT_Y, currentWaterSurfaceY + slope));
      const amp = 2.4 + Math.abs(clampedTilt) * 0.12;
      const midY = (yL + yR) * 0.5;
      const c1y = (yL + midY) * 0.5 + Math.sin(wavePhase) * amp;
      const c2y = (yR + midY) * 0.5 - Math.sin(wavePhase) * amp;
      wavePath.setAttribute("opacity", "1");
      wavePath.setAttribute(
        "d",
        "M34 " + yL.toFixed(1) + " Q72 " + c1y.toFixed(1) + " 110 " + midY.toFixed(1) +
        " Q148 " + c2y.toFixed(1) + " 186 " + yR.toFixed(1)
      );
    }

    function renderModelXray(modelSplit) {
      if (!modelSplit) return;
      const titleEl = document.getElementById("xray-model-title");
      const linkEl = document.getElementById("xray-model-link");
      const flagsEl = document.getElementById("xray-flags");
      const excerptEl = document.getElementById("xray-excerpt");
      const recEl = document.getElementById("xray-rec-line");
      if (titleEl) titleEl.textContent = modelSplit.model_name + " 실제 응답 붉은펜 검수";
      if (linkEl && modelSplit.local_model_url) linkEl.setAttribute("href", modelSplit.local_model_url);
      if (flagsEl) {
        clearNode(flagsEl);
        const flags = Array.isArray(modelSplit.missing_flags) ? modelSplit.missing_flags : [];
        if (flags.length) {
          flags.forEach(function (fl) {
            const sp = document.createElement("span");
            sp.className = "xray-flag";
            sp.textContent = fl;
            flagsEl.appendChild(sp);
          });
        } else {
          const okSp = document.createElement("span");
          okSp.className = "xray-flag is-ok";
          okSp.textContent = "구체 시각 언급됨";
          flagsEl.appendChild(okSp);
        }
      }
      if (excerptEl) excerptEl.textContent = "“" + cleanExcerpt(modelSplit.response_excerpt || modelSplit.evidence_sentence || "") + "”";
      if (recEl) {
        const recs = Array.isArray(modelSplit.mentioned_centers) ? modelSplit.mentioned_centers.slice(0, 3) : [];
        recEl.textContent = "추천 병원: " + (recs.length ? recs.join(", ") : "확인 필요");
      }
      document.querySelectorAll("#ai-model-bar .model-pill").forEach(function (btn) {
        const isAct = btn.getAttribute("data-model-id") === modelSplit.model_id;
        btn.classList.toggle("active", isAct);
        btn.setAttribute("aria-pressed", isAct ? "true" : "false");
      });
    }

    function updateReturnPassStages() {
      const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(examDateIso || ""));
      let activeStage = "d1";
      if (m) {
        const nowMs = Date.now();
        const examDayStartMs = Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3]), 0, 0, 0) - 9 * 3600000;
        const diffDays = Math.ceil((examDayStartMs - nowMs) / (24 * 3600000));
        if (diffDays <= 0) activeStage = "d0";
        else if (diffDays === 1) activeStage = "d1";
        else if (diffDays <= 3) activeStage = "d3";
        else activeStage = "d7";
      }
      document.querySelectorAll("#pass-stage-grid .pass-step").forEach(function (el) {
        const st = el.getAttribute("data-stage");
        el.classList.toggle("is-current", st === activeStage);
        const isPrio =
          (activePrepProfile === "colon" && st === "d3") ||
          (medsAttention && (st === "d7" || st === "d0"));
        el.classList.toggle("is-priority", isPrio);
      });
      document.querySelectorAll("[data-prep-profile]").forEach(function (btn) {
        const prof = btn.getAttribute("data-prep-profile");
        const sel =
          prof === "meds"
            ? medsAttention
            : prof === "colon"
            ? activePrepProfile === "colon"
            : activePrepProfile !== "colon";
        btn.classList.toggle("active", sel);
        btn.setAttribute("aria-pressed", sel ? "true" : "false");
      });
      const wkPill = document.getElementById("week-watch-pill");
      if (wkPill) {
        if (savedWeekStart && boot.week_start && savedWeekStart !== boot.week_start) {
          wkPill.textContent = "GenRank 주간 데이터 갱신됨 (" + savedWeekStart + " → " + boot.week_start + ")";
        } else {
          wkPill.textContent = "저장 시 " + (boot.week_label_ko || "실시간 측정 주") + " 기준 변동 감시";
        }
      }
      const fullIcs = document.getElementById("ics-full-stages-link");
      if (fullIcs) {
        const c = getActiveCenter();
        if (c && c.slug) {
          const prepPart = activePrepProfile === "colon" ? "&prep=colon" : "";
          fullIcs.style.display = "";
          fullIcs.setAttribute(
            "href",
            "/calendar/last-sip.ics?region=" + encodeURIComponent(boot.region_slug) +
            "&center=" + encodeURIComponent(c.slug) +
            "&time=" + encodeURIComponent(examTimeHhmm) +
            "&date=" + encodeURIComponent(examDateIso) +
            "&stages=1" + prepPart
          );
        } else {
          fullIcs.style.display = "none";
        }
      }
    }

    function getActiveCenter() {
      if (previewUnlistedCenter) return previewUnlistedCenter;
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
          updateSavedPassBar();
        });
      });
    }

    function updateGlassVisuals(dragging, customAxisMin) {
      const center = getActiveCenter();
      const res = computeTimingForCenter(center, examTimeHhmm, activePrepProfile);
      const t = parseHhmm(examTimeHhmm);
      const examAxisMin = 1440 + t.h * 60 + t.m;

      if (slider) {
        slider.min = String(AXIS_START_MIN);
        slider.max = String(examAxisMin);
      }

      if (!res.hasNumeric || !res.timing) {
        sipsTaken = 0;
        currentWaterVisible = false;
        currentWaterSurfaceY = SVG_BOT_Y;
        renderWaveGeometry();
        if (waterFill) {
          waterFill.setAttribute("y", String(SVG_BOT_Y));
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
        if (sipCounter) {
          sipCounter.textContent =
            res.ruleType === "colonoscopy"
              ? "대장내시경 별도 안내 확인 필요 (일반 금식 체험 중지)"
              : "공식 시각 확인 후 체험 가능 (숫자 추정 안 함)";
        }
        if (sipBtn) {
          sipBtn.disabled = true;
          sipBtn.textContent = "공식 안내문 확인 필요";
        }
        if (insideTime) {
          insideTime.textContent =
            res.ruleType === "colonoscopy"
              ? "대장내시경 안내 확인"
              : center.identity_verified
              ? "조건형 안내 확인"
              : "물 마감 시각 확인 필요";
          insideTime.setAttribute("fill", "#B83820");
          insideTime.setAttribute("font-size", "14");
        }
        if (insideNote) {
          insideNote.textContent =
            res.ruleType === "colonoscopy"
              ? "장정결제·금식 기준 별도 적용"
              : center.identity_verified
              ? "공식 안내문 원문 참조"
              : "공식 안내문 직접 확인";
        }
        if (bigClock) {
          bigClock.textContent =
            res.ruleType === "colonoscopy"
              ? "대장내시경 별도 안내 확인 필요"
              : center.identity_verified
              ? "조건형 안내 · 원문 확인 필요"
              : "물 마감 시각 확인 필요";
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
            const remMs = cutMs - nowMs;
            daysAhead = Math.floor(remMs / (24 * 3600000));
            mode = examDateExplicit ? "future_days" : "preview";
            activeAxisMin = AXIS_START_MIN;
            liveDiffMin = Math.round(remMs / 60000);
          }
        }
      }

      const pastCutoff = activeAxisMin >= waterCut;
      if (pastCutoff) sipsTaken = 0;
      if (dragging && pastCutoff !== wasPastCutoff) {
        vibrateBrief();
      }
      wasPastCutoff = pastCutoff;

      // Unified bottom-up coordinate system:
      // cutY = exact time-axis position of waterCut (svgYToAxisMin(cutY) === waterCut!).
      // Water rests on the bottom of the glass (SVG_BOT_Y) up to cutY and drains downward as time passes or sips are taken.
      const cutY = axisMinToSvgY(waterCut, examAxisMin);
      const curYAxis = axisMinToSvgY(activeAxisMin, examAxisMin);
      const totalDrinkMin = Math.max(1, waterCut - AXIS_START_MIN);
      const timeRemainRatio = pastCutoff ? 0 : Math.max(0, Math.min(1, (waterCut - activeAxisMin) / totalDrinkMin));
      const sipFactor = !dragging && !pastCutoff ? Math.max(0, 1 - sipsTaken / MAX_SIPS) : 1;
      const maxFillH = Math.max(0, SVG_BOT_Y - cutY);
      const fillH = pastCutoff ? 0 : Math.max(0, Math.round(maxFillH * timeRemainRatio * sipFactor * 10) / 10);
      const surfaceY = Math.round((SVG_BOT_Y - fillH) * 10) / 10;
      const remainRatio = timeRemainRatio * sipFactor;
      currentWaterSurfaceY = surfaceY;
      currentWaterVisible = !(pastCutoff || fillH <= 1);

      if (fastingZone) {
        fastingZone.setAttribute("y", String(SVG_TOP_Y));
        fastingZone.setAttribute("height", String(Math.max(0, Math.round((cutY - SVG_TOP_Y) * 10) / 10)));
        fastingZone.setAttribute("fill-opacity", pastCutoff ? "0.14" : "0.06");
      }
      if (cutoffLine) {
        cutoffLine.setAttribute("y1", String(cutY));
        cutoffLine.setAttribute("y2", String(cutY));
        cutoffLine.setAttribute("opacity", "0.95");
      }

      if (waterFill) {
        waterFill.setAttribute("y", String(surfaceY));
        waterFill.setAttribute("height", String(fillH));
        waterFill.setAttribute(
          "fill",
          pastCutoff ? "#E6DFD1" : remainRatio < 0.28 ? "#B83820" : "#257684"
        );
      }
      if (waterSurface) {
        waterSurface.setAttribute("opacity", currentWaterVisible ? "0.9" : "0");
        waterSurface.setAttribute("y1", String(surfaceY));
        waterSurface.setAttribute("y2", String(surfaceY));
        waterSurface.setAttribute("stroke", remainRatio < 0.28 ? "#8E2815" : "#155360");
      }
      renderWaveGeometry();
      if (sipCounter) {
        if (pastCutoff) {
          sipCounter.textContent = "마감 경과 · 0모금 (입 헹구기만 가능)";
        } else {
          const leftSips = Math.max(0, MAX_SIPS - sipsTaken);
          sipCounter.textContent =
            leftSips === 0
              ? "마지막 한 모금 완료 (0mL · 마감선 도달)"
              : "250mL 잔 기준 · 남은 체험 " + leftSips + "모금 (" + (leftSips * 25) + "mL)";
        }
      }
      if (sipBtn) {
        if (pastCutoff) {
          sipBtn.disabled = true;
          sipBtn.textContent = "마감 경과 (음용 불가)";
        } else {
          sipBtn.disabled = false;
          sipBtn.textContent = sipsTaken >= MAX_SIPS ? "유리컵 다시 채우기" : "컵 기울여 한 모금 (-25mL)";
        }
      }
      if (cursorLine) {
        cursorLine.setAttribute("opacity", dragging || (pastCutoff && mode !== "preview" && mode !== "future_days") ? "0.85" : "0");
        cursorLine.setAttribute("y1", String(curYAxis));
        cursorLine.setAttribute("y2", String(curYAxis));
      }

      if (insideTime) {
        insideTime.setAttribute("font-size", "19");
        insideTime.setAttribute("fill", pastCutoff ? "#B83820" : "#181715");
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

      // 1) Update all AI-model split pills dynamically so exam time / colonoscopy changes never leave stale cutoffs!
      const timedModels = [];
      document.querySelectorAll("#ai-model-bar .model-pill[data-model-id]").forEach(function (btn) {
        const mid = btn.getAttribute("data-model-id") || "";
        const mObj = modelSplits.find(function (m) { return m.model_id === mid; });
        if (!mObj) return;
        const c = centers.find(function (item) { return item.slug === mObj.chosen_center_slug; });
        const r = c ? computeTimingForCenter(c, examTimeHhmm, activePrepProfile) : { hasNumeric: false, timing: null };
        const metaEl = btn.querySelector(".mp-meta");
        const hospName = (c && c.name) || mObj.chosen_center_name || "추천 센터";
        const tag = r.hasNumeric && r.timing ? shortClock(r.timing.water_label_ko) : "원문 확인";
        if (metaEl) metaEl.textContent = hospName + " · " + tag;
        const isAct = mid === activeModelId;
        btn.classList.toggle("active", isAct);
        btn.setAttribute("aria-pressed", isAct ? "true" : "false");
        if (r.hasNumeric && r.timing) {
          timedModels.push({ modelName: mObj.model_name, centerName: hospName, timing: r.timing });
        }
      });

      // 2) Update all hospital chips + aria-pressed + cutoff labels
      document.querySelectorAll(".chip-btn[data-center-slug]").forEach(function (btn) {
        const slug = btn.getAttribute("data-center-slug");
        const c = centers.find(function (item) { return item.slug === slug; });
        if (!c) return;
        const r = computeTimingForCenter(c, examTimeHhmm, activePrepProfile);
        const isAct = c.slug === activeSlug;
        btn.classList.toggle("active", isAct);
        btn.classList.toggle("unverified", !r.hasNumeric);
        btn.setAttribute("aria-pressed", isAct ? "true" : "false");
        if (r.hasNumeric && r.timing) {
          btn.textContent = c.name + " · " + shortClock(r.timing.water_label_ko);
          timed.push({ center: c, timing: r.timing });
        } else if (r.ruleType === "colonoscopy") {
          btn.textContent = c.name + " · 대장내시경 확인";
        } else if (c.identity_verified) {
          btn.textContent = c.name + " · 조건형 확인";
        } else {
          btn.textContent = c.name + " · 확인 필요";
        }
      });

      // 3) Update time pills aria-pressed
      document.querySelectorAll(".time-pill[data-exam-time]").forEach(function (btn) {
        const isSel = btn.getAttribute("data-exam-time") === examTimeHhmm;
        btn.classList.toggle("active", isSel);
        btn.setAttribute("aria-pressed", isSel ? "true" : "false");
      });

      // 4) Update compact 1-line hero subline (NEVER restore multi-line intro above the glass!)
      const heroEl = document.getElementById("hero-spread-subline");
      if (heroEl) {
        clearNode(heroEl);
        if (activePrepProfile === "colon") {
          heroEl.textContent = "대장내시경 포함 시 일반 금식 기준 대신 예약 병원 대장내시경 안내문을 확인하세요.";
        } else if (timed.length >= 2) {
          timed.sort(function (a, b) { return a.timing.water_axis_min - b.timing.water_axis_min; });
          const earliest = timed[0];
          const latest = timed[timed.length - 1];
          const spreadH = (latest.timing.water_axis_min - earliest.timing.water_axis_min) / 60;
          if (spreadH > 0) {
            heroEl.appendChild(document.createTextNode("같은 " + boot.region_name_ko + " " + timeKo + " 검진도 병원별 물 마감이 "));
            const s3 = document.createElement("strong");
            s3.textContent = formatHoursClean(spreadH) + "시간";
            heroEl.appendChild(s3);
            heroEl.appendChild(
              document.createTextNode(
                " 다릅니다 (" + shortClock(earliest.timing.water_label_ko) + " ~ " + shortClock(latest.timing.water_label_ko) + ")."
              )
            );
          } else {
            heroEl.textContent = boot.region_name_ko + " 검진센터 " + timeKo + " 기준 공식 물 마감 시계";
          }
        } else if (timed.length === 1) {
          heroEl.textContent =
            boot.region_name_ko + " " + timeKo + " 기준 " + shortHospitalLabel(timed[0].center.name, 16) +
            " 공식 물 마감: " + shortClock(timed[0].timing.water_label_ko);
        } else {
          heroEl.textContent = timeKo + " 검진은 예약 병원의 공식 안내문을 직접 확인해 주세요.";
        }
      }
      updateSplitStageUi();

      // 5) Update bottom hospital comparison list + propagate time/date/prep into /e/ and topbar links
      // When comparing AI models, topbar links use the atomic pre-comparison baseBooking snapshot so
      // two different appointments (e.g. saved vs shared) can NEVER cross-contaminate.
      const prepPart = activePrepProfile === "colon" ? "&prep=colon" : "";
      const qs = "?time=" + encodeURIComponent(examTimeHhmm) + "&date=" + encodeURIComponent(examDateIso) + prepPart;
      const navSnap = comparingAiPreview
        ? baseBooking
        : { centerSlug: activeSlug, examTimeHhmm: examTimeHhmm, examDateIso: examDateIso, prepProfile: activePrepProfile };
      const navPrepPart = navSnap.prepProfile === "colon" ? "&prep=colon" : "";
      const topQs =
        "?" +
        (navSnap.centerSlug ? "center=" + encodeURIComponent(navSnap.centerSlug) + "&" : "") +
        "time=" + encodeURIComponent(navSnap.examTimeHhmm) +
        "&date=" + encodeURIComponent(navSnap.examDateIso) +
        navPrepPart;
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
        const r = computeTimingForCenter(c, examTimeHhmm, activePrepProfile);
        const nameA = li.querySelector("a.center-name");
        const subSp = li.querySelector("span.center-sub");
        if (nameA) nameA.setAttribute("href", c.local_url + qs);
        if (subSp) {
          let cutTxt = "공식 물 마감: 확인 필요 (미등록)";
          if (r.hasNumeric && r.timing) {
            cutTxt = "공식 물 마감(" + timeKo + " 기준): " + r.timing.water_label_ko;
          } else if (r.ruleType === "colonoscopy") {
            cutTxt = "대장내시경 별도 안내 확인 필요";
          } else if (c.identity_verified) {
            cutTxt = "조건형 안내: " + r.summary;
          }
          subSp.textContent = cutTxt + " · " + formatMentionSummary(c) + " · " + (boot.week_label_ko || "");
        }
      });
    }

    function renderAll() {
      const c = getActiveCenter();
      const res = computeTimingForCenter(c, examTimeHhmm, activePrepProfile);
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

      const cShort = shortHospitalLabel(c.name, 15);
      const heroEntityLink = document.getElementById("hero-entity-genrank-link");
      if (heroEntityLink && c.genrank_url) {
        heroEntityLink.setAttribute("href", c.genrank_url);
        heroEntityLink.textContent = cShort + " · GenRank ↗";
      }
      const glassEntityLink = document.getElementById("glass-entity-genrank-link");
      if (glassEntityLink && c.genrank_url) {
        glassEntityLink.setAttribute("href", c.genrank_url);
        glassEntityLink.textContent = cShort + " · GenRank 페이지 ↗";
      }
      const kickerLink = document.getElementById("kicker-genrank-link");
      if (kickerLink && c.genrank_url) {
        kickerLink.setAttribute("href", c.genrank_url);
        kickerLink.textContent = cShort + " · GenRank ↗";
      }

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
        badgesEl.appendChild(makeLink(cShort + " · GenRank 페이지 ↗", c.genrank_url, true));
      }

      if (quoteText) {
        quoteText.textContent =
          res.ruleType === "colonoscopy"
            ? "대장내시경 포함 시 장정결제 복용 및 금식·물 마감 시각은 일반 건강검진 기준과 크게 다르므로, 예약 병원의 대장내시경 전용 공식 안내문을 반드시 확인해 주세요."
            : c.official_quote;
      }
      const fallbackSearchUrl =
        c.official_search_url ||
        ("https://search.naver.com/search.naver?query=" + encodeURIComponent(c.name + " 건강검진 유의사항 금식"));
      if (quoteFooter) {
        clearNode(quoteFooter);
        if (c.official_url) {
          quoteFooter.appendChild(document.createTextNode("1차 출처: "));
          quoteFooter.appendChild(makeLink(c.official_url, c.official_url, true));
        } else {
          quoteFooter.appendChild(document.createTextNode("예약 병원 안내문 검색: "));
          quoteFooter.appendChild(makeLink(c.name + " 유의사항 찾기 ↗", fallbackSearchUrl, true));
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

      const effMedNotice = c.med_notice || boot.med_notice || "";
      if (medNoticeEl && effMedNotice) {
        medNoticeEl.textContent = effMedNotice;
      }

      // Rebuild action buttons cleanly so text, class, priority, AND href always match the active center & prep profile!
      const prepQs = activePrepProfile === "colon" ? "&prep=colon" : "";
      const icsUrl =
        "/calendar/last-sip.ics?region=" + encodeURIComponent(boot.region_slug) +
        "&center=" + encodeURIComponent(c.slug) +
        "&time=" + encodeURIComponent(examTimeHhmm) +
        "&date=" + encodeURIComponent(examDateIso) + prepQs;
      const shareUrl =
        window.location.origin + "/card?region=" + encodeURIComponent(boot.region_slug) +
        "&center=" + encodeURIComponent(c.slug) +
        "&time=" + encodeURIComponent(examTimeHhmm) +
        "&date=" + encodeURIComponent(examDateIso) + prepQs;

      if (actionStrip) {
        clearNode(actionStrip);
        const offA = document.createElement("a");
        offA.id = "official-guide-link";
        offA.setAttribute("href", c.official_url || fallbackSearchUrl);
        offA.setAttribute("target", "_blank");
        offA.setAttribute("rel", "noopener");

        if (!c.slug) {
          // Unlisted or unconfirmed AI rank-1 hospital: disable calendar/share so previous hospital links never linger
          offA.className = "btn-primary";
          offA.textContent = "이 병원 공식 금식 안내문 찾기 ↗";
          actionStrip.appendChild(offA);
        } else {
          const icsA = document.createElement("a");
          icsA.id = "ics-download-link";
          icsA.setAttribute("href", icsUrl);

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

          const pngBtn = document.createElement("button");
          pngBtn.type = "button";
          pngBtn.id = "download-card-png-btn";
          pngBtn.className = "btn-outline";
          pngBtn.textContent = "가족 카톡용 처방표 이미지(.png)";
          pngBtn.addEventListener("click", function () {
            downloadPrescriptionPng(c, res);
            pngBtn.textContent = "처방표 이미지 저장 완료";
          });
          actionStrip.appendChild(pngBtn);

          const printBtn = document.createElement("button");
          printBtn.type = "button";
          printBtn.id = "print-slip-btn";
          printBtn.className = "btn-outline";
          printBtn.textContent = "냉장고 부착 인쇄 / PDF";
          printBtn.addEventListener("click", function () {
            window.print();
          });
          actionStrip.appendChild(printBtn);

          const shareBtn = document.createElement("button");
          shareBtn.type = "button";
          shareBtn.id = "share-card-btn";
          shareBtn.className = "btn-outline";
          shareBtn.textContent = "공유 링크 복사";
          shareBtn.setAttribute("data-share-url", shareUrl);
          shareBtn.setAttribute("data-share-title", c.name + " 건강검진 물 마감 시간표");
          shareBtn.addEventListener("click", function () {
            handleShare(shareBtn);
          });
          actionStrip.appendChild(shareBtn);
        }
      }

      if (bookingNote) {
        bookingNote.classList.toggle("is-preview", comparingAiPreview);
        if (comparingAiPreview) {
          bookingNote.textContent = "AI 추천 비교 미리보기 중 (저장된 내 예약 유지됨)";
        } else if (restoredBooking) {
          bookingNote.textContent = "저장된 예약 복원됨 (" + examDateIso + ")";
        } else if (examDateExplicit) {
          bookingNote.textContent = examDateIso + " 예약일 설정됨";
        } else {
          bookingNote.textContent = "날짜 선택 시 D-Day 카운트다운";
        }
      }

      syncChecklistForCurrentAppointment();
      updateSavedPassBar();
      updateReturnPassStages();
      updateGlassVisuals(isScrubbing, scrubMin);
      updateLiveBedsideClock();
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

    // Bind AI-model split pills: comparison preview ONLY (never overwrites user's saved hospital booking!)
    document.querySelectorAll("#ai-model-bar .model-pill[data-model-id]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        const mid = btn.getAttribute("data-model-id") || "";
        const mObj = modelSplits.find(function (m) { return m.model_id === mid; });
        if (!mObj) return;
        if (!comparingAiPreview) {
          baseBooking = {
            centerSlug: activeSlug,
            examTimeHhmm: examTimeHhmm,
            examDateIso: examDateIso,
            examDateExplicit: examDateExplicit,
            prepProfile: activePrepProfile,
            medsAttention: medsAttention,
          };
        }
        bookingVersion += 1;
        activeModelId = mid;
        comparingAiPreview = true;
        sipsTaken = 0;
        renderModelXray(mObj);
        if (mObj.chosen_center_slug) {
          previewUnlistedCenter = null;
          activeSlug = mObj.chosen_center_slug;
        } else {
          const fallbackName = mObj.chosen_center_name || (mObj.model_name + " 추천 기관");
          previewUnlistedCenter = {
            slug: "",
            name: fallbackName,
            list_order: 0,
            mentions: null,
            eligible_models: 0,
            identity_verified: false,
            has_numeric_cutoff: false,
            period_summary: "1순위 미확정 또는 상위 목록 외 기관 — 추정 시각을 표시하지 않습니다",
            official_url: "",
            official_search_url: "https://search.naver.com/search.naver?query=" + encodeURIComponent(fallbackName + " 건강검진 금식 유의사항"),
            official_quote: "이 AI 응답에서 확정된 1순위 병원이 이번 주 상세 비교 목록(상위 12곳)에 없거나 순위가 확정되지 않아 숫자 마감 시각을 표시하지 않습니다. 예약 병원의 공식 안내문을 직접 확인해 주세요.",
            med_notice: "복용 중인 혈압약·당뇨약·인슐린·항혈전제는 임의로 중단·변경하지 말고 처방 의료진과 예약 병원에 확인하세요.",
            genrank_url: mObj.local_model_url || "/nationwide",
          };
        }
        renderAll();
        vibrateBrief(20);
        if (soundEnabled) playWaterTone("refill");
      });
    });

    document.querySelectorAll("[data-prep-profile]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        const clicked = btn.getAttribute("data-prep-profile") || "basic";
        if (clicked === "meds") {
          // Independent chronic-medication flag: NEVER strips active colonoscopy safety!
          medsAttention = !medsAttention;
        } else if (clicked === "colon") {
          activePrepProfile = "colon";
          if (!comparingAiPreview) cancelScheduledNotifications("대장내시경 별도 안내 확인");
        } else {
          activePrepProfile = "basic";
          if (!comparingAiPreview) cancelScheduledNotifications();
        }
        sipsTaken = 0;
        if (!comparingAiPreview) persistBooking();
        renderAll();
      });
    });

    if (sipBtn) {
      sipBtn.addEventListener("click", function () {
        if (sipBtn.disabled) return;
        if (sipsTaken >= MAX_SIPS) {
          sipsTaken = 0;
          if (soundEnabled) playWaterTone("refill");
          vibrateBrief(15);
        } else {
          sipsTaken += 1;
          if (!reduceMotion && touchZone) {
            touchZone.classList.add("is-pouring");
            window.setTimeout(function () {
              touchZone.classList.remove("is-pouring");
            }, 300);
          }
          if (sipsTaken >= MAX_SIPS) {
            vibrateBrief([20, 45, 30]);
            if (soundEnabled) playWaterTone("cutoff");
          } else {
            vibrateBrief(16);
            if (soundEnabled) playWaterTone("sip");
          }
        }
        updateGlassVisuals(false, scrubMin);
      });
    }

    if (singleModeBtn) {
      singleModeBtn.addEventListener("click", function () {
        setGlassStageMode(false);
      });
    }
    if (splitCompareBtn) {
      splitCompareBtn.addEventListener("click", function () {
        setGlassStageMode(true);
      });
    }
    if (splitTiltBtn) {
      splitTiltBtn.addEventListener("click", function () {
        triggerSynchronizedSplitTilt();
      });
    }

    if (soundBtn) {
      soundBtn.addEventListener("click", function () {
        soundEnabled = !soundEnabled;
        soundBtn.setAttribute("aria-pressed", soundEnabled ? "true" : "false");
        soundBtn.textContent = soundEnabled ? "물소리 켬" : "물소리 끔";
        if (soundEnabled) playWaterTone("sip");
      });
    }

    function syncTiltButtonsUi(labelOverride) {
      const txt = labelOverride || (tiltEnabled ? "기울기 센서 켜짐" : "폰 기울기 센서");
      [tiltBtn, splitGyroBtn].forEach(function (b) {
        if (!b) return;
        b.setAttribute("aria-pressed", tiltEnabled ? "true" : "false");
        b.textContent = txt;
      });
    }

    function handleDeviceTilt(ev) {
      if (!tiltEnabled || typeof ev.gamma !== "number") return;
      tiltDegrees = Math.max(-22, Math.min(22, ev.gamma * 0.65));
      renderWaveGeometry();
      const nowMs = Date.now();
      const isSteepPour = Math.abs(ev.gamma) >= 34 || (typeof ev.beta === "number" && ev.beta >= 0 && ev.beta <= 22);
      if (isSteepPour && nowMs - lastGyroPourMs > 950) {
        lastGyroPourMs = nowMs;
        if (isSplitSimActive) {
          triggerSynchronizedSplitTilt();
        } else if (sipBtn && !sipBtn.disabled && sipsTaken < MAX_SIPS) {
          sipsTaken += 1;
          if (soundEnabled) playWaterTone("sip");
          vibrateBrief(16);
          updateGlassVisuals(false, scrubMin);
        }
      }
    }

    async function toggleDeviceTiltSensor() {
      if (tiltEnabled) {
        tiltEnabled = false;
        tiltDegrees = 0;
        window.removeEventListener("deviceorientation", handleDeviceTilt);
        syncTiltButtonsUi();
        renderWaveGeometry();
        return;
      }
      if (typeof window.DeviceOrientationEvent === "undefined") {
        syncTiltButtonsUi("센서 미지원 (버튼 체험)");
        return;
      }
      try {
        if (typeof DeviceOrientationEvent.requestPermission === "function") {
          const perm = await DeviceOrientationEvent.requestPermission();
          if (perm !== "granted") {
            syncTiltButtonsUi("센서 권한 거부 (버튼 체험)");
            return;
          }
        }
      } catch {
        syncTiltButtonsUi("센서 권한 거부 (버튼 체험)");
        return;
      }
      tiltEnabled = true;
      window.addEventListener("deviceorientation", handleDeviceTilt);
      syncTiltButtonsUi();
    }

    if (tiltBtn) {
      tiltBtn.addEventListener("click", toggleDeviceTiltSensor);
    }
    if (splitGyroBtn) {
      splitGyroBtn.addEventListener("click", toggleDeviceTiltSensor);
    }

    // Gentle living water meniscus loop (honors prefers-reduced-motion)
    if (!reduceMotion && wavePath) {
      function tickWave() {
        wavePhase = (wavePhase + 0.055) % (Math.PI * 2);
        renderWaveGeometry();
        window.requestAnimationFrame(tickWave);
      }
      window.requestAnimationFrame(tickWave);
    }

    // Bind hospital chips, exam time pills, and exam date picker (explicit booking changes persist)
    document.querySelectorAll(".chip-btn[data-center-slug]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        activeSlug = btn.getAttribute("data-center-slug") || activeSlug;
        previewUnlistedCenter = null;
        sipsTaken = 0;
        comparingAiPreview = false;
        restoredBooking = false;
        cancelScheduledNotifications();
        const matchedModel = modelSplits.find(function (m) { return m.chosen_center_slug === activeSlug; });
        if (matchedModel) {
          activeModelId = matchedModel.model_id;
          renderModelXray(matchedModel);
        }
        vibrateBrief(18);
        persistBooking();
        setGlassStageMode(false);
        renderAll();
      });
    });

    document.querySelectorAll(".time-pill[data-exam-time]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        examTimeHhmm = btn.getAttribute("data-exam-time") || "09:00";
        restoredBooking = false;
        if (!comparingAiPreview) {
          cancelScheduledNotifications();
          persistBooking();
        }
        renderAll();
      });
    });

    if (dateInput) {
      dateInput.addEventListener("change", function () {
        if (/^\d{4}-\d{2}-\d{2}$/.test(dateInput.value)) {
          examDateIso = dateInput.value;
          examDateExplicit = true;
          restoredBooking = false;
          if (!comparingAiPreview) {
            cancelScheduledNotifications();
            persistBooking();
          }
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
        const rect = glassSvg.getBoundingClientRect();
        tiltDegrees = Math.max(-18, Math.min(18, ((ev.clientX - rect.left) - rect.width / 2) * 0.16));
        scrubMin = clientYToAxisMin(ev.clientY);
        if (slider) slider.value = String(scrubMin);
        updateGlassVisuals(true, scrubMin);
      });

      function endDrag() {
        if (!isScrubbing) return;
        isScrubbing = false;
        if (!tiltEnabled) tiltDegrees = 0;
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

    if (savePassBtn) {
      savePassBtn.addEventListener("click", function () {
        if (comparingAiPreview && hasSavedPass) {
          // Restore saved real booking without overwriting it with the AI preview center
          bookingVersion += 1;
          activeSlug = baseBooking.centerSlug;
          examTimeHhmm = baseBooking.examTimeHhmm;
          examDateIso = baseBooking.examDateIso;
          examDateExplicit = Boolean(baseBooking.examDateExplicit);
          activePrepProfile = baseBooking.prepProfile;
          medsAttention = Boolean(baseBooking.medsAttention);
          comparingAiPreview = false;
          previewUnlistedCenter = null;
          if (dateInput) dateInput.value = examDateIso;
          if (notifyCutoffBtn) {
            notifyCutoffBtn.textContent = notifyTimerIds.length > 0 && activeNotifySummary
              ? activeNotifySummary
              : "마감 1시간 전 알림";
          }
          renderAll();
          vibrateBrief(18);
          return;
        }
        if (previewUnlistedCenter) {
          if (bookingNote) bookingNote.textContent = "상위 비교 목록 외 기관은 내 검진표로 저장할 수 없습니다. 예약 병원을 직접 선택해 주세요.";
          return;
        }
        if (comparingAiPreview) {
          // Explicitly committing a previously previewed hospital replaces any prior notification schedule
          cancelScheduledNotifications();
        }
        comparingAiPreview = false;
        previewUnlistedCenter = null;
        persistBooking();
        restoredBooking = true;
        updateSavedPassBar();
        if (bookingNote) bookingNote.textContent = "내 검진표에 저장됨 (" + examDateIso + ")";
        vibrateBrief(20);
      });
    }

    if (clearPassBtn) {
      clearPassBtn.addEventListener("click", function () {
        try {
          window.localStorage.removeItem(bookingKey);
        } catch {
          /* ignore */
        }
        hasSavedPass = false;
        restoredBooking = false;
        cancelScheduledNotifications();
        updateSavedPassBar();
      });
    }

    if (notifyCutoffBtn) {
      notifyCutoffBtn.addEventListener("click", async function () {
        if (comparingAiPreview) {
          notifyCutoffBtn.textContent = "비교 중 알림 불가 (내 병원 선택 후 설정)";
          return;
        }
        const c = getActiveCenter();
        const res = computeTimingForCenter(c, examTimeHhmm, activePrepProfile);
        if (!res.hasNumeric || !res.timing) {
          cancelScheduledNotifications("공식 시각 확인 후 예약 가능");
          return;
        }
        if (typeof window.Notification === "undefined") {
          notifyCutoffBtn.textContent = "캘린더(.ics) 알림을 이용해 주세요";
          return;
        }
        const reqVersion = bookingVersion;
        try {
          const perm = await window.Notification.requestPermission();
          if (reqVersion !== bookingVersion || comparingAiPreview) {
            return;
          }
          if (perm !== "granted") {
            notifyCutoffBtn.textContent = "알림 차단됨 (.ics 이용 권장)";
            return;
          }
        } catch {
          if (reqVersion !== bookingVersion || comparingAiPreview) {
            return;
          }
          notifyCutoffBtn.textContent = "캘린더(.ics) 알림을 이용해 주세요";
          return;
        }
        // Re-read active center & timing after async permission dialog so state changes never leak
        const cNow = getActiveCenter();
        const resNow = computeTimingForCenter(cNow, examTimeHhmm, activePrepProfile);
        if (!resNow.hasNumeric || !resNow.timing) {
          cancelScheduledNotifications("공식 시각 확인 후 예약 가능");
          return;
        }
        cancelScheduledNotifications();
        const cutMs = kstAxisToUtcMs(examDateIso, resNow.timing.water_axis_min);
        const nowMs = Date.now();
        if (cutMs && cutMs > nowMs) {
          const scheduledLabels = [];
          [60, 15].forEach(function (minsBefore) {
            const delay = cutMs - minsBefore * 60000 - nowMs;
            if (delay > 0 && delay < 7 * 24 * 3600000) {
              const tid = window.setTimeout(function () {
                try {
                  new window.Notification("마지막 한 모금 — 물 마감 " + minsBefore + "분 전", {
                    body: cNow.name + " 공식 물 마감: " + shortClock(resNow.timing.water_label_ko),
                  });
                } catch {
                  /* ignore */
                }
              }, delay);
              notifyTimerIds.push(tid);
              scheduledLabels.push(minsBefore + "분 전");
            }
          });
          if (scheduledLabels.length === 0) {
            const remainingMs = cutMs - nowMs;
            if (remainingMs <= 15 * 60000) {
              notifyCutoffBtn.textContent = "마감 15분 이내 (지금 바로 금수 준비)";
            } else {
              notifyCutoffBtn.textContent = "검진 7일 전부터 브라우저 알림 가능 (.ics 권장)";
            }
            return;
          }
          persistBooking();
          updateSavedPassBar();
          activeNotifySummary = "브라우저 알림 예약됨 (" + scheduledLabels.join("·") + ")";
          notifyCutoffBtn.textContent = activeNotifySummary;
        } else {
          notifyCutoffBtn.textContent = "이미 마감 경과 (날짜 확인)";
        }
      });
    }

    if (hospitalSearchInput) {
      hospitalSearchInput.addEventListener("input", function () {
        const q = String(hospitalSearchInput.value || "").trim().toLowerCase();
        document.querySelectorAll("#hospital-comparison-list li[data-compare-slug]").forEach(function (li) {
          const txt = String(li.textContent || "").toLowerCase();
          li.style.display = !q || txt.indexOf(q) >= 0 ? "" : "none";
        });
      });
    }

    bindChecklistOnce();
    const initMatchedModel = modelSplits.find(function (m) { return m.chosen_center_slug === activeSlug; }) || modelSplits[0];
    if (initMatchedModel) {
      activeModelId = initMatchedModel.model_id;
      renderModelXray(initMatchedModel);
    }
    setGlassStageMode(isSplitSimActive);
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

    if (bedsideModeBtn && bedsideOverlay) {
      bedsideModeBtn.addEventListener("click", function () {
        updateLiveBedsideClock();
        bedsideOverlay.removeAttribute("hidden");
        document.body.style.overflow = "hidden";
        if (bedsideCloseBtn) bedsideCloseBtn.focus();
      });
    }

    function closeBedsideOverlay() {
      if (!bedsideOverlay || bedsideOverlay.hasAttribute("hidden")) return;
      bedsideOverlay.setAttribute("hidden", "hidden");
      document.body.style.overflow = "";
      if (bedsideModeBtn) bedsideModeBtn.focus();
    }

    if (bedsideCloseBtn) {
      bedsideCloseBtn.addEventListener("click", closeBedsideOverlay);
    }
    document.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape") closeBedsideOverlay();
    });

    if (logCupBtn) {
      logCupBtn.addEventListener("click", recordHydrationCup);
    }
    if (bedsideCupBtn) {
      bedsideCupBtn.addEventListener("click", recordHydrationCup);
    }
    if (resetCupBtn) {
      resetCupBtn.addEventListener("click", function () {
        if (comparingAiPreview) return;
        try {
          window.localStorage.removeItem(hydrationStorageKey());
        } catch {
          /* ignore */
        }
        updateLiveBedsideClock();
        updateSavedPassBar();
      });
    }

    // Live 1s bedside countdown + 30s SVG water level tick
    window.setInterval(function () {
      updateLiveBedsideClock();
    }, 1000);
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
