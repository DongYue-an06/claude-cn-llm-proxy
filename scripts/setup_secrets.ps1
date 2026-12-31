param(
    [Parameter(Mandatory = $true)]
    [string]$Providers,
    [string]$GatewayDir = "",
    [switch]$Force,
    [switch]$FromEnv,
    [switch]$RotateMasterKey,
    [switch]$NoAcl
)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)

if (-not $GatewayDir) {
    $GatewayDir = Join-Path $env:LOCALAPPDATA 'ClaudeLauncher\gateway'
}
$gwRoot = Split-Path -Parent $PSScriptRoot
$manifestPath = Join-Path $gwRoot 'scripts\providers.json'
if (-not (Test-Path -LiteralPath $manifestPath)) { throw "Cannot find providers.json at $manifestPath" }
$manifest = Get-Content -LiteralPath $manifestPath -Raw -Encoding UTF8 | ConvertFrom-Json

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

New-Item -ItemType Directory -Path $GatewayDir -Force | Out-Null
$envFile = Join-Path $GatewayDir 'providers.env'
$values = [ordered]@{}
if (Test-Path -LiteralPath $envFile) {
    foreach ($line in (Get-Content -LiteralPath $envFile -Encoding UTF8)) {
        $s = $line.Trim()
        if (-not $s -or $s.StartsWith('#') -or $s.IndexOf('=') -lt 1) { continue }
        $idx = $s.IndexOf('=')
        $k = $s.Substring(0, $idx).Trim()
        $v = $s.Substring($idx + 1).Trim()
        $values[$k] = $v
    }
}

function Read-MaskedSecret([string]$Prompt) {
    $secure = Read-Host -Prompt $Prompt -AsSecureString
    $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    try { return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
}

function Set-FileAcl([string]$Path) {
    if ($NoAcl) { return }
    try {
        $me = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
        & icacls.exe $Path /inheritance:r /grant:r "$($me):(F)" "SYSTEM:(F)" | Out-Null
        if ($LASTEXITCODE -ne 0) { Write-Warning "icacls returned $LASTEXITCODE for providers.env; verify its permissions manually." }
    } catch {
        Write-Warning "Could not restrict ACL on providers.env: $($_.Exception.Message)"
    }
}

$summary = @()
foreach ($provId in $selected) {
    $provider = $manifest.providers.$provId
    $envKey = [string]$provider.env_key
    $label = [string]$provider.secret_label
    $existing = $values[$envKey]
    if ($existing -and -not $Force) {
        $summary += "$label : kept existing value"
        continue
    }
    $secret = $null
    if ($FromEnv) {
        $secret = [Environment]::GetEnvironmentVariable($envKey)
        if ([string]::IsNullOrWhiteSpace($secret)) { throw "Environment variable $envKey is empty and -FromEnv was specified." }
    } else {
        $secret = Read-MaskedSecret "$label (input hidden; leave empty to cancel)"
        if ([string]::IsNullOrWhiteSpace($secret)) { throw "No value entered for $label. Nothing was written." }
    }
    if ($secret -match '[\r\n]' -or $secret -ne $secret.Trim()) { throw "The value for $envKey has leading/trailing whitespace or a newline; it was not written." }
    if ($secret.Contains('=') -or $secret.Contains('#')) { throw "The value for $envKey contains '=' or '#'; this simple .env format does not support that. Use a different key or extend setup-secrets.ps1." }
    $values[$envKey] = $secret
    $summary += "$label : set"
    if ($provId -eq 'qwen' -and $secret.StartsWith('sk-sp-')) {
        Write-Warning "Qwen key starts with sk-sp- (typically Token Plan). The default endpoint is pay-as-you-go and may reject it; override QWEN api_base if you use Token Plan."
    }
}

if (-not $values['LITELLM_MASTER_KEY'] -or $RotateMasterKey) {
    $bytes = New-Object byte[] 32
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    $master = -join ($bytes | ForEach-Object { $_.ToString('x2') })
    $values['LITELLM_MASTER_KEY'] = $master
    $summary += "Local gateway master key : generated"
} else {
    $summary += "Local gateway master key : kept existing value"
}

# Keep stable order: master key first, then known env keys, then any other entries.
$ordered = [ordered]@{}
if ($values.Contains('LITELLM_MASTER_KEY')) { $ordered['LITELLM_MASTER_KEY'] = $values['LITELLM_MASTER_KEY'] }
foreach ($provId in $manifest.providers.PSObject.Properties.Name) {
    $k = [string]$manifest.providers.$provId.env_key
    if ($values.Contains($k)) { $ordered[$k] = $values[$k] }
}
foreach ($k in $values.Keys) {
    if (-not $ordered.Contains($k)) { $ordered[$k] = $values[$k] }
}

$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
if (Test-Path -LiteralPath $envFile) {
    $backup = "$envFile.bak-$stamp"
    Copy-Item -LiteralPath $envFile -Destination $backup -Force
    Set-FileAcl $backup
}
$tmp = "$envFile.$stamp.tmp"
$lines = @('# Local secrets for claude-cn-llm-proxy. Do not share or commit this file.')
foreach ($k in $ordered.Keys) { $lines += ("{0}={1}" -f $k, $ordered[$k]) }
[System.IO.File]::WriteAllLines($tmp, [string[]]$lines, [System.Text.UTF8Encoding]::new($false))
Move-Item -LiteralPath $tmp -Destination $envFile -Force
Set-FileAcl $envFile

Write-Output "Secrets updated in: $envFile"
$summary | ForEach-Object { Write-Output (" - " + $_) }
Write-Output "Values were not printed. Keep providers.env private; it is excluded from reports and git."
