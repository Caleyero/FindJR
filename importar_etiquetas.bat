@echo off
REM Importa en este puesto las etiquetas y expedientes exportados en otro (tools\traspaso_etiquetas.py).
REM Uso: arrastrar el .json sobre este archivo, o dejarlo en la carpeta traspaso\ y hacer doble clic.
REM Combina sin borrar nada y hace antes una copia de seguridad. Detiene FinderJR y lo vuelve a arrancar.
setlocal
cd /d "%~dp0"
echo.
echo  FinderJR - Importar etiquetas y expedientes
echo  ===========================================
echo.

if not exist "finder\expedientes.py" (
    echo  Esta copia de FinderJR es antigua. Actualizala primero con menu.bat, opcion "Bajar".
    goto fin
)

set "JSON=%~1"
if "%JSON%"=="" (
    for /f "delims=" %%F in ('dir /b /o:d "traspaso\etiquetas_*.json" 2^>nul') do set "JSON=%~dp0traspaso\%%F"
)
if "%JSON%"=="" (
    echo  No encuentro el archivo exportado. Arrastra el .json sobre este .bat
    echo  o copialo en la carpeta traspaso\ de FinderJR.
    goto fin
)

where python >nul 2>&1
if errorlevel 1 (
    echo  No se encuentra Python en este equipo.
    goto fin
)

echo  Deteniendo FinderJR...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0arranque_automatico.ps1" -Accion Detener
echo.
python tools\traspaso_etiquetas.py importar "%JSON%"
echo.
echo  Arrancando FinderJR...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0arranque_automatico.ps1" -Accion Iniciar

:fin
echo.
pause
