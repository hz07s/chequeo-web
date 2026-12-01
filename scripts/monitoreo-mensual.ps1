# Chequeo mensual de los clientes con plan de monitoreo.
# Lee data\clientes.csv (url, negocio, rubro, distrito), genera un reporte comparado por cliente
# en reportes\AAAA-MM\ y deja las alertas en data\alertas.txt.
#
# Programarlo (día 1 de cada mes a las 9:00), desde PowerShell:
#   $accion = New-ScheduledTaskAction -Execute "pwsh.exe" -Argument "-NoProfile -File D:\Proyectos\chequeo-web\scripts\monitoreo-mensual.ps1"
#   $cuando = New-ScheduledTaskTrigger -Monthly -DaysOfMonth 1 -At 9am   # o -Weekly -DaysOfWeek Monday
#   Register-ScheduledTask -TaskName "ChequeoWeb-Monitoreo" -Action $accion -Trigger $cuando
#
# Nota: New-ScheduledTaskTrigger no tiene -Monthly en todas las versiones; si falla, usa
#   schtasks /Create /TN ChequeoWeb-Monitoreo /SC MONTHLY /D 1 /ST 09:00 /TR "pwsh -NoProfile -File D:\Proyectos\chequeo-web\scripts\monitoreo-mensual.ps1"

$ErrorActionPreference = "Stop"
$raiz = Split-Path -Parent $PSScriptRoot
Set-Location $raiz

$clientes = Join-Path $raiz "data\clientes.csv"
if (-not (Test-Path $clientes)) {
    Write-Error "Falta $clientes (columnas: url,negocio,rubro,distrito). Copia ejemplos\negocios.csv."
}

$mes = Get-Date -Format "yyyy-MM"
$salida = Join-Path $raiz "reportes\$mes"
$alertas = Join-Path $raiz "data\alertas.txt"
$registro = Join-Path $raiz "data\monitoreo.log"

uv run python -m chequeo_web monitorear $clientes --salida $salida --alertas $alertas *>> $registro
$codigo = $LASTEXITCODE

if ($codigo -eq 2) {
    # Hay alertas: aviso visible en el escritorio.
    Add-Type -AssemblyName System.Windows.Forms
    $aviso = New-Object System.Windows.Forms.NotifyIcon
    $aviso.Icon = [System.Drawing.SystemIcons]::Warning
    $aviso.Visible = $true
    $aviso.ShowBalloonTip(15000, "Chequeo Web", "Hay alertas de clientes: revisa data\alertas.txt", "Warning")
    Start-Sleep -Seconds 15  # el globo desaparece si el proceso termina antes
    $aviso.Dispose()
}
exit $codigo
