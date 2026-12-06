# =============================================================================
# Prueba del servidor MCP de FinderJR por HTTP en este equipo.
#  1. Si no hay nada escuchando en el puerto, lo arranca (iniciar_mcp_http.bat, minimizado).
#  2. Envia initialize y tools/list a http://localhost:<puerto>/mcp y muestra el resultado.
#  3. Indica si existe la regla del firewall y la IP local que deben usar los otros equipos.
# Uso:  .\probar_mcp_http.ps1   (o boton derecho > Ejecutar con PowerShell)
# =============================================================================
param([int]$Puerto = 8780)

$url = "http://localhost:$Puerto/mcp"
$cab = @{ Accept = "application/json, text/event-stream" }

function Enviar($cuerpo) {
    $r = Invoke-WebRequest -Uri $url -Method Post -Body $cuerpo -ContentType "application/json" `
        -Headers $cab -UseBasicParsing -TimeoutSec 15
    $texto = [Text.Encoding]::UTF8.GetString($r.RawContentStream.ToArray())
    return @{ Codigo = $r.StatusCode; Json = ($texto | ConvertFrom-Json) }
}

function Escuchando {
    return [bool](Get-NetTCPConnection -LocalPort $Puerto -State Listen -ErrorAction SilentlyContinue)
}

Write-Host "== Servidor ==" -ForegroundColor Cyan
if (Escuchando) {
    Write-Host "  Ya hay un proceso escuchando en el puerto $Puerto."
} else {
    Write-Host "  Arrancando iniciar_mcp_http.bat (ventana minimizada)..."
    Start-Process -FilePath (Join-Path $PSScriptRoot "iniciar_mcp_http.bat") -ArgumentList "$Puerto" -WindowStyle Minimized
    for ($i = 0; $i -lt 15 -and -not (Escuchando); $i++) { Start-Sleep -Seconds 1 }
}
$escucha = Get-NetTCPConnection -LocalPort $Puerto -State Listen -ErrorAction SilentlyContinue
foreach ($e in $escucha) { Write-Host "  Escuchando en $($e.LocalAddress):$($e.LocalPort)" }

Write-Host ""
Write-Host "== Peticion a $url ==" -ForegroundColor Cyan
try {
    $ini = Enviar '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"prueba","version":"1"}}}'
    Write-Host ("  initialize: HTTP {0} -> {1} {2}, protocolo {3}" -f $ini.Codigo, $ini.Json.result.serverInfo.name,
        $ini.Json.result.serverInfo.version, $ini.Json.result.protocolVersion) -ForegroundColor Green
    $lst = Enviar '{"jsonrpc":"2.0","id":2,"method":"tools/list"}'
    Write-Host ("  tools/list: HTTP {0} -> {1}" -f $lst.Codigo, (($lst.Json.result.tools | ForEach-Object { $_.name }) -join ", ")) -ForegroundColor Green
    $est = Enviar '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"estado","arguments":{}}}'
    $datos = $est.Json.result.content[0].text | ConvertFrom-Json
    foreach ($f in $datos.fuentes) {
        Write-Host ("  estado: fuente {0}: {1} documentos, ultima indexacion {2}" -f $f.id, $f.documentos, $f.ultima_indexacion) -ForegroundColor Green
    }
} catch {
    Write-Host "  ERROR: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "  Mira el registro: $(Join-Path $PSScriptRoot 'data\mcp_http.log')"
}

Write-Host ""
Write-Host "== Firewall ==" -ForegroundColor Cyan
$regla = Get-NetFirewallRule -Group "FinderJR" -ErrorAction SilentlyContinue | Where-Object { $_.DisplayName -like "FinderJR MCP HTTP*" }
if ($regla) {
    foreach ($r in $regla) { Write-Host "  Regla presente: $($r.DisplayName) (habilitada: $($r.Enabled), perfiles: $($r.Profile))" -ForegroundColor Green }
} else {
    Write-Host "  No existe la regla. Ejecuta firewall_mcp_http.ps1" -ForegroundColor Yellow
}
foreach ($p in Get-NetConnectionProfile) { Write-Host "  Red '$($p.Name)' ($($p.InterfaceAlias)): $($p.NetworkCategory)" }

Write-Host ""
Write-Host "== IP local de este equipo ==" -ForegroundColor Cyan
$conf = Get-NetIPConfiguration | Where-Object { $_.IPv4DefaultGateway -and $_.NetAdapter.Status -eq "Up" }
foreach ($c in $conf) {
    foreach ($ip in $c.IPv4Address) {
        Write-Host ("  {0}: {1}/{2}  ->  http://{1}:{3}/mcp" -f $c.InterfaceAlias, $ip.IPAddress, $ip.PrefixLength, $Puerto) -ForegroundColor Green
    }
}
Write-Host ""
Read-Host "Pulsa Intro para cerrar"
