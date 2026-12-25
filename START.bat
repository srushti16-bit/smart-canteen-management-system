@echo off
REM Smart Canteen - Quick Start Script
REM This script starts the backend server and opens the frontend

echo.
echo ================================================
echo  Smart Canteen - Quick Start
echo ================================================
echo.

REM Check if backend directory exists
if not exist "backend" (
    echo Error: backend directory not found. Please run from project root.
    pause
    exit /b 1
)

REM Start backend server
echo Starting backend server on http://localhost:5000...
echo.
echo A new window will open - KEEP IT RUNNING while you use the app
echo.
start cmd /k "cd backend && python app.py"

REM Give the server a moment to start
timeout /t 2 /nobreak

REM Open frontend in browser
echo Opening frontend in your browser...
cd frontend
start index.html

echo.
echo ================================================
echo  Frontend opened! Login with demo credentials:
echo  Student: student@test.com / 123456
echo  Staff: staff@test.com / 123456
echo ================================================
echo.
echo Press any key to close this window...
pause >nul
