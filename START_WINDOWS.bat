@echo off
setlocal
cd /d "%~dp0"
set KERAS_BACKEND=tensorflow
set OMP_NUM_THREADS=1
set MKL_NUM_THREADS=1
set OPENBLAS_NUM_THREADS=1
set "PYTHON=.venv\Scripts\python.exe"
if exist .venv64\Scripts\python.exe set "PYTHON=.venv64\Scripts\python.exe"
if exist "%PYTHON%" goto check
where py >nul 2>nul
if errorlevel 1 goto fallback
py -3.11-64 -m venv .venv
if not errorlevel 1 goto check
py -3.12-64 -m venv .venv
if not errorlevel 1 goto check
py -3.13-64 -m venv .venv
if not errorlevel 1 goto check
:fallback
python -m venv .venv
if errorlevel 1 goto fail
:check
"%PYTHON%" -c "import struct,sys; print(sys.version); sys.exit(0 if struct.calcsize('P')==8 and (3,11)<=sys.version_info[:2]<=(3,13) else 1)"
if errorlevel 1 (
  echo Python 3.11, 3.12 or 3.13 64-bit is required. See README.md.
  goto fail
)
"%PYTHON%" -m pip install -r requirements.txt
if errorlevel 1 goto fail
"%PYTHON%" server.py --open
if errorlevel 1 goto fail
exit /b 0
:fail
echo Setup or startup failed. If Windows blocks a DLL, see README.md.
pause
exit /b 1
