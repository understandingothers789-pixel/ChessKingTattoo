@echo off
cd /d "%~dp0"
if exist "..\Chess_Potter_Live_Filter_4_6_Standalone\.venv\Scripts\python.exe" (
  "..\Chess_Potter_Live_Filter_4_6_Standalone\.venv\Scripts\python.exe" native_obs\build_plugin.py %*
) else if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" native_obs\build_plugin.py %*
) else (
  py -3.12 native_obs\build_plugin.py %*
)
if errorlevel 1 (echo Build failed. See README.txt.& exit /b 1)
