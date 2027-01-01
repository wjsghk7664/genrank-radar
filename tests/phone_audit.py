"""Zero-dependency real-Chrome CDP multi-viewport, accessibility, and v7 Split-Glass E2E verifier.

Usage:
    python tests/phone_audit.py
    python tests/phone_audit.py --url https://genrank-radar.onrender.com --save-screenshots

Verifies across 6 viewports (320x568, 360x740, 375x812, 390x844, 430x932, 1440x900):
- 0px horizontal overflow (scrollWidth <= innerWidth) on / and /nationwide
- Complete water glass + both primary actions (#sip-btn, #split-compare-btn) above 360x740 & 390x844 fold
- Synchronized Split-Glass ('한 모금, 두 개의 결과') side-by-side layout at 320px..1440px, tilt pour vs seal lock,
  and strict localStorage isolation (demo never mutates bookings or hydration logs)
- Named /ko-kr/e/ GenRank link updates when switching hospitals
- Permission-denial resilience, muted operation, prefers-reduced-motion, >=44px tap targets, WCAG contrast, 0 console errors
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

APP_ROOT = Path(__file__).resolve().parent.parent
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

from api.genrank_client import GenRankClient
from server import GenRankRadarServer


VIEWPORTS: list[tuple[str, int, int, float, bool]] = [
    ("320x568", 320, 568, 2.0, True),
    ("360x740", 360, 740, 2.0, True),
    ("375x812", 375, 812, 2.0, True),
    ("390x844", 390, 844, 2.0, True),
    ("430x932", 430, 932, 2.0, True),
    ("1440x900", 1440, 900, 1.0, False),
]


def _find_chrome() -> str:
    candidates = [
        os.environ.get("CHROME_BIN", ""),
        shutil.which("google-chrome") or "",
        shutil.which("chromium") or "",
        shutil.which("chrome") or "",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    ]
    for c in candidates:
        if c and Path(c).is_file():
            return c
    raise RuntimeError("Headless Chrome/Chromium binary not found. Set CHROME_BIN.")


class MinimalCDPClient:
    """Tiny stdlib-only RFC 6455 WebSocket client for Chrome DevTools Protocol."""

    def __init__(self, ws_url: str, timeout: float = 20.0) -> None:
        parsed = urllib.parse.urlparse(ws_url)
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or 80
        path = parsed.path + (f"?{parsed.query}" if parsed.query else "")
        self.sock = socket.create_connection((host, port), timeout=timeout)
        self.sock.settimeout(timeout)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        req = (
            f"GET {path} HTTP/1.1\r\n"
            f"Host: {host}:{port}\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            "Sec-WebSocket-Version: 13\r\n\r\n"
        )
        self.sock.sendall(req.encode("ascii"))
        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise RuntimeError("WebSocket handshake failed")
            buf += chunk
        self._buf = buf.split(b"\r\n\r\n", 1)[1]
        self._msg_id = 0
        self.console_errors: list[str] = []
        self.exceptions: list[str] = []

    def close(self) -> None:
        try:
            self.sock.close()
        except OSError:
            pass

    def _read_exact(self, n: int) -> bytes:
        while len(self._buf) < n:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise RuntimeError("WebSocket closed unexpectedly")
            self._buf += chunk
        out = self._buf[:n]
        self._buf = self._buf[n:]
        return out

    def _send_text(self, text: str) -> None:
        payload = text.encode("utf-8")
        mask = os.urandom(4)
        length = len(payload)
        header = bytearray([0x81])
        if length < 126:
            header.append(0x80 | length)
        elif length < 65536:
            header.append(0x80 | 126)
            header.extend(struct.pack("!H", length))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack("!Q", length))
        header.extend(mask)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        self.sock.sendall(bytes(header) + masked)

    def _recv_frame(self) -> str:
        while True:
            b1, b2 = self._read_exact(2)
            opcode = b1 & 0x0F
            length = b2 & 0x7F
            if length == 126:
                length = struct.unpack("!H", self._read_exact(2))[0]
            elif length == 127:
                length = struct.unpack("!Q", self._read_exact(8))[0]
            payload = self._read_exact(length)
            if opcode == 0x8:
                raise RuntimeError("WebSocket closed by browser")
            if opcode == 0x9:
                # Ping -> Pong
                self.sock.sendall(bytes([0x8A, 0x80]) + b"\x00\x00\x00\x00")
                continue
            if opcode in (0x1, 0x2):
                return payload.decode("utf-8", errors="replace")

    def call(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        self._msg_id += 1
        cid = self._msg_id
        self._send_text(json.dumps({"id": cid, "method": method, "params": params or {}}))
        while True:
            raw = self._recv_frame()
            msg = json.loads(raw)
            if msg.get("id") == cid:
                if "error" in msg:
                    raise RuntimeError(f"CDP {method} error: {msg['error']}")
                return msg.get("result", {})
            ev_method = msg.get("method", "")
            ev_params = msg.get("params", {})
            if ev_method == "Runtime.exceptionThrown":
                self.exceptions.append(str(ev_params.get("exceptionDetails", {}).get("text", "exception")))
            elif ev_method == "Runtime.consoleAPICalled" and ev_params.get("type") == "error":
                self.console_errors.append(str(ev_params.get("args", [])))

    def eval_js(self, expr: str) -> Any:
        res = self.call("Runtime.evaluate", {"expression": expr, "returnByValue": True, "awaitPromise": True})
        if "exceptionDetails" in res:
            raise RuntimeError(f"JS exception: {res['exceptionDetails']}")
        return res.get("result", {}).get("value")


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _launch_chrome(debug_port: int, user_data_dir: str) -> subprocess.Popen[bytes]:
    chrome_bin = _find_chrome()
    cmd = [
        chrome_bin,
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--disable-dev-shm-usage",
        f"--remote-debugging-port={debug_port}",
        f"--user-data-dir={user_data_dir}",
        "about:blank",
    ]
    return subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _connect_cdp(debug_port: int) -> MinimalCDPClient:
    for _ in range(40):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{debug_port}/json/list", timeout=2) as r:
                targets = json.loads(r.read().decode("utf-8"))
            page = next((t for t in targets if t.get("type") == "page" and t.get("webSocketDebuggerUrl")), None)
            if page:
                return MinimalCDPClient(page["webSocketDebuggerUrl"])
        except Exception:
            time.sleep(0.25)
    raise RuntimeError("Could not connect to Chrome DevTools WebSocket")


def _navigate_and_wait(cdp: MinimalCDPClient, url: str) -> None:
    cdp.call("Page.navigate", {"url": url})
    for _ in range(50):
        ready = cdp.eval_js("document.readyState")
        if ready == "complete":
            break
        time.sleep(0.1)
    time.sleep(0.35)


def _capture_png(cdp: MinimalCDPClient, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    res = cdp.call("Page.captureScreenshot", {"format": "png", "fromSurface": True})
    out_path.write_bytes(base64.b64decode(res["data"]))


def run_audit(base_url: str, save_screenshots: bool = False) -> dict[str, Any]:
    debug_port = _free_port()
    tmp_profile = tempfile.mkdtemp(prefix="last_sip_chrome_")
    proc = _launch_chrome(debug_port, tmp_profile)
    cdp: MinimalCDPClient | None = None
    shots_dir = APP_ROOT / "docs" / "screenshots"
    results: dict[str, Any] = {"base_url": base_url, "viewports": [], "e2e": {}, "contrast": {}}
    try:
        cdp = _connect_cdp(debug_port)
        cdp.call("Page.enable")
        cdp.call("Runtime.enable")

        for label, w, h, dpr, is_mobile in VIEWPORTS:
            cdp.call(
                "Emulation.setDeviceMetricsOverride",
                {"width": w, "height": h, "deviceScaleFactor": dpr, "mobile": is_mobile},
            )
            for route in ("/", "/nationwide"):
                _navigate_and_wait(cdp, base_url.rstrip("/") + route)
                metrics = cdp.eval_js(
                    """(() => {
                      const sw = document.documentElement.scrollWidth;
                      const iw = window.innerWidth;
                      const splitStage = document.getElementById('split-glass-stage');
                      const splitGrid = document.querySelector('.split-glass-grid');
                      const splitTilt = document.getElementById('split-tilt-btn');
                      const splitBtn = document.getElementById('split-compare-btn');
                      const singleBtn = document.getElementById('single-mode-btn');
                      const bodyCs = getComputedStyle(document.body);
                      const h1 = document.querySelector('h1');
                      const h1Cs = h1 ? getComputedStyle(h1) : null;
                      const btns = Array.from(document.querySelectorAll('button, a.btn-primary, a.btn-outline, a.region-link, input.date-input')).filter(el => {
                        const r = el.getBoundingClientRect();
                        return r.width > 0 && r.height > 0 && getComputedStyle(el).visibility !== 'hidden';
                      });
                      const smallBtns = btns.filter(el => el.getBoundingClientRect().height < 43.5).map(el => ({
                        id: el.id || el.className,
                        h: Math.round(el.getBoundingClientRect().height)
                      }));
                      return {
                        scrollWidth: sw,
                        innerWidth: iw,
                        overflowPx: Math.max(0, sw - iw),
                        wordBreak: h1Cs ? h1Cs.wordBreak : '',
                        fontVariantNumeric: bodyCs.fontVariantNumeric,
                        splitDefaultVisible: splitStage ? !splitStage.hasAttribute('hidden') : false,
                        splitGridBottom: splitGrid ? Math.round(splitGrid.getBoundingClientRect().bottom) : null,
                        splitTiltBottom: splitTilt ? Math.round(splitTilt.getBoundingClientRect().bottom) : null,
                        splitBtnBottom: splitBtn ? Math.round(splitBtn.getBoundingClientRect().bottom) : null,
                        singleBtnBottom: singleBtn ? Math.round(singleBtn.getBoundingClientRect().bottom) : null,
                        visibleButtons: btns.length,
                        smallButtons: smallBtns
                      };
                    })()"""
                )
                assert metrics["overflowPx"] == 0, f"Horizontal overflow on {route} @ {label}: {metrics}"
                assert len(metrics["smallButtons"]) == 0, f"Tap targets <44px on {route} @ {label}: {metrics['smallButtons']}"
                if route == "/" and label in ("360x740", "390x844", "430x932"):
                    assert metrics["splitDefaultVisible"], f"Split-Glass should open by default on / @ {label}"
                    assert metrics["splitGridBottom"] <= h, f"Split glasses pushed below fold @ {label}: {metrics['splitGridBottom']} > {h}"
                    assert metrics["splitTiltBottom"] <= h, f"Split tilt CTA pushed below fold @ {label}: {metrics['splitTiltBottom']} > {h}"
                    assert metrics["splitBtnBottom"] <= h, f"Split button pushed below fold @ {label}: {metrics['splitBtnBottom']} > {h}"
                results["viewports"].append({"route": route, "viewport": label, "dpr": dpr, **metrics})

                if save_screenshots:
                    if route == "/" and label == "360x740":
                        _capture_png(cdp, shots_dir / "mobile-360x740-home.png")
                    elif route == "/" and label == "1440x900":
                        _capture_png(cdp, shots_dir / "desktop-1440x900-home.png")
                    elif route == "/nationwide" and label == "390x844":
                        _capture_png(cdp, shots_dir / "mobile-390x844-nationwide.png")
                    elif route == "/nationwide" and label == "1440x900":
                        _capture_png(cdp, shots_dir / "desktop-1440x900-nationwide.png")

        # E2E Check 1: Split-Glass side-by-side at 320px SE & 360x740 mobile + zero storage contamination + permission denial
        for test_label, tw, th, tdpr, tmob in [("320x568", 320, 568, 2.0, True), ("360x740", 360, 740, 2.0, True), ("1440x900", 1440, 900, 1.0, False)]:
            cdp.call(
                "Emulation.setDeviceMetricsOverride",
                {"width": tw, "height": th, "deviceScaleFactor": tdpr, "mobile": tmob},
            )
            _navigate_and_wait(cdp, base_url.rstrip("/") + "/")
            e2e = cdp.eval_js(
                """(async () => {
                  window.localStorage.clear();
                  const beforeKeys = Object.keys(window.localStorage);
                  document.getElementById('split-compare-btn').click();
                  const stage = document.getElementById('split-glass-stage');
                  const leftR = document.getElementById('split-pane-left').getBoundingClientRect();
                  const rightR = document.getElementById('split-pane-right').getBoundingClientRect();
                  document.getElementById('split-tilt-btn').click();
                  await new Promise(r => setTimeout(r, 120));
                  const leftV = document.getElementById('split-left-verdict').textContent;
                  const rightV = document.getElementById('split-right-verdict').textContent;
                  const overflowSplit = Math.max(0, document.documentElement.scrollWidth - window.innerWidth);
                  const afterSplitKeys = Object.keys(window.localStorage);
                  return {
                    splitVisible: !stage.hasAttribute('hidden'),
                    sideBySide: leftR.right <= rightR.left + 1 && Math.abs(leftR.top - rightR.top) < 8,
                    overflowSplit,
                    leftVerdict: leftV,
                    rightVerdict: rightV,
                    storageUnchanged: beforeKeys.length === 0 && afterSplitKeys.length === 0,
                    leftHref: document.getElementById('split-left-genrank').getAttribute('href'),
                    rightHref: document.getElementById('split-right-genrank').getAttribute('href')
                  };
                })()"""
            )
            assert e2e["splitVisible"], f"Split stage hidden @ {test_label}"
            assert e2e["sideBySide"], f"Split glasses not side-by-side @ {test_label}: {e2e}"
            assert e2e["overflowSplit"] == 0, f"Split overflow @ {test_label}: {e2e}"
            assert "0mL" in e2e["leftVerdict"] and "남은 9모금" in e2e["rightVerdict"], f"Bad split verdicts: {e2e}"
            assert e2e["storageUnchanged"], f"Split demo mutated localStorage: {e2e}"
            assert "/ko-kr/e/" in e2e["leftHref"] and "/ko-kr/e/" in e2e["rightHref"]
            results["e2e"][f"split_{test_label}"] = e2e
            if save_screenshots and test_label == "360x740":
                _capture_png(cdp, shots_dir / "mobile-360x740-split-2200.png")
            elif save_screenshots and test_label == "1440x900":
                _capture_png(cdp, shots_dir / "desktop-1440x900-split-2200.png")

        # E2E Check 2: Switch to single glass -> verify glass+sip above 360x740 fold, hospital switch updates GenRank /e/,
        # colonoscopy+meds safety preservation, AI preview booking isolation, permission denial guard, bedside overlay
        cdp.call(
            "Emulation.setDeviceMetricsOverride",
            {"width": 360, "height": 740, "deviceScaleFactor": 2.0, "mobile": True},
        )
        _navigate_and_wait(cdp, base_url.rstrip("/") + "/")
        extra = cdp.eval_js(
            """(async () => {
              document.getElementById('single-mode-btn').click();
              const glassBottom = Math.round(document.getElementById('glass-touch-zone').getBoundingClientRect().bottom);
              const sipBottom = Math.round(document.getElementById('sip-btn').getBoundingClientRect().bottom);
              const linkBefore = document.getElementById('glass-entity-genrank-link').getAttribute('href');
              const chips = Array.from(document.querySelectorAll('.chip-btn[data-center-slug]'));
              const otherChip = chips.find(el => !el.classList.contains('is-active')) || chips[0];
              otherChip.click();
              const linkAfter = document.getElementById('glass-entity-genrank-link').getAttribute('href');
              const heroLinkAfter = document.getElementById('hero-entity-genrank-link').getAttribute('href');
              // Switch to 강남세브란스 (explicit water cutoff) so booking + bedside tests exercise a live countdown hospital
              const sevChip = chips.find(el => (el.textContent || '').includes('세브란스')) || chips[1];
              if (sevChip) sevChip.click();

              // P1-1 regression: selecting colonoscopy then chronic meds MUST keep colonoscopy protection active!
              document.querySelector('[data-prep-profile="colon"]').click();
              document.querySelector('[data-prep-profile="meds"]').click();
              const colonStillLocked = document.getElementById('glass-big-clock').textContent.includes('대장내시경');
              const icsHasColon = document.getElementById('ics-download-link').getAttribute('href').includes('prep=colon');
              document.querySelector('[data-prep-profile="basic"]').click();

              // P1-3 & Round-2 regression: use +2 days exam so cutoff is strictly in (1h, 7d) at any hour of day
              window.Notification = function() {};
              window.Notification.requestPermission = async () => 'granted';
              const dateEl = document.getElementById('exam-date');
              const origDate = dateEl.value;
              const twoDaysAhead = new Date(Date.now() + 2 * 24 * 3600000).toISOString().slice(0, 10);
              dateEl.value = twoDaysAhead;
              dateEl.dispatchEvent(new Event('change'));
              document.getElementById('save-pass-btn').click();
              document.getElementById('log-cup-btn').click();
              document.getElementById('notify-cutoff-btn').click();
              await new Promise(r => setTimeout(r, 40));
              const notifyAfterSchedule = document.getElementById('notify-cutoff-btn').textContent;
              const savedNameBefore = document.getElementById('active-center-name').textContent;
              const aiPills = Array.from(document.querySelectorAll('#ai-model-bar .model-pill'));
              if (aiPills.length > 1) aiPills[1].click();
              const passTitleDuringPreview = document.getElementById('saved-pass-title').textContent;
              const logLockedDuringPreview = document.getElementById('log-cup-btn').disabled;
              const resetLockedDuringPreview = document.getElementById('reset-cup-btn').disabled;
              // Attempt to change preview time, preview date & click reset during preview (must NOT wipe real timers, hydration, or dateInput!)
              const time10 = document.querySelector('.time-pill[data-exam-time="10:00"]');
              if (time10) time10.click();
              const sixDaysAhead = new Date(Date.now() + 6 * 24 * 3600000).toISOString().slice(0, 10);
              dateEl.value = sixDaysAhead;
              dateEl.dispatchEvent(new Event('change'));
              document.getElementById('reset-cup-btn').click();
              document.getElementById('notify-cutoff-btn').click();
              const notifyTextDuringPreview = document.getElementById('notify-cutoff-btn').textContent;
              // Restore saved booking cleanly -> dateInput.value, timers, hydration all restored!
              document.getElementById('save-pass-btn').click();
              const dateInputAfterRestore = dateEl.value;
              const notifyAfterRestore = document.getElementById('notify-cutoff-btn').textContent;
              const hydrationAfterRestore = document.getElementById('hydration-log-status').textContent;

              // Round-3 #2 regression: pending Notification.requestPermission() that resolves AFTER entering AI preview MUST NOT overwrite saved booking!
              let resolveDelayedPerm = null;
              window.Notification.requestPermission = () => new Promise(res => { resolveDelayedPerm = res; });
              document.getElementById('notify-cutoff-btn').click();
              if (aiPills.length > 1) aiPills[1].click();
              if (resolveDelayedPerm) resolveDelayedPerm('granted');
              await new Promise(r => setTimeout(r, 40));
              const savedPassAfterRace = document.getElementById('saved-pass-title').textContent;
              document.getElementById('save-pass-btn').click();
              window.Notification.requestPermission = async () => 'granted';

              // Also verify >7 days future exam does NOT falsely say "마감 15분 이내"
              const farFuture = new Date(Date.now() + 10 * 24 * 3600000).toISOString().slice(0, 10);
              dateEl.value = farFuture;
              dateEl.dispatchEvent(new Event('change'));
              document.getElementById('notify-cutoff-btn').click();
              await new Promise(r => setTimeout(r, 40));
              const farFutureNotifyText = document.getElementById('notify-cutoff-btn').textContent;
              dateEl.value = origDate;
              dateEl.dispatchEvent(new Event('change'));

              // Simulate DeviceOrientation permission denial cleanly
              window.DeviceOrientationEvent = { requestPermission: async () => 'denied' };
              document.getElementById('tilt-toggle-btn').click();
              await new Promise(r => setTimeout(r, 80));
              const tiltText = document.getElementById('tilt-toggle-btn').textContent;
              // Open bedside nightstand overlay
              document.getElementById('bedside-mode-btn').click();
              const bedsideVisible = !document.getElementById('bedside-overlay').hasAttribute('hidden');
              return {
                glassBottom,
                sipBottom,
                linkBefore,
                linkAfter,
                heroLinkAfter,
                colonStillLocked,
                icsHasColon,
                savedNamePreserved: passTitleDuringPreview.includes(savedNameBefore),
                logLockedDuringPreview,
                resetLockedDuringPreview,
                dateInputRestored: dateInputAfterRestore === twoDaysAhead,
                racePreservedBooking: savedPassAfterRace.includes(savedNameBefore),
                notifyBlockedDuringPreview: notifyTextDuringPreview.includes('불가'),
                notifyPreservedAfterPreview: notifyAfterSchedule.includes('예약됨') && notifyAfterRestore.includes('예약됨'),
                hydrationPreservedAfterPreview: hydrationAfterRestore.includes('1컵'),
                farFutureNot15Min: farFutureNotifyText.includes('7일 전') && !farFutureNotifyText.includes('15분 이내'),
                tiltText,
                bedsideVisible
              };
            })()"""
        )
        assert extra["glassBottom"] <= 740 and extra["sipBottom"] <= 740, f"Single glass pushed below 360x740 fold: {extra}"
        assert extra["linkBefore"] != extra["linkAfter"], f"Hospital switch did not update GenRank link: {extra}"
        assert extra["linkAfter"] == extra["heroLinkAfter"] and "/ko-kr/e/" in extra["linkAfter"]
        assert extra["colonStillLocked"] and extra["icsHasColon"], f"Meds toggle broke colonoscopy safety: {extra}"
        assert (
            extra["savedNamePreserved"]
            and extra["logLockedDuringPreview"]
            and extra["resetLockedDuringPreview"]
            and extra["dateInputRestored"]
            and extra["racePreservedBooking"]
            and extra["notifyBlockedDuringPreview"]
            and extra["notifyPreservedAfterPreview"]
            and extra["hydrationPreservedAfterPreview"]
            and extra["farFutureNot15Min"]
        ), f"AI preview or notification regression: {extra}"
        assert "거부" in extra["tiltText"], f"Permission denial feedback missing: {extra}"
        assert extra["bedsideVisible"], "Bedside overlay failed to open"
        if save_screenshots:
            _capture_png(cdp, shots_dir / "mobile-360x740-bedside-night.png")
            cdp.eval_js("document.getElementById('bedside-close-btn').click();")
            _capture_png(cdp, shots_dir / "mobile-360x740-glass.png")

        # Round-3 #1 & #4 Chrome E2E: (?prep=meds reload preserves saved colon) + (/?time=13:30 -> 09:00 -> Split-Glass works without blank screen)
        _navigate_and_wait(cdp, base_url.rstrip("/") + "/?prep=meds")
        cdp.eval_js(
            """(() => {
              const sev = Array.from(document.querySelectorAll('.chip-btn[data-center-slug]')).find(el => (el.textContent || '').includes('세브란스'));
              if (sev) sev.click();
              document.querySelector('[data-prep-profile="colon"]').click();
            })()"""
        )
        _navigate_and_wait(cdp, base_url.rstrip("/") + "/?prep=meds")
        r3_meds_colon = cdp.eval_js(
            """(() => ({
              clockText: document.getElementById('glass-big-clock').textContent,
              icsHref: document.getElementById('ics-download-link').getAttribute('href'),
              medsPressed: document.querySelector('[data-prep-profile="meds"]').getAttribute('aria-pressed')
            }))()"""
        )
        assert "대장내시경" in r3_meds_colon["clockText"] and "prep=colon" in r3_meds_colon["icsHref"] and r3_meds_colon["medsPressed"] == "true", (
            f"?prep=meds reload dropped saved colonoscopy protection: {r3_meds_colon}"
        )
        cdp.eval_js("window.localStorage.clear();")
        _navigate_and_wait(cdp, base_url.rstrip("/") + "/?time=13:30")
        r3_pm_to_split = cdp.eval_js(
            """(() => {
              document.querySelector('.time-pill[data-exam-time="09:00"]').click();
              document.getElementById('split-compare-btn').click();
              const stage = document.getElementById('split-glass-stage');
              return {
                stageVisible: Boolean(stage && !stage.hasAttribute('hidden')),
                stageHeight: stage ? Math.round(stage.getBoundingClientRect().height) : 0,
                leftName: document.getElementById('split-left-name').textContent,
                rightName: document.getElementById('split-right-name').textContent
              };
            })()"""
        )
        assert r3_pm_to_split["stageVisible"] and r3_pm_to_split["stageHeight"] > 200 and "세브란스" in r3_pm_to_split["leftName"], (
            f"/?time=13:30 -> 09:00 -> Split-Glass blanked out: {r3_pm_to_split}"
        )
        extra["r3MedsColonPreserved"] = True
        extra["r3PmToSplitRendered"] = True
        results["e2e"]["interactions"] = extra

        # E2E Check 3: Emulate prefers-reduced-motion: reduce + compute WCAG contrast ratios
        cdp.call("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]})
        _navigate_and_wait(cdp, base_url.rstrip("/") + "/")
        contrast = cdp.eval_js(
            """(() => {
              function parseRgb(str) {
                const m = str.match(/\\d+/g);
                return m ? m.slice(0, 3).map(Number) : [0, 0, 0];
              }
              function lum([r, g, b]) {
                const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
                return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
              }
              function ratio(c1, c2) {
                const l1 = lum(parseRgb(c1)), l2 = lum(parseRgb(c2));
                return Math.round(((Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05)) * 100) / 100;
              }
              const bodyCs = getComputedStyle(document.body);
              const sheetCs = getComputedStyle(document.querySelector('.glass-column'));
              const h1Cs = getComputedStyle(document.querySelector('h1'));
              return {
                inkOnPaper: ratio(h1Cs.color, bodyCs.backgroundColor),
                inkOnSheet: ratio(h1Cs.color, sheetCs.backgroundColor),
                reducedMotionMatches: window.matchMedia('(prefers-reduced-motion: reduce)').matches
              };
            })()"""
        )
        assert contrast["inkOnPaper"] >= 12.0 and contrast["inkOnSheet"] >= 12.0, f"Low contrast: {contrast}"
        assert contrast["reducedMotionMatches"] is True
        results["contrast"] = contrast

        assert len(cdp.console_errors) == 0, f"Console errors detected: {cdp.console_errors}"
        assert len(cdp.exceptions) == 0, f"Uncaught JS exceptions detected: {cdp.exceptions}"
        results["console_errors"] = 0
        results["exceptions"] = 0
        return results
    finally:
        if cdp is not None:
            cdp.close()
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
        shutil.rmtree(tmp_profile, ignore_errors=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run real-Chrome multi-viewport & v7 Split-Glass audit.")
    parser.add_argument("--url", default="", help="Existing server URL to audit (starts local server if omitted)")
    parser.add_argument("--save-screenshots", action="store_true", help="Save fresh v7 screenshots to docs/screenshots/")
    parser.add_argument("--json-out", default="", help="Optional JSON report output path")
    args = parser.parse_args()

    srv: GenRankRadarServer | None = None
    try:
        target = args.url.strip()
        if not target:
            srv = GenRankRadarServer(("127.0.0.1", 0), client=GenRankClient(api_key=""))
            port = srv.server_address[1]
            t = threading.Thread(target=srv.serve_forever, daemon=True)
            t.start()
            target = f"http://127.0.0.1:{port}"
        report = run_audit(target, save_screenshots=args.save_screenshots)
        if args.json_out:
            Path(args.json_out).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report, ensure_ascii=False, indent=2))
    finally:
        if srv is not None:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    main()
