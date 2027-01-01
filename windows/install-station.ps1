# Lets Windows start the aircraft receiver by itself, see "Run unattended" in README.md.
#
# As administrator: starts with Windows, also when nobody signs in.
# Otherwise:        starts when you sign in.
#
#   -Remove         stop it and do not start it any more

param([switch]$Remove)
$ErrorActionPreference = 'Stop'
$name = 'SDR station'
$root = Split-Path $PSScriptRoot -Parent
$python = Join-Path $root '.venv\Scripts\pythonw.exe'
$me = [Security.Principal.WindowsIdentity]::GetCurrent()
$admin = ([Security.Principal.WindowsPrincipal]$me).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

if (Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue) {
    Stop-ScheduledTask -TaskName $name
    Unregister-ScheduledTask -TaskName $name -Confirm:$false
}
if ($Remove) { 'Removed.'; return }
if (-not (Test-Path $python)) { throw "Python environment not found: $python" }

$action = New-ScheduledTaskAction -Execute $python -Argument 'station.py' `
    -WorkingDirectory (Join-Path $root 'claude-sdr-control')
# The second trigger starts it again should it ever stop; a second copy is never started
$repeat = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Minutes 5)
if ($admin) {
    $first = New-ScheduledTaskTrigger -AtStartup
    $principal = New-ScheduledTaskPrincipal -UserId $me.Name -LogonType S4U -RunLevel Limited
} else {
    $first = New-ScheduledTaskTrigger -AtLogOn -User $me.Name
    $principal = New-ScheduledTaskPrincipal -UserId $me.Name -LogonType Interactive -RunLevel Limited
}
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan)
$settings.Priority = 4      # normal; the default is low, and samples would get lost
Register-ScheduledTask -TaskName $name -Action $action -Trigger $first, $repeat `
    -Principal $principal -Settings $settings | Out-Null
Start-ScheduledTask -TaskName $name

if ($admin) { 'Installed. It runs now, and starts with Windows, also when nobody signs in.' }
else { 'Installed. It runs now, and starts when you sign in. Run this as administrator to start it without signing in.' }
