<#
Programa la copia de seguridad diaria en el Programador de tareas de Windows (D71).

    .\backend\scripts\schedule_backup.ps1                 cada día a las 14:00
    .\backend\scripts\schedule_backup.ps1 -Hora 22:00     a otra hora
    .\backend\scripts\schedule_backup.ps1 -Quitar         deja de hacerla

Repetirlo cambia la tarea que ya hay. Si el equipo está apagado a esa hora, la copia se
hace al encenderlo. Solo se ejecuta con la sesión de este usuario iniciada: así no hay que
guardar su contraseña. El resultado de cada día queda en backups\registro.log.
#>
param(
    [ValidatePattern('^([01]\d|2[0-3]):[0-5]\d$')] [string] $Hora = '14:00',
    [switch] $Quitar
)
$ErrorActionPreference = 'Stop'
$nombre = 'InsightFlow - copia de seguridad'

if ($Quitar) {
    Unregister-ScheduledTask -TaskName $nombre -Confirm:$false
    Write-Output "Tarea «$nombre» quitada. Las copias que ya hay no se borran."
    return
}

$backend = Split-Path -Parent $PSScriptRoot
# pythonw no abre ninguna ventana.
$python = Join-Path $backend '.venv\Scripts\pythonw.exe'
if (-not (Test-Path $python)) { throw "No existe $python. Crea antes el entorno virtual (README.md)." }

$accion = New-ScheduledTaskAction -Execute $python -Argument 'scripts\backup.py crear --registro' -WorkingDirectory $backend
$cada = New-ScheduledTaskTrigger -Daily -At $Hora
$ajustes = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 2)
Register-ScheduledTask -TaskName $nombre -Action $accion -Trigger $cada -Settings $ajustes -Force `
    -Description 'Copia diaria de la base de datos y los archivos originales de InsightFlow.' | Out-Null
Write-Output "Copia de seguridad programada cada día a las $Hora."
