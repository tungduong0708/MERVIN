@echo off
echo Starting Keyframe Server...
cd /d "%~dp0"
if not exist "node_modules" (
    echo Installing dependencies...
    call npm install
)
echo.
echo Starting server on port 3001...
node server.js
pause
