param(
    [Parameter(Mandatory = $true)]
    [string]$Providers,
    [string]$GatewayDir = "",
    [switch]$SkipVenv,
    [switch]$SkipTask,
    [switch]$NoStart,
    [switch]$SkipProbe,
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'
$scriptDir = $PSScriptRoot
$repoRoot = Split-Path -Parent $scriptDir
$manifestPath = Join-Path $scriptDir 'providers.json'
if (-not (Test-Path -LiteralPath $manifestPath)) { throw "providers.json not found: $manifestPath" }
$manifest = Get-Content -LiteralPath $manifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
if (-not $GatewayDir) { $GatewayDir = Join-Path $env:LOCALAPPDATA 'ClaudeLauncher\gateway' }
$port = [int]$manifest.gateway.port
$litellmVersion = [string]$manifest.gateway.litellm_version
$pythonVersion = [string]$manifest.gateway.python_version
$startupTimeout = [int]$manifest.gateway.startup_timeout_seconds

$selected = @()
foreach ($raw in ($Providers -replace ([string][char]0xFF0C), ',' -replace ([string][char]0x3001), ',').Split(',')) {
    $name = $raw.Trim().ToLowerInvariant()
    if (-not $name) { continue }
    if ($name -in @('all', '*')) {
        $selected = @($manifest.providers.PSObject.Properties.Name)
        break
    }
    if (@($manifest.providers.PSObject.Properties.Name) -notcontains $name) {
        throw "Unknown provider '$raw'. Supported: $($manifest.providers.PSObject.Properties.Name -join ', ')"
    }
    if ($selected -notcontains $name) { $selected += $name }
}
if ($selected.Count -eq 0) { throw 'No provider selected.' }

function Write-Step([string]$Message) { Write-Output ("[install-gateway] " + $Message) }

$venvDir = Join-Path $GatewayDir '.venv'
$venvPython = Join-Path $venvDir 'Scripts\python.exe'
$litellmExe = Join-Path $venvDir 'Scripts\litellm.exe'

function Invoke-RepoPython([string[]]$Arguments) {
    if (Test-Path -LiteralPath $venvPython) {
        & $venvPython @Arguments 2>&1 | Out-Host
        return $LASTEXITCODE
    }
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd) {
        & $cmd.Source @Arguments 2>&1 | Out-Host
        return $LASTEXITCODE
    }
    $py = Get-Command py -ErrorAction SilentlyContinue
    if ($py) {
        & $py.Source -3 @Arguments 2>&1 | Out-Host
        return $LASTEXITCODE
    }
    throw 'Python was not found. Install Python 3.12 or use an existing gateway .venv.'
}

# 1) Generate gateway files from the manifest.
$setupArgs = @((Join-Path $scriptDir 'setup_gateway.py'), '--providers', ($selected -join ','), '--gateway-dir', $GatewayDir)
if ($DryRun) { $setupArgs += '--dry-run' }
Write-Step ("Generating gateway configuration for: " + ($selected -join ', '))
$code = Invoke-RepoPython $setupArgs
if ($code -ne 0) { throw "setup_gateway.py failed with exit code $code" }
if ($DryRun) { Write-Step 'DRY RUN complete. No files, venv, processes, or tasks were created.'; exit 0 }

# 2) Verify that the required secret names are present (values are never printed).
$envFile = Join-Path $GatewayDir 'providers.env'
$envMap = @{}
if (Test-Path -LiteralPath $envFile) {
    foreach ($line in (Get-Content -LiteralPath $envFile -Encoding UTF8)) {
        $s = $line.Trim()
        if (-not $s -or $s.StartsWith('#') -or $s.IndexOf('=') -lt 1) { continue }
        $idx = $s.IndexOf('=')
        $envMap[$s.Substring(0, $idx).Trim()] = $s.Substring($idx + 1).Trim()
    }
}
$needed = @('LITELLM_MASTER_KEY')
foreach ($provId in $selected) { $needed += [string]$manifest.providers.$provId.env_key }
$missing = @()
foreach ($k in $needed) { if (-not $envMap.ContainsKey($k) -or [string]::IsNullOrWhiteSpace($envMap[$k])) { $missing += $k } }
if ($missing.Count -gt 0) {
    throw ("Missing secret values in providers.env (presence only): " + ($missing -join ', ') + ". Run scripts/setup-secrets.ps1 -Providers '$($selected -join ',')' in a visible terminal first.")
}
Write-Step ("Secret presence check passed for: " + ($needed -join ', '))

