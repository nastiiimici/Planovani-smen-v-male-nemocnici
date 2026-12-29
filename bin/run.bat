@echo off
rem Spusteni aplikace na Windows bez PyCharmu (dvojklikem nebo z prikazove radky).
rem Autorka: Anastasiia Liashenko, skolni projekt 2026.
chcp 65001 >nul
setlocal
cd /d "%~dp0\.."
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1

where py >nul 2>nul
if not errorlevel 1 goto pouzij_py
where python >nul 2>nul
if errorlevel 1 goto chyba
python main.py %*
goto konec

:pouzij_py
py -3 main.py %*
goto konec

:chyba
echo Python 3 nebyl nalezen. Nainstalujte Python 3.8 nebo novejsi a zkuste to znovu.
pause
exit /b 1

:konec
endlocal
