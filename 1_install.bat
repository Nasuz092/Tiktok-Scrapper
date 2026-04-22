@echo off
echo ================================================
echo   TikTok Scraper - Installer Dependensi
echo ================================================
echo.
echo Menginstal dependensi Python...
pip install pywebview playwright pandas openpyxl pyinstaller
echo.
echo Menginstal browser Chromium untuk Playwright...
playwright install chromium
echo.
echo ================================================
echo   Instalasi selesai!
echo   Jalankan: jalankan_app.bat
echo ================================================
pause
