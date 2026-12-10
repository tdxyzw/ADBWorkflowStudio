@echo off
chcp 65001 >nul
setlocal

echo ============================================
echo   ADB Workflow Studio - Build EXE
echo ============================================

where pyinstaller >nul 2>nul
if errorlevel 1 (
    echo [INFO] Installing dependencies...
    python -m pip install -r requirements.txt
)

echo [INFO] Building single-file exe...
python -m PyInstaller -F -w -n ADBWorkflowStudio ^
  --add-data "config;config" ^
  --add-data "adb;adb" ^
  --add-data "plugins;plugins" ^
  --hidden-import yaml ^
  --hidden-import PySide6.QtCore ^
  --hidden-import PySide6.QtGui ^
  --hidden-import PySide6.QtWidgets ^
  main.py

echo.
echo [DONE] Output: dist\ADBWorkflowStudio.exe
endlocal
pause
