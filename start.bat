@echo off
setlocal
cd /d "%~dp0"
set "PYTHON_EXE=%~dp0..\.venv\Scripts\python.exe"
if not exist "%PYTHON_EXE%" goto localvenv
"%PYTHON_EXE%" -c "import fastapi, uvicorn, streamlit, pandas, plotly, pydeck; assert tuple(map(int, streamlit.__version__.split('.')[:2])) >= (1,69)" >nul 2>&1
if not errorlevel 1 goto launch
:localvenv
set "PYTHON_EXE=%~dp0.venv\Scripts\python.exe"
if exist "%PYTHON_EXE%" goto verify
where py >nul 2>&1
if errorlevel 1 (
  python -m venv .venv
) else (
  py -3 -m venv .venv
)
if errorlevel 1 goto failed
:verify
"%PYTHON_EXE%" -c "import fastapi, uvicorn, streamlit, pandas, plotly, pydeck; assert tuple(map(int, streamlit.__version__.split('.')[:2])) >= (1,69)" >nul 2>&1
if not errorlevel 1 goto launch
"%PYTHON_EXE%" -m pip install -r requirements.txt
if errorlevel 1 goto failed
:launch
"%PYTHON_EXE%" launch.py %*
if errorlevel 1 goto failed
exit /b 0
:failed
echo Urban Pulse failed to start. Copy the error above to ChatGPT.
pause
exit /b 1
