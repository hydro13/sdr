# Adds yesterday's flights around Brussels Airport from the adsb.lol archive every
# day, see "Routes around Brussels Airport" in README.md. About 2.5 GB per day.
#
# Starts at 07:00, or as soon as possible after that. Days that are missing are
# tried again at 13:00 and 19:00, and for a week. Log: claude-sdr-control\logs\archive.log
#
#   -Copy FOLDER    read from an own copy (see install-mirror.ps1) instead of downloading.
#                   Looks every hour, and adds all days that are in it, up to 400 days back.
#   -Remove         do not do this any more

param([string]$Copy, [switch]$Remove)
$ErrorActionPreference = 'Stop'
$name = 'SDR archive'
$root = Split-Path $PSScriptRoot -Parent
$folder = Join-Path $root 'claude-sdr-control'
$python = Join-Path $root '.venv\Scripts\pythonw.exe'

if (Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue) {
    Stop-ScheduledTask -TaskName $name
    Unregister-ScheduledTask -TaskName $name -Confirm:$false
}
if ($Remove) { 'Removed.'; return }
if (-not (Test-Path $python)) { throw "Python environment not found: $python" }
New-Item -ItemType Directory -Force (Join-Path $folder 'logs') | Out-Null

if ($Copy) {
    $arguments = "import_adsblol.py --missing 400 --copy `"$Copy`" --log logs\archive.log"
    $triggers = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Hours 1)
} else {
    $arguments = 'import_adsblol.py --missing 7 --log logs\archive.log'
    $triggers = '07:00', '13:00', '19:00' | ForEach-Object { New-ScheduledTaskTrigger -Daily -At $_ }
}
$action = New-ScheduledTaskAction -Execute $python -WorkingDirectory $folder -Argument $arguments
$principal = New-ScheduledTaskPrincipal -LogonType Interactive -RunLevel Limited `
    -UserId ([Security.Principal.WindowsIdentity]::GetCurrent().Name)
# The default priority is low, so receiving goes first
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan)
Register-ScheduledTask -TaskName $name -Action $action -Trigger $triggers `
    -Principal $principal -Settings $settings | Out-Null
"Installed. It runs $(if ($Copy) { 'every hour' } else { 'every day at 07:00' }) while you are signed in."
