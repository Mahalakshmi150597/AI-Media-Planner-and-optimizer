@echo off
setlocal
cd /d "%~dp0"
set APP_MODE=local-demo
set PYTHONPATH=.
echo.
echo ==========================================================
echo    MEDIAPILOT - NXT24 N1 / CH031 - LOCAL DEMO
 echo ==========================================================
echo.
echo Installing Python dependencies if needed...
py -3 -m pip install -r requirements-local.txt
if errorlevel 1 goto failed
echo.
echo Preparing the labelled synthetic demo campaign...
py -3 -m scripts.seed
if errorlevel 1 goto failed
echo.
echo Open flight cockpit: http://127.0.0.1:8000/dv360.html
echo Open cross-platform planner: http://127.0.0.1:8000/
echo The app is available only on this computer.
py -3 -m uvicorn backend.api:app --host 127.0.0.1 --port 8000 --no-proxy-headers
if errorlevel 1 goto failed
goto end
:failed
echo.
echo Startup failed. Verify Python 3.11+ is installed and PATH is configured.
pause
:end
endlocal
