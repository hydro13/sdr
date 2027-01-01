# Keeps an own copy of the worldwide adsb.lol archive up to date, see adsblol-mirror\README.md.
# About 3.5 GB per day. Log: claude-sdr-control\logs\mirror.log
#
#   -Target FOLDER  existing folder on the disk for the archive
#   -First DAY      oldest day to copy, as YYYY-MM-DD
#   -Parquet        also turn every day into Parquet files that can be searched, and work out
#                   the flights in them (logs: parquet.log and flights.log)
#   -Remove         do not do this any more; what was copied stays

param([string]$Target, [string]$First, [switch]$Parquet, [switch]$Remove)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$python = Join-Path $root '.venv\Scripts\pythonw.exe'

if (-not $Remove) {
    if (-not $First -or -not $Target -or -not (Test-Path $Target)) { throw 'Give an existing folder with -Target, and a day with -First.' }
    if (-not (Test-Path $python)) { throw "Python environment not found: $python" }
}
foreach ($name in 'SDR mirror', 'SDR parquet', 'SDR flights') {
    if (Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue) {
        Stop-ScheduledTask -TaskName $name
        Unregister-ScheduledTask -TaskName $name -Confirm:$false
    }
}
if ($Remove) { 'Removed.'; return }
New-Item -ItemType Directory -Force (Join-Path $root 'claude-sdr-control\logs') | Out-Null

# Every hour it looks for new days; a second copy is never started
$trigger = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Hours 1)
$principal = New-ScheduledTaskPrincipal -LogonType Interactive -RunLevel Limited `
    -UserId ([Security.Principal.WindowsIdentity]::GetCurrent().Name)
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan)
$logs = '..\claude-sdr-control\logs'
$tasks = [ordered]@{ 'SDR mirror' = "mirror_adsblol.py `"$Target`" $First --log $logs\mirror.log" }
if ($Parquet) {
    $tasks['SDR parquet'] = "convert_parquet.py `"$Target`" --log $logs\parquet.log"
    $tasks['SDR flights'] = "find_flights.py `"$Target`" --log $logs\flights.log"
}
foreach ($name in $tasks.Keys) {
    $action = New-ScheduledTaskAction -Execute $python -Argument $tasks[$name] `
        -WorkingDirectory (Join-Path $root 'adsblol-mirror')
    Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger `
        -Principal $principal -Settings $settings | Out-Null
    Start-ScheduledTask -TaskName $name
}
'Installed. It runs now, and looks for new days every hour while you are signed in.'
