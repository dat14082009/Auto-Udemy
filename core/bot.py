"""
core/bot.py - Core Playwright Automation Engine for FPT Polytechnic Udemy Business.
Handles anti-detection persistent context, learning path traversal, section/lecture processing,
video fast-forwarding, article dwell, quiz answering, and return navigation.
"""

import os
import re
import time
import shutil
import logging
import threading
from typing import Optional, Callable, Dict, Any, List
from playwright.sync_api import sync_playwright, Playwright, BrowserContext, Page, Locator, TimeoutError as PlaywrightTimeoutError

from core import selectors as sel

logger = logging.getLogger("UdemyBot")


class UdemyBot:
    def __init__(
        self,
        user_data_dir: str = "./user_data_dir",
        seek_percentage: float = 0.99,
        article_dwell_seconds: int = 1,
        playback_rate: float = 4.0,
        quiz_auto_solve: bool = True,
        on_log: Optional[Callable[[str, str], None]] = None,
        on_status_change: Optional[Callable[[str], None]] = None,
        on_progress_update: Optional[Callable[[Dict[str, Any]], None]] = None,
    ):
        self.user_data_dir = os.path.abspath(user_data_dir)
        self.seek_percentage = seek_percentage
        self.article_dwell_seconds = article_dwell_seconds
        self.playback_rate = playback_rate
        self.quiz_auto_solve = quiz_auto_solve

        # Callbacks
        self.on_log = on_log or (lambda msg, lvl: print(f"[{lvl.upper()}] {msg}"))
        self.on_status_change = on_status_change or (lambda s: None)
        self.on_progress_update = on_progress_update or (lambda p: None)

        # Threading / Control Events
        self.stop_event = threading.Event()
        self.pause_event = threading.Event()
        self.pause_event.set()  # Start in unpaused state

        # State tracking
        self.is_running = False
        self.learning_path_url: Optional[str] = None
        self.current_course_title = ""
        self.current_section_title = ""
        self.current_lecture_title = ""

        # Playwright handles
        self.playwright: Optional[Playwright] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None

    def log(self, message: str, level: str = "info"):
        """Emit a log message to callback and standard logger."""
        logger.log(getattr(logging, level.upper(), logging.INFO), message)
        self.on_log(message, level)

    def set_status(self, status: str):
        """Update current status string."""
        self.on_status_change(status)

    def update_progress(self, **kwargs):
        """Send progress stats to callback."""
        self.on_progress_update(kwargs)

    # =========================================================================
    # BROWSER LIFECYCLE & PERSISTENT CONTEXT
    # =========================================================================
    def detect_browser_channel(self) -> Optional[str]:
        """Detect installed Chrome or Edge channel for Google OAuth compatibility."""
        # 1. Chrome check
        chrome_paths = [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        ]
        if shutil.which("chrome") or any(os.path.exists(p) for p in chrome_paths):
            return "chrome"

        # 2. Edge check
        edge_paths = [
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        ]
        if shutil.which("msedge") or any(os.path.exists(p) for p in edge_paths):
            return "msedge"

        return None

    def launch_browser(self, target_url: str = "https://fpl.udemy.com/") -> Page:
        """Launch persistent browser context with anti-detection flags."""
        os.makedirs(self.user_data_dir, exist_ok=True)
        channel = self.detect_browser_channel()
        self.log(f"Khởi động trình duyệt (Profile: {self.user_data_dir}, Channel: {channel or 'Chromium default'})...")

        if not self.playwright:
            self.playwright = sync_playwright().start()

        launch_args = [
            "--disable-blink-features=AutomationControlled",
            "--start-maximized",
            "--no-default-browser-check",
            "--no-first-run",
            "--disable-infobars",
            "--autoplay-policy=no-user-gesture-required",
        ]

        launch_kwargs = {
            "user_data_dir": self.user_data_dir,
            "headless": False,
            "args": launch_args,
            "ignore_default_args": ["--enable-automation", "--disable-component-update"],
            "no_viewport": True,
        }
        if channel:
            launch_kwargs["channel"] = channel

        self.context = self.playwright.chromium.launch_persistent_context(**launch_kwargs)

        # Anti-detection stealth init script (without breaking DRM / Widevine plugins)
        self.context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {
                get: () => undefined
            });
            if (!window.chrome) {
                window.chrome = {};
            }
            if (!window.chrome.runtime) {
                window.chrome.runtime = {};
            }
        """)

        # Get or create active page
        pages = self.context.pages
        self.page = pages[0] if pages else self.context.new_page()

        # Check if already on target URL, otherwise navigate
        current_url = self.page.url
        if not current_url.startswith("https://fpl.udemy.com"):
            self.log(f"Đang mở trang: {target_url}")
            try:
                self.page.goto(target_url, wait_until="domcontentloaded", timeout=60000)
            except Exception as e:
                self.log(f"Lưu ý điều hướng: {e}", "warning")

        self.set_status("Trình duyệt đã mở. Vui lòng đăng nhập nếu chưa đăng nhập.")
        return self.page

    def close(self):
        """Cleanly close context and playwright."""
        try:
            if self.context:
                self.context.close()
                self.context = None
            if self.playwright:
                self.playwright.stop()
                self.playwright = None
            self.log("Đã đóng trình duyệt.")
        except Exception as e:
            logger.debug(f"Error during close: {e}")

    # =========================================================================
    # FLOW CONTROL & PAUSE / STOP
    # =========================================================================
    def pause(self):
        """Pause automation loop (thread-safe, callable from UI thread)."""
        self.pause_event.clear()
        self.log("⏸️ Automation đã tạm dừng.", "warning")
        self.set_status("Tạm dừng")

    def resume(self):
        """Resume automation loop (thread-safe, callable from UI thread)."""
        self.pause_event.set()
        self.log("▶️ Automation tiếp tục hoạt động.", "info")
        self.set_status("Đang chạy")

    def stop(self):
        """Signal automation to stop immediately (thread-safe, callable from UI thread)."""
        self.stop_event.set()
        self.pause_event.set()  # Unblock if paused
        self.is_running = False
        self.log("⏹️ Automation đã nhận lệnh dừng.", "warning")
        self.set_status("Đã dừng")

    def check_flow_control(self):
        """Check if stopped or paused. Raises InterruptedError if stopped. Runs strictly in worker thread."""
        if self.stop_event.is_set():
            raise InterruptedError("Automation stopped by user.")
        if not self.pause_event.is_set():
            self._update_in_page_hud_status("Đang tạm dừng...")
            while not self.pause_event.is_set():
                if self.stop_event.is_set():
                    raise InterruptedError("Automation stopped by user.")
                time.sleep(0.2)
            self._update_in_page_hud_status("Đang chạy...")

    def sleep_with_check(self, seconds: float, step: float = 0.2):
        """Sleep incrementally while continuously checking pause/stop events every step seconds."""
        elapsed = 0.0
        while elapsed < seconds:
            self.check_flow_control()
            time.sleep(min(step, seconds - elapsed))
            elapsed += step

    # =========================================================================
    # IN-PAGE HUD OVERLAY
    # =========================================================================
    def inject_in_page_hud(self):
        """Inject floating DOM HUD on the active Udemy page for live feedback."""
        if not self.page:
            return
        try:
            self.page.evaluate("""
                () => {
                    if (document.getElementById('fpl-udemy-hud')) return;
                    const hud = document.createElement('div');
                    hud.id = 'fpl-udemy-hud';
                    hud.style.position = 'fixed';
                    hud.style.bottom = '20px';
                    hud.style.right = '20px';
                    hud.style.zIndex = '999999';
                    hud.style.backgroundColor = '#1c1d1f';
                    hud.style.color = '#ffffff';
                    hud.style.padding = '12px 16px';
                    hud.style.borderRadius = '8px';
                    hud.style.boxShadow = '0 4px 16px rgba(0,0,0,0.4)';
                    hud.style.fontFamily = 'sans-serif';
                    hud.style.fontSize = '13px';
                    hud.style.minWidth = '240px';
                    hud.style.border = '1px solid #a435f0';
                    hud.innerHTML = `
                        <div style="font-weight:bold; color:#d1a8ff; margin-bottom:6px; display:flex; justify-content:space-between;">
                            <span>⚡ FPL Udemy Automation</span>
                            <span id="fpl-hud-status" style="font-size:11px; background:#a435f0; padding:2px 6px; border-radius:4px;">Đang chạy</span>
                        </div>
                        <div id="fpl-hud-course" style="color:#e0e0e0; font-size:12px; margin-bottom:4px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; max-width:260px;">Khóa học: Đang quét...</div>
                        <div id="fpl-hud-lecture" style="color:#b0b0b0; font-size:11px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; max-width:260px;">Bài học: -</div>
                    `;
                    document.body.appendChild(hud);
                }
            """)
        except Exception as e:
            logger.debug(f"Failed to inject in-page HUD: {e}")

    def _update_in_page_hud_status(self, status: str, course: Optional[str] = None, lecture: Optional[str] = None):
        """Update text in the floating HUD."""
        if not self.page:
            return
        try:
            self.page.evaluate("""
                ({ status, course, lecture }) => {
                    const statusEl = document.getElementById('fpl-hud-status');
                    if (statusEl && status) statusEl.textContent = status;
                    const courseEl = document.getElementById('fpl-hud-course');
                    if (courseEl && course) courseEl.textContent = 'Khóa học: ' + course;
                    const lectureEl = document.getElementById('fpl-hud-lecture');
                    if (lectureEl && lecture) lectureEl.textContent = 'Bài: ' + lecture;
                }
            """, {"status": status, "course": course, "lecture": lecture})
        except Exception:
            pass

    # =========================================================================
    # POPUP & MODAL AUTO-DISMISS
    # =========================================================================
    def dismiss_popups(self):
        """Auto-close any blocking modals like 'Lên lịch thời gian học', rating prompts, or video errors."""
        if not self.page:
            return
        for sel_query in sel.MODAL_DISMISS_BUTTONS:
            try:
                btns = self.page.locator(sel_query)
                count = btns.count()
                for i in range(count):
                    btn = btns.nth(i)
                    if btn.is_visible():
                        self.log("Tự động đóng popup/modal quảng cáo/nhắc nhở...", "debug")
                        btn.click(timeout=1000)
                        self.page.wait_for_timeout(300)
            except Exception:
                continue

        # Check for Video error / protected video modal specifically
        try:
            err_box = self.page.locator('div:has-text("Lỗi video"), div:has-text("Video error")').first
            if err_box.count() > 0 and err_box.is_visible():
                self.log("Phát hiện hộp thoại 'Lỗi video', tự động đóng...", "warning")
                for btn_txt in ['button:has-text("Đóng")', 'button:has-text("Thử lại")', 'button:has-text("Close")', 'button:has-text("Retry")']:
                    b = err_box.locator(btn_txt).first
                    if b.count() > 0 and b.is_visible():
                        b.click(timeout=1000)
                        self.page.wait_for_timeout(400)
                        break
        except Exception:
            pass

    # =========================================================================
    # FIND HELPER WITH MULTI-FALLBACK
    # =========================================================================
    def find_first_visible(self, selector_list: List[str], parent: Optional[Locator] = None, timeout: int = 2000) -> Optional[Locator]:
        """Iterate through a prioritized list of selectors and return the first visible Locator."""
        root = parent if parent is not None else self.page
        if not root:
            return None
        for s in selector_list:
            try:
                loc = root.locator(s).first
                if loc.is_visible(timeout=timeout):
                    return loc
            except Exception:
                continue
        return None

    # =========================================================================
    # TAB & PAGE SYNC HELPER (MULTI-TAB / ACTIVE WINDOW RESOLUTION)
    # =========================================================================
    def _safe_page_url(self, page: Page) -> str:
        """
        Read the current URL of a page using ONLY the Playwright property
        (which mirrors the browser address bar), never page.evaluate().
        This avoids failures on pages where JS execution is blocked/stalled.
        """
        try:
            if page.is_closed():
                return ""
            return page.url or ""
        except Exception:
            return ""

    def get_current_url(self) -> str:
        """Get the real-time URL of self.page from the browser address bar."""
        if not self.page:
            return ""
        return self._safe_page_url(self.page)

    def sync_active_page(self) -> Optional[Page]:
        """
        Scan all open tabs in persistent context and bind self.page
        to the most relevant Udemy learning tab.
        Uses ONLY page.url (Playwright property = browser address bar).
        Never uses page.evaluate() to avoid silent failures on SPA pages.
        """
        if not self.context:
            return None

        try:
            pages = self.context.pages
        except Exception:
            return self.page

        if not pages:
            return self.page

        valid_pages = []
        for p in pages:
            try:
                if not p.is_closed():
                    valid_pages.append(p)
            except Exception:
                continue

        if not valid_pages:
            return self.page

        # Log all tabs for debugging (only once every 10 calls to avoid spam)
        if not hasattr(self, '_sync_call_count'):
            self._sync_call_count = 0
        self._sync_call_count += 1

        if self._sync_call_count % 10 == 1:
            for i, p in enumerate(valid_pages):
                url = self._safe_page_url(p)
                self.log(f"[Tab Scan] Tab {i}: {url}", "debug")

        # Priority 1: Tab with /learning-paths/ or /learn/ or /course/ in URL
        # Check newest tabs first (reversed order)
        for p in reversed(valid_pages):
            url = self._safe_page_url(p)
            if "/learning-paths/" in url or "/learn/" in url:
                if self.page != p:
                    self.page = p
                    self.log(f"🎯 Đã nhận diện tab học tập: {url}", "info")
                    try:
                        p.bring_to_front()
                    except Exception:
                        pass
                return self.page

        # Priority 2: Tab with /course/ in URL
        for p in reversed(valid_pages):
            url = self._safe_page_url(p)
            if "/course/" in url:
                if self.page != p:
                    self.page = p
                    self.log(f"🎯 Đã nhận diện tab khóa học: {url}", "info")
                return self.page

        # Priority 3: Any tab on fpl.udemy.com
        for p in reversed(valid_pages):
            url = self._safe_page_url(p)
            if "fpl.udemy.com" in url:
                if self.page != p:
                    self.page = p
                return self.page

        # Priority 4: Keep current page if still valid, else use last
        if self.page in valid_pages:
            return self.page

        self.page = valid_pages[-1]
        return self.page

    # =========================================================================
    # PHASE 1 & 2: LEARNING PATH DETECTION & TRAVERSAL
    # =========================================================================
    def _classify_current_page(self) -> str:
        """
        Classify where we are based on the browser address bar AND visible screen DOM.
        Returns: 'learning_path', 'course_player', 'udemy_other', or 'unknown'.
        """
        self.sync_active_page()
        url = self.get_current_url().lower()

        if "/learning-paths/" in url:
            return "learning_path"
        if "/learn/" in url or ("/course/" in url and "/learn" in url):
            return "course_player"
        if "/course/" in url:
            return "course_player"

        # Also check visible page DOM elements directly from the screen
        if self.page and not self.page.is_closed():
            try:
                # Check for Learning Path elements on screen
                has_lp_dom = self.page.locator(
                    '[data-purpose="path-step-container"], .path-step-container, [data-purpose="learning-path-progress"], div:has(> a[href*="/course/"])'
                ).count() > 0
                if has_lp_dom:
                    return "learning_path"

                # Check for Course Player elements on screen
                has_player_dom = self.page.locator(
                    '[data-purpose="course-curriculum"], [data-purpose="section-panel"], video'
                ).count() > 0
                if has_player_dom:
                    return "course_player"
            except Exception:
                pass

        if "fpl.udemy.com" in url:
            return "udemy_other"
        return "unknown"

    def is_learning_path_page(self) -> bool:
        """Check if current page is a Learning Path page."""
        return self._classify_current_page() == "learning_path"

    def is_course_player_page(self) -> bool:
        """Check if current page is a Course Player page."""
        return self._classify_current_page() == "course_player"

    def check_learning_path_progress(self) -> float:
        """Parse Learning Path progress bar or ratio. Returns percentage (0.0 to 100.0)."""
        if not self.page:
            return 0.0

        # Try evaluating progress text in page (e.g. "28.57% hoàn thành" or "2/7")
        try:
            progress_data = self.page.evaluate("""
                () => {
                    const text = document.body.innerText || '';
                    // 1. Look for percentage e.g. "28.57% hoàn thành" or "100% hoàn thành"
                    const pctMatch = text.match(/(\\d+(?:\\.\\d+)?)\\s*%\\s*hoàn thành/i) || text.match(/(\\d+(?:\\.\\d+)?)\\s*%\\s*complete/i);
                    if (pctMatch) return { pct: parseFloat(pctMatch[1]) };

                    // 2. Look for ratio e.g. "2/7" near "Tiến độ"
                    const ratioMatch = text.match(/(\\d+)\\s*\\/\\s*(\\d+)/);
                    if (ratioMatch) {
                        const done = parseInt(ratioMatch[1]);
                        const total = parseInt(ratioMatch[2]);
                        if (total > 0) return { pct: (done / total) * 100 };
                    }
                    return null;
                }
            """)
            if progress_data and "pct" in progress_data:
                return float(progress_data["pct"])
        except Exception as e:
            logger.debug(f"Error checking learning path progress: {e}")

        return 0.0

    def open_first_uncompleted_course(self) -> Dict[str, Any]:
        """
        Scan all course cards on the Learning Path vertical timeline.
        Strictly excludes footer, header, navigation, and cookie banners (e.g. 'Tùy chọn cookie').
        Identify the first uncompleted course:
        - Completed courses: have the PURPLE CHECKMARK (✓ in #a435f0).
        - Uncompleted courses: have an EMPTY CIRCLE (○) on the timeline.
        Scroll into view and click the first uncompleted course to open the Course Player.
        Returns dict: { 'found': bool, 'title': str, 'slug': str, 'href': str, 'index': int, 'totalCourses': int, 'completedCount': int, 'allCompleted': bool }
        """
        if not self.page:
            return {"found": False, "reason": "no_page"}

        self.dismiss_popups()

        try:
            res = self.page.evaluate("""
                () => {
                    function isPurpleColor(str) {
                        if (!str) return false;
                        const s = str.toLowerCase();
                        if (s.includes('#a435f0') || s.includes('#5624d0') || s.includes('#6d28d9') || 
                            s.includes('#7c3aed') || s.includes('#8710d8') || s.includes('#9333ea') || 
                            s.includes('#c026d3') || s.includes('164, 53, 240') || s.includes('86, 36, 208')) {
                            return true;
                        }
                        const m = s.match(/rgba?\\((\\d+),\\s*(\\d+),\\s*(\\d+)/);
                        if (m) {
                            const r = parseInt(m[1]), g = parseInt(m[2]), b = parseInt(m[3]);
                            if (b >= 130 && r >= 50 && b > g + 40 && r > g) return true;
                        }
                        return false;
                    }

                    // Elements and areas to strictly EXCLUDE (footer, header, nav, cookie overlays)
                    const excludeContainers = Array.from(document.querySelectorAll(
                        'footer, header, nav, aside, [id*="onetrust"], [class*="onetrust"], ' +
                        '[id*="cookie"], [class*="cookie"], [role="banner"], [role="navigation"], ' +
                        '.ud-footer, [data-purpose="footer"]'
                    ));

                    function isInsideExcluded(el) {
                        return excludeContainers.some(ex => ex.contains(el));
                    }

                    const blacklistedWords = [
                        'cookie', 'tùy chọn', 'điều khoản', 'quyền riêng tư', 'trợ giúp', 'hỗ trợ',
                        'khả năng tiếp cận', 'chính sách', 'khám phá', 'lộ trình', 'tiến độ', 'giảng dạy',
                        'học tập', 'đăng ký', 'đăng nhập', 'đăng xuất', 'chuỗi mới', 'kỹ năng',
                        'hoàn thành nốt', 'terms', 'privacy', 'help', 'accessibility', 'settings'
                    ];

                    function isInvalidTitle(text) {
                        if (!text || text.length < 5) return true;
                        const lower = text.toLowerCase();
                        return blacklistedWords.some(w => lower.includes(w));
                    }

                    const courseItems = [];
                    const seenRows = new Set();
                    const seenTitles = new Set();

                    // Step 1: Collect candidates by headings h3 / h4 (excluding footer/nav/cookie)
                    const headings = Array.from(document.querySelectorAll('h3, h4'))
                        .filter(h => !isInsideExcluded(h));

                    for (const h of headings) {
                        const title = (h.innerText || '').trim().split('\\n')[0].trim();
                        if (isInvalidTitle(title)) continue;

                        const row = h.closest(
                            '[data-purpose="path-step-container"], [data-purpose*="course-card"], .path-step-container, ' +
                            'div[class*="learning-path-curriculum-item"], div[class*="step-card"], div[class*="timeline-item"], ' +
                            'div[class*="timeline-step"], div[class*="path-step"], li'
                        ) || h.parentElement.parentElement || h.parentElement;

                        if (isInsideExcluded(row)) continue;

                        if (!seenRows.has(row) && !seenTitles.has(title)) {
                            seenRows.add(row);
                            seenTitles.add(title);
                            const link = row.querySelector('a[href*="/course/"], a[href*="/learn/"], a') || h.querySelector('a') || h;
                            const href = (link && link.getAttribute ? link.getAttribute('href') : '') || '';
                            const slugMatch = href.match(/\\/course\\/([^\\/\\?#]+)/i) || href.match(/\\/learn\\/([^\\/\\?#]+)/i);
                            const slug = slugMatch ? slugMatch[1] : title;
                            courseItems.push({ title, slug, href, row, link });
                        }
                    }

                    // Step 2: Also add any course links with /course/ or /learn/ not yet covered
                    const links = Array.from(document.querySelectorAll('a[href*="/course/"], a[href*="/learn/"]'))
                        .filter(l => !isInsideExcluded(l));

                    for (const link of links) {
                        const href = link.getAttribute('href') || '';
                        const slugMatch = href.match(/\\/course\\/([^\\/\\?#]+)/i) || href.match(/\\/learn\\/([^\\/\\?#]+)/i);
                        const slug = slugMatch ? slugMatch[1] : href;
                        if (!slug || slug.length < 2) continue;

                        const row = link.closest(
                            '[data-purpose="path-step-container"], [data-purpose*="course-card"], .path-step-container, ' +
                            'div[class*="learning-path-curriculum-item"], div[class*="step-card"], div[class*="timeline-item"], ' +
                            'div[class*="timeline-step"], div[class*="path-step"], li'
                        ) || link.parentElement.parentElement || link;

                        if (isInsideExcluded(row)) continue;

                        const titleEl = row.querySelector('h3, h4, [data-purpose*="title"]') || link;
                        let title = (titleEl ? titleEl.innerText : '').trim().split('\\n')[0].trim();
                        if (!title || title.length < 3) title = (link.innerText || '').trim().split('\\n')[0].trim();
                        if (!title || title.length < 3) title = slug;

                        if (isInvalidTitle(title)) continue;

                        if (!seenRows.has(row) && !seenTitles.has(title)) {
                            seenRows.add(row);
                            seenTitles.add(title);
                            courseItems.push({ title, slug, href, row, link });
                        }
                    }

                    // Sort items strictly top-to-bottom
                    courseItems.sort((a, b) => a.row.getBoundingClientRect().top - b.row.getBoundingClientRect().top);

                    if (courseItems.length === 0) {
                        return { found: false, totalCourses: 0, reason: "no_courses_found" };
                    }

                    // Check completion: PURPLE CHECKMARK vs EMPTY CIRCLE
                    function isItemCompleted(item) {
                        const row = item.row;

                        if (row.querySelector('[data-purpose="completed-icon"], [data-purpose*="badge-completed"], [data-purpose*="check-circle"]')) {
                            return true;
                        }
                        if (row.querySelectorAll('[class*="completed"]:not([class*="uncompleted"])').length > 0) {
                            return true;
                        }

                        const ariaEls = row.querySelectorAll('[aria-label]');
                        for (const el of ariaEls) {
                            const label = (el.getAttribute('aria-label') || '').toLowerCase();
                            if ((label.includes('đã hoàn thành') || label === 'hoàn thành' || label.includes('completed')) &&
                                !label.includes('chưa') && !label.includes('not') && !label.includes('tiến độ') && !label.includes('lộ trình')) {
                                return true;
                            }
                        }

                        const svgs = Array.from(row.querySelectorAll('svg'));
                        for (const svg of svgs) {
                            const fill = (svg.getAttribute('fill') || '').toLowerCase();
                            const stroke = (svg.getAttribute('stroke') || '').toLowerCase();
                            const style = (svg.getAttribute('style') || '').toLowerCase();
                            const svgClass = (svg.getAttribute('class') || '').toLowerCase();
                            const html = svg.innerHTML || '';
                            const comp = window.getComputedStyle(svg);

                            const hasCheckShape = html.includes('polyline') || svgClass.includes('check') || (html.includes('d="M') && !html.includes('circle'));
                            const isPurple = isPurpleColor(fill) || isPurpleColor(stroke) || isPurpleColor(style) || 
                                             isPurpleColor(comp.fill) || isPurpleColor(comp.stroke) || isPurpleColor(comp.color);

                            if (hasCheckShape && (isPurple || svgClass.includes('completed'))) {
                                return true;
                            }
                            if (isPurple && !svgClass.includes('uncompleted')) {
                                return true;
                            }
                        }

                        let marker = row.querySelector('[class*="marker"], [class*="circle"], [class*="dot"]') ||
                                     (row.parentElement ? row.parentElement.querySelector('[class*="marker"], [class*="circle"], [class*="dot"]') : null);
                        if (marker) {
                            const comp = window.getComputedStyle(marker);
                            if (isPurpleColor(comp.backgroundColor) || isPurpleColor(comp.borderColor)) {
                                return true;
                            }
                        }

                        return false;
                    }

                    let completedCount = 0;
                    let firstUncompleted = null;

                    for (let i = 0; i < courseItems.length; i++) {
                        const item = courseItems[i];
                        const done = isItemCompleted(item);
                        item.isCompleted = done;
                        if (done) {
                            completedCount++;
                        } else if (!firstUncompleted) {
                            firstUncompleted = {
                                index: i,
                                slug: item.slug,
                                title: item.title,
                                href: item.href,
                                row: item.row,
                                link: item.link
                            };
                        }
                    }

                    if (firstUncompleted) {
                        firstUncompleted.row.scrollIntoView({ block: 'center', behavior: 'instant' });
                        
                        const linkEl = firstUncompleted.row.querySelector('a[href*="/course/"], a[href*="/learn/"]') || firstUncompleted.link;
                        const titleEl = firstUncompleted.row.querySelector('h3, h4');
                        const imgEl = firstUncompleted.row.querySelector('img');
                        const clickTarget = linkEl || titleEl || imgEl || firstUncompleted.row;

                        try {
                            clickTarget.click();
                            clickTarget.dispatchEvent(new MouseEvent('mousedown', { bubbles: true, cancelable: true, view: window }));
                            clickTarget.dispatchEvent(new MouseEvent('mouseup', { bubbles: true, cancelable: true, view: window }));
                            clickTarget.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, view: window }));
                        } catch (e) {}

                        const finalHref = (linkEl && linkEl.getAttribute ? linkEl.getAttribute('href') : '') || firstUncompleted.href || '';

                        return {
                            found: true,
                            index: firstUncompleted.index,
                            slug: firstUncompleted.slug,
                            title: firstUncompleted.title,
                            href: finalHref,
                            totalCourses: courseItems.length,
                            completedCount: completedCount,
                            allCompleted: false
                        };
                    }

                    return {
                        found: false,
                        totalCourses: courseItems.length,
                        completedCount: completedCount,
                        allCompleted: completedCount === courseItems.length && courseItems.length > 0
                    };
                }
            """)
            return res or {"found": False}
        except Exception as e:
            self.log(f"Lỗi khi quét danh sách khóa học: {e}", "warning")
            return {"found": False}

    def find_uncompleted_course_on_path(self) -> Optional[Locator]:
        """
        Scan all course cards on the Learning Path vertical timeline.
        Returns the Locator of the first uncompleted course card/link.
        """
        if not self.page:
            return None

        self.dismiss_popups()

        uncompleted_info = self.page.evaluate("""
            () => {
                function isPurpleColor(str) {
                    if (!str) return false;
                    const s = str.toLowerCase();
                    if (s.includes('#a435f0') || s.includes('#5624d0') || s.includes('#6d28d9') || 
                        s.includes('#7c3aed') || s.includes('#8710d8') || s.includes('#9333ea') || 
                        s.includes('#c026d3') || s.includes('164, 53, 240') || s.includes('86, 36, 208')) {
                        return true;
                    }
                    const m = s.match(/rgba?\\((\\d+),\\s*(\\d+),\\s*(\\d+)/);
                    if (m) {
                        const r = parseInt(m[1]), g = parseInt(m[2]), b = parseInt(m[3]);
                        if (b >= 130 && r >= 50 && b > g + 40 && r > g) return true;
                    }
                    return false;
                }

                const excludeContainers = Array.from(document.querySelectorAll(
                    'footer, header, nav, aside, [id*="onetrust"], [class*="onetrust"], ' +
                    '[id*="cookie"], [class*="cookie"], [role="banner"], [role="navigation"], ' +
                    '.ud-footer, [data-purpose="footer"]'
                ));

                function isInsideExcluded(el) {
                    return excludeContainers.some(ex => ex.contains(el));
                }

                const blacklistedWords = [
                    'cookie', 'tùy chọn', 'điều khoản', 'quyền riêng tư', 'trợ giúp', 'hỗ trợ',
                    'khả năng tiếp cận', 'chính sách', 'khám phá', 'lộ trình', 'tiến độ', 'giảng dạy',
                    'học tập', 'đăng ký', 'đăng nhập', 'đăng xuất', 'chuỗi mới', 'kỹ năng',
                    'hoàn thành nốt', 'terms', 'privacy', 'help', 'accessibility', 'settings'
                ];

                function isInvalidTitle(text) {
                    if (!text || text.length < 5) return true;
                    const lower = text.toLowerCase();
                    return blacklistedWords.some(w => lower.includes(w));
                }

                const courseItems = [];
                const seenRows = new Set();
                const seenTitles = new Set();

                // Step 1: Collect candidates by headings h3 / h4 (excluding footer/nav/cookie)
                const headings = Array.from(document.querySelectorAll('h3, h4'))
                    .filter(h => !isInsideExcluded(h));

                for (const h of headings) {
                    const title = (h.innerText || '').trim().split('\\n')[0].trim();
                    if (isInvalidTitle(title)) continue;

                    const row = h.closest(
                        '[data-purpose="path-step-container"], [data-purpose*="course-card"], .path-step-container, ' +
                        'div[class*="learning-path-curriculum-item"], div[class*="step-card"], div[class*="timeline-item"], ' +
                        'div[class*="timeline-step"], div[class*="path-step"], li'
                    ) || h.parentElement.parentElement || h.parentElement;

                    if (isInsideExcluded(row)) continue;

                    if (!seenRows.has(row) && !seenTitles.has(title)) {
                        seenRows.add(row);
                        seenTitles.add(title);
                        const link = row.querySelector('a[href*="/course/"], a[href*="/learn/"], a') || h.querySelector('a') || h;
                        const href = (link && link.getAttribute ? link.getAttribute('href') : '') || '';
                        const slugMatch = href.match(/\\/course\\/([^\\/\\?#]+)/i) || href.match(/\\/learn\\/([^\\/\\?#]+)/i);
                        const slug = slugMatch ? slugMatch[1] : title;
                        courseItems.push({ title, slug, href, row, link });
                    }
                }

                // Step 2: Also add any course links with /course/ or /learn/ not yet covered
                const links = Array.from(document.querySelectorAll('a[href*="/course/"], a[href*="/learn/"]'))
                    .filter(l => !isInsideExcluded(l));

                for (const link of links) {
                    const href = link.getAttribute('href') || '';
                    const slugMatch = href.match(/\\/course\\/([^\\/\\?#]+)/i) || href.match(/\\/learn\\/([^\\/\\?#]+)/i);
                    const slug = slugMatch ? slugMatch[1] : href;
                    if (!slug || slug.length < 2) continue;

                    const row = link.closest(
                        '[data-purpose="path-step-container"], [data-purpose*="course-card"], .path-step-container, ' +
                        'div[class*="learning-path-curriculum-item"], div[class*="step-card"], div[class*="timeline-item"], ' +
                        'div[class*="timeline-step"], div[class*="path-step"], li'
                    ) || link.parentElement.parentElement || link;

                    if (isInsideExcluded(row)) continue;

                    const titleEl = row.querySelector('h3, h4, [data-purpose*="title"]') || link;
                    let title = (titleEl ? titleEl.innerText : '').trim().split('\\n')[0].trim();
                    if (!title || title.length < 3) title = (link.innerText || '').trim().split('\\n')[0].trim();
                    if (!title || title.length < 3) title = slug;

                    if (isInvalidTitle(title)) continue;

                    if (!seenRows.has(row) && !seenTitles.has(title)) {
                        seenRows.add(row);
                        seenTitles.add(title);
                        courseItems.push({ title, slug, href, row, link });
                    }
                }

                courseItems.sort((a, b) => a.row.getBoundingClientRect().top - b.row.getBoundingClientRect().top);

                for (let i = 0; i < courseItems.length; i++) {
                    const item = courseItems[i];
                    const row = item.row;

                    let isDone = false;
                    if (row.querySelector('[data-purpose="completed-icon"], [data-purpose*="badge-completed"], [data-purpose*="check-circle"]')) {
                        isDone = true;
                    }
                    if (!isDone && row.querySelectorAll('[class*="completed"]:not([class*="uncompleted"])').length > 0) {
                        isDone = true;
                    }
                    if (!isDone) {
                        const svgs = Array.from(row.querySelectorAll('svg'));
                        for (const svg of svgs) {
                            const fill = (svg.getAttribute('fill') || '').toLowerCase();
                            const stroke = (svg.getAttribute('stroke') || '').toLowerCase();
                            const style = (svg.getAttribute('style') || '').toLowerCase();
                            const svgClass = (svg.getAttribute('class') || '').toLowerCase();
                            const html = svg.innerHTML || '';
                            const comp = window.getComputedStyle(svg);

                            const hasCheckShape = html.includes('polyline') || svgClass.includes('check') || (html.includes('d="M') && !html.includes('circle'));
                            const isPurple = isPurpleColor(fill) || isPurpleColor(stroke) || isPurpleColor(style) || 
                                             isPurpleColor(comp.fill) || isPurpleColor(comp.stroke) || isPurpleColor(comp.color);

                            if (hasCheckShape && (isPurple || svgClass.includes('completed'))) {
                                isDone = true;
                                break;
                            }
                            if (isPurple && !svgClass.includes('uncompleted')) {
                                isDone = true;
                                break;
                            }
                        }
                    }

                    if (!isDone) {
                        return { found: true, index: i, title: item.title, slug: item.slug, href: item.href };
                    }
                }

                return { found: false };
            }
        """)

        if uncompleted_info and uncompleted_info.get("found"):
            course_title = uncompleted_info.get("title", "")
            slug = uncompleted_info.get("slug", "")
            idx = uncompleted_info.get("index", 0)
            self._last_uncompleted_idx = idx

            # 1. Try finding by title text
            if course_title:
                clean_title = course_title.split("-")[0].strip()
                title_loc = self.page.locator(f'h3:has-text("{clean_title}"), h4:has-text("{clean_title}"), a:has-text("{clean_title}")').first
                try:
                    if title_loc.is_visible(timeout=1000):
                        return title_loc
                except Exception:
                    pass

            # 2. Try finding by slug in href
            if slug:
                slug_loc = self.page.locator(f'a[href*="{slug}"]').first
                try:
                    if slug_loc.is_visible(timeout=1000):
                        return slug_loc
                except Exception:
                    pass

            # 3. Fallback to nth course link on page
            course_links = self.page.locator('a[href*="/course/"], a[href*="/learn/"]')
            if course_links.count() > idx:
                return course_links.nth(idx)

        return None

    def click_uncompleted_course_on_path(self, idx: int) -> bool:
        """Directly click the uncompleted course card via in-page JS."""
        if not self.page:
            return False
        return bool(self.page.evaluate("""
            (targetIdx) => {
                const excludeContainers = Array.from(document.querySelectorAll(
                    'footer, header, nav, aside, [id*="onetrust"], [class*="onetrust"], ' +
                    '[id*="cookie"], [class*="cookie"], [role="banner"], [role="navigation"], ' +
                    '.ud-footer, [data-purpose="footer"]'
                ));
                function isInsideExcluded(el) { return excludeContainers.some(ex => ex.contains(el)); }

                const blacklistedWords = [
                    'cookie', 'tùy chọn', 'điều khoản', 'quyền riêng tư', 'trợ giúp', 'hỗ trợ',
                    'khả năng tiếp cận', 'chính sách', 'khám phá', 'lộ trình', 'tiến độ', 'giảng dạy',
                    'học tập', 'đăng ký', 'đăng nhập', 'đăng xuất', 'chuỗi mới', 'kỹ năng',
                    'hoàn thành nốt', 'terms', 'privacy', 'help', 'accessibility', 'settings'
                ];
                function isInvalidTitle(text) {
                    if (!text || text.length < 5) return true;
                    return blacklistedWords.some(w => text.toLowerCase().includes(w));
                }

                const courseItems = [];
                const seenRows = new Set();
                const seenTitles = new Set();

                const headings = Array.from(document.querySelectorAll('h3, h4')).filter(h => !isInsideExcluded(h));
                for (const h of headings) {
                    const title = (h.innerText || '').trim().split('\\n')[0].trim();
                    if (isInvalidTitle(title)) continue;
                    const row = h.closest(
                        '[data-purpose="path-step-container"], [data-purpose*="course-card"], .path-step-container, ' +
                        'div[class*="learning-path-curriculum-item"], div[class*="step-card"], div[class*="timeline-item"], ' +
                        'div[class*="timeline-step"], div[class*="path-step"], li'
                    ) || h.parentElement.parentElement || h.parentElement;
                    if (isInsideExcluded(row)) continue;
                    if (!seenRows.has(row) && !seenTitles.has(title)) {
                        seenRows.add(row);
                        seenTitles.add(title);
                        courseItems.push({ row, link: row.querySelector('a') || h, title });
                    }
                }

                const links = Array.from(document.querySelectorAll('a[href*="/course/"], a[href*="/learn/"]'))
                    .filter(l => !isInsideExcluded(l));

                for (const link of links) {
                    const href = link.getAttribute('href') || '';
                    const slugMatch = href.match(/\\/course\\/([^\\/\\?#]+)/i) || href.match(/\\/learn\\/([^\\/\\?#]+)/i);
                    const slug = slugMatch ? slugMatch[1] : href;
                    if (!slug || slug.length < 2) continue;

                    const row = link.closest(
                        '[data-purpose="path-step-container"], [data-purpose*="course-card"], .path-step-container, ' +
                        'div[class*="learning-path-curriculum-item"], div[class*="step-card"], div[class*="timeline-item"], ' +
                        'div[class*="timeline-step"], div[class*="path-step"], li'
                    ) || link.parentElement.parentElement || link;

                    if (isInsideExcluded(row)) continue;

                    const titleEl = row.querySelector('h3, h4, [data-purpose*="title"]') || link;
                    let title = (titleEl ? titleEl.innerText : '').trim().split('\\n')[0].trim();
                    if (!title || title.length < 3) title = slug;
                    if (isInvalidTitle(title)) continue;

                    if (!seenRows.has(row) && !seenTitles.has(title)) {
                        seenRows.add(row);
                        seenTitles.add(title);
                        courseItems.push({ row, link, title });
                    }
                }
                            seenRows.add(row);
                            seenTitles.add(title);
                            courseItems.push({ row, link: row.querySelector('a') || h, title });
                        }
                    }
                }

                courseItems.sort((a, b) => a.row.getBoundingClientRect().top - b.row.getBoundingClientRect().top);

                if (targetIdx < courseItems.length) {
                    const item = courseItems[targetIdx];
                    item.row.scrollIntoView({ block: 'center', behavior: 'instant' });
                    const clickable = item.row.querySelector('a[href*="/course/"], a[href*="/learn/"], h3 a, h4 a, h3, h4, button, a') || item.link || item.row;
                    clickable.click();
                    return true;
                }
                return false;
            }
        """, idx))

    # =========================================================================
    # PHASE 3: COURSE PLAYER SIDEBAR & SECTIONS
    # =========================================================================
    def ensure_curriculum_sidebar_open(self):
        """Ensure the right sidebar 'Nội dung khóa học' is open and visible."""
        if not self.page:
            return

        self.dismiss_popups()

        # Check if sidebar container is visible
        sidebar = self.find_first_visible(sel.SIDEBAR_CONTAINERS, timeout=2000)
        if sidebar and sidebar.is_visible():
            return

        # If not visible, click toggle button
        toggle_btn = self.find_first_visible(sel.SIDEBAR_TOGGLE_BUTTONS, timeout=2000)
        if toggle_btn:
            self.log("Mở thanh bên 'Nội dung khóa học'...")
            toggle_btn.click()
            self.page.wait_for_timeout(1000)

    def ensure_only_selected_sections_enabled(self):
        """Ensure the 'Chỉ hiển thị các phần đã chọn' filter toggle is active if present."""
        if not self.page:
            return
        try:
            # Check toggle status
            toggle = self.find_first_visible(sel.ONLY_SELECTED_SECTIONS_TOGGLE, timeout=1000)
            if toggle:
                # Check if checked
                is_checked = toggle.is_checked() if toggle.is_enabled() else True
                if not is_checked:
                    self.log("Kích hoạt chế độ: 'Chỉ hiển thị các phần đã chọn'...")
                    toggle.click()
                    self.page.wait_for_timeout(800)
        except Exception:
            pass

    def get_sections_info(self) -> List[Dict[str, Any]]:
        """
        Scan all sections in the curriculum sidebar.
        Returns list of dicts: {index, title, key, completed_count, total_count, is_completed, is_expanded}
        Guarantees deduplication so sections (like Section 1) are never counted multiple times.
        """
        if not self.page:
            return []

        self.ensure_curriculum_sidebar_open()
        self.ensure_only_selected_sections_enabled()

        sections_data = self.page.evaluate("""
            () => {
                const results = [];
                const seenKeys = new Set();

                // Strategy 1: Search by section header buttons (most accurate & unique in Udemy)
                const headerButtons = Array.from(document.querySelectorAll(
                    'button[data-purpose="section-heading"], [data-purpose="section-heading"], button[class*="section-heading"], button[aria-expanded], [role="button"][aria-expanded]'
                )).filter(b => {
                    const t = (b.innerText || '').trim();
                    return (t.includes('Phần') || t.includes('Section')) && (t.includes('/') || /\\d+/.test(t));
                });

                if (headerButtons.length > 0) {
                    headerButtons.forEach((btn, idx) => {
                        const text = (btn.innerText || '').trim();
                        const titleEl = btn.querySelector('[data-purpose="section-title"], span[class*="section-title"]') || btn;
                        let rawTitle = (titleEl.innerText || text).split('\\n')[0].trim();
                        // Extract e.g. "Phần 1", "Phần 2"
                        const keyMatch = rawTitle.match(/(Phần\\s*\\d+|Section\\s*\\d+)/i);
                        const key = keyMatch ? keyMatch[1].toLowerCase() : rawTitle.toLowerCase();
                        if (seenKeys.has(key)) return;
                        seenKeys.add(key);

                        const match = text.match(/(\\d+)\\s*\\/\\s*(\\d+)/);
                        let completed = 0;
                        let total = 0;
                        if (match) {
                            completed = parseInt(match[1]);
                            total = parseInt(match[2]);
                        }

                        const expanded = btn.getAttribute('aria-expanded') === 'true';

                        results.push({
                            index: results.length,
                            title: rawTitle,
                            key: key,
                            completedCount: completed,
                            totalCount: total,
                            isCompleted: total > 0 && completed >= total,
                            isExpanded: expanded
                        });
                    });
                }

                // Strategy 2: If no buttons found, search panels and deduplicate
                if (results.length === 0) {
                    const panels = Array.from(document.querySelectorAll(
                        '[data-purpose="section-panel"], div[class*="section--panel"], div[class*="section-container"], div[data-purpose*="section"]'
                    )).filter(p => {
                        const text = p.innerText || '';
                        return text.includes('Phần') || text.includes('Section') || text.includes('/');
                    });

                    panels.forEach((panel) => {
                        const text = (panel.innerText || '').trim();
                        const titleEl = panel.querySelector('[data-purpose="section-title"], span[class*="section-title"], h3, h4, button');
                        const rawTitle = titleEl ? titleEl.innerText.trim().split('\\n')[0] : '';
                        if (!rawTitle) return;
                        const keyMatch = rawTitle.match(/(Phần\\s*\\d+|Section\\s*\\d+)/i);
                        const key = keyMatch ? keyMatch[1].toLowerCase() : rawTitle.toLowerCase();
                        if (seenKeys.has(key)) return;
                        seenKeys.add(key);

                        const match = text.match(/(\\d+)\\s*\\/\\s*(\\d+)/);
                        let completed = 0;
                        let total = 0;
                        if (match) {
                            completed = parseInt(match[1]);
                            total = parseInt(match[2]);
                        }

                        const btn = panel.querySelector('button[aria-expanded], [role="button"][aria-expanded]');
                        let expanded = false;
                        if (btn) {
                            expanded = btn.getAttribute('aria-expanded') === 'true';
                        } else {
                            const items = panel.querySelectorAll('[data-purpose="curriculum-item"], li[class*="curriculum-item"]');
                            expanded = items.length > 0;
                        }

                        results.push({
                            index: results.length,
                            title: rawTitle,
                            key: key,
                            completedCount: completed,
                            totalCount: total,
                            isCompleted: total > 0 && completed >= total,
                            isExpanded: expanded
                        });
                    });
                }

                return results;
            }
        """)
        return sections_data or []

    def expand_section(self, section_index: int, section_key: Optional[str] = None):
        """Click the section header to expand its lecture items."""
        if not self.page:
            return

        self.log(f"Mở rộng phần #{section_index + 1}...")
        try:
            expanded = self.page.evaluate("""
                ({ idx, key }) => {
                    const buttons = Array.from(document.querySelectorAll(
                        'button[data-purpose="section-heading"], [data-purpose="section-heading"], button[class*="section-heading"], button[aria-expanded], [role="button"][aria-expanded]'
                    )).filter(b => {
                        const t = (b.innerText || '').trim();
                        return (t.includes('Phần') || t.includes('Section')) && (t.includes('/') || /\\d+/.test(t));
                    });

                    const seen = new Set();
                    const uniqueBtns = [];
                    for (const b of buttons) {
                        const t = (b.innerText || '').trim();
                        const m = t.match(/(Phần\\s*\\d+|Section\\s*\\d+)/i);
                        const k = m ? m[1].toLowerCase() : t.split('\\n')[0].toLowerCase();
                        if (!seen.has(k)) {
                            seen.add(k);
                            uniqueBtns.push({ btn: b, key: k });
                        }
                    }

                    let targetBtn = null;
                    if (key) {
                        const found = uniqueBtns.find(item => item.key.includes(key.toLowerCase()) || key.toLowerCase().includes(item.key));
                        if (found) targetBtn = found.btn;
                    }
                    if (!targetBtn && idx < uniqueBtns.length) {
                        targetBtn = uniqueBtns[idx].btn;
                    }

                    if (targetBtn) {
                        if (targetBtn.getAttribute('aria-expanded') !== 'true') {
                            targetBtn.scrollIntoView({ block: 'center', behavior: 'instant' });
                            targetBtn.click();
                            return true;
                        }
                        return false;
                    }

                    const panels = Array.from(document.querySelectorAll(
                        '[data-purpose^="section-panel"], div[class*="section--section--"], div[class*="accordion-panel-module--panel--"], [data-purpose="section-panel"], div[class*="section--panel"], div[class*="section-container"]'
                    )).filter(p => (p.innerText || '').includes('Phần') || (p.innerText || '').includes('Section'));

                    if (idx < panels.length) {
                        const p = panels[idx];
                        const btn = p.querySelector('button[aria-expanded], [role="button"]') || p.querySelector('button');
                        if (btn && btn.getAttribute('aria-expanded') !== 'true') {
                            btn.scrollIntoView({ block: 'center', behavior: 'instant' });
                            btn.click();
                            return true;
                        }
                    }
                    return false;
                }
            """, {"idx": section_index, "key": section_key or ""})
            if expanded:
                self.page.wait_for_timeout(1000)
        except Exception as e:
            logger.debug(f"Error expanding section {section_index}: {e}")

    # =========================================================================
    # PHASE 4: LECTURE ITEM PROCESSING
    # =========================================================================
    def get_lectures_in_section(self, section_index: int, section_key: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get all lecture items in the given section safely."""
        if not self.page:
            return []

        try:
            lectures_data = self.page.evaluate("""
                ({ secIdx, secKey }) => {
                    const results = [];
                    const panelSelector = '[data-purpose^="section-panel"], div[class*="section--section--"], div[class*="accordion-panel-module--panel--"], [data-purpose="section-panel"], div[class*="section--panel"], div[class*="section-container"]';

                    // 1. Locate section button & container
                    const buttons = Array.from(document.querySelectorAll(
                        'button[data-purpose="section-heading"], [data-purpose="section-heading"], button[class*="section-heading"], button[aria-expanded], [role="button"][aria-expanded]'
                    )).filter(b => {
                        const t = (b.innerText || '').trim();
                        return (t.includes('Phần') || t.includes('Section')) && (t.includes('/') || /\\d+/.test(t));
                    });

                    const seen = new Set();
                    const uniqueBtns = [];
                    for (const b of buttons) {
                        const t = (b.innerText || '').trim();
                        const m = t.match(/(Phần\\s*\\d+|Section\\s*\\d+)/i);
                        const k = m ? m[1].toLowerCase() : t.split('\\n')[0].toLowerCase();
                        if (!seen.has(k)) {
                            seen.add(k);
                            uniqueBtns.push({ btn: b, key: k });
                        }
                    }

                    let panel = null;
                    if (secKey) {
                        const found = uniqueBtns.find(item => item.key.includes(secKey.toLowerCase()) || secKey.toLowerCase().includes(item.key));
                        if (found) {
                            panel = found.btn.closest(panelSelector) || found.btn.parentElement.parentElement;
                        }
                    }
                    if (!panel && secIdx !== undefined && secIdx < uniqueBtns.length) {
                        const b = uniqueBtns[secIdx].btn;
                        panel = b.closest(panelSelector) || b.parentElement.parentElement;
                    }

                    // Fallback to panel query
                    if (!panel) {
                        const panels = Array.from(document.querySelectorAll(panelSelector)).filter(p => (p.innerText || '').includes('Phần') || (p.innerText || '').includes('Section'));
                        if (secIdx !== undefined && secIdx < panels.length) {
                            panel = panels[secIdx];
                        }
                    }

                    // CRITICAL NULL CHECK: If panel is not found, return empty results safely
                    if (!panel) return results;

                    function isItemDone(item) {
                        if (!item) return false;
                        const cb = item.querySelector('input[type="checkbox"], [role="checkbox"]');
                        if (cb) {
                            if (cb.checked === true || cb.getAttribute('aria-checked') === 'true') return true;
                            if (cb.checked === false || cb.getAttribute('aria-checked') === 'false') return false;
                        }
                        if (item.querySelector('.ud-checkbox-checked, [class*="checkbox-checked"]')) return true;
                        const text = (item.innerText || '').trim();
                        if (text.startsWith('Đã hoàn thành') || text.startsWith('Completed')) return true;
                        if (text.startsWith('Chưa hoàn thành') || text.startsWith('Not completed')) return false;
                        if (cb) {
                            const al = (cb.getAttribute('aria-label') || '').toLowerCase();
                            if (al.includes('là chưa hoàn thành') || al.includes('mark as uncompleted') || al.includes('mark as incomplete')) return true;
                            if (al.includes('là đã hoàn thành') || al.includes('mark as completed') || al.includes('mark as complete')) return false;
                        }
                        const allDescendants = [item, ...Array.from(item.querySelectorAll('*'))];
                        for (const el of allDescendants) {
                            const cls = (el.getAttribute('class') || '').toLowerCase();
                            const style = el.getAttribute('style') || '';
                            const fill = (el.getAttribute('fill') || '').toLowerCase();
                            const stroke = (el.getAttribute('stroke') || '').toLowerCase();
                            if (cls.includes('completed') || cls.includes('checked') || cls.includes('success')) {
                                if (!cls.includes('uncompleted') && !cls.includes('unchecked') && !cls.includes('not-completed')) {
                                    return true;
                                }
                            }
                            if (fill.includes('#a435f0') || fill.includes('164, 53, 240') ||
                                stroke.includes('#a435f0') || stroke.includes('164, 53, 240') ||
                                style.includes('#a435f0') || style.includes('164, 53, 240')) {
                                return true;
                            }
                            try {
                                const cs = window.getComputedStyle(el);
                                const bg = cs.backgroundColor || '';
                                const bc = cs.borderColor || '';
                                const c = cs.color || '';
                                if (bg.includes('164, 53, 240') || bc.includes('164, 53, 240') || c.includes('164, 53, 240')) {
                                    return true;
                                }
                            } catch (e) {}
                            if (el.tagName && el.tagName.toLowerCase() === 'svg') {
                                const svgHtml = el.innerHTML || '';
                                if (svgHtml.includes('polyline') || svgHtml.includes('points="') ||
                                    cls.includes('check') || (el.getAttribute('data-purpose') || '').includes('check')) {
                                    if (!cls.includes('play') && !cls.includes('pause') && !cls.includes('expand')) {
                                        return true;
                                    }
                                }
                            }
                        }
                        return false;
                    }

                    function getCleanTitle(item) {
                        let title = '';
                        const titleEl = item.querySelector('[data-purpose="item-title"], [class*="item-title"], [class*="lecture-title"], a[href*="/learn/"], button[class*="item-link"]') || item.querySelector('a, button');
                        if (titleEl) {
                            title = (titleEl.innerText || '').trim().split('\\n')[0].trim();
                        }
                        if (!title || /^\\d+\\s*(phút|giây|min|sec|m|s)$/i.test(title)) {
                            const lines = (item.innerText || '').split('\\n').map(l => l.trim()).filter(Boolean);
                            for (const l of lines) {
                                if (!/^\\d+\\s*(phút|giây|min|sec|m|s)$/i.test(l) && l.length > 2) {
                                    title = l;
                                    break;
                                }
                            }
                        }
                        return title;
                    }

                    // Query ONLY top-level lecture rows, NEVER nested child divs!
                    const rawItems = Array.from(panel.querySelectorAll(
                        'li[data-purpose="curriculum-item"], [data-purpose="curriculum-item"], li[class*="curriculum-item"], li:has(input[type="checkbox"])'
                    ));
                    const items = rawItems.filter(el => !rawItems.some(other => other !== el && other.contains(el)));

                    items.forEach((item) => {
                        const title = getCleanTitle(item);
                        // Discard invalid entries (e.g. metadata like "7 phút")
                        if (!title || /^\\d+\\s*(phút|giây|min|sec|m|s)$/i.test(title)) return;

                        results.push({
                            itemIndex: results.length,
                            title: title,
                            isChecked: isItemDone(item)
                        });
                    });
                    return results;
                }
            """, {"secIdx": section_index, "secKey": section_key or ""})
            return lectures_data or []
        except Exception as e:
            logger.debug(f"Error getting lectures in section {section_index}: {e}")
            return []

    def click_lecture_item(self, section_index: int, item_index: int, lecture_title: Optional[str] = None):
        """Scroll and click a lecture item inside a section with title fallback."""
        if not self.page:
            return

        try:
            # 1. If lecture_title is provided, try direct title match in curriculum sidebar
            if lecture_title:
                clean_title = lecture_title.split('\n')[0].strip()
                clicked = self.page.evaluate("""
                    (title) => {
                        const sidebar = document.querySelector('aside, [data-purpose="sidebar"], [class*="sidebar"], [class*="curriculum-navigation"]') || document;
                        const rawItems = Array.from(sidebar.querySelectorAll(
                            'li[data-purpose="curriculum-item"], [data-purpose="curriculum-item"], li[class*="curriculum-item"], li:has(input[type="checkbox"])'
                        ));
                        const items = rawItems.filter(el => !rawItems.some(other => other !== el && other.contains(el)));
                        for (const item of items) {
                            const t = (item.innerText || '').trim();
                            if (t.includes(title) || title.includes(t.split('\\n')[0])) {
                                item.scrollIntoView({ block: 'center', behavior: 'instant' });
                                const link = item.querySelector('[class*="item-link"], [class*="item-container"], a, button, [role="button"]') || item;
                                link.click();
                                return true;
                            }
                        }
                        return false;
                    }
                """, clean_title)
                if clicked:
                    self.page.wait_for_timeout(1500)
                    return

            # 2. Section + item index click
            self.page.evaluate("""
                ({ secIdx, itemIdx }) => {
                    const panelSelector = '[data-purpose^="section-panel"], div[class*="section--section--"], div[class*="accordion-panel-module--panel--"], [data-purpose="section-panel"], div[class*="section--panel"], div[class*="section-container"]';
                    const buttons = Array.from(document.querySelectorAll(
                        'button[data-purpose="section-heading"], [data-purpose="section-heading"], button[class*="section-heading"], button[aria-expanded], [role="button"][aria-expanded]'
                    )).filter(b => {
                        const t = (b.innerText || '').trim();
                        return (t.includes('Phần') || t.includes('Section')) && (t.includes('/') || /\\d+/.test(t));
                    });

                    const seen = new Set();
                    const uniqueBtns = [];
                    for (const b of buttons) {
                        const t = (b.innerText || '').trim();
                        const m = t.match(/(Phần\\s*\\d+|Section\\s*\\d+)/i);
                        const k = m ? m[1].toLowerCase() : t.split('\\n')[0].toLowerCase();
                        if (!seen.has(k)) {
                            seen.add(k);
                            uniqueBtns.push(b);
                        }
                    }

                    let panel = null;
                    if (secIdx < uniqueBtns.length) {
                        const b = uniqueBtns[secIdx];
                        panel = b.closest(panelSelector) || b.parentElement.parentElement;
                    }

                    if (!panel) {
                        const panels = Array.from(document.querySelectorAll(panelSelector)).filter(p => (p.innerText || '').includes('Phần') || (p.innerText || '').includes('Section'));
                        if (secIdx < panels.length) panel = panels[secIdx];
                    }

                    if (panel) {
                        const rawItems = Array.from(panel.querySelectorAll(
                            'li[data-purpose="curriculum-item"], [data-purpose="curriculum-item"], li[class*="curriculum-item"], li:has(input[type="checkbox"])'
                        ));
                        const items = rawItems.filter(el => !rawItems.some(other => other !== el && other.contains(el)));
                        if (itemIdx < items.length) {
                            const item = items[itemIdx];
                            item.scrollIntoView({ block: 'center', behavior: 'instant' });
                            const link = item.querySelector('[class*="item-link"], [class*="item-container"], a, button, [role="button"]') || item;
                            link.click();
                        }
                    }
                }
            """, {"secIdx": section_index, "itemIdx": item_index})
            self.page.wait_for_timeout(1500)
        except Exception as e:
            logger.debug(f"Error clicking lecture item: {e}")

    def find_and_click_first_uncompleted_lecture(self) -> Optional[Dict[str, Any]]:
        """
        Scan all lecture items currently visible or in expanded sections in the curriculum sidebar.
        Find the first item that does NOT have a purple checkmark (is uncompleted),
        scroll it into view, and click it!
        Returns dict with clicked item info, or None.
        """
        if not self.page:
            return None

        self.ensure_curriculum_sidebar_open()

        try:
            result = self.page.evaluate("""
                () => {
                    function isItemDone(item) {
                        if (!item) return false;
                        const cb = item.querySelector('input[type="checkbox"], [role="checkbox"]');
                        if (cb) {
                            if (cb.checked === true || cb.getAttribute('aria-checked') === 'true') return true;
                            if (cb.checked === false || cb.getAttribute('aria-checked') === 'false') return false;
                        }
                        if (item.querySelector('.ud-checkbox-checked, [class*="checkbox-checked"]')) return true;
                        const text = (item.innerText || '').trim();
                        if (text.startsWith('Đã hoàn thành') || text.startsWith('Completed')) return true;
                        if (text.startsWith('Chưa hoàn thành') || text.startsWith('Not completed')) return false;
                        if (cb) {
                            const al = (cb.getAttribute('aria-label') || '').toLowerCase();
                            if (al.includes('là chưa hoàn thành') || al.includes('mark as uncompleted') || al.includes('mark as incomplete')) return true;
                            if (al.includes('là đã hoàn thành') || al.includes('mark as completed') || al.includes('mark as complete')) return false;
                        }
                        const allDescendants = [item, ...Array.from(item.querySelectorAll('*'))];
                        for (const el of allDescendants) {
                            const cls = (el.getAttribute('class') || '').toLowerCase();
                            const style = el.getAttribute('style') || '';
                            const fill = (el.getAttribute('fill') || '').toLowerCase();
                            const stroke = (el.getAttribute('stroke') || '').toLowerCase();
                            if (cls.includes('completed') || cls.includes('checked') || cls.includes('success')) {
                                if (!cls.includes('uncompleted') && !cls.includes('unchecked') && !cls.includes('not-completed')) {
                                    return true;
                                }
                            }
                            if (fill.includes('#a435f0') || fill.includes('164, 53, 240') ||
                                stroke.includes('#a435f0') || stroke.includes('164, 53, 240') ||
                                style.includes('#a435f0') || style.includes('164, 53, 240')) {
                                return true;
                            }
                            try {
                                const cs = window.getComputedStyle(el);
                                const bg = cs.backgroundColor || '';
                                const bc = cs.borderColor || '';
                                const c = cs.color || '';
                                if (bg.includes('164, 53, 240') || bc.includes('164, 53, 240') || c.includes('164, 53, 240')) {
                                    return true;
                                }
                            } catch (e) {}
                            if (el.tagName && el.tagName.toLowerCase() === 'svg') {
                                const svgHtml = el.innerHTML || '';
                                if (svgHtml.includes('polyline') || svgHtml.includes('points="') ||
                                    cls.includes('check') || (el.getAttribute('data-purpose') || '').includes('check')) {
                                    if (!cls.includes('play') && !cls.includes('pause') && !cls.includes('expand')) {
                                        return true;
                                    }
                                }
                            }
                        }
                        return false;
                    }

                    function getCleanTitle(item) {
                        let title = '';
                        const titleEl = item.querySelector('[data-purpose="item-title"], [class*="item-title"], [class*="lecture-title"], a[href*="/learn/"], button[class*="item-link"]') || item.querySelector('a, button');
                        if (titleEl) {
                            title = (titleEl.innerText || '').trim().split('\\n')[0].trim();
                        }
                        if (!title || /^\\d+\\s*(phút|giây|min|sec|m|s)$/i.test(title)) {
                            const lines = (item.innerText || '').split('\\n').map(l => l.trim()).filter(Boolean);
                            for (const l of lines) {
                                if (!/^\\d+\\s*(phút|giây|min|sec|m|s)$/i.test(l) && l.length > 2) {
                                    title = l;
                                    break;
                                }
                            }
                        }
                        return title;
                    }

                    // Find ONLY top-level curriculum items scoped to the sidebar
                    const sidebar = document.querySelector('aside, [data-purpose="sidebar"], [class*="sidebar"], [class*="curriculum-navigation"]') || document;
                    const rawItems = Array.from(sidebar.querySelectorAll(
                        'li[data-purpose="curriculum-item"], [data-purpose="curriculum-item"], li[class*="curriculum-item"], li:has(input[type="checkbox"])'
                    ));
                    const items = rawItems.filter(el => !rawItems.some(other => other !== el && other.contains(el)));

                    for (let i = 0; i < items.length; i++) {
                        const item = items[i];
                        const title = getCleanTitle(item);
                        if (!title || /^\\d+\\s*(phút|giây|min|sec|m|s)$/i.test(title)) continue;

                        if (!isItemDone(item)) {
                            // Found the first uncompleted lecture!
                            item.scrollIntoView({ block: 'center', behavior: 'instant' });
                            const link = item.querySelector('[class*="item-link"], [class*="item-container"], a, button, [role="button"]') || item;
                            link.click();
                            return { found: true, title: title, index: i };
                        }
                    }

                    return { found: false };
                }
            """)
            if result and result.get("found"):
                self.log(f"🎯 Phát hiện và chọn bài chưa hoàn thành: {result.get('title')}", "info")
                self.page.wait_for_timeout(1500)
                return result
            return None
        except Exception as e:
            logger.debug(f"Error in find_and_click_first_uncompleted_lecture: {e}")
            return None

    def is_lecture_completed(self, section_index: int, item_index: int, lecture_title: Optional[str] = None) -> bool:
        """Check if a specific lecture's checkbox is marked completed."""
        if not self.page:
            return False

        try:
            return bool(self.page.evaluate("""
                ({ secIdx, itemIdx, title }) => {
                    function isItemDone(item) {
                        if (!item) return false;
                        const cb = item.querySelector('input[type="checkbox"], [role="checkbox"]');
                        if (cb) {
                            if (cb.checked === true || cb.getAttribute('aria-checked') === 'true') return true;
                            if (cb.checked === false || cb.getAttribute('aria-checked') === 'false') return false;
                        }
                        if (item.querySelector('.ud-checkbox-checked, [class*="checkbox-checked"]')) return true;
                        const text = (item.innerText || '').trim();
                        if (text.startsWith('Đã hoàn thành') || text.startsWith('Completed')) return true;
                        if (text.startsWith('Chưa hoàn thành') || text.startsWith('Not completed')) return false;
                        if (cb) {
                            const al = (cb.getAttribute('aria-label') || '').toLowerCase();
                            if (al.includes('là chưa hoàn thành') || al.includes('mark as uncompleted') || al.includes('mark as incomplete')) return true;
                            if (al.includes('là đã hoàn thành') || al.includes('mark as completed') || al.includes('mark as complete')) return false;
                        }
                        const allDescendants = [item, ...Array.from(item.querySelectorAll('*'))];
                        for (const el of allDescendants) {
                            const cls = (el.getAttribute('class') || '').toLowerCase();
                            const style = el.getAttribute('style') || '';
                            const fill = (el.getAttribute('fill') || '').toLowerCase();
                            const stroke = (el.getAttribute('stroke') || '').toLowerCase();
                            if (cls.includes('completed') || cls.includes('checked') || cls.includes('success')) {
                                if (!cls.includes('uncompleted') && !cls.includes('unchecked') && !cls.includes('not-completed')) {
                                    return true;
                                }
                            }
                            if (fill.includes('#a435f0') || fill.includes('164, 53, 240') ||
                                stroke.includes('#a435f0') || stroke.includes('164, 53, 240') ||
                                style.includes('#a435f0') || style.includes('164, 53, 240')) {
                                return true;
                            }
                            try {
                                const cs = window.getComputedStyle(el);
                                const bg = cs.backgroundColor || '';
                                const bc = cs.borderColor || '';
                                const c = cs.color || '';
                                if (bg.includes('164, 53, 240') || bc.includes('164, 53, 240') || c.includes('164, 53, 240')) {
                                    return true;
                                }
                            } catch (e) {}
                            if (el.tagName && el.tagName.toLowerCase() === 'svg') {
                                const svgHtml = el.innerHTML || '';
                                if (svgHtml.includes('polyline') || svgHtml.includes('points="') ||
                                    cls.includes('check') || (el.getAttribute('data-purpose') || '').includes('check')) {
                                    if (!cls.includes('play') && !cls.includes('pause') && !cls.includes('expand')) {
                                        return true;
                                    }
                                }
                            }
                        }
                        return false;
                    }

                    const sidebar = document.querySelector('aside, [data-purpose="sidebar"], [class*="sidebar"], [class*="curriculum-navigation"]') || document;

                    // 1. Try by title match across top-level curriculum items in sidebar
                    if (title) {
                        const rawItems = Array.from(sidebar.querySelectorAll(
                            'li[data-purpose="curriculum-item"], [data-purpose="curriculum-item"], li[class*="curriculum-item"], li:has(input[type="checkbox"])'
                        ));
                        const items = rawItems.filter(el => !rawItems.some(other => other !== el && other.contains(el)));
                        for (const item of items) {
                            const t = (item.innerText || '').trim();
                            if (t.includes(title) || title.includes(t.split('\\n')[0])) {
                                return isItemDone(item);
                            }
                        }
                    }

                    // 2. Try by section + item index
                    const panelSelector = '[data-purpose^="section-panel"], div[class*="section--section--"], div[class*="accordion-panel-module--panel--"], [data-purpose="section-panel"], div[class*="section--panel"], div[class*="section-container"]';
                    const buttons = Array.from(document.querySelectorAll(
                        'button[data-purpose="section-heading"], [data-purpose="section-heading"], button[class*="section-heading"], button[aria-expanded], [role="button"][aria-expanded]'
                    )).filter(b => {
                        const t = (b.innerText || '').trim();
                        return (t.includes('Phần') || t.includes('Section')) && (t.includes('/') || /\\d+/.test(t));
                    });

                    const seen = new Set();
                    const uniqueBtns = [];
                    for (const b of buttons) {
                        const t = (b.innerText || '').trim();
                        const m = t.match(/(Phần\\s*\\d+|Section\\s*\\d+)/i);
                        const k = m ? m[1].toLowerCase() : t.split('\\n')[0].toLowerCase();
                        if (!seen.has(k)) {
                            seen.add(k);
                            uniqueBtns.push(b);
                        }
                    }

                    let panel = null;
                    if (secIdx < uniqueBtns.length) {
                        const b = uniqueBtns[secIdx];
                        panel = b.closest(panelSelector) || b.parentElement.parentElement;
                    }

                    if (!panel) {
                        const panels = Array.from(document.querySelectorAll(panelSelector)).filter(p => (p.innerText || '').includes('Phần') || (p.innerText || '').includes('Section'));
                        if (secIdx < panels.length) panel = panels[secIdx];
                    }

                    if (panel) {
                        const rawItems = Array.from(panel.querySelectorAll(
                            'li[data-purpose="curriculum-item"], [data-purpose="curriculum-item"], li[class*="curriculum-item"], li:has(input[type="checkbox"])'
                        ));
                        const items = rawItems.filter(el => !rawItems.some(other => other !== el && other.contains(el)));
                        if (itemIdx < items.length) {
                            return isItemDone(items[itemIdx]);
                        }
                    }
                    return false;
                }
            """, {"secIdx": section_index, "itemIdx": item_index, "title": lecture_title or ""}))
        except Exception:
            return False

    def wait_for_lecture_completion(self, section_index: int, item_index: int, timeout_seconds: int = 25, lecture_title: Optional[str] = None) -> bool:
        """Poll the lecture checkbox until checked or timeout."""
        start_time = time.time()
        while time.time() - start_time < timeout_seconds:
            self.check_flow_control()
            if self.is_lecture_completed(section_index, item_index, lecture_title=lecture_title):
                return True
            self.sleep_with_check(1.0, step=0.2)
        return False

    # =========================================================================
    # CONTENT STRATEGY A: VIDEO LECTURE
    # =========================================================================
    def handle_video_lecture(self, section_index: int, item_index: int, lecture_title: Optional[str] = None) -> bool:
        """
        Execute smart video scrub strategy:
        1. Wait for video metadata (readyState >= 1, duration > 0).
        2. Mute audio & start playback.
        3. Seek to ~98% (or duration - 1.0s).
        4. Accelerate playbackRate to 2.0x-4.0x so it naturally completes.
        5. Fallback progressive seek if checkbox does not update.
        """
        if not self.page:
            return False

        self.log(f"🎬 Phát hiện Video. Bắt đầu xử lý tua nhanh thông minh ({int(self.seek_percentage * 100)}%)...")
        self._update_in_page_hud_status("Đang xem video...", lecture=lecture_title or self.current_lecture_title)

        # 1. Wait for video element and duration with auto-play trigger
        video_ready = False
        for attempt in range(30):
            self.check_flow_control()
            # Auto-click play button or initial play button if present
            try:
                self.page.evaluate("""
                    () => {
                        const initBtn = document.querySelector(
                            'button[data-purpose="video-play-button-initial"], [class*="video-play-button-initial"], button[data-purpose="play-toggle"]'
                        );
                        if (initBtn && initBtn.offsetParent !== null) {
                            initBtn.click();
                        }
                        const v = document.querySelector('video');
                        if (v && v.paused && v.readyState === 0) {
                            v.play().catch(() => {});
                        }
                    }
                """)
            except Exception:
                pass

            is_ready = False
            try:
                is_ready = self.page.evaluate("""
                    () => {
                        const v = document.querySelector('video');
                        if (!v) return false;
                        return v.readyState >= 1 && v.duration > 0;
                    }
                """)
            except Exception:
                pass

            if is_ready:
                video_ready = True
                break
            self.sleep_with_check(0.5, step=0.1)

        if not video_ready:
            self.dismiss_popups()
            # If the lecture is already completed in the sidebar, treat as success immediately!
            if self.is_lecture_completed(section_index, item_index, lecture_title=lecture_title):
                self.log(f"⚡ Bài học '{lecture_title or ''}' đã được xác nhận hoàn thành trên thanh bên.", "info")
                return True
            self.log("Không thể đọc thời lượng video hoặc video không tải được.", "warning")
            return False

        # 2. Seek to target percentage
        video_info = self.page.evaluate("""
            ({ seekPct, rate }) => {
                const v = document.querySelector('video');
                if (!v) return null;
                v.muted = true;
                const duration = v.duration;
                // Target: duration * seekPct, keeping at least 1.0s remaining before end for natural event firing
                const targetTime = Math.max(0, Math.min(duration * seekPct, Math.max(0, duration - 1.0)));
                v.currentTime = targetTime;
                v.playbackRate = rate;
                v.dispatchEvent(new Event('timeupdate', { bubbles: true }));
                v.dispatchEvent(new Event('seeking', { bubbles: true }));
                v.dispatchEvent(new Event('seeked', { bubbles: true }));
                v.play().catch(() => {});
                return { duration: duration, targetTime: targetTime };
            }
        """, {"seekPct": self.seek_percentage, "rate": self.playback_rate})

        if video_info:
            dur = video_info.get("duration", 0)
            target_t = video_info.get("targetTime", 0)
            self.log(f"Tua video: {target_t:.1f}s / {dur:.1f}s (Tốc độ {self.playback_rate}x, Âm thanh: Tắt)")

        # Also simulate progress bar click if available near seek_percentage width
        try:
            pbar = self.find_first_visible(sel.VIDEO_PROGRESS_BAR, timeout=1000)
            if pbar:
                box = pbar.bounding_box()
                if box:
                    click_x = box["x"] + box["width"] * self.seek_percentage
                    click_y = box["y"] + box["height"] * 0.5
                    self.page.mouse.click(click_x, click_y)
        except Exception:
            pass

        # 3. Wait for video completion and checkbox update
        self.log("Chờ hoàn thành bài giảng video...")
        if self.wait_for_lecture_completion(section_index, item_index, timeout_seconds=12, lecture_title=lecture_title):
            self.log("✅ Video đã đánh dấu hoàn thành!", "info")
            return True

        # Fallback Progressive Seek: 50% -> 85% -> 98%
        self.log("Kích hoạt cơ chế Fallback Progressive Seek...", "warning")
        for fallback_pct in [0.50, 0.85, 0.98]:
            self.check_flow_control()
            self.page.evaluate("""
                (pct) => {
                    const v = document.querySelector('video');
                    if (v && v.duration) {
                        v.currentTime = Math.max(0, Math.min(v.duration * pct, Math.max(0, v.duration - 1.0)));
                        v.dispatchEvent(new Event('timeupdate', { bubbles: true }));
                        v.dispatchEvent(new Event('seeking', { bubbles: true }));
                        v.dispatchEvent(new Event('seeked', { bubbles: true }));
                        v.play().catch(() => {});
                    }
                }
            """, fallback_pct)
            self.sleep_with_check(1.5, step=0.2)

        # Cancel auto-advance popup if it appears
        try:
            cancel_btn = self.find_first_visible(sel.AUTO_ADVANCE_CANCEL_BUTTON, timeout=1000)
            if cancel_btn:
                cancel_btn.click()
        except Exception:
            pass

        return self.wait_for_lecture_completion(section_index, item_index, timeout_seconds=10, lecture_title=lecture_title)

    # =========================================================================
    # CONTENT STRATEGY B: ARTICLE / DOCUMENT LECTURE
    # =========================================================================
    def handle_article_lecture(self, section_index: int, item_index: int, lecture_title: Optional[str] = None) -> bool:
        """
        Handle article/document lecture with fast natural scroll & instant completion detection:
        1. Immediately check if already completed in sidebar.
        2. Smoothly scroll container & page down to bottom to trigger view/read events.
        3. Check completion at each step; as soon as marked completed, exit immediately without waiting!
        4. Fallback poll up to 5 seconds.
        """
        if not self.page:
            return False

        self.log(f"📄 Phát hiện Tài liệu/Bài đọc. Bắt đầu cuộn đọc...")
        self._update_in_page_hud_status("Đang đọc tài liệu...", lecture=lecture_title or self.current_lecture_title)

        # Pre-check: if already completed, finish immediately!
        if self.is_lecture_completed(section_index, item_index, lecture_title=lecture_title):
            self.log(f"⚡ Tài liệu '{lecture_title or ''}' đã được xác nhận hoàn thành trên thanh bên.", "info")
            return True

        # Fast multi-stage scroll down to bottom
        scroll_pcts = [0.35, 0.70, 1.0]
        for pct in scroll_pcts:
            self.check_flow_control()
            try:
                self.page.evaluate("""
                    (pct) => {
                        const containers = [
                            document.querySelector('[data-purpose="safely-set-inner-html:article-view:content"]'),
                            document.querySelector('[data-purpose*="article"]'),
                            document.querySelector('.player-area'),
                            document.querySelector('main')
                        ].filter(Boolean);

                        containers.forEach(el => {
                            el.scrollTop = el.scrollHeight * pct;
                            el.dispatchEvent(new Event('scroll', { bubbles: true }));
                        });

                        window.scrollTo(0, document.body.scrollHeight * pct);
                        window.dispatchEvent(new Event('scroll'));
                    }
                """, pct)
            except Exception:
                pass

            # Check if lecture completed immediately
            if self.is_lecture_completed(section_index, item_index, lecture_title=lecture_title):
                self.log("✅ Tài liệu đã đánh dấu hoàn thành!", "info")
                return True

            self.sleep_with_check(0.3, step=0.1)

        # Wait up to 5 seconds, checking completion every 0.3s
        self.log("Chờ tài liệu đánh dấu hoàn thành...")
        start_wait = time.time()
        while time.time() - start_wait < 5.0:
            self.check_flow_control()
            if self.is_lecture_completed(section_index, item_index, lecture_title=lecture_title):
                self.log("✅ Tài liệu đã đánh dấu hoàn thành!", "info")
                return True
            self.sleep_with_check(0.3, step=0.1)

        # Final check
        return self.is_lecture_completed(section_index, item_index, lecture_title=lecture_title)

    # =========================================================================
    # CONTENT STRATEGY C: QUIZ / PRACTICE TEST
    # =========================================================================
    def handle_quiz_lecture(self, section_index: int, item_index: int, lecture_title: Optional[str] = None) -> bool:
        """
        Handle quiz/practice test using systematic trial-and-error:
        1. Click Start / Resume Quiz ('Bắt đầu làm trắc nghiệm', 'Tiếp tục làm trắc nghiệm').
        2. For each question:
           - Test answer options from top to bottom (radio #1, #2, #3, ...).
           - Click 'Kiểm tra đáp án'.
           - If correct (button becomes 'Xem kết quả' or 'Câu hỏi tiếp theo' or shows 'Chính xác'):
             Click the advance button to proceed to the next question.
           - If incorrect:
             Try the next option.
        3. Submit quiz / view results and wait for sidebar completion mark.
        """
        if not self.page:
            return False

        self.log("📝 Phát hiện Bài trắc nghiệm/Kiểm tra. Tự động giải trắc nghiệm...")
        self._update_in_page_hud_status("Đang làm trắc nghiệm...", lecture=lecture_title or self.current_lecture_title)

        # 1. Click Start / Resume / Retry Quiz button (up to 2 passes if retry -> start)
        for _ in range(2):
            start_btn = self.find_first_visible(sel.QUIZ_START_BUTTON, timeout=2000)
            if start_btn:
                btn_txt = ""
                try:
                    btn_txt = (start_btn.inner_text() or "").strip()
                except Exception:
                    pass
                self.log(f"Bấm '{btn_txt or 'Bắt đầu bài trắc nghiệm'}'...")
                try:
                    start_btn.click()
                except Exception:
                    self.page.evaluate("""() => {
                        const btn = document.querySelector('button[data-purpose="start-or-resume-quiz"], button[data-purpose="retry-button"]') ||
                                    Array.from(document.querySelectorAll('button')).find(b => {
                                        const t = (b.innerText || '').trim();
                                        return t.includes('Bắt đầu') || t.includes('Tiếp tục làm trắc nghiệm') || t.includes('Thử làm lại');
                                    });
                        if (btn) btn.click();
                    }""")
                self.page.wait_for_timeout(2000)
            else:
                break

        # 2. Loop through questions (up to 30 questions)
        for q in range(30):
            self.check_flow_control()

            # Check if quiz finished or already completed in sidebar
            if self.is_lecture_completed(section_index, item_index, lecture_title=lecture_title):
                self.log("✅ Bài trắc nghiệm đã được xác nhận hoàn thành!", "info")
                return True

            # Check if results screen reached
            results_reached = self.page.evaluate("""() => {
                const text = document.body.innerText || '';
                return text.includes('Xem lại tài liệu') || text.includes('Bạn đã trả lời đúng') || text.includes('kết quả trắc nghiệm');
            }""")
            if results_reached:
                self.log("🏁 Đã đến màn hình kết quả trắc nghiệm!")
                # Click 'Tiếp tục' if available on results screen
                cont_btn = self.find_first_visible([
                    'button:has-text("Tiếp tục")',
                    'button:has-text("Tiếp theo")',
                    'button:has-text("Continue")',
                    'button:has-text("Next")',
                    '[data-purpose="finish-quiz-button"]',
                ], timeout=1500)
                if cont_btn:
                    try:
                        cont_btn.click()
                    except Exception:
                        pass
                    self.page.wait_for_timeout(1500)
                break

            radios = self.page.locator('input[type="radio"]')
            r_count = radios.count()

            if r_count == 0:
                # Check if there is an advance or submit button
                action_btn = self.find_first_visible([
                    'button:has-text("Xem kết quả")',
                    'button:has-text("Câu hỏi tiếp theo")',
                    'button:has-text("Tiếp theo")',
                    'button:has-text("Tiếp tục")',
                ], timeout=1500)
                if action_btn:
                    self.log(f"Bấm nút điều hướng: '{action_btn.inner_text()}'...")
                    action_btn.click()
                    self.page.wait_for_timeout(2000)
                    continue
                else:
                    break

            self.log(f"❓ Câu hỏi #{q + 1}: Tìm thấy {r_count} phương án lựa chọn. Bắt đầu kiểm thử từ trên xuống dưới...")
            solved = False

            for idx in range(r_count):
                self.check_flow_control()
                self.log(f"  👉 Thử phương án #{idx + 1}...")

                # 1. Click radio & label
                try:
                    self.page.evaluate(f"""() => {{
                        const radios = document.querySelectorAll('input[type="radio"]');
                        if (radios[{idx}]) {{
                            const label = radios[{idx}].closest('label') || radios[{idx}];
                            label.click();
                        }}
                    }}""")
                except Exception:
                    pass
                try:
                    radios.nth(idx).click(force=True, timeout=1000)
                except Exception:
                    pass
                self.page.wait_for_timeout(400)

                # 2. Click 'Kiểm tra đáp án'
                check_btn = self.page.locator('button[data-purpose="next-question-button"]:has-text("Kiểm tra"), button:has-text("Kiểm tra đáp án")')
                if check_btn.count() > 0:
                    try:
                        check_btn.first.click(timeout=1000)
                    except Exception:
                        self.page.evaluate("""() => {
                            const btn = document.querySelector('button[data-purpose="next-question-button"]') ||
                                        Array.from(document.querySelectorAll('button')).find(b => (b.innerText || '').includes('Kiểm tra'));
                            if (btn) btn.click();
                        }""")
                    self.page.wait_for_timeout(1200)

                # 3. Check outcome accurately:
                # Ensure we do NOT treat 'incorrect' class as 'correct', and check if button changed from 'Kiểm tra' to 'Xem kết quả' / 'tiếp theo'.
                outcome = self.page.evaluate(f"""() => {{
                    const nextBtn = document.querySelector('button[data-purpose="next-question-button"]') ||
                                    Array.from(document.querySelectorAll('button')).find(b => {{
                                        const p = b.getAttribute('data-purpose') || '';
                                        const t = (b.innerText || '').trim();
                                        return p === 'next-question-button' || t.includes('Xem kết quả') || t.includes('tiếp theo');
                                    }});
                    const btnText = nextBtn ? (nextBtn.innerText || '').trim() : '';
                    const isCheckBtn = btnText.includes('Kiểm tra') || btnText.includes('Check');
                    const isAdvanceBtn = btnText.includes('Xem kết quả') || btnText.includes('tiếp theo') || 
                                         btnText.includes('Next') || btnText.includes('Tiếp tục') || 
                                         btnText.includes('Finish') || btnText.includes('Hoàn thành');

                    const radios = Array.from(document.querySelectorAll('input[type="radio"]'));
                    const selectedRadio = radios[{idx}];
                    const selectedLabel = selectedRadio ? (selectedRadio.closest('label') || selectedRadio.parentElement) : null;
                    const labelClass = selectedLabel ? selectedLabel.className : '';
                    const labelText = selectedLabel ? (selectedLabel.innerText || '') : '';

                    const isLabelCorrect = labelClass.includes('correct') && !labelClass.includes('incorrect');
                    const isLabelIncorrect = labelClass.includes('incorrect') || labelText.includes('Thử lại') || labelText.includes('Không chính xác');

                    const isCorrect = (isAdvanceBtn && !isCheckBtn) || (isLabelCorrect && !isLabelIncorrect);
                    return {{
                        isCorrect: isCorrect,
                        btnText: btnText,
                        isCheckBtn: isCheckBtn,
                        isAdvanceBtn: isAdvanceBtn,
                        isLabelIncorrect: isLabelIncorrect
                    }};
                }}""")

                if outcome and outcome.get("isCorrect"):
                    self.log(f"  🎉 Phương án #{idx + 1} CHÍNH XÁC! Tiến hành chuyển tiếp...")
                    adv_btn = self.page.locator('button:has-text("Xem kết quả"), button:has-text("Câu hỏi tiếp theo"), button:has-text("Tiếp theo"), button[data-purpose="next-question-button"]:not(:has-text("Kiểm tra"))')
                    if adv_btn.count() > 0:
                        try:
                            adv_btn.first.click(timeout=1000)
                        except Exception:
                            pass
                        self.page.wait_for_timeout(2000)
                    solved = True
                    break
                else:
                    self.log(f"  ❌ Phương án #{idx + 1} chưa đúng, chuyển sang phương án tiếp theo...")

            if not solved:
                # Try skip if allowed
                skip = self.page.locator('button[data-purpose="skip-question-button"], button:has-text("Bỏ qua câu hỏi")')
                if skip.count() > 0:
                    self.log("Bỏ qua câu hỏi này...")
                    try:
                        skip.first.click()
                    except Exception:
                        pass
                    self.page.wait_for_timeout(2000)

            if not solved:
                # Try skip if allowed
                skip = self.page.locator('button[data-purpose="skip-question-button"], button:has-text("Bỏ qua câu hỏi")')
                if skip.count() > 0:
                    self.log("Bỏ qua câu hỏi này...")
                    try:
                        skip.first.click()
                    except Exception:
                        pass
                    self.page.wait_for_timeout(2000)

        self.log("Chờ bài trắc nghiệm ghi nhận hoàn thành...")
        return self.wait_for_lecture_completion(section_index, item_index, timeout_seconds=15, lecture_title=lecture_title)

    # =========================================================================
    # DISPATCH LECTURE BASED ON TYPE
    # =========================================================================
    def process_current_lecture(self, section_index: int, item_index: int, lecture_title: Optional[str] = None) -> bool:
        """Inspect the main player content and dispatch to video, article, or quiz handler."""
        if not self.page:
            return False

        self.dismiss_popups()
        self.page.wait_for_timeout(1000)

        # Pre-check: If this lecture is ALREADY verified completed in the sidebar, return True immediately!
        if self.is_lecture_completed(section_index, item_index, lecture_title=lecture_title):
            self.log(f"⚡ Bài học '{lecture_title or ''}' đã hoàn thành sẵn trên hệ thống. Tiếp tục bài tiếp theo!", "info")
            return True

        # PRIORITY 1: Check if lecture is Quiz by title or URL or Quiz elements FIRST!
        is_quiz = False
        if lecture_title and any(k in lecture_title.lower() for k in ["trắc nghiệm", "quiz", "kiểm tra", "practice"]):
            is_quiz = True
        elif "/quiz/" in (self.page.url or "") or "/practice/" in (self.page.url or ""):
            is_quiz = True
        else:
            quiz_btn = self.find_first_visible(sel.QUIZ_START_BUTTON, timeout=500)
            quiz_cont = self.find_first_visible(sel.QUIZ_CONTAINER, timeout=500)
            if quiz_btn or quiz_cont:
                is_quiz = True

        if is_quiz:
            return self.handle_quiz_lecture(section_index, item_index, lecture_title=lecture_title)

        # PRIORITY 2: Check for Video element
        video_el = self.page.locator('video').first
        if video_el.count() > 0:
            return self.handle_video_lecture(section_index, item_index, lecture_title=lecture_title)

        # PRIORITY 3: Check for Article container
        article_cont = self.find_first_visible(sel.ARTICLE_CONTAINER, timeout=1000)
        if article_cont:
            return self.handle_article_lecture(section_index, item_index, lecture_title=lecture_title)

        # Fallback: if no specific element matched, simulate reading dwell
        self.log("Không phát hiện định dạng đặc thù, áp dụng thời gian dừng đọc mặc định...")
        return self.handle_article_lecture(section_index, item_index, lecture_title=lecture_title)

    # =========================================================================
    # PHASE 5: RETURN TO LEARNING PATH
    # =========================================================================
    def return_to_learning_path(self):
        """Click the '< Quay lại lộ trình' button or navigate back to the Learning Path URL."""
        if not self.page:
            return

        self.log("🔙 Đang quay lại trang Lộ trình học tập...")
        self.set_status("Quay lại lộ trình học tập")

        back_btn = self.find_first_visible(sel.BACK_TO_LEARNING_PATH_BUTTONS, timeout=3000)
        if back_btn:
            self.log("Bấm nút '< Quay lại lộ trình'...")
            back_btn.click()
            try:
                self.page.wait_for_url("**/learning-paths/**", timeout=10000)
            except Exception:
                pass
        elif self.learning_path_url:
            self.log(f"Điều hướng trực tiếp về URL lộ trình: {self.learning_path_url}")
            self.page.goto(self.learning_path_url, wait_until="domcontentloaded")
        else:
            self.page.go_back()

        self.page.wait_for_timeout(2000)

    # =========================================================================
    # MAIN AUTOMATION LOOP
    # =========================================================================
    def run_automation_loop(self, target_url: Optional[str] = None):
        """
        Execute the full end-to-end multi-phase automation:
        - target_url: Optional Learning Path URL provided by the user/GUI
        - Phase 1 & 2: Traversal of Learning Path
        - Phase 3: Traversal of Sections in Course
        - Phase 4: Traversal and Completion of Lectures
        - Phase 5: Return to Learning Path and repeat until 100%.
        """
        self.is_running = True
        self.stop_event.clear()
        self.pause_event.set()

        try:
            if not self.page or self.page.is_closed():
                self.launch_browser(target_url or "https://fpl.udemy.com/")

            self.inject_in_page_hud()
            self.sync_active_page()

            # If user provided a target learning path URL, set and navigate if needed
            if target_url and target_url.strip():
                self.learning_path_url = target_url.strip()
                current_url = self.get_current_url()
                if not "/learning-paths/" in current_url and not "/learn/" in current_url:
                    self.log(f"🌐 Điều hướng trực tiếp tới Lộ trình học tập: {self.learning_path_url}", "info")
                    try:
                        self.page.goto(self.learning_path_url, wait_until="domcontentloaded", timeout=30000)
                        self.page.wait_for_timeout(2000)
                    except Exception as e:
                        self.log(f"Lưu ý điều hướng: {e}", "warning")

            # Record initial Learning Path URL if currently on one
            current_url = self.get_current_url()
            if "/learning-paths/" in current_url:
                self.learning_path_url = current_url
                self.log(f"Đã lưu URL Lộ trình học tập: {self.learning_path_url}")

            courses_completed_count = 0
            lectures_completed_count = 0

            while not self.stop_event.is_set():
                self.check_flow_control()
                self.sync_active_page()
                self.dismiss_popups()
                self.inject_in_page_hud()

                current_url = self.get_current_url()
                page_type = self._classify_current_page()

                self.log(f"📍 URL hiện tại: {current_url} → Phân loại: {page_type}", "debug")

                # -------------------------------------------------------------
                # SCENARIO 1: ON LEARNING PATH PAGE
                # -------------------------------------------------------------
                if page_type == "learning_path":
                    self.learning_path_url = current_url
                    self.set_status("Đang kiểm tra Lộ trình học tập...")
                    self._update_in_page_hud_status("Kiểm tra Lộ trình...")

                    # Check overall progress
                    progress = self.check_learning_path_progress()
                    self.log(f"📊 Tiến độ lộ trình hiện tại: {progress:.1f}%")
                    self.update_progress(learning_path_pct=progress)

                    if progress >= 100.0:
                        self.log("🎉 CHÚC MỪNG: Lộ trình học tập đã đạt 100% HOÀN THÀNH!", "info")
                        self.set_status("Hoàn thành 100%!")
                        self._update_in_page_hud_status("Hoàn thành 100%!")
                        break

                    # Scan and open the first uncompleted course
                    self.log("Đang quét danh sách khóa học trong lộ trình học tập...")
                    course_info = self.open_first_uncompleted_course()

                    if course_info.get("allCompleted") and progress >= 99.0:
                        self.log("🎉 CHÚC MỪNG: Lộ trình học tập đã đạt 100% HOÀN THÀNH!", "info")
                        self.set_status("Hoàn thành 100%!")
                        self._update_in_page_hud_status("Hoàn thành 100%!")
                        break

                    if course_info.get("found"):
                        course_title = course_info.get("title", "Khóa học")
                        course_idx = course_info.get("index", 0)
                        course_href = course_info.get("href", "")
                        total_c = course_info.get("totalCourses", 7)
                        done_c = course_info.get("completedCount", 0)
                        self.current_course_title = course_title
                        self.log(f"🎯 Phát hiện khóa học chưa hoàn thành: '{course_title}' (Vị trí #{course_idx + 1}/{total_c})")
                        self.log(f"👉 Đang mở khóa học: '{course_title}' (Đã xong {done_c}/{total_c} khóa)...")

                        # Wait for course player to load on either current page or new tab
                        loaded = False
                        for _ in range(3):
                            self.page.wait_for_timeout(1000)
                            self.sync_active_page()
                            if self.is_course_player_page():
                                loaded = True
                                break

                        # Fallback 1: Playwright Native Mouse Click by text/heading
                        if not loaded:
                            clean_title = course_title.split("-")[0].strip()
                            self.log(f"🖱️ Bấm vào khóa học: '{clean_title}' bằng Playwright Mouse Click...", "info")
                            try:
                                loc = self.page.locator(f'h3:has-text("{clean_title}"), h4:has-text("{clean_title}"), a:has-text("{clean_title}")').first
                                if loc.count() > 0:
                                    loc.scroll_into_view_if_needed(timeout=3000)
                                    loc.click(force=True, timeout=5000)
                            except Exception as e:
                                logger.debug(f"Locator click error: {e}")

                        # Check if loaded after Playwright click
                        if not loaded:
                            for _ in range(3):
                                self.page.wait_for_timeout(1000)
                                self.sync_active_page()
                                if self.is_course_player_page():
                                    loaded = True
                                    break

                        # Fallback 2: Direct URL navigation (The Ultimate Guarantee!)
                        if not loaded and course_href:
                            full_href = course_href if course_href.startswith("http") else f"https://fpl.udemy.com{course_href}"
                            self.log(f"🌐 Điều hướng trực tiếp tới URL khóa học: {full_href}", "info")
                            try:
                                self.page.goto(full_href, wait_until="domcontentloaded", timeout=25000)
                                self.page.wait_for_timeout(2000)
                                self.sync_active_page()
                            except Exception as e:
                                self.log(f"Lưu ý điều hướng: {e}", "warning")

                        # Check if landed on a Course Landing Page with "Tiếp tục học" / "Bắt đầu học" button
                        try:
                            start_btn = self.page.locator(
                                'button:has-text("Tiếp tục học"), a:has-text("Tiếp tục học"), '
                                'button:has-text("Bắt đầu học"), a:has-text("Bắt đầu học"), '
                                'button:has-text("Continue"), a:has-text("Continue"), '
                                '[data-purpose="start-or-continue-learning"]'
                            ).first
                            if start_btn.count() > 0 and start_btn.is_visible(timeout=2000):
                                self.log("Bấm nút 'Tiếp tục học' / 'Bắt đầu học' để vào giao diện học...", "info")
                                start_btn.click(force=True)
                                self.page.wait_for_timeout(2000)
                                self.sync_active_page()
                        except Exception:
                            pass

                        # Wait again for player
                        for _ in range(10):
                            self.page.wait_for_timeout(1000)
                            self.sync_active_page()
                            if self.is_course_player_page():
                                loaded = True
                                break
                    else:
                        self.log("Chưa phát hiện được khóa học cần làm, đang cuộn nhẹ trang để quét lại...", "warning")
                        try:
                            self.page.evaluate("window.scrollBy(0, 350);")
                        except Exception:
                            pass
                        self.sleep_with_check(2.0)
                        continue

                # -------------------------------------------------------------
                # SCENARIO 2: ON COURSE PLAYER PAGE
                # -------------------------------------------------------------
                elif page_type == "course_player":
                    self.set_status("Đang học khóa học...")
                    self.ensure_curriculum_sidebar_open()
                    self.ensure_only_selected_sections_enabled()

                    # Get sections
                    sections = self.get_sections_info()
                    if not sections:
                        self.log("Đang đợi danh sách nội dung khóa học tải...", "warning")
                        self.page.wait_for_timeout(2000)
                        sections = self.get_sections_info()

                    if not sections:
                        self.log("Không tìm thấy phần bài học nào trong thanh bên.", "warning")
                        self.sleep_with_check(3.0)
                        continue

                    all_sections_done = True
                    uncompleted_found_in_sections = False

                    for sec in sections:
                        self.check_flow_control()
                        sec_idx = sec["index"]
                        sec_title = sec["title"]
                        sec_key = sec.get("key", "")
                        completed_c = sec["completedCount"]
                        total_c = sec["totalCount"]
                        self.current_section_title = sec_title

                        if sec["isCompleted"]:
                            self.log(f"⏩ Bỏ qua phần đã xong: {sec_title} ({completed_c}/{total_c})")
                            continue

                        all_sections_done = False
                        uncompleted_found_in_sections = True
                        self.log(f"📂 Đang xử lý: {sec_title} ({completed_c}/{total_c})")

                        # Expand section if collapsed
                        if not sec["isExpanded"]:
                            self.expand_section(sec_idx, sec_key)
                            self.page.wait_for_timeout(1000)

                        # Get lectures inside this section
                        lectures = self.get_lectures_in_section(sec_idx, sec_key)
                        if not lectures:
                            self.expand_section(sec_idx, sec_key)
                            self.page.wait_for_timeout(1500)
                            lectures = self.get_lectures_in_section(sec_idx, sec_key)

                        for lec in lectures:
                            self.check_flow_control()
                            lec_idx = lec["itemIndex"]
                            lec_title = lec["title"]
                            self.current_lecture_title = lec_title

                            if lec["isChecked"]:
                                continue

                            self.log(f"▶️ Bài học: {lec_title}")
                            self._update_in_page_hud_status("Đang học...", lecture=lec_title)

                            # Click into lecture
                            self.click_lecture_item(sec_idx, lec_idx, lec_title)

                            # Process lecture content with up to 3 retries
                            success = False
                            for attempt in range(1, 4):
                                self.check_flow_control()
                                if attempt > 1:
                                    self.log(f"Thử lại bài học ({attempt}/3)...", "warning")

                                success = self.process_current_lecture(sec_idx, lec_idx, lec_title)
                                if success:
                                    break
                                self.page.wait_for_timeout(1000)

                            if success:
                                lectures_completed_count += 1
                                self.log(f"✅ Hoàn thành bài: {lec_title} (Tổng số bài xong: {lectures_completed_count})")
                                self.update_progress(lectures_done=lectures_completed_count)
                            else:
                                self.log(f"⚠️ Chưa xác nhận hoàn thành bài: {lec_title}. Tiếp tục bài kế tiếp.", "warning")

                    # Fallback direct scan: If sections were scanned but no incomplete section processed,
                    # or if the screen still shows an uncompleted lecture checkbox:
                    if not all_sections_done or not uncompleted_found_in_sections:
                        direct_item = self.find_and_click_first_uncompleted_lecture()
                        if direct_item:
                            lec_title = direct_item.get("title", "")
                            self.current_lecture_title = lec_title
                            self.log(f"▶️ Xử lý bài học chưa hoàn thành trực tiếp: {lec_title}")
                            self._update_in_page_hud_status("Đang học...", lecture=lec_title)
                            success = self.process_current_lecture(0, direct_item.get("index", 0), lec_title)
                            if success:
                                lectures_completed_count += 1
                                self.log(f"✅ Hoàn thành bài: {lec_title} (Tổng số bài xong: {lectures_completed_count})")
                                self.update_progress(lectures_done=lectures_completed_count)

                    # If all sections in this course are completed
                    if all_sections_done:
                        courses_completed_count += 1
                        self.log(f"🏆 ĐÃ HOÀN THÀNH KHÓA HỌC HIỆN TẠI! (Tổng số khóa xong: {courses_completed_count})", "info")
                        self.update_progress(courses_done=courses_completed_count)
                        self.return_to_learning_path()
                    else:
                        # Re-scan course sections or reload
                        self.page.wait_for_timeout(2000)

                else:
                    self.log(f"📍 Đang ở trang: {current_url} (loại: {page_type})", "warning")

                    # List all tabs for the user to understand what the bot sees
                    if self.context:
                        try:
                            tab_urls = []
                            for i, p in enumerate(self.context.pages):
                                if not p.is_closed():
                                    tab_urls.append(f"  Tab {i}: {self._safe_page_url(p)}")
                            if tab_urls:
                                self.log("Danh sách tab đang mở:\n" + "\n".join(tab_urls), "info")
                        except Exception:
                            pass

                    # Try to find learning path or course content on the CURRENT page
                    # even if the URL doesn't match (some Udemy SPA URLs may be misleading)
                    has_lp_content = False
                    has_course_content = False

                    try:
                        has_lp_content = self.page.locator('[data-purpose="path-step-container"], .path-step-container, a[href*="/course/"]').count() > 0
                    except Exception:
                        pass

                    try:
                        has_course_content = self.page.locator('[data-purpose="course-curriculum"], [data-purpose="section-panel"], video').count() > 0
                    except Exception:
                        pass

                    if has_lp_content:
                        self.log("⚡ Phát hiện nội dung Lộ trình học tập trên trang hiện tại (URL không khớp nhưng DOM chứa danh sách khóa học)!", "info")
                        # Treat as learning path page
                        progress = self.check_learning_path_progress()
                        self.log(f"📊 Tiến độ lộ trình: {progress:.1f}%")
                        self.update_progress(learning_path_pct=progress)

                        uncompleted_card = self.find_uncompleted_course_on_path()
                        if uncompleted_card:
                            self.log("Mở khóa học chưa hoàn thành...")
                            try:
                                uncompleted_card.click()
                            except Exception:
                                if hasattr(self, "_last_uncompleted_idx"):
                                    self.click_uncompleted_course_on_path(self._last_uncompleted_idx)
                            self.page.wait_for_timeout(3000)
                            continue

                    elif has_course_content:
                        self.log("⚡ Phát hiện nội dung khóa học trên trang hiện tại (URL không khớp nhưng DOM chứa curriculum)!", "info")
                        # Process as course player - fall through on next iteration
                        self.page.wait_for_timeout(1000)
                        continue

                    # If on any Udemy page, try to navigate to learning paths
                    if "fpl.udemy.com" in current_url:
                        nav_lp = self.find_first_visible(sel.LEARNING_PATHS_NAV_LINKS, timeout=2000)
                        if nav_lp:
                            self.log("Tự động bấm vào 'Lộ trình học tập' trên thanh điều hướng...", "info")
                            nav_lp.click()
                            self.page.wait_for_timeout(3000)
                            continue

                    self.log("Vui lòng mở trang Lộ trình học tập hoặc khóa học trên trình duyệt.", "warning")
                    self.sleep_with_check(3.0)

        except InterruptedError:
            self.log("Automation đã dừng theo yêu cầu của bạn.", "warning")
        except Exception as e:
            self.log(f"Lỗi không mong muốn trong quá trình thực thi: {e}", "error")
            logger.exception("Unexpected automation error")
        finally:
            self.is_running = False
            self.set_status("Đã dừng")
            self._update_in_page_hud_status("Đã dừng")
