@echo off
rem AttendIQ LIVE demo: a 5, 10 or 15 minute demo class with the phones (no videos). See INSTRUCTIONS.md.
title AttendIQ live demo
cd /d "%~dp0..\apps\edge"
if not exist ".venv\Scripts\python.exe" (
  echo apps\edge\.venv is missing. Set up the edge first ^(README.md, Quick start^).
  pause
  exit /b 1
)
set /p MIN=Class length in minutes (5, 10 or 15):
".venv\Scripts\python.exe" -m edge.demo --live %MIN% %*
echo.
pause
