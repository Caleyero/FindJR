# =============================================================================
# FinderJR en segundo plano permanente (este PC).
#
# Con el arranque automatico instalado, FinderJR se inicia al entrar en Windows
# sin abrir el navegador y sin apagarse al cerrar la pestana, de modo que basta
# un favorito a http://localhost:8766/ para usarlo en cualquier momento.
#
# Arranque sin sesion (opcional, para el acceso desde Internet): una tarea
# programada arranca FinderJR al encender el PC aunque nadie inicie sesion
# (p. ej. tras reiniciar por actualizaciones). Corre en la sesion 0, sin
# escritorio: al iniciar sesion, el acceso directo de Inicio la releva por una
# instancia en la sesion del usuario (para que "Abrir" y "Abrir ubicacion" se
# vean). La tarea se repite cada 10 min: si no hay ninguna instancia (p. ej. tras
# cerrar sesion) vuelve a arrancarla; si ya la hay, sale al momento.
#
# Uso:
#   .\arranque_automatico.ps1 -Accion Instalar       acceso directo en Inicio + arranca ya
#   .\arranque_automatico.ps1 -Accion InstalarTarea  tarea programada sin sesion (pide permisos de administrador)
#   .\arranque_automatico.ps1 -Accion QuitarTarea    quita la tarea programada (pide permisos de administrador)
#   .\arranque_automatico.ps1 -Accion Quitar         quita acceso directo y tarea, y detiene FinderJR
#   .\arranque_automatico.ps1 -Accion Iniciar        arranca en segundo plano (si no lo esta)
#   .\arranque_automatico.ps1 -Accion Relevo         lo usa el acceso directo de Inicio (ver arriba)
#   .\arranque_automatico.ps1 -Accion Detener        detiene el proceso en segundo plano
#   .\arranque_automatico.ps1 -Accion Estado         indica si esta instalado y respondiendo
# =============================================================================

param(
    [ValidateSet("Instalar", "InstalarTarea", "QuitarTarea", "Quitar", "Iniciar", "Relevo", "Detener", "Estado",
                 "RegistrarTareaAdmin", "BorrarTareaAdmin")]
    [string]$Accion = "Estado",
    [string]$Usuario = ""
)

$ErrorActionPreference = "Stop"

$url       = "http://localhost:8766/"
$puerto    = 8766
$vbs       = Join-Path $PSScriptRoot "finderjr_fondo.vbs"
$vbsSesion = Join-Path $PSScriptRoot "finderjr_sesion.vbs"
$startup   = [Environment]::GetFolderPath("Startup")
$lnk       = Join-Path $startup "FinderJR.lnk"
$tarea     = "FinderJR sin sesion"

function Test-FinderJR {
    try {
        $r = Invoke-WebRequest -Uri "$($url)api/status" -UseBasicParsing -TimeoutSec 5
        return ($r.StatusCode -eq 200)
    } catch {
        return $false
    }
}

function Test-PuertoLibre {
    try {
        $l = New-Object System.Net.Sockets.TcpListener([System.Net.IPAddress]::Loopback, $puerto)
        $l.Start()
        $l.Stop()
        return $true
    } catch {
        return $false
    }
}

function Get-FinderJRProcess {
    Get-CimInstance Win32_Process -Filter "Name = 'python.exe' OR Name = 'pythonw.exe'" |
        Where-Object { $_.CommandLine -match 'app_finder\.py' }
}

function Get-SesionActual {
    return (Get-Process -Id $PID).SessionId
}

