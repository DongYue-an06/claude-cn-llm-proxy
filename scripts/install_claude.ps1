param(
    [string]$MsixPath = "",
    [switch]$Elevate,
    [switch]$NoElevate,
    [switch]$ForceReinstall,
    [switch]$AllowUnverified,
    [switch]$DryRun,
    [string]$LogPath = ""
)

$ErrorActionPreference = 'Stop'
$scriptDir = $PSScriptRoot
$repoRoot = Split-Path -Parent $scriptDir
$knownPath = Join-Path $scriptDir 'known_good.json'
if (-not (Test-Path -LiteralPath $knownPath)) { throw "known_good.json not found: $knownPath" }
$known = Get-Content -LiteralPath $knownPath -Raw -Encoding UTF8 | ConvertFrom-Json
$targetVersion = [string]$known.claude_desktop.version
$expectedSha = ([string]$known.claude_desktop.msix_sha256).ToLowerInvariant()
$expectedBytes = [int64]$known.claude_desktop.msix_bytes
$logDir = Join-Path $env:LOCALAPPDATA 'ClaudeLauncher\logs'
$cacheDir = Join-Path $env:LOCALAPPDATA 'ClaudeLauncher\cache'
if (-not (Test-Path -LiteralPath $logDir)) { New-Item -ItemType Directory -Path $logDir -Force | Out-Null }
if (-not $LogPath) { $LogPath = Join-Path $logDir ("install-claude-{0}.log" -f (Get-Date -Format 'yyyyMMdd-HHmmss')) }
if (-not $DryRun -and $NoElevate) {
    try { Start-Transcript -LiteralPath $LogPath -Force | Out-Null } catch { }
}
function Write-Step([string]$Message) { Write-Output ("[install-claude] " + $Message) }
function Test-Admin {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    $p = [Security.Principal.WindowsPrincipal]::new($id)
    return $p.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}
function Get-ClaudePackage {
    return (Get-AppxPackage -Name 'Claude' -ErrorAction SilentlyContinue | Sort-Object Version -Descending | Select-Object -First 1)
}
function Get-ArgsForChild {
    $child = @('-NoProfile','-ExecutionPolicy','Bypass','-File', ('"' + $PSCommandPath + '"'), '-NoElevate', '-LogPath', ('"' + $LogPath + '"'))
    if ($MsixPath) { $child += @('-MsixPath', ('"' + $MsixPath + '"')) }
    if ($ForceReinstall) { $child += '-ForceReinstall' }
    if ($AllowUnverified) { $child += '-AllowUnverified' }
    if ($DryRun) { $child += '-DryRun' }
    return $child
}

Write-Step "Target Claude Desktop version: $targetVersion"
$pkg = Get-ClaudePackage
$currentVersion = if ($pkg) { [string]$pkg.Version } else { $null }
if ($pkg) { Write-Step "Installed package: $($pkg.PackageFullName); version=$currentVersion; status=$($pkg.Status)" }
else { Write-Step "Claude Desktop MSIX package is not installed." }

if ($pkg -and $currentVersion -eq $targetVersion -and -not $ForceReinstall) {
    Write-Step "Already at the tested version. Nothing to do. Use -ForceReinstall to reinstall."
    exit 0
}
if ($pkg -and -not $ForceReinstall) {
    try {
        if ([version]$currentVersion -gt [version]$targetVersion) {
            throw "Installed version $currentVersion is newer than the pinned tested version $targetVersion. Auto mode refuses to downgrade. Use manual mode or uninstall/rollback explicitly."
        }
    } catch {
        if ($_.Exception.Message -like '*newer than*') { throw }
    }
}

if ($DryRun) {
    Write-Step "DRY RUN: would install Claude Desktop $targetVersion from the pinned official MSIX."
    Write-Step "DRY RUN: would download URL: $($known.claude_desktop.msix_url)"
    Write-Step "DRY RUN: expected SHA-256: $expectedSha; bytes: $expectedBytes"
    Write-Step "DRY RUN: no files were changed."
    exit 0
}

if (-not (Test-Admin)) {
    if (-not $Elevate) {
        throw "Administrator rights are required to install the MSIX package. Re-run with -Elevate (a UAC prompt will appear), or install manually from $($known.claude_desktop.official_download_page)."
    }
    Write-Step "Requesting administrator rights (UAC prompt)..."
    $childArgs = Get-ArgsForChild
    try {
        $proc = Start-Process -FilePath 'powershell.exe' -ArgumentList ($childArgs -join ' ') -Verb RunAs -PassThru -Wait -ErrorAction Stop
        Write-Step "Elevated installer exited with code $($proc.ExitCode). Log: $LogPath"
        exit ([int]$proc.ExitCode)
    } catch {
        throw "Elevation failed or was cancelled. No changes were made. You can run this script from an elevated PowerShell, or install manually from $($known.claude_desktop.official_download_page)."
    }
}

