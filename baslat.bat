@echo off
chcp 65001 >nul
setlocal
title BookLab - Yerel Sunucu

cd /d "%~dp0"

if not exist ".venv\Scripts\activate.bat" (
    echo [HATA] .venv sanal ortami bulunamadi!
    echo Beklenen konum: "%~dp0.venv\Scripts\activate.bat"
    pause
    exit /b 1
)

echo ==================================================
echo   BookLab Laboratuvar Rezervasyon Sistemi
echo ==================================================
echo [1/2] Sanal ortam (.venv) etkinlestiriliyor...
call ".venv\Scripts\activate.bat"

echo [2/2] Sunucu baslatiliyor: http://127.0.0.1:8000/
echo       Durdurmak icin bu pencerede CTRL+C basin.
echo ==================================================
echo.

:: 2 saniye sonra varsayilan tarayicida uygulamayi ac
start "" /b cmd /c "timeout /t 2 /nobreak >nul & start http://127.0.0.1:8000/"

python manage.py runserver 127.0.0.1:8000

echo.
echo Sunucu durduruldu.
pause
endlocal
