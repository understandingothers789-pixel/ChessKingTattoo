@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto own
if exist "..\Chess_Potter_Live_Filter_4_6_Standalone\.venv\Scripts\python.exe" goto reuse
py -3.12 -m venv .venv
if not errorlevel 1 goto own
py -3.11 -m venv .venv
if errorlevel 1 goto fail
:own
if exist ".venv\installed-5.0.3" goto run
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto fail
echo installed>".venv\installed-5.0.3"
:run
".venv\Scripts\python.exe" app.py %*
exit /b %errorlevel%
:reuse
"..\Chess_Potter_Live_Filter_4_6_Standalone\.venv\Scripts\python.exe" app.py %*
exit /b %errorlevel%
:fail
echo Setup failed. Install Python 3.12 x64 and see README.txt.
exit /b 1
