' Acceso directo de Inicio (al iniciar sesion): arranca FinderJR en segundo plano
' permanente en la sesion del usuario. Si lo arranco antes la tarea programada
' "FinderJR sin sesion" (sesion 0, sin escritorio), la releva por esta sesion.
Option Explicit
Dim fso, scriptDir, WshShell
Set fso = CreateObject("Scripting.FileSystemObject")
scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)
Set WshShell = CreateObject("WScript.Shell")
WshShell.CurrentDirectory = scriptDir
WshShell.Run "powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File """ & _
    fso.BuildPath(scriptDir, "arranque_automatico.ps1") & """ -Accion Relevo", 0, False
