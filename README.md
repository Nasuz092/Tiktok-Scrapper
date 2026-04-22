# TikTok Scraper Desktop v2.0

Aplikasi desktop untuk scraping data TikTok menggunakan **PyWebView** (UI berbasis WebView2/Edge) + **Playwright** (otomasi browser).

---

## Fitur

- **Mode Follower / Following** — Scrape daftar follower atau following dari profil target beserta stats dan top 5 konten.
- **Mode Video Konten** — Ambil hingga 1.000 video dari profil target (URL, like, view, komentar, tanggal).
- **Mode Komentar** — Scrape seluruh komentar + reply dari single video (mendukung emoji penuh).
- UI modern berbasis HTML/CSS/JS — ringan, dark theme TikTok.
- Output langsung ke `.xlsx` di folder `hasil-scrapping/`.

---

## Struktur File

```
tiktok_scraper/
├── main.py                  # Entry point
├── api.py                   # API class (JS ↔ Python bridge)
├── scraper.py               # Scraper engine (Playwright)
├── output.py                # Export ke Excel
├── utils.py                 # Helper functions & konfigurasi
├── ui/
│   └── index.html           # UI (HTML + CSS + JS)
├── hasil-scrapping/         # Folder output (dibuat otomatis)
├── 1_install.bat            # Installer dependensi
├── jalankan_app.bat         # Launcher
└── tiktok_scraper.spec      # PyInstaller spec
```

---

## Cara Pakai

### 1. Install dependensi (sekali saja)
```
1_install.bat
```
atau manual:
```bash
pip install pywebview playwright pandas openpyxl
playwright install chromium
```

### 2. Jalankan aplikasi
```
jalankan_app.bat
```
atau:
```bash
python main.py
```

### 3. Langkah scraping
1. Klik **[▲ Buka Chrome Debug]** → Chrome akan terbuka
2. Login ke TikTok di Chrome tersebut
3. Isi **target** (username atau URL/ID video)
4. Pilih **mode** scraping
5. Klik **[▶ MULAI SCRAPING]**
6. Klik **[⏹ HENTIKAN & SIMPAN]** kapan saja untuk simpan hasil

---

## Format Output

```
hasil-scrapping/
  [ddmmyyyy]-[follower]-[username].xlsx
  [ddmmyyyy]-[following]-[username].xlsx
  [ddmmyyyy]-[video]-[username].xlsx
  [ddmmyyyy]-[comment]-[video_id].xlsx
```

### Kolom per Mode

**Follower / Following:**
`Username, Bio, FollowerCount, FollowingCount, VideoCount, TopVideo1..5 (URL/Views/Likes)`

**Video Konten:**
`VideoURL, LikeCount, ViewCount, CommentCount, PostedAt`

**Komentar:**
`CommentDate, Username, CommentText, LikeCount, ReplyCount`

---

## Build ke .exe (opsional)

```bash
pyinstaller tiktok_scraper.spec
```

File `.exe` akan ada di folder `dist/`.

---

## Catatan
- Pastikan Chrome sudah terbuka dalam **Debug Mode** (port 9222) sebelum klik MULAI.
- Mode Komentar: isi target dengan URL video TikTok atau ID numeriknya.
- Untuk mode Video dan Komentar, enrich/top video tidak berlaku.
