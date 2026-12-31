param(
    [Parameter(Mandatory = $true)]
    [string]$BackupDir,
    [string]$GatewayDir = "",
    [switch]$StopProcesses,
    [switch]$RestartGateway
)

$ErrorActionPreference = 'Stop'
$scriptDir = $PSScriptRoot
if (-not $GatewayDir) { $GatewayDir = Join-Path $env:LOCALAPPDATA 'ClaudeLauncher\gateway' }
if (-not (Test-Path -LiteralPath (Join-Path $BackupDir 'manifest.json'))) { throw "Invalid backup directory (missing manifest.json): $BackupDir" }
function Write-Step([string]$Message) { Write-Output ("[rollback] " + $Message) }

if ($StopProcesses) {
    Write-Step "Stopping Claude Desktop processes and the local gateway..."
    $procs = Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object { $_.Name -in @('claude.exe', 'cowork-svc.exe') }
    foreach ($p in $procs) { try { Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue } catch { } }
    $stopScript = Join-Path $GatewayDir 'stop-gateway.ps1'
    if (Test-Path -LiteralPath $stopScript) {
        try { & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $stopScript | Out-Host } catch { Write-Step ("WARNING stopping gateway: " + $_.Exception.Message) }
    }
    Start-Sleep -Seconds 2
}

$venvPython = Join-Path $GatewayDir '.venv\Scripts\python.exe'
$restoreArgs = @((Join-Path $scriptDir 'state.py'), 'restore', '--backup', $BackupDir, '--gateway-dir', $GatewayDir)
if (Test-Path -LiteralPath $venvPython) {
    & $venvPython @restoreArgs 2>&1 | Out-Host
    $code = $LASTEXITCODE
} else {
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if (-not $cmd) { throw 'Python was not found; cannot run state.py restore.' }
    & $cmd.Source @restoreArgs 2>&1 | Out-Host
    $code = $LASTEXITCODE
}
if ($code -ne 0) { throw "restore failed with exit code $code. Backup remains at $BackupDir" }
Write-Step "Configuration files restored from: $BackupDir"

if ($RestartGateway) {
    $startScript = Join-Path $GatewayDir 'start-gateway.ps1'
    if (Test-Path -LiteralPath $startScript) {
        Write-Step "Restarting gateway..."
        & powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File $startScript
        Write-Step "Gateway start requested. Check health before using Claude."
    } else {
        Write-Step "WARNING: start-gateway.ps1 was not found; not restarting the gateway."
    }
}
Write-Step "If the Chinese patch was installed, uninstall it separately with: install_zh_patch.ps1 -Action uninstall -Elevate"
Write-Step "Restart Claude Desktop manually after rollback. No API keys were printed."
exit 0
