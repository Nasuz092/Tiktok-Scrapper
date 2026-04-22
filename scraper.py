"""
scraper.py — TikTok Scraper Engine
Mendukung tiga mode:
  A. follower / following  → username, bio, stats, top 5 konten
  B. video                 → hingga 1000 video dari profil target
  C. comment               → komentar + reply dari single video
"""

import re
import time
import json
import threading
from datetime import datetime, timezone

try:
    from playwright.sync_api import sync_playwright
    PLAYWRIGHT_OK = True
except ImportError:
    PLAYWRIGHT_OK = False

from utils import CDP_URL
import output as out_handler


# ══════════════════════════════════════════════════════════════
#  Helper
# ══════════════════════════════════════════════════════════════
def _ts_to_str(ts) -> str:
    """Konversi Unix timestamp ke string tanggal."""
    try:
        return datetime.fromtimestamp(int(ts), tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return str(ts)


def _extract_video_id(url_or_id: str) -> str:
    """Ekstrak video ID dari URL TikTok atau kembalikan as-is jika sudah ID."""
    m = re.search(r"/video/(\d+)", url_or_id)
    return m.group(1) if m else url_or_id.strip()


# ══════════════════════════════════════════════════════════════
#  Scraper Engine
# ══════════════════════════════════════════════════════════════
class TikTokScraper:
    POPUP_SELS = [
        "div[class*='DivUserListContainer']",
        "div[class*='DivFollowerContainer']",
        "div[class*='DivScrollWrapper']",
        "[role='dialog'] div[style*='overflow']",
        "section[role='dialog'] > div > div",
    ]

    def __init__(self, window):
        """
        window: pywebview window object (untuk push JS events).
        """
        self._window = window
        self.running  = False
        self.lock     = threading.Lock()

        # State per-session
        self.all_users    = []
        self.all_videos   = []
        self.all_comments = []
        self.seen_ids     = set()

    # ── JS Push Helpers ───────────────────────────────────────
    def _log(self, msg: str, tag: str = "info"):
        self._push("onLogMessage", {"msg": msg, "tag": tag})

    def _count(self, value: int):
        self._push("onCountUpdate", {"value": value})

    def _progress(self, value: float = -1, text: str = ""):
        self._push("onProgress", {"value": value, "text": text})

    def _status(self, text: str):
        self._push("onStatus", {"text": text})

    def _done(self, file: str = "", count: int = 0, success: bool = True):
        self._push("onScrapingDone", {"file": file, "count": count, "success": success})

    def _push(self, fn: str, data: dict):
        try:
            self._window.evaluate_js(f"window.{fn}({json.dumps(data, ensure_ascii=False)})")
        except Exception:
            pass

    # ── Control ───────────────────────────────────────────────
    def stop(self):
        self.running = False

    # ══════════════════════════════════════════════════════════
    #  MODE A: Follower / Following
    # ══════════════════════════════════════════════════════════
    def _parse_user_list(self, user_list: list) -> int:
        added = 0
        for item in user_list:
            if not isinstance(item, dict):
                continue
            user  = item.get("user") or item
            stats = item.get("stats") or {}
            if not isinstance(user, dict):
                continue
            uid = str(user.get("id") or user.get("uid") or "")
            if not uid:
                continue
            with self.lock:
                if uid in self.seen_ids:
                    continue
                self.seen_ids.add(uid)
                unique_id = user.get("uniqueId") or user.get("unique_id") or ""
                self.all_users.append({
                    "Username"       : unique_id,
                    "Bio"            : user.get("signature") or "",
                    "FollowerCount"  : stats.get("followerCount")  or stats.get("follower_count")  or 0,
                    "FollowingCount" : stats.get("followingCount") or stats.get("following_count") or 0,
                    "VideoCount"     : stats.get("videoCount")     or stats.get("video_count")     or 0,
                    # Top 5 konten — diisi saat enrich
                    "TopVideo1_URL"  : "", "TopVideo1_Views": "", "TopVideo1_Likes": "",
                    "TopVideo2_URL"  : "", "TopVideo2_Views": "", "TopVideo2_Likes": "",
                    "TopVideo3_URL"  : "", "TopVideo3_Views": "", "TopVideo3_Likes": "",
                    "TopVideo4_URL"  : "", "TopVideo4_Views": "", "TopVideo4_Likes": "",
                    "TopVideo5_URL"  : "", "TopVideo5_Views": "", "TopVideo5_Likes": "",
                })
                added += 1
        return added

    def _on_response_follower(self, response):
        if not self.running:
            return
        url = response.url
        if not any(k in url for k in ["follower", "following", "userList", "user/list"]):
            return
        try:
            data = response.json()
            user_list = (
                data.get("userList")
                or data.get("followers")
                or data.get("followings")
                or (data.get("data") or {}).get("userList")
                or []
            )
            if isinstance(user_list, list) and user_list:
                added = self._parse_user_list(user_list)
                if added > 0:
                    self._log(f"✅  +{added} akun baru  (Total: {len(self.all_users)})", "success")
                    self._count(len(self.all_users))
        except Exception:
            pass

    def _find_scrollable(self, page):
        for sel in self.POPUP_SELS:
            try:
                el = page.query_selector(sel)
                if el:
                    sh = page.evaluate(f"""
                        () => {{
                            const el = document.querySelector(`{sel}`);
                            return el ? el.scrollHeight : 0;
                        }}
                    """)
                    if sh > 300:
                        return sel
            except Exception:
                pass
        return None

    def _scroll_popup(self, page, max_stagnant=20, scroll_delay=2.5):
        stagnant   = 0
        last_count = 0
        self._log("🔄  Auto-scroll dimulai...", "phase")

        while self.running and stagnant < max_stagnant:
            sel = self._find_scrollable(page)
            if sel:
                page.evaluate(f"""
                    () => {{
                        const el = document.querySelector(`{sel}`);
                        if (!el) return;
                        el.scrollTop = el.scrollHeight;
                        setTimeout(() => {{ el.scrollTop -= 500; }}, 350);
                        setTimeout(() => {{ el.scrollTop = el.scrollHeight; }}, 850);
                    }}
                """)
            else:
                page.mouse.wheel(0, 700)

            time.sleep(scroll_delay)

            current = len(self.all_users)
            if current == last_count:
                stagnant += 1
                self._log(f"⏳  Menunggu data... ({stagnant}/{max_stagnant})", "wait")
            else:
                stagnant   = 0
                last_count = current

        self._log(f"🏁  Scroll selesai. Total: {len(self.all_users)} akun", "phase")

    def _enrich_top_videos(self, page, max_users=None):
        """Ambil top 5 konten per akun (berdasarkan performa terbaik)."""
        targets = self.all_users[:max_users] if max_users else self.all_users
        total   = len(targets)
        self._log(f"🎬  Phase 2: Top video untuk {total} akun...", "phase")

        for i, user in enumerate(targets, 1):
            if not self.running:
                break
            username = user.get("Username")
            if not username:
                continue

            self._log(f"  🔍 [{i}/{total}] @{username}", "info")
            self._progress(int(i / total * 100), f"Phase 2: {i}/{total}")

            captured_items = []

            def capture(response, items=captured_items):
                ru = response.url
                if "item_list" not in ru and "aweme/v1/web/aweme/post" not in ru:
                    return
                try:
                    d     = response.json()
                    raw   = d.get("itemList") or d.get("aweme_list") or []
                    items.extend(raw)
                except Exception:
                    pass

            page.on("response", capture)
            try:
                page.goto(f"https://www.tiktok.com/@{username}",
                          wait_until="domcontentloaded", timeout=20000)
                page.wait_for_load_state("networkidle", timeout=8000)
                time.sleep(1.5)
            except Exception:
                pass
            finally:
                page.remove_listener("response", capture)

            if captured_items:
                # Urutkan berdasarkan playCount (views) — ambil top 5
                sorted_by_view = sorted(
                    captured_items,
                    key=lambda x: (x.get("stats") or {}).get("playCount") or 0,
                    reverse=True
                )[:5]

                def mk_url(item):
                    a   = item.get("author") or {}
                    uid = (a.get("uniqueId") or a.get("unique_id")) if isinstance(a, dict) else ""
                    vid = item.get("id") or ""
                    return f"https://www.tiktok.com/@{uid}/video/{vid}" if uid and vid else ""

                for idx, vid_item in enumerate(sorted_by_view, 1):
                    s = vid_item.get("stats") or {}
                    user[f"TopVideo{idx}_URL"]   = mk_url(vid_item)
                    user[f"TopVideo{idx}_Views"] = s.get("playCount", 0)
                    user[f"TopVideo{idx}_Likes"] = s.get("diggCount", 0)

            time.sleep(1)

    def _run_follower(self, target, mode, do_enrich, max_enrich, max_stagnant, scroll_delay):
        """Mode A: Scrape follower atau following."""
        self._log(f"🚀  Mulai scraping @{target} — {mode.upper()}", "phase")
        self._progress(-1, "Menghubungkan ke Chrome...")

        try:
            with sync_playwright() as p:
                try:
                    browser = p.chromium.connect_over_cdp(CDP_URL)
                except Exception as e:
                    self._log(f"❌  Gagal konek Chrome: {e}", "error")
                    self._log("💡  Klik [Buka Chrome Debug] terlebih dahulu!", "warn")
                    self._done(success=False)
                    return

                context = browser.contexts[0]
                page    = context.pages[0] if context.pages else context.new_page()
                page.on("response", self._on_response_follower)

                self._progress(-1, "Membuka profil TikTok...")
                url = f"https://www.tiktok.com/@{target}"
                self._log(f"🌐  Navigasi → {url}", "info")
                try:
                    page.goto(url, wait_until="domcontentloaded", timeout=30000)
                    page.wait_for_load_state("networkidle", timeout=15000)
                except Exception as e:
                    self._log(f"⚠️  Timeout load (lanjut): {e}", "warn")

                time.sleep(2)

                btn_title = "Followers" if mode in ("followers", "follower") else "Following"
                self._progress(-1, f"Membuka popup {btn_title}...")
                self._log(f"🖱️  Cari tombol '{btn_title}'...", "info")

                clicked = False
                for sel in [
                    f"strong[title='{btn_title}']",
                    f"[data-e2e='{mode}-count']",
                    f"[data-e2e='user-{mode}']",
                    f"a[href*='/{mode}']",
                ]:
                    try:
                        el = page.query_selector(sel)
                        if el:
                            el.click()
                            clicked = True
                            self._log(f"✅  Klik '{btn_title}' berhasil", "success")
                            break
                    except Exception:
                        pass

                if not clicked:
                    try:
                        page.get_by_text(btn_title, exact=False).first.click()
                        clicked = True
                        self._log(f"✅  Klik teks '{btn_title}' berhasil", "success")
                    except Exception:
                        pass

                if not clicked:
                    self._log(f"⚠️  Klik otomatis gagal — popup perlu dibuka manual!", "warn")
                    self._push("onManualClick", {"btn": btn_title})
                    for _ in range(90):
                        if not self.running:
                            break
                        time.sleep(1)

                time.sleep(3)
                self._progress(-1, "Scroll dan kumpulkan data...")

                try:
                    self._scroll_popup(page, max_stagnant, scroll_delay)
                except KeyboardInterrupt:
                    self._log("⏹  Dihentikan", "warn")

                if do_enrich and self.all_users and self.running:
                    self._enrich_top_videos(page, max_enrich)

                if self.all_users:
                    _, fpath = out_handler.save_follower(self.all_users, target, mode)
                    fname    = fpath.split("\\")[-1].split("/")[-1]
                    self._log(f"💾  Disimpan: {fname}", "save")
                    self._done(file=fname, count=len(self.all_users), success=True)
                else:
                    self._log("❌  Tidak ada data untuk disimpan.", "error")
                    self._done(success=False)

        except Exception as e:
            import traceback
            self._log(f"❌  Error: {e}", "error")
            self._log(traceback.format_exc(), "error")
        finally:
            self.running = False
            self._status("Selesai")

    # ══════════════════════════════════════════════════════════
    #  MODE B: Video Konten (hingga 1000 video)
    # ══════════════════════════════════════════════════════════
    def _on_response_video(self, response):
        if not self.running:
            return
        url = response.url
        if "item_list" not in url and "aweme/v1/web/aweme/post" not in url:
            return
        try:
            data  = response.json()
            items = data.get("itemList") or data.get("aweme_list") or []
            if not isinstance(items, list) or not items:
                return
            added = 0
            for item in items:
                vid_id = str(item.get("id") or "")
                if not vid_id or vid_id in self.seen_ids:
                    continue
                with self.lock:
                    self.seen_ids.add(vid_id)
                    s = item.get("stats") or {}
                    a = item.get("author") or {}
                    uid = a.get("uniqueId") or a.get("unique_id") or ""
                    self.all_videos.append({
                        "VideoURL"     : f"https://www.tiktok.com/@{uid}/video/{vid_id}",
                        "LikeCount"    : s.get("diggCount")    or s.get("digg_count")    or 0,
                        "ViewCount"    : s.get("playCount")    or s.get("play_count")    or 0,
                        "CommentCount" : s.get("commentCount") or s.get("comment_count") or 0,
                        "PostedAt"     : _ts_to_str(item.get("createTime") or item.get("create_time") or 0),
                    })
                    added += 1
            if added > 0:
                self._log(f"✅  +{added} video baru  (Total: {len(self.all_videos)})", "success")
                self._count(len(self.all_videos))
        except Exception:
            pass

    def _run_video(self, target, max_stagnant, scroll_delay):
        """Mode B: Scrape hingga 1000 video dari profil target."""
        self._log(f"🚀  Mulai scraping VIDEO @{target}", "phase")
        self._progress(-1, "Menghubungkan ke Chrome...")

        try:
            with sync_playwright() as p:
                try:
                    browser = p.chromium.connect_over_cdp(CDP_URL)
                except Exception as e:
                    self._log(f"❌  Gagal konek Chrome: {e}", "error")
                    self._done(success=False)
                    return

                context = browser.contexts[0]
                page    = context.pages[0] if context.pages else context.new_page()
                page.on("response", self._on_response_video)

                url = f"https://www.tiktok.com/@{target}"
                self._log(f"🌐  Navigasi → {url}", "info")
                self._progress(-1, "Membuka profil TikTok...")
                try:
                    page.goto(url, wait_until="domcontentloaded", timeout=30000)
                    page.wait_for_load_state("networkidle", timeout=15000)
                except Exception as e:
                    self._log(f"⚠️  Timeout load (lanjut): {e}", "warn")

                time.sleep(2)
                self._log("🔄  Auto-scroll untuk kumpulkan video...", "phase")
                self._progress(-1, "Scroll dan kumpulkan video...")

                stagnant   = 0
                last_count = 0

                while self.running and stagnant < max_stagnant and len(self.all_videos) < 1000:
                    page.mouse.wheel(0, 1000)
                    time.sleep(scroll_delay)

                    current = len(self.all_videos)
                    if current == last_count:
                        stagnant += 1
                        self._log(f"⏳  Menunggu data... ({stagnant}/{max_stagnant})", "wait")
                    else:
                        stagnant   = 0
                        last_count = current

                self._log(f"🏁  Selesai. Total: {len(self.all_videos)} video", "phase")

                if self.all_videos:
                    _, fpath = out_handler.save_video(self.all_videos, target)
                    fname    = fpath.split("\\")[-1].split("/")[-1]
                    self._log(f"💾  Disimpan: {fname}", "save")
                    self._done(file=fname, count=len(self.all_videos), success=True)
                else:
                    self._log("❌  Tidak ada video ditemukan.", "error")
                    self._done(success=False)

        except Exception as e:
            import traceback
            self._log(f"❌  Error: {e}", "error")
            self._log(traceback.format_exc(), "error")
        finally:
            self.running = False
            self._status("Selesai")

    # ══════════════════════════════════════════════════════════
    #  MODE C: Komentar Single Video
    # ══════════════════════════════════════════════════════════
    def _on_response_comment(self, response):
        if not self.running:
            return
        url = response.url
        if "comment/list" not in url and "comment" not in url:
            return
        try:
            data     = response.json()
            comments = data.get("comments") or data.get("comment_list") or []
            if not isinstance(comments, list) or not comments:
                return
            added = 0
            for c in comments:
                cid = str(c.get("cid") or c.get("id") or "")
                if not cid or cid in self.seen_ids:
                    continue
                with self.lock:
                    self.seen_ids.add(cid)
                    user = c.get("user") or {}
                    # Komentar utama
                    self.all_comments.append({
                        "CommentDate" : _ts_to_str(c.get("create_time") or 0),
                        "Username"    : user.get("unique_id") or user.get("uniqueId") or "",
                        "CommentText" : c.get("text") or "",
                        "LikeCount"   : c.get("digg_count") or 0,
                        "ReplyCount"  : c.get("reply_comment_total") or c.get("reply_total") or 0,
                    })
                    added += 1

                    # Reply / balasan komentar
                    for reply in (c.get("reply_list") or c.get("reply_comment") or []):
                        rid = str(reply.get("cid") or reply.get("id") or "")
                        if rid and rid not in self.seen_ids:
                            self.seen_ids.add(rid)
                            ru = reply.get("user") or {}
                            self.all_comments.append({
                                "CommentDate" : _ts_to_str(reply.get("create_time") or 0),
                                "Username"    : ru.get("unique_id") or ru.get("uniqueId") or "",
                                "CommentText" : reply.get("text") or "",
                                "LikeCount"   : reply.get("digg_count") or 0,
                                "ReplyCount"  : 0,
                            })
                            added += 1

            if added > 0:
                self._log(f"✅  +{added} komentar baru  (Total: {len(self.all_comments)})", "success")
                self._count(len(self.all_comments))
        except Exception:
            pass

    def _run_comment(self, target, max_stagnant, scroll_delay):
        """Mode C: Scrape komentar + reply dari single video."""
        video_id = _extract_video_id(target)
        self._log(f"🚀  Mulai scraping KOMENTAR video: {video_id}", "phase")
        self._progress(-1, "Menghubungkan ke Chrome...")

        try:
            with sync_playwright() as p:
                try:
                    browser = p.chromium.connect_over_cdp(CDP_URL)
                except Exception as e:
                    self._log(f"❌  Gagal konek Chrome: {e}", "error")
                    self._done(success=False)
                    return

                context = browser.contexts[0]
                page    = context.pages[0] if context.pages else context.new_page()
                page.on("response", self._on_response_comment)

                self._log(f"🌐  Membuka video: {target}", "info")
                self._progress(-1, "Membuka halaman video...")
                try:
                    page.goto(target if target.startswith("http") else f"https://www.tiktok.com/video/{video_id}",
                              wait_until="domcontentloaded", timeout=30000)
                    page.wait_for_load_state("networkidle", timeout=15000)
                except Exception as e:
                    self._log(f"⚠️  Timeout load (lanjut): {e}", "warn")

                time.sleep(2)
                self._log("🔄  Scroll bagian komentar...", "phase")
                self._progress(-1, "Scroll dan kumpulkan komentar...")

                stagnant   = 0
                last_count = 0

                while self.running and stagnant < max_stagnant:
                    # Scroll ke bawah bagian komentar
                    page.evaluate("""
                        () => {
                            const el = document.querySelector('[class*="DivCommentListContainer"]')
                                     || document.querySelector('[class*="comment-list"]')
                                     || document.scrollingElement;
                            if (el) el.scrollTop += 800;
                        }
                    """)
                    page.mouse.wheel(0, 600)
                    time.sleep(scroll_delay)

                    current = len(self.all_comments)
                    if current == last_count:
                        stagnant += 1
                        self._log(f"⏳  Menunggu komentar... ({stagnant}/{max_stagnant})", "wait")
                    else:
                        stagnant   = 0
                        last_count = current

                self._log(f"🏁  Selesai. Total: {len(self.all_comments)} komentar", "phase")

                if self.all_comments:
                    _, fpath = out_handler.save_comment(self.all_comments, video_id)
                    fname    = fpath.split("\\")[-1].split("/")[-1]
                    self._log(f"💾  Disimpan: {fname}", "save")
                    self._done(file=fname, count=len(self.all_comments), success=True)
                else:
                    self._log("❌  Tidak ada komentar ditemukan.", "error")
                    self._done(success=False)

        except Exception as e:
            import traceback
            self._log(f"❌  Error: {e}", "error")
            self._log(traceback.format_exc(), "error")
        finally:
            self.running = False
            self._status("Selesai")

    # ══════════════════════════════════════════════════════════
    #  Entry Point
    # ══════════════════════════════════════════════════════════
    def run(self, target: str, mode: str, do_enrich: bool = False,
            max_enrich: int = None, max_stagnant: int = 20, scroll_delay: float = 2.5):
        """
        Jalankan scraping sesuai mode.
        mode: "follower" | "followers" | "following" | "video" | "comment"
        """
        self.running      = True
        self.all_users    = []
        self.all_videos   = []
        self.all_comments = []
        self.seen_ids     = set()

        if mode in ("follower", "followers", "following"):
            self._run_follower(target, mode, do_enrich, max_enrich, max_stagnant, scroll_delay)
        elif mode == "video":
            self._run_video(target, max_stagnant, scroll_delay)
        elif mode == "comment":
            self._run_comment(target, max_stagnant, scroll_delay)
        else:
            self._log(f"❌  Mode tidak dikenal: {mode}", "error")
            self._done(success=False)
