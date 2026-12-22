@echo off
setlocal
cd /d "%~dp0"
set "PYTHON_EXE=%~dp0..\.venv\Scripts\python.exe"
if exist "%PYTHON_EXE%" goto run
set "PYTHON_EXE=%~dp0.venv\Scripts\python.exe"
if exist "%PYTHON_EXE%" goto run
set "PYTHON_EXE=python"
:run
"%PYTHON_EXE%" benchmark.py
pause
