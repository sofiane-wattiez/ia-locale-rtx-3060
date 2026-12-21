@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
title Installation IA locale
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0installer.ps1" %*
set "result=%errorlevel%"
if not "%result%"=="0" echo Installation interrompue. Relance le script apres correction.
if "%~1"=="" pause
exit /b %result%
