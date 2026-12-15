@echo off
setlocal
pushd "%~dp0" || exit /b 1
if exist ".venv\Scripts\python.exe" goto setup
where py >nul 2>nul
if errorlevel 1 goto fallback
py -3.12 -m venv .venv
if errorlevel 1 goto fallback
goto setup
:fallback
python -m venv .venv
if errorlevel 1 goto failed
:setup
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -X utf8 -B 05_figures.py
if errorlevel 1 goto failed
echo Done. Open "%CD%\figures\python" for the plots.
popd
pause
exit /b 0
:failed
echo Run failed. Read the error above. Check Python 3.12 and package installation.
popd
pause
exit /b 1
