@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "PY="
for %%P in ("%LOCALAPPDATA%\Programs\GIMP 3\bin\python.exe" "%ProgramFiles%\GIMP 3\bin\python.exe" "%ProgramFiles(x86)%\GIMP 3\bin\python.exe") do (
  if not defined PY if exist "%%~P" set "PY=%%~P"
)
if not defined PY where py >nul 2>nul && set "PY=py"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY (
  echo Nie znaleziono Pythona. Zainstaluj GIMP 3 albo Pythona 3.
  pause
  exit /b 1
)
"%PY%" profile.py install
pause
