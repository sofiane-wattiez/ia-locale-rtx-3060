@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0"
if not exist "Strata\python\python.exe" (
    echo Lance d'abord Installer IA.cmd dans ce dossier.
    pause
    exit /b 1
)
title IA locale - RTX 3060
set "PYTHONUTF8=1"
set "STRATA_PYTHON="
set "STRATA_COMPONENTS_DIR=%~dp0Strata-components"
set "STRATA_INSTALL_DIR=%~dp0install"
if exist "install\models.txt" (
    set "STRATA_PROFILE_DIR=%~dp0install\profiles"
    set "STRATA_SETTINGS_FILE=%~dp0install\settings.json"
)
set "STRATA_CMD=%~dp0Strata\bin\strata.cmd"
:menu
cls
echo.
echo    IA LOCALE    /    Qwen et Strata
echo    ----------------------------------------------------
echo.
echo    AUTOMATIQUE    Texte et images
echo      1    Qwen3.5 9B    Huihui Abliterated
echo      2    Qwen3-VL 8B   Instruct Uncensored
echo.
echo    STRATA    GPU + RAM
echo      3    Qwen4 35B     Compact Uncensored
echo      4    Arreter Qwen4 si la fenetre a ete fermee
echo.
echo    MODE MIXTE    Si la memoire graphique est occupee
echo      5    Qwen3.5 9B    GPU + processeur et RAM
echo      6    Qwen3-VL 8B   GPU + processeur et RAM
echo.
echo      7    Voir le materiel et les reglages automatiques
echo      0    Quitter
echo.
choice /c 12345670 /n /m "    Choix [1-7 ou 0] ? "
set "n=%errorlevel%"
if %n% GEQ 8 exit /b 0
if %n% EQU 0 exit /b 0
if %n% EQU 7 (
    "%~dp0Strata\python\python.exe" -I -X utf8 "%~dp0hardware.py"
    pause
    goto menu
)
if %n% EQU 4 goto stop
if %n% EQU 3 goto strata
if %n% EQU 1 set "opts=9b"
if %n% EQU 2 set "opts=8b"
if %n% EQU 5 set "opts=9b --ram"
if %n% EQU 6 set "opts=8b --ram"
"%~dp0Strata\python\python.exe" -I -X utf8 "%~dp0local.py" %opts%
if errorlevel 1 pause
goto menu
:strata
"%~dp0Strata\python\python.exe" -I -c "import socket,sys; s=socket.socket(); s.settimeout(1); sys.exit(s.connect_ex(('127.0.0.1',8091))==0)"
if errorlevel 1 (
    echo Port 8091 occupe. Arrete d'abord le petit Qwen dans sa fenetre.
    pause
    goto menu
)
echo Demarrage de Strata sur http://127.0.0.1:8092
"%~dp0Strata\python\python.exe" -I -X utf8 "%~dp0hardware.py" strata --preset Qwen4-3060-UC --no-tui --open
if errorlevel 1 (
    pause
    goto menu
)
echo Garde cette fenetre ouverte. Appuie sur une touche ici pour arreter Qwen4.
pause >nul
:stop
call "%STRATA_CMD%" launch --stop --preset Qwen4-3060-UC
if errorlevel 1 pause
goto menu
