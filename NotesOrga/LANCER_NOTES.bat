@echo off
title NotesOrga LREGE - port 5007
cd /d "%~dp0"
echo Demarrage NotesOrga (port 5007)...
start "" http://localhost:5007
python app.py
pause
