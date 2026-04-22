"""
utils.py — Helper functions untuk TikTok Scraper
"""

import os
import urllib.request
from datetime import datetime

# ── Konfigurasi Tetap ────────────────────────────────────────
CDP_URL = "http://localhost:9222"

OUTPUT_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hasil-scrapping")

CHROME_PATHS = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    os.path.expanduser(r"~\AppData\Local\Google\Chrome\Application\chrome.exe"),
]
CHROME_USER_DATA = r"C:\temp\chrome_debug"


def find_chrome() -> str:
    for p in CHROME_PATHS:
        if os.path.exists(p):
            return p
    try:
        import winreg
        key = winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe"
        )
        val, _ = winreg.QueryValueEx(key, "")
        if os.path.exists(val):
            return val
    except Exception:
        pass
    return r"C:\Program Files\Google\Chrome\Application\chrome.exe"


def is_chrome_active() -> bool:
    try:
        urllib.request.urlopen(CDP_URL + "/json", timeout=2)
        return True
    except Exception:
        return False


def make_filename(mode: str, target: str, ext: str = "xlsx") -> str:
    """
    Format: [ddmmyyyy]-[tipe]-[nama-akun-target].xlsx
    Contoh : [22042026]-[follower]-[khaby.lame].xlsx
             [22042026]-[comment]-[7291038472918374].xlsx
    """
    date_str    = datetime.now().strftime("%d%m%Y")
    safe_target = "".join(c for c in target if c.isalnum() or c in "_-.").lower()

    mode_map = {
        "followers": "follower",
        "follower":  "follower",
        "following": "following",
        "video":     "video",
        "comment":   "comment",
    }
    tipe = mode_map.get(mode, mode)

    return f"[{date_str}]-[{tipe}]-[{safe_target}].{ext}"
