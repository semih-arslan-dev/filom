@echo off
rem Filom.exe uretir: "Arkadasa gonder\Filom.exe". Gerekli: Python 3.10+ ve PyInstaller
cd /d "%~dp0"
python -m PyInstaller --version >nul 2>&1 || (echo PyInstaller bulunamadi. Kurmak icin: pip install pyinstaller & exit /b 1)
python -m unittest testler/test_cekirdek.py || (echo Testler basarisiz. & exit /b 1)
python -m PyInstaller --noconfirm --clean --onefile --windowed --name Filom --icon filom.ico --add-data "arayuz.html;." --add-data "filom.ico;." filom.pyw || (echo Derleme basarisiz. & exit /b 1)
if not exist "Arkadasa gonder" mkdir "Arkadasa gonder"
copy /y "dist\Filom.exe" "Arkadasa gonder\Filom.exe" >nul
echo Hazir: Arkadasa gonder\Filom.exe
