@echo off
rem Simulasyon: calistir.bat baslangic.json talepler.jsonl > sonuclar.jsonl
rem Canli mod : calistir.bat baslangic.json talepler.jsonl --canli > gunluk.jsonl
setlocal
set "KOK=%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (
    py -3 "%KOK%calistir.py" %*
) else (
    python "%KOK%calistir.py" %*
)
exit /b %errorlevel%
