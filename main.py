"""
main.py — Entry Point TikTok Scraper Desktop
UI: PyWebView (WebView2/Edge Chromium)
"""

import os
import sys
import webview

from api import Api


def get_html_path() -> str:
    """Cari path index.html (support PyInstaller bundle & dev mode)."""
    if getattr(sys, "frozen", False):
        # Mode PyInstaller
        base = sys._MEIPASS
    else:
        base = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, "ui", "index.html")


def main():
    api    = Api()
    html   = get_html_path()

    window = webview.create_window(
        title    = "TikTok Scraper",
        url      = html,
        js_api   = api,
        width    = 1100,
        height   = 760,
        min_size = (900, 640),
        background_color = "#0f0f0f",
        text_select = False,
    )

    # Berikan referensi window ke API agar bisa push event ke JS
    api.set_window(window)

    webview.start(debug=False)


if __name__ == "__main__":
    main()
