@echo off
cd /d "%~dp0"
call Build_Native_Plugin.cmd --install %*
