@echo off
rem Web arayuzunu baslatir ve tarayicida acar: http://localhost:8765
setlocal
set "KOK=%~dp0"
start "" http://localhost:8765
where py >nul 2>nul
if %errorlevel%==0 (
    py -3 "%KOK%web\sunucu_web.py" %*
) else (
    python "%KOK%web\sunucu_web.py" %*
)
