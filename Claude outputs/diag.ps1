$o = Join-Path $PSScriptRoot "diag.log"
& {
"== puerto 8766"
Get-NetTCPConnection -LocalPort 8766 -ErrorAction SilentlyContinue | Select-Object LocalAddress,State,OwningProcess | Format-Table -AutoSize | Out-String
foreach ($c in (Get-NetTCPConnection -LocalPort 8766 -State Listen -ErrorAction SilentlyContinue)) {
  Get-Process -Id $c.OwningProcess -ErrorAction SilentlyContinue | Select-Object Id,ProcessName,SessionId,StartTime,Path | Format-List | Out-String
  Get-CimInstance Win32_Process -Filter "ProcessId=$($c.OwningProcess)" | Select-Object ProcessId,ParentProcessId,SessionId,CommandLine | Format-List | Out-String
}
"== python"
Get-CimInstance Win32_Process | Where-Object { $_.Name -match 'python|wsl' } | Select-Object ProcessId,ParentProcessId,SessionId,Name,CreationDate,CommandLine | Format-List | Out-String
"== tarea"
schtasks /query /tn "FinderJR sin sesion" /v /fo list
} *> $o
