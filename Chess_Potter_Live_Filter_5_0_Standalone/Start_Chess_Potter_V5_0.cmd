@echo off
setlocal EnableExtensions DisableDelayedExpansion
title Chess Potter Live Filter 5.0
cd /d "%~dp0" || goto folder_error
if not exist "app.py" goto folder_error

rem Prefer the existing app environment, then the previously used V4.6 environment.
set "PY_EXE="
set "PY_ARGS="
call :try_python "%~dp0.venv\Scripts\python.exe"
if not defined PY_EXE call :try_python "%~dp0venv\Scripts\python.exe"
if not defined PY_EXE call :try_python "%USERPROFILE%\Downloads\Chess_Potter_Live_Filter_4_6_Standalone\.venv\Scripts\python.exe"
if not defined PY_EXE (
    python -c "import sys" >nul 2>&1
    if not errorlevel 1 set "PY_EXE=python"
)
if not defined PY_EXE (
    py -3 -c "import sys" >nul 2>&1
    if not errorlevel 1 (
        set "PY_EXE=py"
        set "PY_ARGS=-3"
    )
)
if not defined PY_EXE goto python_error

echo Starting Chess Potter Live Filter 5.0 at 1080p / 60 FPS...
"%PY_EXE%" %PY_ARGS% app.py --obs-bridge --no-preview --width 1920 --height 1080 --fps 60 --tracking-fps 60 --tracking-width 768
set "APP_EXIT=%ERRORLEVEL%"
if "%APP_EXIT%"=="0" exit /b 0
echo.
echo Chess Potter exited with error code %APP_EXIT%.
echo Keep this window open or send a screenshot of the error above.
pause
exit /b %APP_EXIT%

:try_python
if not exist "%~1" exit /b 0
"%~1" -c "import sys" >nul 2>&1
if not errorlevel 1 set "PY_EXE=%~1"
exit /b 0

:folder_error
echo Place this launcher inside the Chess Potter 5.0 folder, next to app.py.
pause
exit /b 1

:python_error
echo No working Python installation was found.
echo The existing Chess Potter Python environment must be installed or restored.
pause
exit /b 1
