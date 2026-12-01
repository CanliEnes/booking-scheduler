@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title Yazlab 2 - Rezervasyon Sunucusu

:menu
cls
echo.
echo   YAZLAB 2 - Kayit Haftasi Rezervasyon Sunucusu
echo   ---------------------------------------------
echo.
echo   1. Web arayuzunu ac          (tarayicida http://localhost:8765)
echo   2. Ornek senaryo - simulasyon (sonuclar ekrana yazilir)
echo   3. Ornek senaryo - canli mod  (islem gunlugu ekrana yazilir)
echo   4. Testleri calistir
echo   0. Cikis
echo.
set "secim="
set /p "secim=  Secimin: "

if "%secim%"=="1" goto arayuz
if "%secim%"=="2" goto simulasyon
if "%secim%"=="3" goto canli
if "%secim%"=="4" goto testler
if "%secim%"=="0" exit /b 0
goto menu

:arayuz
echo.
echo   Arayuz baslatiliyor. Kapatmak icin bu pencerede Ctrl+C.
echo.
call arayuz.bat
pause
goto menu

:simulasyon
echo.
call calistir.bat ornek\baslangic.json ornek\talepler.jsonl
echo.
pause
goto menu

:canli
echo.
call calistir.bat ornek\baslangic.json ornek\talepler.jsonl --canli
echo.
pause
goto menu

:testler
echo.
py -3 testler\testleri_calistir.py
echo.
pause
goto menu
