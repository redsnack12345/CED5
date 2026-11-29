@echo off
chcp 65001 > nul
title 사용자 프로필 및 시간표 앱 실행기
cd /d "%~dp0"

echo ========================================================
echo   사용자 프로필 및 시간표 관리 시스템을 실행합니다...
echo ========================================================

REM 1. py 명령어로 실행 시도
py standalone_profile_app.py
if %ERRORLEVEL% EQU 0 goto end

REM 2. python 명령어로 실행 시도
python standalone_profile_app.py
if %ERRORLEVEL% EQU 0 goto end

REM 3. 기본 Python 전체 경로로 실행 시도
"C:\Users\user\AppData\Local\Python\bin\python.exe" standalone_profile_app.py
if %ERRORLEVEL% EQU 0 goto end

echo.
echo [오류] 파이썬을 실행하지 못했습니다.
pause

:end
