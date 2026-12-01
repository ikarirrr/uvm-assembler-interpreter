@echo off
REM Run all project tests on Windows.
cd /d "%~dp0"
python -m unittest discover -s tests -v
exit /b %ERRORLEVEL%
