@echo off
REM ===========================================================================
REM Servidor MCP de FinderJR por HTTP para la red local: http://<IP-de-este-PC>:8780/mcp
REM Solo lectura (mismo script que usa Claude Desktop por stdio: tools\mcp_finderjr.py).
REM
REM Uso:  iniciar_mcp_http.bat            puerto 8780
REM       iniciar_mcp_http.bat 9000       otro puerto
REM Se queda en marcha mientras el servidor funcione (Ctrl+C para pararlo).
REM El registro de peticiones se guarda en data\mcp_http.log
REM Para el arranque con Windows: Programador de tareas (ver CLAUDE.md).
REM ===========================================================================
cd /d "%~dp0"

set "PUERTO=8780"
if not "%~1"=="" set "PUERTO=%~1"
set "LOG=%~dp0data\mcp_http.log"

where python >nul 2>&1
if errorlevel 1 goto sin_python

echo FinderJR MCP (HTTP) en el puerto %PUERTO%. Registro: %LOG%
echo Para pararlo: Ctrl+C o cerrar esta ventana.
python "%~dp0tools\mcp_finderjr.py" --http --port %PUERTO% 2>> "%LOG%"
exit /b %errorlevel%

:sin_python
echo FinderJR MCP: no se ha encontrado Python en el PATH.>> "%LOG%"
echo No se ha encontrado Python en el PATH.
exit /b 1
