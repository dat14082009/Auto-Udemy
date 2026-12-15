"""
test_automation.py - Automated Mock DOM & Unit Test Suite for UdemyBot.
Verifies all 5 phases of the automation engine against mock DOM pages mimicking
the exact structure of FPT Polytechnic Udemy Business.
"""

import os
import sys
import time
import socket
import threading
import unittest
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from playwright.sync_api import sync_playwright

import core.selectors as sel
from core.bot import UdemyBot

# Global mock server state
MOCK_STATE = {
    "lp_progress_pct": 28.57,
    "course_docker_completed": False,
    "current_lecture": "18",
    "item_18_done": False,  # Video
    "item_19_done": False,  # Article
    "item_20_done": False,  # Quiz
    "item_21_done": False,  # Video in Section 3
    "popup_dismissed": False,
}


def get_free_port():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class MockUdemyHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # Suppress standard logging to keep test console clean
        pass

    def do_GET(self):
        url_path = self.path

        if "/favicon" in url_path:
            self.send_response(204)
            self.end_headers()
            return

        if "/learning-paths/" in url_path:
            html = self.generate_learning_path_html()
            encoded = html.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(encoded)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(encoded)

        elif "/course/" in url_path:
            # Detect lecture id from path e.g. /lecture/18, /lecture/19, /lecture/20, /lecture/21
            for lec_id in ["18", "19", "20", "21"]:
                if f"lecture/{lec_id}" in url_path:
                    MOCK_STATE["current_lecture"] = lec_id
                    break

            html = self.generate_course_player_html()
            encoded = html.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(encoded)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(encoded)

        else:
            self.send_response(302)
            self.send_header("Location", "/learning-paths/poly-soa2042/")
            self.send_header("Content-Length", "0")
            self.send_header("Connection", "close")
            self.end_headers()

    def generate_learning_path_html(self) -> str:
        # Check if docker course is completed
        all_docker_done = (
            MOCK_STATE["item_18_done"]
            and MOCK_STATE["item_19_done"]
            and MOCK_STATE["item_20_done"]
            and MOCK_STATE["item_21_done"]
        )
        if all_docker_done:
            MOCK_STATE["course_docker_completed"] = True
            MOCK_STATE["lp_progress_pct"] = 100.0

        pct = MOCK_STATE["lp_progress_pct"]
        is_docker_done = MOCK_STATE["course_docker_completed"]

        docker_marker = (
            '<svg data-purpose="completed-icon" class="completed" fill="#a435f0" width="24" height="24"><polyline points="20 6 9 17 4 12"></polyline></svg>'
            if is_docker_done
            else '<svg class="uncompleted" width="24" height="24"><circle cx="12" cy="12" r="8" fill="none" stroke="#6a6f73" stroke-width="2"></circle></svg>'
        )

        html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>Poly - SOA2042 - Lộ trình học tập</title>
