@echo off
cd /d "%~dp0"
py -m pip install pyinstaller || goto fail
py -m PyInstaller --onefile --noconsole --name RobRunTimer rob_run_counter.py || goto fail
echo.
echo Done. Your file is dist\RobRunTimer.exe
pause
exit /b
:fail
echo.
echo Build failed. Check that Python is installed, then read the error above.
pause