function Start-FinderJR {
    if (Test-FinderJR) {
        Write-Host "  FinderJR ya esta en marcha en $url" -ForegroundColor Green
        return
    }
    Start-Process -FilePath "wscript.exe" -ArgumentList @("//B", "//Nologo", "`"$vbs`"")
    for ($i = 0; $i -lt 45; $i++) {
        Start-Sleep -Seconds 1
        if (Test-FinderJR) {
            Write-Host "  FinderJR en marcha en $url" -ForegroundColor Green
            return
        }
    }
    Write-Host "  AVISO: FinderJR no responde tras 45 s. Prueba a arrancarlo con iniciar_finderjr.bat para ver si falta Python o alguna dependencia." -ForegroundColor Yellow
}

function Stop-FinderJR {
    $procs = @(Get-FinderJRProcess)
    if ($procs.Count -eq 0) {
        Write-Host "  FinderJR no estaba en marcha." -ForegroundColor DarkGray
        return
    }
    foreach ($p in $procs) {
        try {
            Stop-Process -Id $p.ProcessId -Force
        } catch {
            Write-Host "  AVISO: no se pudo detener el proceso $($p.ProcessId) (sesion $($p.SessionId)): $($_.Exception.Message)" -ForegroundColor Yellow
        }
    }
    Write-Host "  FinderJR detenido." -ForegroundColor Green
}

# Al iniciar sesion: si FinderJR corre en otra sesion (la 0, arrancado por la tarea
# programada sin escritorio), se detiene y se arranca en la sesion del usuario.
function Invoke-Relevo {
    $sesion = Get-SesionActual
    for ($intento = 0; $intento -lt 3; $intento++) {
        $ajenos = @(Get-FinderJRProcess | Where-Object { $_.SessionId -ne $sesion })
        if ($ajenos.Count -eq 0) { break }
        foreach ($p in $ajenos) {
            try { Stop-Process -Id $p.ProcessId -Force } catch { }
        }
        for ($i = 0; $i -lt 30; $i++) {
            if (Test-PuertoLibre) { break }
            Start-Sleep -Seconds 1
        }
        Start-FinderJR
        Start-Sleep -Seconds 2
    }
    Start-FinderJR
}

function Test-Admin {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    return ([Security.Principal.WindowsPrincipal]$id).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

# Vuelve a ejecutar este script como administrador (ventana de UAC) y espera.
function Invoke-ComoAdmin([string]$accion) {
    $usr = "$env:USERDOMAIN\$env:USERNAME"
    $argumentos = "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -Accion $accion -Usuario `"$usr`""
    try {
        $p = Start-Process -FilePath "powershell.exe" -ArgumentList $argumentos -Verb RunAs -Wait -PassThru
    } catch {
        Write-Host "  Cancelado: hacen falta permisos de administrador." -ForegroundColor Yellow
        return
    }
    if ($p.ExitCode -ne 0) {
        Write-Host "  AVISO: la ventana de administrador termino con error ($($p.ExitCode))." -ForegroundColor Yellow
    }
}

function Register-TareaSinSesion([string]$usr) {
    $pyw = (Get-Command pythonw.exe -ErrorAction SilentlyContinue).Source
    if (-not $pyw) { throw "No se encuentra pythonw.exe en el PATH." }
    $app = Join-Path $PSScriptRoot "app_finder.py"

    $accionTarea = New-ScheduledTaskAction -Execute $pyw `
        -Argument "`"$app`" --no-browser --no-auto-shutdown" -WorkingDirectory $PSScriptRoot
    $alArrancar = New-ScheduledTaskTrigger -AtStartup
    $alArrancar.Delay = "PT30S"
    # Vigilancia: cada 10 min. Si ya hay una instancia (en esta u otra sesion) sale al momento.
    $vigilancia = New-ScheduledTaskTrigger -Once -At (Get-Date).Date -RepetitionInterval (New-TimeSpan -Minutes 10)
    # S4U = "ejecutar tanto si el usuario inicio sesion como si no" sin guardar la contrasena
    # (sin acceso a recursos de red: las carpetas de las fuentes deben ser locales).
    $principal = New-ScheduledTaskPrincipal -UserId $usr -LogonType S4U -RunLevel Limited
    $ajustes = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
        -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew -StartWhenAvailable `
        -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)

    Register-ScheduledTask -TaskName $tarea -Action $accionTarea -Trigger @($alArrancar, $vigilancia) `
        -Principal $principal -Settings $ajustes -Force `
        -Description "FinderJR al encender el PC aunque no se inicie sesion (acceso desde Internet). arranque_automatico.ps1" | Out-Null
}

function Get-Tarea {
    try {
        return Get-ScheduledTask -TaskName $tarea -ErrorAction Stop
    } catch {
        return $null
    }
}

function Set-AccesoDirecto {
    $shell = New-Object -ComObject WScript.Shell
    $sc = $shell.CreateShortcut($lnk)
    $sc.TargetPath       = "$env:WINDIR\System32\wscript.exe"
    $sc.Arguments        = "//B //Nologo `"$vbsSesion`""
    $sc.WorkingDirectory = $PSScriptRoot
    $sc.Description      = "FinderJR en segundo plano ($url)"
    $sc.Save()
}

switch ($Accion) {
    "Instalar" {
        Set-AccesoDirecto
        Write-Host "  Arranque automatico instalado: $lnk" -ForegroundColor Green
        Start-FinderJR
        Write-Host ""
        Write-Host "  Anade este favorito en el navegador: $url" -ForegroundColor White
    }
    "InstalarTarea" {
        # El acceso directo hace el relevo al iniciar sesion: se instala (o actualiza) tambien.
        Set-AccesoDirecto
        Invoke-ComoAdmin "RegistrarTareaAdmin"
        if (Get-Tarea) {
            Write-Host "  Tarea programada '$tarea' instalada: FinderJR arrancara al encender el PC aunque no se inicie sesion." -ForegroundColor Green
            Write-Host "  Al iniciar sesion, el acceso directo de Inicio la pasa a tu sesion." -ForegroundColor White
        } else {
            Write-Host "  La tarea programada no se ha instalado." -ForegroundColor Yellow
        }
        Start-FinderJR
    }
    "QuitarTarea" {
        if (Get-Tarea) {
            Invoke-ComoAdmin "BorrarTareaAdmin"
            if (Get-Tarea) {
                Write-Host "  La tarea programada sigue instalada." -ForegroundColor Yellow
            } else {
                Write-Host "  Tarea programada quitada." -ForegroundColor Green
            }
        } else {
            Write-Host "  La tarea programada no estaba instalada." -ForegroundColor DarkGray
        }
    }
    "RegistrarTareaAdmin" {
        try {
            Register-TareaSinSesion $Usuario
            Write-Host "  Tarea programada registrada para $Usuario." -ForegroundColor Green
            Start-Sleep -Seconds 2
        } catch {
            Write-Host "  ERROR: $($_.Exception.Message)" -ForegroundColor Red
            Read-Host "  Pulsa Intro para cerrar"
            exit 1
        }
    }
    "BorrarTareaAdmin" {
        try {
            Unregister-ScheduledTask -TaskName $tarea -Confirm:$false
        } catch {
            Write-Host "  ERROR: $($_.Exception.Message)" -ForegroundColor Red
            Read-Host "  Pulsa Intro para cerrar"
            exit 1
        }
    }
    "Quitar" {
        if (Test-Path $lnk) {
            Remove-Item $lnk -Force
            Write-Host "  Arranque automatico quitado." -ForegroundColor Green
        } else {
            Write-Host "  El arranque automatico no estaba instalado." -ForegroundColor DarkGray
        }
        if (Get-Tarea) {
            Invoke-ComoAdmin "BorrarTareaAdmin"
            if (-not (Get-Tarea)) { Write-Host "  Tarea programada quitada." -ForegroundColor Green }
        }
        Stop-FinderJR
    }
    "Iniciar" { Start-FinderJR }
    "Relevo"  { Invoke-Relevo }
    "Detener" { Stop-FinderJR }
    "Estado" {
        $inst = if (Test-Path $lnk) { "instalado" } else { "no instalado" }
        $t = Get-Tarea
        $sinSesion = if ($t) { "instalado ($($t.State))" } else { "no instalado" }
        $run  = if (Test-FinderJR) { "respondiendo en $url" } else { "parado" }
        Write-Host "  Arranque automatico: $inst" -ForegroundColor White
        Write-Host "  Arranque sin sesion: $sinSesion" -ForegroundColor White
        Write-Host "  FinderJR:            $run" -ForegroundColor White
        foreach ($p in @(Get-FinderJRProcess)) {
            $donde = if ($p.SessionId -eq 0) { "sesion 0, sin escritorio" } else { "sesion $($p.SessionId)" }
            Write-Host "                       proceso $($p.ProcessId) ($donde)" -ForegroundColor DarkGray
        }
    }
}