# 3) Ensure the LiteLLM virtual environment.
if (-not $SkipVenv) {
    if ((Test-Path -LiteralPath $litellmExe) -and (Test-Path -LiteralPath $venvPython)) {
        Write-Step "Existing LiteLLM virtual environment found; skipping install."
    } else {
        $uv = Get-Command uv -ErrorAction SilentlyContinue
        if (-not $uv) {
            $py312 = Get-Command py -ErrorAction SilentlyContinue
            $fallbackOk = $false
            if ($py312) {
                try {
                    $pyArg = "-" + $pythonVersion
                    $exe = & $py312.Source $pyArg -c "import sys; print(sys.executable)" 2>$null
                    if ($LASTEXITCODE -eq 0 -and $exe) { $fallbackOk = $true; Write-Step "uv not found; using $exe to create the virtual environment."; New-Item -ItemType Directory -Path $GatewayDir -Force | Out-Null; & $exe -m venv $venvDir; $fallbackOk = ($LASTEXITCODE -eq 0) }
                } catch { $fallbackOk = $false }
            }
            if (-not $fallbackOk) {
                throw "uv was not found and Python $pythonVersion could not be used via 'py -$pythonVersion'. Install uv (for example: winget install --id=astral-sh.uv -e), then re-run; or pass -SkipVenv after preparing a compatible .venv."
            }
        } else {
            New-Item -ItemType Directory -Path $GatewayDir -Force | Out-Null
            Write-Step "Creating Python $pythonVersion virtual environment with uv..."
            & $uv.Source venv --python $pythonVersion $venvDir
            if ($LASTEXITCODE -ne 0) { throw "uv venv failed with exit code $LASTEXITCODE" }
        }
        if (-not (Test-Path -LiteralPath $venvPython)) { throw "Virtual environment Python not found after creation: $venvPython" }
        Write-Step "Installing litellm[proxy]==$litellmVersion (this can take a few minutes)..."
        $installLog = Join-Path $GatewayDir 'install-litellm.log'
        if (-not $SkipVenv -and $uv) {
            & $uv.Source pip install --python $venvPython ("litellm[proxy]==" + $litellmVersion) 2>&1 | Tee-Object -FilePath $installLog
        } else {
            & $venvPython -m pip install ("litellm[proxy]==" + $litellmVersion) 2>&1 | Tee-Object -FilePath $installLog
        }
        if ($LASTEXITCODE -ne 0) { throw "LiteLLM installation failed with exit code $LASTEXITCODE. See $installLog" }
        if (-not (Test-Path -LiteralPath $litellmExe)) { throw "litellm.exe was not found after installation: $litellmExe" }
        Write-Step "LiteLLM installed."
    }
} else {
    Write-Step "Skipping virtual environment setup (-SkipVenv)."
}

# 4) Start the gateway and wait for health.
if (-not $NoStart) {
    $startScript = Join-Path $GatewayDir 'start-gateway.ps1'
    if (-not (Test-Path -LiteralPath $startScript)) { throw "start-gateway.ps1 not found: $startScript" }
    Write-Step "Starting gateway..."
    & powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File $startScript
    $healthy = $false
    $healthUrl = "http://127.0.0.1:$port/health/liveliness"
    $deadline = (Get-Date).AddSeconds($startupTimeout)
    while ((Get-Date) -lt $deadline) {
        Start-Sleep -Seconds 2
        try {
            $r = Invoke-WebRequest -Uri $healthUrl -UseBasicParsing -TimeoutSec 3
            if ($r.StatusCode -eq 200) { $healthy = $true; break }
        } catch { }
    }
    if (-not $healthy) {
        Write-Step "Gateway did not become healthy within $startupTimeout seconds at $healthUrl."
        $logsFile = Join-Path $GatewayDir 'gateway.logs'
        if (Test-Path -LiteralPath $logsFile) {
            Get-Content -LiteralPath $logsFile -ErrorAction SilentlyContinue | ForEach-Object {
                if ($_ -and (Test-Path -LiteralPath $_)) { Write-Step "Recent log: $($_)"; Get-Content -LiteralPath $_ -Tail 8 -ErrorAction SilentlyContinue }
            }
        }
        throw "Gateway health check failed. Check logs and run rollback if needed."
    }
    Write-Step "Gateway healthy at $healthUrl"
} else {
    Write-Step "Skipping gateway start (-NoStart)."
}

# 5) Register logon task (current user). Failure here is reported as a warning, not fatal.
if (-not $SkipTask) {
    try {
        $taskName = 'ClaudeLocalModelGateway'
        $startScript = Join-Path $GatewayDir 'start-gateway.ps1'
        $action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument ("-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"{0}`"" -f $startScript) -WorkingDirectory $GatewayDir
        $trigger = New-ScheduledTaskTrigger -AtLogOn -User ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name)
        try { $trigger.Delay = 'PT10S' } catch { }
        $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -Hidden -MultipleInstances IgnoreNew -StartWhenAvailable
        $principal = New-ScheduledTaskPrincipal -UserId ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
        Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Description 'Starts the local LiteLLM gateway for Claude Desktop on user logon (claude-cn-llm-proxy).' -Force | Out-Null
        Write-Step "Scheduled task registered: $taskName"
    } catch {
        Write-Step ("WARNING: could not register the logon task: " + $_.Exception.Message)
    }
} else {
    Write-Step "Skipping scheduled task registration (-SkipTask)."
}

# 6) Basic probe (health + /v1/models only; no paid inference).
if (-not $SkipProbe) {
    Write-Step "Running basic gateway probe..."
    $probeArgs = @((Join-Path $scriptDir 'probe_gateway.py'), '--providers', ($selected -join ','), '--gateway-dir', $GatewayDir)
    $code = Invoke-RepoPython $probeArgs
    if ($code -ne 0) { throw "Gateway probe failed with exit code $code" }
} else {
    Write-Step "Skipping probe (-SkipProbe)."
}
Write-Step "Gateway setup complete. Next: import export-config.json in Claude Desktop, then run verification."
exit 0
