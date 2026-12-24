@echo off
rem Jumping to a missing label ends this file first, so Ctrl+C does not ask "Terminate batch job (Y/N)?"
goto :missing 2>nul || powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\startup.ps1" %* || pause
