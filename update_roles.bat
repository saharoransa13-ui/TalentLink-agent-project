@echo off
rem Refresh data\roles.json from O*NET and ESCO.
rem Runs the three scripts in order, shows the comparison, and replaces
rem roles.json only if you answer y. The old file is backed up first.
cd /d "%~dp0"

echo.
echo [1/3] O*NET technology skills...
.venv\Scripts\python.exe -m backend.role_sources.fetch_onet || goto failed

echo.
echo [2/3] ESCO essential and optional skills...
.venv\Scripts\python.exe -m backend.role_sources.fetch_esco || goto failed

echo.
echo [3/3] Building data\roles_candidate.json...
.venv\Scripts\python.exe -m backend.role_sources.build_roles || goto failed

echo.
echo Opening data\role_sources\roles_diff.md - review it before answering.
start "" "data\role_sources\roles_diff.md"
echo.
set "ok="
set /p ok=Replace data\roles.json with the candidate? (y/n): 
if /i not "%ok%"=="y" (
    echo roles.json was not changed.
    goto end
)

.venv\Scripts\python.exe -c "import datetime, pathlib, shutil; h = pathlib.Path('data/roles_history'); h.mkdir(exist_ok=True); stamp = datetime.datetime.now().isoformat(timespec='minutes').replace(':', ''); backup = h / ('roles_' + stamp + '.json'); shutil.copy('data/roles.json', backup); shutil.copy('data/roles_candidate.json', 'data/roles.json'); print('Backup saved to', backup); print('data/roles.json replaced. Restart the server to use it.')" || goto failed
goto end

:failed
echo.
echo A step failed (see the message above). data\roles.json was not changed.

:end
echo.
pause
