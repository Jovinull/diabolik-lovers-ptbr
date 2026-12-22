@echo off
rem Opens the graphical installer (needs Python 3.9+ with tkinter). Not tested on Windows by the maintainers.
cd /d "%~dp0.."
set PYTHONPATH=src
where py >nul 2>nul && (py -3 -m dlptbr_installer gui %*) || (python -m dlptbr_installer gui %*)
pause