</head>
<body style="background:#1c1d1f; color:#fff; font-family:sans-serif;">
    <header>
        <a href="/learning-paths/poly-soa2042/" data-purpose="learning-paths-nav-item">Lộ trình học tập</a>
    </header>
    <div data-purpose="learning-path-progress">
        Tiến độ <span id="progress-text">{pct:.2f}% hoàn thành</span> ({'7/7' if pct >= 100 else '2/7'})
    </div>
    <div class="learning-path-timeline">
        <!-- Course 1: Completed -->
        <div data-purpose="path-step-container" class="path-step-container">
            <svg data-purpose="completed-icon" class="completed" fill="#a435f0" width="24" height="24"><polyline points="20 6 9 17 4 12"></polyline></svg>
            <h3>LPI Linux Essentials Certification Course</h3>
            <span>1 trong số 1 phần</span>
        </div>
        <!-- Course 2: Completed -->
        <div data-purpose="path-step-container" class="path-step-container">
            <svg data-purpose="completed-icon" class="completed" fill="#a435f0" width="24" height="24"><polyline points="20 6 9 17 4 12"></polyline></svg>
            <h3>The Perfect Nginx Server - Ubuntu (22.04) Edition</h3>
            <span>6 trong số 6 phần</span>
        </div>
        <!-- Course 3: Target Course -->
        <div data-purpose="path-step-container" class="path-step-container" id="course-docker">
            {docker_marker}
            <h3><a href="/course/docker-beginner/learn/lecture/18" data-purpose="course-card">Docker for the Absolute Beginner - Hands On - DevOps</a></h3>
            <span>{'7 trong số 7 phần' if is_docker_done else '4 trong số 7 phần'}</span>
        </div>
        <!-- Course 4: Uncompleted -->
        <div data-purpose="path-step-container" class="path-step-container">
            <svg class="uncompleted" width="24" height="24"><circle cx="12" cy="12" r="8" fill="none" stroke="#6a6f73" stroke-width="2"></circle></svg>
            <h3><a href="/course/google-workspace/learn/" data-purpose="course-card">Master Google Workspace: Google Docs, Forms, Sheets, Slides</a></h3>
            <span>6 trong số 8 phần</span>
        </div>
        <!-- Course 5: Uncompleted -->
        <div data-purpose="path-step-container" class="path-step-container">
            <svg class="uncompleted" width="24" height="24"><circle cx="12" cy="12" r="8" fill="none" stroke="#6a6f73" stroke-width="2"></circle></svg>
            <h3><a href="/course/crm-overview/learn/" data-purpose="course-card">CRM (Customer Relationship Management) Software Overview</a></h3>
            <span>8 trong số 12 phần</span>
        </div>
        <!-- Course 6: Uncompleted -->
        <div data-purpose="path-step-container" class="path-step-container">
            <svg class="uncompleted" width="24" height="24"><circle cx="12" cy="12" r="8" fill="none" stroke="#6a6f73" stroke-width="2"></circle></svg>
            <h3><a href="/course/hrm-course/learn/" data-purpose="course-card">Certification Course in Human Resource Management (HRM)</a></h3>
            <span>1 trong số 10 phần</span>
        </div>
        <!-- Course 7: Uncompleted -->
        <div data-purpose="path-step-container" class="path-step-container">
            <svg class="uncompleted" width="24" height="24"><circle cx="12" cy="12" r="8" fill="none" stroke="#6a6f73" stroke-width="2"></circle></svg>
            <h3><a href="/course/soa204/learn/" data-purpose="course-card">SOA204 - Phần mềm miễn phí và mã nguồn mở</a></h3>
            <span>2 trong số 2 phần</span>
        </div>
    </div>