$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$backupDir = Join-Path $env:LOCALAPPDATA ("ClaudeLauncher\backups\pre-claude-install-$stamp")
New-Item -ItemType Directory -Path $backupDir -Force | Out-Null
if ($pkg) {
    [pscustomobject]@{
        packageFullName = [string]$pkg.PackageFullName
        version = $currentVersion
        status = [string]$pkg.Status
        recordedAt = (Get-Date).ToString('o')
    } | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $backupDir 'previous-package.json') -Encoding UTF8
}
Write-Step "Previous state recorded at $backupDir"

# Resolve the MSIX: user-supplied path or pinned official URL.
$localMsix = $MsixPath
$unverified = $false
if (-not $localMsix) {
    if (-not (Test-Path -LiteralPath $cacheDir)) { New-Item -ItemType Directory -Path $cacheDir -Force | Out-Null }
    $hashShort = $expectedSha.Substring(0, [Math]::Min(12, $expectedSha.Length))
    $localMsix = Join-Path $cacheDir ("Claude-{0}-{1}.msix" -f $targetVersion, $hashShort)
    if (-not (Test-Path -LiteralPath $localMsix) -or ((Get-Item -LiteralPath $localMsix).Length -ne $expectedBytes)) {
        Write-Step "Downloading official Claude Desktop $targetVersion MSIX (~$([math]::Round($expectedBytes / 1MB)) MB)..."
        $url = [string]$known.claude_desktop.msix_url
        $curl = Get-Command curl.exe -ErrorAction SilentlyContinue
        if ($curl) {
            & curl.exe -L --fail --retry 3 --connect-timeout 30 -o $localMsix $url
            if ($LASTEXITCODE -ne 0) { throw "curl failed to download the MSIX (exit $LASTEXITCODE). Check network access to downloads.claude.ai or pass -MsixPath." }
        } else {
            $ProgressPreference = 'SilentlyContinue'
            Invoke-WebRequest -Uri $url -OutFile $localMsix -TimeoutSec 900
        }
    } else {
        Write-Step "Using cached MSIX: $localMsix"
    }
} else {
    if (-not (Test-Path -LiteralPath $localMsix)) { throw "MSIX file not found: $localMsix" }
    $unverified = $true
}
$item = Get-Item -LiteralPath $localMsix
$actualSha = (Get-FileHash -LiteralPath $localMsix -Algorithm SHA256).Hash.ToLowerInvariant()
$sig = Get-AuthenticodeSignature -LiteralPath $localMsix
if ($sig.Status -ne 'Valid' -or -not $sig.SignerCertificate -or ($sig.SignerCertificate.Subject -notmatch 'Anthropic')) {
    throw "MSIX Authenticode failed or signer is not Anthropic: status=$($sig.Status)"
}
if ($unverified -and $actualSha -ne $expectedSha) {
    if (-not $AllowUnverified) {
        throw "User-supplied MSIX does not match the pinned known-good SHA-256 and -AllowUnverified was not passed. Refusing to install an unverified build."
    }
    Write-Step "WARNING: installing a non-pinned MSIX with -AllowUnverified (SHA-256 $actualSha)."
} elseif ($actualSha -ne $expectedSha) {
    throw "Downloaded MSIX SHA-256 mismatch. Expected $expectedSha but got $actualSha. Refusing to install."
}
Write-Step "MSIX verified: version $targetVersion, SHA-256 $actualSha, signer $($sig.SignerCertificate.Subject)"

# Stop Claude-related processes before installing.
$procs = Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object { $_.Name -in @('claude.exe','cowork-svc.exe') }
if ($procs) {
    Write-Step ("Stopping {0} Claude process(es)..." -f @($procs).Count)
    foreach ($p in $procs) { try { Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue } catch { } }
    Start-Sleep -Seconds 2
}
Write-Step "Installing MSIX with Add-AppxPackage..."
Add-AppxPackage -Path $localMsix -ErrorAction Stop
Start-Sleep -Seconds 2
$after = Get-ClaudePackage
if (-not $after) { throw "Installation finished but Get-AppxPackage did not find Claude." }
if ([string]$after.Version -ne $targetVersion) { throw "Installed version is $($after.Version), expected $targetVersion." }
Write-Step "Installed successfully: $($after.PackageFullName); Status=$($after.Status)"
exit 0
