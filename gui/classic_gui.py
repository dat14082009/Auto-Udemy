"""
gui.py - Modern Desktop Controller Interface for FPT Polytechnic Udemy Business Automation.
Built using CustomTkinter with standard Tkinter fallback.
Features:
- Direct Learning Path URL input with clipboard paste button
- Dedicated single-thread worker pattern ensuring Playwright stays in one thread
- Real-time status, statistics, and colored log console
"""

import sys
import queue
import datetime
import threading
import tkinter as tk
from tkinter import ttk, messagebox
from typing import Optional

# Try importing customtkinter, fallback to tkinter if not present
try:
    import customtkinter as ctk
    USE_CUSTOMTKINTER = True
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")
except ImportError:
    USE_CUSTOMTKINTER = False

from core.bot import UdemyBot


class UdemyAutomationGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("FPT Polytechnic Udemy Business - Auto Learning Suite")
        self.root.geometry("980x790")
        self.root.minsize(850, 680)

        # UI State variables
        default_lp_url = "https://fpl.udemy.com/learning-paths/12423213/"
        if USE_CUSTOMTKINTER:
            self.status_var = ctk.StringVar(value="Sẵn sàng")
            self.lp_url_var = ctk.StringVar(value=default_lp_url)
            self.courses_done_var = ctk.StringVar(value="0")
            self.lectures_done_var = ctk.StringVar(value="0")
            self.lp_progress_var = ctk.StringVar(value="0.0%")
            self.seek_pct_var = ctk.DoubleVar(value=0.99)
            self.dwell_time_var = ctk.IntVar(value=1)
            self.speed_var = ctk.StringVar(value="4.0x")
            self.quiz_auto_var = ctk.BooleanVar(value=True)
        else:
            self.status_var = tk.StringVar(value="Sẵn sàng")
            self.lp_url_var = tk.StringVar(value=default_lp_url)
            self.courses_done_var = tk.StringVar(value="0")
            self.lectures_done_var = tk.StringVar(value="0")
            self.lp_progress_var = tk.StringVar(value="0.0%")
            self.seek_pct_var = tk.DoubleVar(value=0.99)
            self.dwell_time_var = tk.IntVar(value=1)
            self.speed_var = tk.StringVar(value="4.0x")
            self.quiz_auto_var = tk.BooleanVar(value=True)

        self.log_queue = queue.Queue()
        self.cmd_queue = queue.Queue()
        self.bot: Optional[UdemyBot] = None

        self._build_ui()
        self._start_log_consumer()
        self._get_or_create_bot()

        # Start the dedicated single worker thread where Playwright lives exclusively
        self.worker_thread = threading.Thread(target=self._worker_loop, daemon=True)
        self.worker_thread.start()

    def _build_ui(self):
        """Construct the entire visual layout."""
        if USE_CUSTOMTKINTER:
            self._build_customtkinter_ui()
        else:
            self._build_standard_tkinter_ui()

    # =========================================================================
    # CUSTOMTKINTER MODERN UI
    # =========================================================================
    def _build_customtkinter_ui(self):
        # 1. Header Frame
        header = ctk.CTkFrame(self.root, corner_radius=10, fg_color="#18191c")
        header.pack(fill="x", padx=16, pady=(16, 6))

        title_lbl = ctk.CTkLabel(
            header,
            text="🎓 FPT POLYTECHNIC UDEMY BUSINESS AUTOMATION",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color="#c084fc"
        )
        title_lbl.pack(anchor="w", padx=16, pady=(10, 2))

        sub_lbl = ctk.CTkLabel(
            header,
            text="⚡ Tối ưu tốc độ cao: Tua video 99% (Tốc độ 4.0x) • Tự động lướt tài liệu • Tự động giải Quiz • Duyệt lộ trình",
            font=ctk.CTkFont(size=12),
            text_color="#9ca3af"
        )
        sub_lbl.pack(anchor="w", padx=16, pady=(0, 10))

        # 2. Learning Path URL Input Frame
        url_frame = ctk.CTkFrame(self.root, corner_radius=10, fg_color="#18191c")
        url_frame.pack(fill="x", padx=16, pady=(0, 6))

        url_lbl = ctk.CTkLabel(
            url_frame,
            text="🎯 URL Lộ trình học tập:",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#c084fc"
        )
        url_lbl.pack(side="left", padx=(14, 6), pady=8)

        self.url_entry = ctk.CTkEntry(
            url_frame,
            textvariable=self.lp_url_var,
            font=ctk.CTkFont(family="Consolas", size=12),
            placeholder_text="https://fpl.udemy.com/learning-paths/...",
            height=34
        )
        self.url_entry.pack(side="left", fill="x", expand=True, padx=6, pady=8)

        self.btn_paste_url = ctk.CTkButton(
            url_frame,
            text="📋 Dán URL",
            width=85,
            height=34,
            command=self._paste_clipboard_url,
            fg_color="#374151",
            hover_color="#4b5563",
            font=ctk.CTkFont(size=12)
        )
        self.btn_paste_url.pack(side="right", padx=(6, 14), pady=8)

        # 3. Main Action Controls Frame (Symmetrical 2x2 Grid)
        control_frame = ctk.CTkFrame(self.root, corner_radius=10, fg_color="#18191c")
        control_frame.pack(fill="x", padx=16, pady=6)
        control_frame.grid_columnconfigure((0, 1), weight=1)

        # Top Row: Primary Actions
        self.btn_open_browser = ctk.CTkButton(
            control_frame,
            text="🌐 1. Mở Trình Duyệt / Đăng Nhập",
            command=self.on_open_browser,
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color="#3b82f6",
            hover_color="#2563eb",
            height=42,
            corner_radius=8
        )
        self.btn_open_browser.grid(row=0, column=0, sticky="ew", padx=(14, 6), pady=(12, 5))

        self.btn_start = ctk.CTkButton(
            control_frame,
            text="🚀 2. Bắt Đầu / Tiếp Tục Tự Động Hóa",
            command=self.on_start,
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color="#8b5cf6",
            hover_color="#7c3aed",
            height=42,
            corner_radius=8
        )
        self.btn_start.grid(row=0, column=1, sticky="ew", padx=(6, 14), pady=(12, 5))

        # Bottom Row: Flow Controls
        self.btn_pause = ctk.CTkButton(
            control_frame,
            text="⏸️ Tạm Dừng",
            command=self.on_toggle_pause,
            fg_color="#eab308",
            hover_color="#ca8a04",
            text_color="#000000",
            font=ctk.CTkFont(size=12, weight="bold"),
            state="disabled",
            height=36,
            corner_radius=8
        )
        self.btn_pause.grid(row=1, column=0, sticky="ew", padx=(14, 6), pady=(5, 12))

        self.btn_stop = ctk.CTkButton(
            control_frame,
            text="⏹️ Dừng Lại",
            command=self.on_stop,
            fg_color="#ef4444",
            hover_color="#dc2626",
            font=ctk.CTkFont(size=12, weight="bold"),
            state="disabled",
            height=36,
            corner_radius=8
        )
        self.btn_stop.grid(row=1, column=1, sticky="ew", padx=(6, 14), pady=(5, 12))

        # 4. Status & Statistics Dashboard Card
        stat_frame = ctk.CTkFrame(self.root, corner_radius=10, fg_color="#18191c")
        stat_frame.pack(fill="x", padx=16, pady=4)
        stat_frame.grid_columnconfigure((0, 1, 2, 3), weight=1)

        def make_stat(parent, col, title, var, color):
            box = ctk.CTkFrame(parent, fg_color="transparent")
            box.grid(row=0, column=col, sticky="nsew", pady=6)
            ctk.CTkLabel(box, text=title, font=ctk.CTkFont(size=11), text_color="#9ca3af").pack()
            ctk.CTkLabel(box, textvariable=var, font=ctk.CTkFont(size=16, weight="bold"), text_color=color).pack()

        make_stat(stat_frame, 0, "Trạng Thái", self.status_var, "#38bdf8")
        make_stat(stat_frame, 1, "Tiến Độ Lộ Trình", self.lp_progress_var, "#a855f7")
        make_stat(stat_frame, 2, "Khóa Học Đã Xong", self.courses_done_var, "#34d399")
        make_stat(stat_frame, 3, "Bài Học Đã Xong", self.lectures_done_var, "#f59e0b")

        # 5. Real-Time Log Console
        log_header = ctk.CTkFrame(self.root, fg_color="transparent")
        log_header.pack(fill="x", padx=16, pady=(6, 0))

        ctk.CTkLabel(log_header, text="📋 NHẬT KÝ HOẠT ĐỘNG THỜI GIAN THỰC", font=ctk.CTkFont(size=12, weight="bold")).pack(side="left")

        ctk.CTkButton(
            log_header,
            text="Xóa log",
            width=65,
            height=24,
            command=self.clear_logs,
            fg_color="#374151",
            hover_color="#4b5563",
            font=ctk.CTkFont(size=11)
        ).pack(side="right")

        self.log_textbox = ctk.CTkTextbox(
            self.root,
            corner_radius=10,
            font=ctk.CTkFont(family="Consolas", size=12),
            fg_color="#0f172a",
            text_color="#e2e8f0"
        )
        self.log_textbox.pack(fill="both", expand=True, padx=16, pady=(4, 16))

    # =========================================================================
    # STANDARD TKINTER FALLBACK UI
    # =========================================================================
    def _build_standard_tkinter_ui(self):
        header = tk.Frame(self.root, bg="#2d3748", padx=12, pady=10)
        header.pack(fill="x", padx=10, pady=5)
        tk.Label(header, text="🎓 FPT POLYTECHNIC UDEMY BUSINESS AUTOMATION", font=("Arial", 14, "bold"), fg="#c084fc", bg="#2d3748").pack(anchor="w")

        # URL Frame
        url_frame = tk.Frame(self.root, padx=10, pady=5)
        url_frame.pack(fill="x", padx=10, pady=5)
        tk.Label(url_frame, text="URL Lộ trình: ", font=("Arial", 10, "bold")).pack(side="left")
        self.url_entry = tk.Entry(url_frame, textvariable=self.lp_url_var, font=("Consolas", 10))
        self.url_entry.pack(side="left", fill="x", expand=True, padx=5)

        # Buttons (2x2 Grid)
        btn_frame = tk.Frame(self.root, padx=10, pady=5)
        btn_frame.pack(fill="x", padx=10, pady=5)
        btn_frame.grid_columnconfigure((0, 1), weight=1)

        self.btn_open_browser = tk.Button(btn_frame, text="🌐 1. Mở Trình Duyệt / Đăng Nhập", command=self.on_open_browser, bg="#3b82f6", fg="white", font=("Arial", 10, "bold"), height=2)
        self.btn_open_browser.grid(row=0, column=0, sticky="ew", padx=4, pady=3)

        self.btn_start = tk.Button(btn_frame, text="🚀 2. Bắt Đầu / Tiếp Tục Tự Động Hóa", command=self.on_start, bg="#8b5cf6", fg="white", font=("Arial", 10, "bold"), height=2)
        self.btn_start.grid(row=0, column=1, sticky="ew", padx=4, pady=3)

        self.btn_pause = tk.Button(btn_frame, text="⏸️ Tạm Dừng", command=self.on_toggle_pause, bg="#eab308", fg="black", font=("Arial", 10, "bold"), state="disabled", height=2)
        self.btn_pause.grid(row=1, column=0, sticky="ew", padx=4, pady=3)

        self.btn_stop = tk.Button(btn_frame, text="⏹️ Dừng Lại", command=self.on_stop, bg="#ef4444", fg="white", font=("Arial", 10, "bold"), state="disabled", height=2)
        self.btn_stop.grid(row=1, column=1, sticky="ew", padx=4, pady=3)

        self.log_textbox = tk.Text(self.root, font=("Consolas", 10), bg="#1e293b", fg="#e2e8f0")
        self.log_textbox.pack(fill="both", expand=True, padx=10, pady=10)

    # =========================================================================
    # EVENT HANDLERS & LOGIC
    # =========================================================================
    def _paste_clipboard_url(self):
        """Paste URL from system clipboard into input entry."""
        try:
            cb = self.root.clipboard_get()
            if cb and ("fpl.udemy.com" in cb or "udemy.com" in cb):
                self.lp_url_var.set(cb.strip())
                self.add_log(f"Đã dán URL từ clipboard: {cb.strip()}", "info")
            elif cb:
                self.lp_url_var.set(cb.strip())
        except Exception:
            pass

    def _get_or_create_bot(self) -> UdemyBot:
        """Create bot instance if not already existing, strictly within worker thread."""
        if not self.bot:
            self.bot = UdemyBot(
                user_data_dir="./user_data_dir",
                seek_percentage=0.99,
                article_dwell_seconds=1,
                playback_rate=4.0,
                quiz_auto_solve=True,
                on_log=self.add_log,
                on_status_change=self.set_status,
                on_progress_update=self.on_progress_update,
            )
        return self.bot

    # =========================================================================
    # DEDICATED PERSISTENT WORKER THREAD
    # =========================================================================
    def _worker_loop(self):
        """
        Runs continuously in a single thread. All Playwright interactions
        (launch, navigation, scraping, clicking) execute exclusively here.
        This prevents Playwright greenlet errors and ensures CDP updates are live.
        """
        while True:
            cmd, payload = self.cmd_queue.get()
            try:
                if cmd == "LAUNCH_BROWSER":
                    target_url = payload or "https://fpl.udemy.com/"
                    self.add_log(f"Đang khởi động trình duyệt Google Chrome/MS Edge...", "info")
                    bot = self._get_or_create_bot()
                    bot.launch_browser(target_url)
                    self.add_log("Trình duyệt đã sẵn sàng!", "info")
                    self.add_log("Hãy đăng nhập Google nếu chưa đăng nhập, sau đó bấm '🚀 2. Bắt Đầu'.", "info")

                elif cmd == "START_AUTOMATION":
                    target_lp_url = payload
                    bot = self._get_or_create_bot()
                    self.add_log(f"Bắt đầu quy trình tự động hóa...", "info")
                    bot.run_automation_loop(target_url=target_lp_url)

                elif cmd == "PAUSE":
                    if self.bot:
                        self.bot.pause()

                elif cmd == "RESUME":
                    if self.bot:
                        self.bot.resume()

                elif cmd == "STOP":
                    if self.bot:
                        self.bot.stop()

                elif cmd == "QUIT":
                    if self.bot:
                        self.bot.stop()
                        self.bot.close()
                    break

            except Exception as e:
                self.add_log(f"Lỗi worker: {e}", "error")
            finally:
                if cmd == "START_AUTOMATION":
                    self.root.after(0, self._on_automation_finished)

    def on_open_browser(self):
        """Dispatch browser launch command to worker thread."""
        target_url = self.lp_url_var.get().strip() or "https://fpl.udemy.com/"
        self.cmd_queue.put(("LAUNCH_BROWSER", target_url))

    def on_start(self):
        """Dispatch start automation command to worker thread."""
        bot = self._get_or_create_bot()
        if bot.is_running:
            if not bot.pause_event.is_set():
                bot.resume()
                if USE_CUSTOMTKINTER:
                    self.btn_pause.configure(text="⏸️ Tạm Dừng", fg_color="#eab308", hover_color="#ca8a04", text_color="#000000")
                else:
                    self.btn_pause.configure(text="⏸️ Tạm Dừng", bg="#eab308", fg="black")
            return

        target_lp_url = self.lp_url_var.get().strip()

        # Update button states
        if USE_CUSTOMTKINTER:
            self.btn_start.configure(state="disabled")
            self.btn_pause.configure(state="normal", text="⏸️ Tạm Dừng", fg_color="#eab308", hover_color="#ca8a04", text_color="#000000")
            self.btn_stop.configure(state="normal")
        else:
            self.btn_start.configure(state="disabled")
            self.btn_pause.configure(state="normal", text="⏸️ Tạm Dừng", bg="#eab308", fg="black")
            self.btn_stop.configure(state="normal")

        self.cmd_queue.put(("START_AUTOMATION", target_lp_url))

    def _on_automation_finished(self):
        if USE_CUSTOMTKINTER:
            self.btn_start.configure(state="normal")
            self.btn_pause.configure(state="disabled", text="⏸️ Tạm Dừng", fg_color="#eab308", hover_color="#ca8a04", text_color="#000000")
            self.btn_stop.configure(state="disabled")
        else:
            self.btn_start.configure(state="normal")
            self.btn_pause.configure(state="disabled", text="⏸️ Tạm Dừng", bg="#eab308", fg="black")
            self.btn_stop.configure(state="disabled")

    def on_toggle_pause(self):
        """Toggle pause/resume state directly and immediately."""
        bot = self._get_or_create_bot()
        if bot.pause_event.is_set():
            bot.pause()
            if USE_CUSTOMTKINTER:
                self.btn_pause.configure(text="▶️ Tiếp Tục", fg_color="#22c55e", hover_color="#16a34a", text_color="#ffffff")
            else:
                self.btn_pause.configure(text="▶️ Tiếp Tục", bg="#22c55e", fg="white")
        else:
            bot.resume()
            if USE_CUSTOMTKINTER:
                self.btn_pause.configure(text="⏸️ Tạm Dừng", fg_color="#eab308", hover_color="#ca8a04", text_color="#000000")
            else:
                self.btn_pause.configure(text="⏸️ Tạm Dừng", bg="#eab308", fg="black")

    def on_stop(self):
        """Stop automation immediately."""
        bot = self._get_or_create_bot()
        bot.stop()
        if USE_CUSTOMTKINTER:
            self.btn_pause.configure(state="disabled", text="⏸️ Tạm Dừng", fg_color="#eab308", hover_color="#ca8a04", text_color="#000000")
            self.btn_stop.configure(state="disabled")
            self.btn_start.configure(state="normal")
        else:
            self.btn_pause.configure(state="disabled", text="⏸️ Tạm Dừng", bg="#eab308", fg="black")
            self.btn_stop.configure(state="disabled")
            self.btn_start.configure(state="normal")

    def set_status(self, status: str):
        self.status_var.set(status)

    def on_progress_update(self, data: dict):
        if "courses_done" in data:
            self.courses_done_var.set(str(data["courses_done"]))
        if "lectures_done" in data:
            self.lectures_done_var.set(str(data["lectures_done"]))
        if "learning_path_pct" in data:
            self.lp_progress_var.set(f"{data['learning_path_pct']:.1f}%")

    def add_log(self, message: str, level: str = "info"):
        now_str = datetime.datetime.now().strftime("%H:%M:%S")
        prefix = f"[{now_str}]"
        self.log_queue.put((prefix, message, level))

    def _start_log_consumer(self):
        """Periodic consumer pulling logs from queue to the UI text widget."""
        try:
            while not self.log_queue.empty():
                prefix, message, level = self.log_queue.get_nowait()
                line = f"{prefix} [{level.upper()}] {message}\n"
                if USE_CUSTOMTKINTER:
                    self.log_textbox.insert("end", line)
                    self.log_textbox.see("end")
                else:
                    self.log_textbox.insert("end", line)
                    self.log_textbox.see("end")
        except Exception:
            pass
        self.root.after(100, self._start_log_consumer)

    def clear_logs(self):
        if USE_CUSTOMTKINTER:
            self.log_textbox.delete("1.0", "end")
        else:
            self.log_textbox.delete("1.0", "end")

    def on_close(self):
        """Window close event handler."""
        self.cmd_queue.put(("QUIT", None))
        if hasattr(self, "worker_thread") and self.worker_thread.is_alive():
            try:
                self.worker_thread.join(timeout=3.0)
            except Exception:
                pass
        self.root.destroy()
        sys.exit(0)


if __name__ == "__main__":
    from main import main
    main()

