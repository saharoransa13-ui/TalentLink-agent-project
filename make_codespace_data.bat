@echo off
cd /d "%~dp0"
echo Packing the knowledge base for GitHub Codespaces...
if exist codespace_data.zip del codespace_data.zip
powershell -NoProfile -Command "Compress-Archive -Path data\knowledge_base, data\chroma_db, data\recommendation_index.npz -DestinationPath codespace_data.zip"
if errorlevel 1 (
  echo Packing failed.
  pause
  exit /b 1
)
echo.
echo Done: codespace_data.zip
echo Upload it to the project folder in your Codespace, then run:  bash start_codespace.sh
pause
