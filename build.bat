@echo off
:: ============================================================
:: Stock Portfolio Tracker — PyInstaller Build Script
:: ============================================================

echo.
echo ============================================================
echo  Building Stock Portfolio Tracker .exe ...
echo ============================================================
echo.

:: Kill running instance so PyInstaller can overwrite the .exe
echo  Closing any running instance...
taskkill /f /im StockPortfolioTracker.exe >nul 2>&1
timeout /t 1 /nobreak >nul

:: Ensure PyInstaller is installed
.venv\Scripts\python -m pip install pyinstaller --quiet

:: Clean previous builds
if exist "dist" rmdir /s /q "dist"
if exist "build" rmdir /s /q "build"
if exist "StockPortfolioTracker.spec" del "StockPortfolioTracker.spec"

:: Build the executable
.venv\Scripts\pyinstaller ^
    --onefile ^
    --windowed ^
    --name "StockPortfolioTracker" ^
    --icon "assets\icon.ico" ^
    --add-data "assets\icon.ico;assets" ^
    --hidden-import "PySide6.QtSvg" ^
    --hidden-import "PySide6.QtXml" ^
    --hidden-import "yfinance" ^
    --hidden-import "requests" ^
    --hidden-import "sqlite3" ^
    --collect-submodules "yfinance" ^
    --collect-submodules "app" ^
    --noconfirm ^
    main.py

echo.
if exist "dist\StockPortfolioTracker.exe" (
    echo  SUCCESS: dist\StockPortfolioTracker.exe created!
    echo.
    echo  File size:
    for %%A in ("dist\StockPortfolioTracker.exe") do echo    %%~zA bytes
) else (
    echo  BUILD FAILED - check output above for errors.
    exit /b 1
)

echo.
echo ============================================================
echo  Done!
echo ============================================================
