@echo off
:: ============================================================
:: Stock Portfolio Tracker — PyInstaller Build Script
:: ============================================================
:: Usage: Double-click build.bat or run from project root
:: ============================================================

echo.
echo ============================================================
echo  Building Stock Portfolio Tracker .exe ...
echo ============================================================
echo.

:: Ensure PyInstaller is installed
pip install pyinstaller --quiet

:: Clean previous builds
if exist "dist" rmdir /s /q "dist"
if exist "build" rmdir /s /q "build"
if exist "StockPortfolioTracker.spec" del "StockPortfolioTracker.spec"

:: Build the executable
pyinstaller ^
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
pause
