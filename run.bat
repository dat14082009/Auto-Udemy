@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"
title FPT Polytechnic Udemy Business Automation Suite

echo =====================================================================
echo    FPT POLYTECHNIC UDEMY BUSINESS AUTOMATION
echo =====================================================================
echo.

:: Tim kiem Python executable
set "PY_CMD="
set "PLAYWRIGHT_BROWSERS_PATH=%~dp0.venv\ms-playwright"

if exist "%~dp0.venv\Scripts\python.exe" (
    set "PY_CMD="%~dp0.venv\Scripts\python.exe""
    goto :FOUND_PYTHON
)

py -3 --version >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    set "PY_CMD=py -3"
    goto :FOUND_PYTHON
)

python --version >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    set "PY_CMD=python"
    goto :FOUND_PYTHON
)

if exist "D:\Users\Gia Huy\AppData\Local\Programs\Python\Python312\python.exe" (
    set "PY_CMD="D:\Users\Gia Huy\AppData\Local\Programs\Python\Python312\python.exe""
    goto :FOUND_PYTHON
)

if exist "%LocalAppData%\Programs\Python\Python312\python.exe" (
    set "PY_CMD="%LocalAppData%\Programs\Python\Python312\python.exe""
    goto :FOUND_PYTHON
)

if exist "C:\Python312\python.exe" (
    set "PY_CMD="C:\Python312\python.exe""
    goto :FOUND_PYTHON
)

echo [LOI] Khong tim thay Python tren he thong!
echo Vui long cai dat Python va tick vao "Add Python to PATH".
pause
exit /b 1

:FOUND_PYTHON
echo [OK] Phat hien Python: %PY_CMD%

echo [1/3] Kiem tra va cai dat thu vien can thiet...
%PY_CMD% -m pip install -r requirements.txt --quiet --disable-pip-version-check

echo [2/3] Kiem tra trinh duyet Playwright...
%PY_CMD% -m playwright install chromium --quiet >nul 2>&1

echo [3/3] Dang khoi chay giao dien Desktop Controller...
echo.
%PY_CMD% main.py

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [LUU Y] Ung dung da thoat voi ma loi: %ERRORLEVEL%
    pause
)
