@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
 echo Create the virtual environment and install requirements first. See INSTALL.md.
 pause
 exit /b 1
)
start "ReverseForge" ".venv\Scripts\pythonw.exe" reverseforge.py
