$log = Join-Path $PSScriptRoot "reiniciar.log"
"$(Get-Date) detener PID 22708 (elevado)" | Out-File $log
try {
  Start-Process -FilePath "taskkill.exe" -ArgumentList "/PID 22708 /F" -Verb RunAs -Wait -WindowStyle Hidden
  "taskkill lanzado" | Out-File $log -Append
} catch { "UAC rechazado o error: $($_.Exception.Message)" | Out-File $log -Append; exit 1 }
Start-Sleep -Seconds 4
"proceso sigue vivo: $([bool](Get-Process -Id 22708 -ErrorAction SilentlyContinue))" | Out-File $log -Append
Set-Location (Split-Path $PSScriptRoot -Parent)
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File "arranque_automatico.ps1" -Accion Iniciar *>> $log
