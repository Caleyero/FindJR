# =============================================================================
# Regla del Firewall de Windows para el servidor MCP de FinderJR por HTTP.
#
# Permite conexiones TCP ENTRANTES al puerto del MCP (8780 por defecto) solo
# desde la subred local (LocalSubnet), en los perfiles de red Privado y Dominio.
# Si se vuelve a ejecutar, sustituye la regla anterior.
#
# Uso (pide permisos de administrador si no los tiene):
#   .\firewall_mcp_http.ps1                 crea o actualiza la regla (puerto 8780)
#   .\firewall_mcp_http.ps1 -Puerto 9000    otro puerto
#   .\firewall_mcp_http.ps1 -Quitar         borra la regla
# =============================================================================

param(
    [int]$Puerto = 8780,
    [switch]$Quitar
)

$nombre = "FinderJR MCP HTTP (TCP $Puerto, red local)"
$grupo  = "FinderJR"

$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $admin) {
    $argumentos = @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "`"$PSCommandPath`"", "-Puerto", "$Puerto")
    if ($Quitar) { $argumentos += "-Quitar" }
    Start-Process -FilePath "powershell.exe" -Verb RunAs -ArgumentList $argumentos
    exit
}

$ErrorActionPreference = "Stop"
try {
    Get-NetFirewallRule -Group $grupo -ErrorAction SilentlyContinue |
        Where-Object { $_.DisplayName -like "FinderJR MCP HTTP*" } |
        Remove-NetFirewallRule

    if ($Quitar) {
        Write-Host "Regla del MCP de FinderJR eliminada." -ForegroundColor Green
    } else {
        New-NetFirewallRule -DisplayName $nombre -Group $grupo `
            -Description "Servidor MCP de FinderJR (solo lectura) para otros equipos de la red local." `
            -Direction Inbound -Action Allow -Protocol TCP -LocalPort $Puerto `
            -RemoteAddress LocalSubnet -Profile Domain, Private | Out-Null
        Write-Host "Regla creada: $nombre" -ForegroundColor Green
        Write-Host "  Entrante, TCP $Puerto, solo desde LocalSubnet, perfiles Dominio y Privado."

        # Avisos que impedirian que funcione aunque la regla exista
        $publicas = Get-NetConnectionProfile | Where-Object { $_.NetworkCategory -eq "Public" }
        foreach ($p in $publicas) {
            Write-Host ""
            Write-Host "AVISO: la red '$($p.Name)' ($($p.InterfaceAlias)) es PUBLICA y la regla no se aplica en ella." -ForegroundColor Yellow
            Write-Host "  Si es la red de casa u oficina, cambiala a privada con:" -ForegroundColor Yellow
            Write-Host "  Set-NetConnectionProfile -InterfaceIndex $($p.InterfaceIndex) -NetworkCategory Private" -ForegroundColor Yellow
        }
        $bloqueos = Get-NetFirewallRule -Direction Inbound -Action Block -Enabled True -ErrorAction SilentlyContinue |
            Where-Object { ($_ | Get-NetFirewallApplicationFilter).Program -match "python" }
        foreach ($b in $bloqueos) {
            Write-Host ""
            Write-Host "AVISO: hay una regla que BLOQUEA Python y prevalece sobre la nueva: '$($b.DisplayName)'" -ForegroundColor Yellow
            Write-Host "  Revisala en 'Firewall de Windows Defender con seguridad avanzada' > Reglas de entrada." -ForegroundColor Yellow
        }
    }
} catch {
    Write-Host "Error: $($_.Exception.Message)" -ForegroundColor Red
}
Write-Host ""
Read-Host "Pulsa Intro para cerrar"
