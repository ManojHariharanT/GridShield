@echo off
setlocal
cd /d "%~dp0"
set "PYTHON=.venv\Scripts\python.exe"
if exist .venv64\Scripts\python.exe set "PYTHON=.venv64\Scripts\python.exe"
echo Keep START_WINDOWS.bat running while you check the application.
"%PYTHON%" test_preprocessing.py || goto fail
"%PYTHON%" test_real_consumers.py || goto fail
echo All application checks passed. See local_test_results.json.
pause
exit /b 0
:fail
echo Verification failed. Check the error above and confirm the server is ready on port 8000.
pause
exit /b 1
