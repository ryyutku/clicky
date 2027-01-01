@echo off
cd /d "%~dp0"
echo Clicky is running. Say "Clicky", press Ctrl+Alt+K, or push the mouse to the top middle of the screen. Close this window or press Ctrl+C to quit.
.venv\Scripts\python.exe -X utf8 buddy.py
