"""
main.py - Application Entry Point for FPT Polytechnic Udemy Business Automation.
Launches the 3D Spatial & Tactile Desktop Dashboard (pywebview WebView2 with Three.js).
Falls back to Tkinter GUI if pywebview is unavailable.
"""

import sys
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)

def main():
    try:
        from gui.spatial_app import run_spatial_app
        return run_spatial_app()
    except Exception as e:
        logging.warning(f"Spatial 3D UI unavailable ({e}), falling back to desktop GUI...")
        try:
            import customtkinter as ctk
            root = ctk.CTk()
        except ImportError:
            import tkinter as tk
            root = tk.Tk()

        from gui.classic_gui import UdemyAutomationGUI
        app = UdemyAutomationGUI(root)
        root.protocol("WM_DELETE_WINDOW", app.on_close)
        root.mainloop()

if __name__ == "__main__":
    sys.exit(main() or 0)