</body>
</html>"""
        return html

    def generate_course_player_html(self) -> str:
        curr_lec = MOCK_STATE["current_lecture"]
        i18 = "checked" if MOCK_STATE["item_18_done"] else ""
        i19 = "checked" if MOCK_STATE["item_19_done"] else ""
        i20 = "checked" if MOCK_STATE["item_20_done"] else ""
        i21 = "checked" if MOCK_STATE["item_21_done"] else ""

        # Section 2 completed count
        sec2_done = 4 + (1 if MOCK_STATE["item_18_done"] else 0) + (1 if MOCK_STATE["item_19_done"] else 0) + (1 if MOCK_STATE["item_20_done"] else 0)
        sec3_done = 1 if MOCK_STATE["item_21_done"] else 0

        # Main player content based on current lecture
        main_content = ""
        if curr_lec == "18":
            main_content = """
            <div data-purpose="video-player" id="player-container">
                <h2>18. Demo - Accessing labs (Video)</h2>
                <video id="v-player" controls preload="metadata" style="width:600px; height:340px; background:#000;">
                </video>
                <div data-purpose="video-progress-bar" id="pbar" style="width:600px; height:12px; background:#555; cursor:pointer;">
                    <div style="width:20%; height:100%; background:#a435f0;"></div>
                </div>
                <script>
                    const v = document.getElementById('v-player');
                    Object.defineProperty(v, 'duration', { value: 120, writable: false });
                    Object.defineProperty(v, 'readyState', { value: 4, writable: false });
                    v.play = function() { return Promise.resolve(); };
                    // When seeked near end, trigger checkbox completion
                    v.addEventListener('seeking', function() {
                        if (v.currentTime >= 100) {
                            setTimeout(() => {
                                const chk = document.getElementById('chk-18');
                                if (chk) {
                                    chk.checked = true;
                                    chk.setAttribute('aria-checked', 'true');
                                }
                            }, 400);
                        }
                    });
                </script>
            </div>
            """
        elif curr_lec == "19":
            main_content = """
            <div data-purpose="safely-set-inner-html:article-view:content" style="height:2000px; padding:20px; background:#222; overflow-y:auto;">
                <h2>19. Course setup (Article/Document)</h2>
                <p>Welcome to Docker setup guide. Scroll to read...</p>
                <div style="height:1600px;"></div>
                <p>End of article. You have completed the setup.</p>
                <script>
                    function onScrollDone() {
                        setTimeout(() => {
                            const chk = document.getElementById('chk-19');
                            if (chk) {
                                chk.checked = true;
                                chk.setAttribute('aria-checked', 'true');
                            }
                        }, 200);
                    }
                    const c = document.querySelector('[data-purpose="safely-set-inner-html:article-view:content"]');
                    if (c) c.addEventListener('scroll', onScrollDone);
                    window.addEventListener('scroll', onScrollDone);
                    const p = document.querySelector('.player-area');
                    if (p) p.addEventListener('scroll', onScrollDone);
                </script>
            </div>
            """
        elif curr_lec == "20":
            main_content = """
            <div data-purpose="quiz-container" style="padding:20px;">
                <h2>20. Labs - Basic Docker Commands (Quiz)</h2>
                <button data-purpose="start-or-resume-quiz" id="start-q-btn" onclick="document.getElementById('q-box').style.display='block'; this.style.display='none';">Bắt đầu bài trắc nghiệm</button>
                <div id="q-box" style="display:none; margin-top:16px;">
                    <p>Câu 1: Câu lệnh nào liệt kê các container đang chạy?</p>
                    <label id="lbl-1"><input type="radio" name="q1" value="a" data-purpose="quiz-answer"> docker ps</label><br>
                    <label id="lbl-2"><input type="radio" name="q1" value="b" data-purpose="quiz-answer"> docker images</label><br>
                    <button data-purpose="next-question-button" id="sub-q-btn" onclick="submitQuiz()">Kiểm tra đáp án</button>
                </div>
                <script>
                    function submitQuiz() {
                        const btn = document.getElementById('sub-q-btn');
                        if (btn) btn.innerText = 'Xem kết quả';
                        const lbl1 = document.getElementById('lbl-1');
                        if (lbl1) lbl1.className = 'mc-quiz-answer--correct';
                        setTimeout(() => {
                            const chk = document.getElementById('chk-20');
                            if (chk) {
                                chk.checked = true;
                                chk.setAttribute('aria-checked', 'true');
                            }
                        }, 500);
                    }
                </script>
            </div>
            """
        elif curr_lec == "21":
            main_content = """
            <div data-purpose="video-player">
                <h2>21. Running Docker Containers (Video)</h2>
                <video id="v-player-21" controls preload="metadata" style="width:600px; height:340px; background:#000;">
                </video>
                <div data-purpose="video-progress-bar" style="width:600px; height:12px; background:#555;"></div>
                <script>
                    const v2 = document.getElementById('v-player-21');
                    Object.defineProperty(v2, 'duration', { value: 60, writable: false });
                    Object.defineProperty(v2, 'readyState', { value: 4, writable: false });
                    v2.play = function() { return Promise.resolve(); };
                    v2.addEventListener('seeking', function() {
                        if (v2.currentTime >= 50) {
                            setTimeout(() => {
                                const chk = document.getElementById('chk-21');
                                if (chk) {
                                    chk.checked = true;
                                    chk.setAttribute('aria-checked', 'true');
                                }
                            }, 400);
                        }
                    });
                </script>
            </div>
            """

        html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>Docker for the Absolute Beginner - Player</title>
    <style>
        body {{ margin:0; font-family:sans-serif; background:#1c1d1f; color:#fff; display:flex; flex-direction:column; height:100vh; }}
        header {{ height:50px; background:#2d2f31; display:flex; align-items:center; padding:0 16px; gap:20px; }}
        header a {{ color:#a435f0; text-decoration:none; font-weight:bold; }}
        .main-layout {{ display:flex; flex:1; overflow:hidden; }}
        .player-area {{ flex:1; overflow-y:auto; padding:20px; }}
        aside {{ width:360px; background:#18191c; border-left:1px solid #3e4143; display:flex; flex-direction:column; }}
        .curriculum-header {{ padding:12px 16px; border-bottom:1px solid #3e4143; }}
        .section-panel {{ border-bottom:1px solid #3e4143; }}
        .section-heading {{ width:100%; text-align:left; background:transparent; border:none; color:#fff; padding:12px 16px; cursor:pointer; display:flex; justify-content:space-between; font-weight:bold; }}
        .curriculum-items {{ list-style:none; margin:0; padding:0; }}
        .curriculum-item {{ padding:8px 16px; display:flex; align-items:center; gap:8px; border-top:1px solid #2d2f31; }}
        .curriculum-item a {{ color:#fff; text-decoration:none; font-size:13px; }}
    </style>
</head>
<body>
    <header>
        <a href="/learning-paths/poly-soa2042/" data-purpose="back-to-learning-path">&lt; Quay lại lộ trình</a>
        <span>Docker for the Absolute Beginner - Hands On - DevOps</span>
    </header>

    <div class="main-layout">
        <div class="player-area">
            {main_content}
        </div>

        <aside data-purpose="course-curriculum">
            <div class="curriculum-header">
                <h2 style="font-size:15px; margin:0 0 6px 0;">Nội dung khóa học</h2>
                <label style="font-size:12px; color:#aaa;">
                    <input type="checkbox" id="selected-sections" checked> Chỉ hiển thị các phần đã chọn
                </label>
            </div>

            <!-- Section 1 (Already complete) -->
            <div data-purpose="section-panel" class="section-panel">
                <button data-purpose="section-heading" class="section-heading" aria-expanded="false">
                    <span data-purpose="section-title">Phần 1: Introduction</span>
                    <span data-purpose="section-progress">13 / 13 | 24 phút</span>
                </button>
            </div>

            <!-- Section 2 (Incomplete, Collapsed initially) -->
            <div data-purpose="section-panel" class="section-panel" id="panel-sec-2">
                <button data-purpose="section-heading" class="section-heading" id="btn-sec-2" aria-expanded="false" onclick="toggleSec(2)">
                    <span data-purpose="section-title">Phần 2: Docker Commands</span>
                    <span data-purpose="section-progress" id="sec-2-prog">{sec2_done} / 7 | 19 phút</span>
                </button>
                <ul class="curriculum-items" id="items-sec-2" style="display:none;">
                    <li data-purpose="curriculum-item" class="curriculum-item"><input type="checkbox" checked disabled><a href="#">14. Basic Docker Commands</a></li>
                    <li data-purpose="curriculum-item" class="curriculum-item"><input type="checkbox" checked disabled><a href="#">15. Demo - Docker Commands Part - 1</a></li>
                    <li data-purpose="curriculum-item" class="curriculum-item"><input type="checkbox" checked disabled><a href="#">16. Demo - Docker Commands Part - 2</a></li>
                    <li data-purpose="curriculum-item" class="curriculum-item"><input type="checkbox" checked disabled><a href="#">17. Demo - Docker Commands Part - 3</a></li>
                    <li data-purpose="curriculum-item" class="curriculum-item" id="item-18">
                        <input type="checkbox" id="chk-18" {i18} onchange="markDone('18')">
                        <a href="/course/docker-beginner/learn/lecture/18" data-purpose="item-title">18. Demo - Accessing labs</a>
                    </li>
                    <li data-purpose="curriculum-item" class="curriculum-item" id="item-19">
                        <input type="checkbox" id="chk-19" {i19} onchange="markDone('19')">
                        <a href="/course/docker-beginner/learn/lecture/19" data-purpose="item-title">19. Course setup</a>
                    </li>
                    <li data-purpose="curriculum-item" class="curriculum-item" id="item-20">
                        <input type="checkbox" id="chk-20" {i20} onchange="markDone('20')">
                        <a href="/course/docker-beginner/learn/lecture/20" data-purpose="item-title">20. Labs - Basic Docker Commands</a>
                    </li>
                </ul>
            </div>

            <!-- Section 3 (Incomplete, Collapsed initially) -->
            <div data-purpose="section-panel" class="section-panel" id="panel-sec-3">
                <button data-purpose="section-heading" class="section-heading" id="btn-sec-3" aria-expanded="false" onclick="toggleSec(3)">
                    <span data-purpose="section-title">Phần 3: Docker Run Commands</span>
                    <span data-purpose="section-progress" id="sec-3-prog">{sec3_done} / 1 | 5 phút</span>
                </button>
                <ul class="curriculum-items" id="items-sec-3" style="display:none;">
                    <li data-purpose="curriculum-item" class="curriculum-item" id="item-21">
                        <input type="checkbox" id="chk-21" {i21} onchange="markDone('21')">
                        <a href="/course/docker-beginner/learn/lecture/21" data-purpose="item-title">21. Running Docker Containers</a>
                    </li>
                </ul>
            </div>
        </aside>
    </div>

    <!-- Simulated Prompt Modal (Auto-Dismiss Test) -->
    <div id="schedule-modal" style="display:{'none' if MOCK_STATE['popup_dismissed'] else 'block'}; position:fixed; top:20%; left:30%; background:#2d2f31; padding:20px; border-radius:8px; border:1px solid #a435f0; z-index:99999;">
        <p>Lên lịch thời gian học để duy trì thói quen</p>
        <button data-purpose="modal-dismiss-button" onclick="dismissModal()">Để sau</button>
    </div>

    <script>
        function toggleSec(num) {{
            const btn = document.getElementById('btn-sec-' + num);
            const ul = document.getElementById('items-sec-' + num);
            const isExp = btn.getAttribute('aria-expanded') === 'true';
            btn.setAttribute('aria-expanded', !isExp);
            ul.style.display = isExp ? 'none' : 'block';
        }}
        function dismissModal() {{
            document.getElementById('schedule-modal').style.display = 'none';
        }}
        function markDone(id) {{
            fetch('/mark-done?id=' + id);
        }}
    </script>
</body>
</html>"""
        return html


