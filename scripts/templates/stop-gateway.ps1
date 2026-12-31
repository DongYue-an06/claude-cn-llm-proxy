$ErrorActionPreference = 'Continue'
$gw = Split-Path -Parent $MyInvocation.MyCommand.Path
$pidFile = Join-Path $gw 'gateway.pid'
$port = @@PORT@@
$stopped = 0

function Stop-GatewayProcess([int]$ProcessId) {
    $proc = Get-CimInstance Win32_Process -Filter ("ProcessId=" + $ProcessId) -ErrorAction SilentlyContinue
    if (-not $proc) { return $false }
    $belongs = ($proc.ExecutablePath -like "$gw*") -or ($proc.CommandLine -like "*$gw*")
    if (-not $belongs) { Write-Warning ("Process {0} does not look like this gateway; not stopping it" -f $ProcessId); return $false }
    try { taskkill.exe /PID $ProcessId /T /F | Out-Null; $script:stopped++; Write-Output ("Stopped gateway process tree {0}" -f $ProcessId); return $true }
    catch { Write-Warning $_.Exception.Message; return $false }
}

if (Test-Path -LiteralPath $pidFile) {
    $rootPid = (Get-Content -LiteralPath $pidFile -ErrorAction SilentlyContinue | Select-Object -First 1)
    if ($rootPid -match '^\d+$') { [void](Stop-GatewayProcess ([int]$rootPid)) }
}
foreach ($conn in (Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue)) {
    [void](Stop-GatewayProcess ([int]$conn.OwningProcess))
}
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like "*$gw*" -and ($_.Name -match '^(python|litellm).*\.exe$') } | ForEach-Object {
    [void](Stop-GatewayProcess ([int]$_.ProcessId))
}
if ($stopped -eq 0) { Write-Output 'No gateway process stopped.' }
