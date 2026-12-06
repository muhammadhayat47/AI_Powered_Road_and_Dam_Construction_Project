@echo off
title AI Road and Dam Construction Management System - Server
color 0A

echo =====================================================================
echo  AI-Powered Road and Dam Construction Project Management System
echo  BS Computer Science Final Year Project - Zimran Ahmad
echo =====================================================================
echo.
echo Starting Flask Server on http://127.0.0.1:5050 ...
echo Please keep this command prompt window open while using the website!
echo.

cd /d "c:\Users\LAPTOPS HUB\Desktop\AI_Powered_Road_and_Dam_Contruction_Project"

:: Open the browser after 2 seconds automatically
start "" cmd /c "timeout /t 2 >nul & start http://127.0.0.1:5050"

:: Start Flask app
python run.py

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [ERROR] The server stopped unexpectedly.
    pause
)