class SilentThreadingHTTPServer(ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        # Ignore normal client disconnects/aborts cleanly
        pass


class AutomationTestSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # 1. Start mock server
        cls.port = get_free_port()
        cls.server = SilentThreadingHTTPServer(("127.0.0.1", cls.port), MockUdemyHandler)
        cls.server.daemon_threads = True
        cls.server_thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.server_thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.port}"

        # 2. Launch headless browser using installed Chrome or Edge channel
        cls.playwright = sync_playwright().start()
        try:
            cls.browser = cls.playwright.chromium.launch(headless=True, channel="chrome")
        except Exception:
            cls.browser = cls.playwright.chromium.launch(headless=True, channel="msedge")
        cls.context = cls.browser.new_context()
        cls.page = cls.context.new_page()

    @classmethod
    def tearDownClass(cls):
        cls.page.close()
        cls.context.close()
        cls.browser.close()
        cls.playwright.stop()
        cls.server.shutdown()

    def setUp(self):
        # Reset MOCK_STATE before each test run to ensure strict isolation
        MOCK_STATE["lp_progress_pct"] = 28.57
        MOCK_STATE["course_docker_completed"] = False
        MOCK_STATE["current_lecture"] = "18"
        MOCK_STATE["item_18_done"] = False
        MOCK_STATE["item_19_done"] = False
        MOCK_STATE["item_20_done"] = False
        MOCK_STATE["item_21_done"] = False
        MOCK_STATE["popup_dismissed"] = False

        # Initialize Bot instance wired to test page
        self.bot = UdemyBot(
            seek_percentage=0.94,
            article_dwell_seconds=3,  # Speed up for test
            playback_rate=4.0,
            quiz_auto_solve=True,
            on_log=lambda m, lvl: print(f"  [TEST LOG] {m}"),
        )
        self.bot.page = self.page
        self.bot.context = self.context

    def test_01_syntax_compilation(self):
        """Phase 1 QA: Static & Syntax Verification."""
        import py_compile
        for f in [
            os.path.join("core", "selectors.py"),
            os.path.join("core", "bot.py"),
            os.path.join("gui", "classic_gui.py"),
            os.path.join("gui", "spatial_app.py"),
            "main.py",
        ]:
            self.assertTrue(os.path.exists(f), f"File {f} must exist.")
            py_compile.compile(f, doraise=True)

    def test_02_learning_path_detection_and_course_filtering(self):
        """Phase 2 QA: Assert completed courses skipped & uncompleted course detected."""
        self.page.goto(f"{self.base_url}/learning-paths/poly-soa2042/")
        self.assertTrue(self.bot.is_learning_path_page())

        progress = self.bot.check_learning_path_progress()
        self.assertAlmostEqual(progress, 28.57, places=1)

        uncompleted_loc = self.bot.find_uncompleted_course_on_path()
        self.assertIsNotNone(uncompleted_loc, "Must identify first uncompleted course on timeline.")

        course_info = self.bot.open_first_uncompleted_course()
        self.assertTrue(course_info.get("found"), "Should find uncompleted course.")
        self.assertEqual(course_info.get("index"), 2, "First uncompleted course must be Course #3 (index 2).")
        self.assertEqual(course_info.get("completedCount"), 2, "Must detect exactly 2 completed courses (Courses 1 and 2).")
        self.assertEqual(course_info.get("totalCourses"), 7, "Must detect all 7 courses on timeline.")
        self.assertIn("Docker", course_info.get("title", ""), "Title must match Course 3.")
        # Allow the click navigation to settle cleanly before next test
        try:
            self.page.wait_for_url("**/course/**", timeout=5000)
            self.page.wait_for_load_state("domcontentloaded", timeout=5000)
            self.page.wait_for_timeout(500)
        except Exception:
            pass

    def test_03_modal_popup_auto_dismissal(self):
        """Phase 3 QA: Verify modal auto-dismissal ('Lên lịch thời gian học')."""
        try:
            self.page.goto(f"{self.base_url}/course/docker-beginner/learn/lecture/18", wait_until="domcontentloaded")
        except Exception:
            self.page.wait_for_load_state("domcontentloaded")
        modal = self.page.locator('#schedule-modal')
        self.assertTrue(modal.is_visible(), "Modal should be initially visible.")

        self.bot.dismiss_popups()
        self.assertFalse(modal.is_visible(), "Modal should be automatically dismissed.")
        MOCK_STATE["popup_dismissed"] = True

    def test_04_section_accordion_expansion(self):
        """Phase 3 QA: Verify collapsed section expands upon request."""
        try:
            self.page.goto(f"{self.base_url}/course/docker-beginner/learn/lecture/18", wait_until="domcontentloaded")
        except Exception:
            self.page.wait_for_load_state("domcontentloaded")
        sections = self.bot.get_sections_info()
        self.assertEqual(len(sections), 3)

        # Section 1 is completed (13/13)
        self.assertTrue(sections[0]["isCompleted"])

        # Section 2 is incomplete (4/7) and collapsed
        self.assertFalse(sections[1]["isCompleted"])
        self.assertFalse(sections[1]["isExpanded"])

        # Expand section 2
        self.bot.expand_section(1)
        sections_after = self.bot.get_sections_info()
        self.assertTrue(sections_after[1]["isExpanded"], "Section 2 should now be expanded.")

    def test_05_video_lecture_seek_and_completion(self):
        """Phase 4 QA (CASE A): Verify video scrubbing and checkbox wait."""
        self.page.goto(f"{self.base_url}/course/docker-beginner/learn/lecture/18")
        self.bot.expand_section(1)

        # Confirm item 18 is initially unchecked
        self.assertFalse(self.bot.is_lecture_completed(1, 4))

        # Handle video lecture
        success = self.bot.handle_video_lecture(1, 4)
        self.assertTrue(success, "Video lecture handling should succeed.")
        MOCK_STATE["item_18_done"] = True

        # Confirm checkbox is now checked
        self.assertTrue(self.bot.is_lecture_completed(1, 4))

    def test_06_article_lecture_dwell_scroll_and_completion(self):
        """Phase 4 QA (CASE B): Verify article natural scrolling and completion."""
        self.page.goto(f"{self.base_url}/course/docker-beginner/learn/lecture/19")
        self.bot.expand_section(1)

        self.assertFalse(self.bot.is_lecture_completed(1, 5))
        success = self.bot.handle_article_lecture(1, 5)
        self.assertTrue(success, "Article lecture handling should succeed.")
        MOCK_STATE["item_19_done"] = True

        self.assertTrue(self.bot.is_lecture_completed(1, 5))

    def test_07_quiz_lecture_auto_solve_and_completion(self):
        """Phase 4 QA (CASE C): Verify quiz auto-solve and completion."""
        self.page.goto(f"{self.base_url}/course/docker-beginner/learn/lecture/20")
        self.bot.expand_section(1)

        self.assertFalse(self.bot.is_lecture_completed(1, 6))
        success = self.bot.handle_quiz_lecture(1, 6)
        self.assertTrue(success, "Quiz lecture handling should succeed.")
        MOCK_STATE["item_20_done"] = True

        self.assertTrue(self.bot.is_lecture_completed(1, 6))

    def test_08_return_to_learning_path_navigation(self):
        """Phase 5 QA: Verify '< Quay lại lộ trình' button returns to Learning Path."""
        self.page.goto(f"{self.base_url}/course/docker-beginner/learn/lecture/20")
        MOCK_STATE["item_18_done"] = True
        MOCK_STATE["item_19_done"] = True
        MOCK_STATE["item_20_done"] = True
        MOCK_STATE["item_21_done"] = True  # Mark all items complete

        self.bot.learning_path_url = f"{self.base_url}/learning-paths/poly-soa2042/"
        self.bot.return_to_learning_path()

        self.assertTrue(self.bot.is_learning_path_page(), "Should return to Learning Path page.")

        # Progress should now reflect 100%
        progress = self.bot.check_learning_path_progress()
        self.assertEqual(progress, 100.0, "Progress should reach 100% after all courses done.")

    def test_09_uncompleted_lecture_detection_and_auto_next(self):
        """Phase 4 QA: Verify skipping completed lectures (14-17) and auto-clicking next uncompleted lecture (18)."""
        # Reset mock state so item 18 is uncompleted initially
        MOCK_STATE["item_18_done"] = False
        self.page.goto(f"{self.base_url}/course/docker-beginner/learn/lecture/17")
        self.bot.expand_section(1)

        # 1. Verify get_sections_info deduplication (no duplicate sections)
        sections = self.bot.get_sections_info()
        self.assertEqual(len(sections), 3, "Must have exactly 3 unique sections without duplication.")

        # 2. Get lectures in Section 2 (index 1)
        lectures = self.bot.get_lectures_in_section(1)
        self.assertGreater(len(lectures), 0, "Should find lectures inside Section 2.")

        # 3. Find first uncompleted lecture in list
        uncompleted_lecs = [l for l in lectures if not l["isChecked"]]
        self.assertGreater(len(uncompleted_lecs), 0, "Should have uncompleted lectures.")
        first_uncompleted = uncompleted_lecs[0]
        self.assertIn("18", first_uncompleted["title"], "First uncompleted lecture must be Lecture 18.")

        # 4. Test direct uncompleted finder and clicker
        found_item = self.bot.find_and_click_first_uncompleted_lecture()
        self.assertIsNotNone(found_item, "Must find and click first uncompleted lecture directly.")
        self.assertIn("18", found_item.get("title", ""), "Direct click must target Lecture 18.")

    def test_10_click_uncompleted_course_fallback(self):
        """Phase 2 QA: Direct fallback click via bot.click_uncompleted_course_on_path()."""
        self.page.goto(f"{self.base_url}/learning-paths/poly-soa2042/")
        self.assertTrue(self.bot.is_learning_path_page())

        # Test clicking Course #3 (index 2) via fallback evaluator
        clicked = self.bot.click_uncompleted_course_on_path(2)
        self.assertTrue(clicked, "click_uncompleted_course_on_path(2) should return True for valid course.")

        # Ensure navigation was triggered
        self.page.wait_for_url("**/course/**", timeout=5000)
        self.page.wait_for_load_state("domcontentloaded", timeout=5000)
        self.assertIn("/course/", self.page.url, "Clicking course on path should navigate to /course/ URL.")

        # Test out-of-range index returns False safely without error
        self.page.goto(f"{self.base_url}/learning-paths/poly-soa2042/")
        invalid_clicked = self.bot.click_uncompleted_course_on_path(999)
        self.assertFalse(invalid_clicked, "click_uncompleted_course_on_path(999) should return False for out-of-range index.")

        # Test negative index returns False safely
        neg_clicked = self.bot.click_uncompleted_course_on_path(-1)
        self.assertFalse(neg_clicked, "click_uncompleted_course_on_path(-1) should return False for negative index.")

    def test_11_is_lecture_completed_guards(self):
        """Phase 4 QA: Verify guard against empty string or whitespace matching in is_lecture_completed()."""
        self.page.goto(f"{self.base_url}/course/docker-beginner/learn/lecture/18")
        self.bot.expand_section(1)

        # Item 18 is uncompleted initially
        MOCK_STATE["item_18_done"] = False

        # 1. Test empty string title does not falsely match completed items
        # Lecture 18 is not done, so passing empty/whitespace should not match any completed item
        self.assertFalse(self.bot.is_lecture_completed(1, 4, lecture_title=""))
        self.assertFalse(self.bot.is_lecture_completed(1, 4, lecture_title="   "))
        self.assertFalse(self.bot.is_lecture_completed(1, 4, lecture_title="\n\t"))
        self.assertFalse(self.bot.is_lecture_completed(1, 4, lecture_title=None))

        # 2. Test short title (<3 chars) does not match randomly
        self.assertFalse(self.bot.is_lecture_completed(1, 4, lecture_title="a"))
        self.assertFalse(self.bot.is_lecture_completed(1, 4, lecture_title="18"))

        # 3. Test accurate title matching when completed
        MOCK_STATE["item_18_done"] = True
        self.page.reload()
        self.bot.expand_section(1)
        self.assertTrue(self.bot.is_lecture_completed(1, 4, lecture_title="Bài 18: Dockerfile căn bản"))



if __name__ == "__main__":
    unittest.main(verbosity=2)
