@echo off
rem Command-line installer. Not tested on Windows by the maintainers.
cd /d "%~dp0.."
set PYTHONPATH=src
where py >nul 2>nul && (py -3 -m dlptbr_installer %*) || (python -m dlptbr_installer %*)
