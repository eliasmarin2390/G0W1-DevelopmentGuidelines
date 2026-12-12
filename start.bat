@echo off
setlocal
cd /d "%~dp0"

if exist ".venv\Scripts\pythonw.exe" (
    start "" ".venv\Scripts\pythonw.exe" -m gow1_local_controller.launcher
    exit /b 0
)

where pyw.exe >nul 2>nul
if not errorlevel 1 (
    start "" pyw.exe -3 -m gow1_local_controller.launcher
    exit /b 0
)

where pythonw.exe >nul 2>nul
if not errorlevel 1 (
    start "" pythonw.exe -m gow1_local_controller.launcher
    exit /b 0
)

echo No se encontro Python para iniciar GOW1 Local Controller.
echo Instala Python y las dependencias del proyecto, o crea el entorno .venv.
pause
exit /b 1
