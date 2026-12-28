@echo off
cd /d "%~dp0src-tauri"
echo Building Stock Portfolio Tracker v2 (Rust + Tauri v2) release binary...
cargo build --release
if errorlevel 1 (
    echo Build failed!
    pause
    exit /b 1
)
echo.
echo Built native binary: %~dp0src-tauri\target\release\stock-portfolio-tracker.exe
