"""
desktop_app.py - High-Performance 3D Spatial & Tactile Desktop Controller
for FPT Polytechnic Udemy Business Automation Suite v3.2.

Architecture:
- Frontend: Three.js 60FPS WebGL Orbital Core + CSS3D Tilt Cards via Microsoft Edge WebView2 (pywebview).
- Bridge: Thread-safe pywebview js_api bridge.
- Worker: Single persistent Playwright worker thread processing queue commands (Launch, Start, Pause, Stop).
- Zero public state variables on js_api class (all state attributes prefixed with '_').
"""

import os
import sys
import json
import queue
import logging
import datetime
import threading
from typing import Optional, Dict, Any

import webview
from core.bot import UdemyBot

logger = logging.getLogger("DesktopApp")


class DesktopAPI:
    """
    pywebview js_api Bridge.
    CRITICAL RULE: All internal state attributes MUST start with an underscore ('_').
    Only callable API methods may be public.
    """

    def __init__(self):
        self._window: Optional[webview.Window] = None
        self._bot: Optional[UdemyBot] = None
        self._cmd_queue: queue.Queue = queue.Queue()
        self._is_running: bool = False
        self._is_paused: bool = False
        self._active_target_url: str = "https://fpl.udemy.com/learning-paths/12423213/"

        # Start the dedicated single worker thread where Playwright lives exclusively
        self._worker_thread = threading.Thread(target=self._worker_loop, daemon=True)
        self._worker_thread.start()

    def _set_window(self, window: webview.Window):
        """Set the pywebview Window reference."""
        self._window = window

    def _eval_js(self, script: str):
        """Safely evaluate JavaScript in the UI."""
        if not self._window:
            return
        try:
            self._window.evaluate_js(script)
        except Exception as e:
            logger.debug(f"evaluate_js error: {e}")

    def _get_or_create_bot(self) -> UdemyBot:
        """Create bot instance with callbacks wired to the UI, strictly in worker thread."""
        if not self._bot:
            self._bot = UdemyBot(
                user_data_dir="./user_data_dir",
                seek_percentage=0.99,
                article_dwell_seconds=1,
                playback_rate=4.0,
                quiz_auto_solve=True,
                on_log=self._on_bot_log,
                on_status_change=self._on_bot_status_change,
                on_progress_update=self._on_bot_progress_update,
            )
        return self._bot

    def _on_bot_log(self, message: str, level: str = "info"):
        msg_json = json.dumps(message)
        lvl_json = json.dumps(level.upper())
        self._eval_js(f"window.logToTerminal('BOT', {lvl_json}, {msg_json})")

    def _on_bot_status_change(self, status: str):
        status_json = json.dumps(status)
        self._eval_js(f"window.updateStatus({status_json})")

    def _on_bot_progress_update(self, data: Dict[str, Any]):
        try:
            data_json = json.dumps(data)
            self._eval_js(f"window.updateProgress({data_json})")
        except Exception:
            pass

    def _worker_loop(self):
        """
        Runs continuously in a single thread. All Playwright interactions
        (launch, navigation, scraping, clicking) execute exclusively here.
        This prevents cross-thread errors in Playwright.
        """
        while True:
            try:
                cmd, payload = self._cmd_queue.get()
                if cmd == "LAUNCH":
                    target_url = payload or "https://fpl.udemy.com/"
                    self._eval_js("window.logToTerminal('BROWSER', 'INFO', 'Initializing Chrome/Edge with persistent profile...')")
                    bot = self._get_or_create_bot()
                    bot.launch_browser(target_url)
                    self._eval_js("window.onBrowserOnline()")

                elif cmd == "START":
                    target_lp_url = payload or self._active_target_url
                    self._is_running = True
                    self._is_paused = False
                    self._eval_js("window.setEngineState(true, false)")
                    self._eval_js("window.updateStatus('Đang thực thi lộ trình...')")
                    self._eval_js("window.logToTerminal('PIPELINE', 'INFO', 'Starting Udemy automation pipeline...')")

                    bot = self._get_or_create_bot()
                    bot.run_automation_loop(target_url=target_lp_url)

                    self._is_running = False
                    self._is_paused = False
                    self._eval_js("window.setEngineState(false, false)")
                    self._eval_js("window.updateStatus('Hoàn thành lộ trình')")
                    self._eval_js("window.logToTerminal('PIPELINE', 'SUCCESS', 'Pipeline execution finished successfully.')")

                elif cmd == "QUIT":
                    if self._bot:
                        self._bot.stop()
                        self._bot.close()
                    break

            except Exception as e:
                self._is_running = False
                self._is_paused = False
                err_msg = json.dumps(str(e))
                self._eval_js(f"window.logToTerminal('ERROR', 'ERROR', {err_msg})")
                self._eval_js("window.setEngineState(false, false)")
                self._eval_js("window.updateStatus('Lỗi thực thi')")

    # =========================================================================
    # PUBLIC API METHODS (ACCESSIBLE FROM JAVASCRIPT VIA window.pywebview.api)
    # ZERO non-callable state variables must be exposed!
    # =========================================================================
    def ping(self) -> Dict[str, Any]:
        """Handshake ping from UI to confirm bridge is alive."""
        return {
            "status": "ok",
            "message": "Pong from Spatial Python Core v3.2",
            "timestamp": datetime.datetime.now().isoformat()
        }

    def launch_browser(self, target_url: str = "") -> Dict[str, Any]:
        """Dispatched when user clicks '1. LAUNCH B-BROWSER'."""
        url = target_url.strip() or "https://fpl.udemy.com/"
        self._cmd_queue.put(("LAUNCH", url))
        return {"ok": True, "action": "LAUNCH", "url": url}

    def start_pipeline(self, target_lp_url: str = "") -> Dict[str, Any]:
        """Dispatched when user clicks '2. EXECUTE PIPELINE'."""
        url = target_lp_url.strip() or "https://fpl.udemy.com/learning-paths/12423213/"
        self._active_target_url = url

        bot = self._get_or_create_bot()
        if bot.is_running:
            if not bot.pause_event.is_set():
                bot.resume()
                self._is_paused = False
                self._eval_js("window.onPauseToggled(false)")
            return {"ok": True, "action": "RESUME", "url": url}

        self._cmd_queue.put(("START", url))
        return {"ok": True, "action": "START", "url": url}

    def pause_pipeline(self) -> Dict[str, Any]:
        """Dispatched when user clicks 'PAUSE ENGINE'."""
        bot = self._get_or_create_bot()
        if self._is_running:
            if bot.pause_event.is_set():
                bot.pause()
                self._is_paused = True
                self._eval_js("window.logToTerminal('OPERATOR', 'PAUSED', 'Automation loop paused.')")
            else:
                bot.resume()
                self._is_paused = False
                self._eval_js("window.logToTerminal('OPERATOR', 'RESUMED', 'Automation loop resumed.')")
        return {"ok": True, "paused": self._is_paused}

    def halt_pipeline(self) -> Dict[str, Any]:
        """Dispatched when user clicks 'HALT EXECUTION'."""
        bot = self._get_or_create_bot()
        bot.stop()
        self._is_running = False
        self._is_paused = False
        return {"ok": True, "action": "HALT"}

    def get_clipboard(self) -> Dict[str, Any]:
        """Read system clipboard text for the PASTE button."""
        text = ""
        try:
            import pyperclip
            text = pyperclip.paste()
        except Exception:
            try:
                import tkinter as tk
                root = tk.Tk()
                root.withdraw()
                text = root.clipboard_get()
                root.destroy()
            except Exception:
                pass
        return {"ok": True, "text": text.strip() if text else ""}


def run_spatial_app():
    """Launch the pywebview Spatial 3D Desktop Application."""
    api = DesktopAPI()
    if getattr(sys, 'frozen', False):
        # In PyInstaller bundle, look in _MEIPASS or next to exe
        meipass = getattr(sys, '_MEIPASS', None)
        if meipass and os.path.exists(os.path.join(meipass, "ui", "index.html")):
            html_path = os.path.join(meipass, "ui", "index.html")
        else:
            exe_dir = os.path.dirname(sys.executable)
            html_path = os.path.join(exe_dir, "ui", "index.html")
    else:
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        html_path = os.path.join(project_root, "ui", "index.html")

    window = webview.create_window(
        title="FPT Polytechnic Udemy Business // Spatial Controller v3.2",
        url=html_path,
        js_api=api,
        width=1160,
        height=840,
        min_size=(960, 700),
        background_color="#08090C",
        text_select=True,
    )

    api._set_window(window)

    def on_closing():
        api._cmd_queue.put(("QUIT", None))

    window.events.closing += on_closing
    webview.start(debug=False)
    return 0


if __name__ == "__main__":
    sys.exit(run_spatial_app())
