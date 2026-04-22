"""
api.py — Python API Class
Semua method di sini dapat dipanggil langsung dari JavaScript
via window.pywebview.api.<method>()
"""

import os
import json
import subprocess
import threading

from utils import find_chrome, is_chrome_active, OUTPUT_FOLDER, CHROME_USER_DATA, make_filename
from scraper import TikTokScraper

try:
    from playwright.sync_api import sync_playwright
    PLAYWRIGHT_OK = True
except ImportError:
    PLAYWRIGHT_OK = False


class Api:
    def __init__(self):
        self._window  = None       # Di-set oleh main.py setelah window dibuat
        self._scraper = None
        self._thread  = None
        self._chrome_path = find_chrome()

    def set_window(self, window):
        self._window = window

    # ── Chrome Management ─────────────────────────────────────
    def launch_chrome(self) -> dict:
        """Buka Chrome dalam mode --remote-debugging-port=9222"""
        if not os.path.exists(self._chrome_path):
            return {"ok": False, "message": f"Chrome tidak ditemukan:\n{self._chrome_path}"}

        if is_chrome_active():
            return {"ok": True, "message": "Chrome Debug sudah berjalan di port 9222."}

        os.makedirs(CHROME_USER_DATA, exist_ok=True)
        cmd = [
            self._chrome_path,
            "--remote-debugging-port=9222",
            f"--user-data-dir={CHROME_USER_DATA}",
            "https://www.tiktok.com"
        ]
        try:
            subprocess.Popen(
                cmd,
                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
            return {"ok": True, "message": "Chrome berhasil dibuka! Silakan login ke TikTok."}
        except Exception as e:
            return {"ok": False, "message": f"Gagal buka Chrome: {e}"}

    def check_chrome(self) -> dict:
        """Cek apakah Chrome debug aktif."""
        active = is_chrome_active()
        if active:
            return {"ok": True,  "message": "Chrome aktif di port 9222"}
        else:
            return {"ok": False, "message": "Chrome Debug tidak terdeteksi"}

    def open_output_folder(self) -> None:
        """Buka folder hasil-scrapping/ di File Explorer."""
        os.makedirs(OUTPUT_FOLDER, exist_ok=True)
        try:
            os.startfile(OUTPUT_FOLDER)
        except AttributeError:
            subprocess.Popen(["xdg-open", OUTPUT_FOLDER])

    # ── Scraping Control ──────────────────────────────────────
    def start_scraping(self, params: dict) -> dict:
        """
        Mulai scraping. Spawn thread terpisah agar UI tidak freeze.
        params = {
            target      : str,
            mode        : "follower" | "following" | "video" | "comment",
            max_stagnant: int,
            delay       : float,
            enrich      : bool,
            max_enrich  : int | None
        }
        """
        if not PLAYWRIGHT_OK:
            return {"ok": False, "message": "playwright belum terinstall!\npip install playwright\nplaywright install chromium"}

        if self._thread and self._thread.is_alive():
            return {"ok": False, "message": "Scraping sudah berjalan."}

        target       = str(params.get("target", "")).strip().lstrip("@")
        mode         = str(params.get("mode", "follower"))
        max_stagnant = int(params.get("max_stagnant", 20))
        delay        = float(params.get("delay", 2.5))
        do_enrich    = bool(params.get("enrich", False))
        max_enrich   = params.get("max_enrich")
        if max_enrich is not None:
            try:
                max_enrich = int(max_enrich)
            except Exception:
                max_enrich = None

        if not target:
            return {"ok": False, "message": "Target tidak boleh kosong!"}

        # Preview nama file
        fname = make_filename(mode, target)
        if self._window:
            self._push("onLogMessage", {"msg": f"📝  File output: {fname}", "tag": "phase"})

        self._scraper = TikTokScraper(self._window)
        self._thread  = threading.Thread(
            target=self._scraper.run,
            args=(target, mode, do_enrich, max_enrich, max_stagnant, delay),
            daemon=True
        )
        self._thread.start()
        return {"ok": True, "message": f"Scraping dimulai: @{target} [{mode}]"}

    def stop_scraping(self) -> dict:
        """Hentikan scraping & simpan data saat ini ke .xlsx"""
        if self._scraper:
            self._scraper.stop()
            return {"ok": True, "message": "Menghentikan scraping..."}
        return {"ok": False, "message": "Tidak ada scraping yang berjalan."}

    # ── Getters ───────────────────────────────────────────────
    def get_output_folder(self) -> str:
        """Return path absolut folder output."""
        return OUTPUT_FOLDER

    def get_status(self) -> dict:
        """Return status saat ini."""
        running    = bool(self._thread and self._thread.is_alive())
        chrome_ok  = is_chrome_active()
        count      = 0
        if self._scraper:
            count = (len(self._scraper.all_users)
                     or len(self._scraper.all_videos)
                     or len(self._scraper.all_comments))
        return {"running": running, "count": count, "chrome_ok": chrome_ok}

    # ── Internal ──────────────────────────────────────────────
    def _push(self, fn: str, data: dict):
        try:
            if self._window:
                self._window.evaluate_js(
                    f"window.{fn}({json.dumps(data, ensure_ascii=False)})"
                )
        except Exception:
            pass
