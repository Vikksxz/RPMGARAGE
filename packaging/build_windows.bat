@echo off
setlocal
cd /d %~dp0\..
if not exist .venv\Scripts\python.exe (
  echo Crea primero el entorno: python -m venv .venv
  exit /b 1
)
.venv\Scripts\python.exe -m pip install -e ".[dev]" pyinstaller
.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean packaging\RPMGARAGE.spec
echo.
echo Build listo en dist\RPMGARAGE\RPMGARAGE.exe
