@echo off
chcp 65001 >nul
setlocal

REM ============================================================
REM  Agri Trace - one click launcher for Windows
REM  Double click this file. No need to open a terminal.
REM
REM  IMPORTANT: keep this file with CRLF line endings and ASCII only.
REM  Windows batch parsing is unreliable with LF-only files, and one
REM  bad line makes the window close before reaching "pause", which
REM  looks like "double click does nothing".
REM
REM  If anything fails, read run.log next to this file.
REM ============================================================

cd /d "%~dp0"

set "PORT=8000"
set "PY="
set "LOG=%~dp0run.log"

echo [%DATE% %TIME%] launcher start > "%LOG%"
echo   dir=%CD% >> "%LOG%"

REM --- 1. locate a real python interpreter --------------------
REM Priority: bundled runtime > py launcher > python on PATH
if exist "%USERPROFILE%\.workbuddy\binaries\python\versions\3.13.12\python.exe" (
    set "PY=%USERPROFILE%\.workbuddy\binaries\python\versions\3.13.12\python.exe"
)
if not defined PY (
    for /d %%D in ("%USERPROFILE%\.workbuddy\binaries\python\versions\*") do (
        if exist "%%D\python.exe" set "PY=%%D\python.exe"
    )
)
if not defined PY (
    for /f "delims=" %%P in ('where py 2^>nul') do (
        if not defined PY set "PY=%%P"
    )
)

if not defined PY (
    echo.
    echo  [ERROR] Python interpreter not found.
    echo.
    echo  Please install Python 3.11+ from https://www.python.org/downloads/
    echo  Remember to tick "Add python.exe to PATH" during installation.
    echo.
    echo  [ERROR] Python not found >> "%LOG%"
    pause
    exit /b 1
)

echo   python=%PY% >> "%LOG%"

echo.
echo  ============================================
echo    Agri Trace Platform - Local Launcher
echo  ============================================
echo.
echo  Python : %PY%
echo  Project: %CD%
echo.

"%PY%" -c "import sys;print('  Version:', sys.version.split()[0])"
if errorlevel 1 (
    echo.
    echo  [ERROR] That interpreter cannot run. Fix PATH or the bundled copy.
    echo.
    echo  [ERROR] interpreter failed to run >> "%LOG%"
    pause
    exit /b 1
)

REM --- 2. port already in use? -------------------------------
REM If the port is taken, do not start a second server: just open it.
"%PY%" -c "import socket;s=socket.socket();s.settimeout(0.5);raise SystemExit(0 if s.connect_ex(('127.0.0.1',%PORT%))==0 else 1)"
if not errorlevel 1 (
    echo  [WARN] Port %PORT% is already in use - a server is probably running.
    echo         Opening it directly instead of starting another one.
    echo.
    echo   port %PORT% busy, open existing >> "%LOG%"
    start "" "http://127.0.0.1:%PORT%/"
    timeout /t 3 >nul
    exit /b 0
)

REM --- 3. ensure dependencies --------------------------------
REM A missing package here is normal after the bundled Python runtime is
REM upgraded (site-packages gets reset). Show progress instead of "silent
REM install": a quiet pip looks exactly like a frozen window.
"%PY%" -c "import fastapi, uvicorn, sqlalchemy, jwt, qrcode, jinja2" >nul 2>&1
if errorlevel 1 (
    echo.
    echo  [1/3] Dependencies missing. Installing now, 1-3 minutes expected.
    echo        Download progress is printed below. Keep this window open.
    echo   pip install via default source >> "%LOG%"
    "%PY%" -m pip install --disable-pip-version-check --timeout 30 --retries 2 -r requirements.txt
    if errorlevel 1 (
        echo.
        echo  [WARN] Default source failed or is too slow. Retrying with Aliyun mirror...
        echo   pip install via aliyun mirror >> "%LOG%"
        "%PY%" -m pip install --disable-pip-version-check --timeout 30 --retries 2 -r requirements.txt -i https://mirrors.aliyun.com/pypi/simple/
        if errorlevel 1 (
            echo.
            echo  [WARN] Aliyun mirror failed too. Last try with Tsinghua mirror...
            echo   pip install via tsinghua mirror >> "%LOG%"
            "%PY%" -m pip install --disable-pip-version-check --timeout 30 --retries 2 -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
            if errorlevel 1 (
                echo.
                echo  [ERROR] Dependency installation failed. Check your network, then run one of:
                echo          "%PY%" -m pip install -r requirements.txt
                echo          "%PY%" -m pip install -r requirements.txt -i https://mirrors.aliyun.com/pypi/simple/
                echo.
                echo  [ERROR] pip install failed >> "%LOG%"
                pause
                exit /b 1
            )
        )
    )
    echo.
    echo  [1/3] Dependencies installed.
) else (
    echo  [1/3] Dependencies already satisfied.
)

REM --- 4. seed database if missing ---------------------------
if not exist "data\app.db" (
    echo  [2/3] Creating database with demo data...
    "%PY%" scripts\seed.py
    if errorlevel 1 (
        echo.
        echo  [ERROR] Database initialization failed. See messages above.
        echo.
        echo  [ERROR] seed failed >> "%LOG%"
        pause
        exit /b 1
    )
) else (
    echo  [2/3] Database already exists, keeping current data.
)

REM --- 5. start server ---------------------------------------
echo  [3/3] Starting server on http://127.0.0.1:%PORT%
echo.
echo  --------------------------------------------------------
echo    Root path      : http://127.0.0.1:%PORT%/
echo                     not logged in -^> login page; logged in -^> home
echo    Shop           : http://127.0.0.1:%PORT%/shop
echo    Scan page      : http://127.0.0.1:%PORT%/trace/PC-20251101-DEMO-ITM0001
echo    API docs       : http://127.0.0.1:%PORT%/docs
echo.
echo    Demo accounts  : Passw0rd!
echo      merchant01   merchant  (producer side)
echo      admin01      admin     (platform side, use this for /console)
echo      admin02      admin     (regulator side)
echo      consumer01   consumer
echo.
echo    Press Ctrl+C to stop the server. Log: run.log
echo  --------------------------------------------------------
echo.

echo   starting uvicorn >> "%LOG%"

REM Open the ROOT path (not the scan page): root redirects to /login when
REM anonymous and to the home page when logged in.
REM The 4s delay runs inside python so we avoid nested-quote problems with
REM "start ... & start ...", which behave differently across shells.
start "" /b "%PY%" -c "import time,webbrowser;time.sleep(4);webbrowser.open('http://127.0.0.1:%PORT%/')"

"%PY%" -m uvicorn app.main:app --host 127.0.0.1 --port %PORT% --reload
echo   uvicorn exited >> "%LOG%"

echo.
echo  Server stopped.
pause
