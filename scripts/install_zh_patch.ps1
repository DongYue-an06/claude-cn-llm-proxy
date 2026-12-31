param(
    [ValidateSet('install', 'uninstall')]
    [string]$Action = 'install',
    [string]$ArchivePath = '',
    [string]$RepoDir = '',
    [string]$Language = 'zh-CN',
    [switch]$AllowTakeOwnership,
    [switch]$Elevate,
    [switch]$NoElevate,
    [switch]$AllowArchiveHashMismatch,
    [switch]$AllowUnverifiedVersion,
    [switch]$DryRun,
    [string]$LogPath = ''
)

$ErrorActionPreference = 'Stop'
$scriptDir = $PSScriptRoot
$knownPath = Join-Path $scriptDir 'known_good.json'
if (-not (Test-Path -LiteralPath $knownPath)) { throw "known_good.json not found: $knownPath" }
$known = Get-Content -LiteralPath $knownPath -Raw -Encoding UTF8 | ConvertFrom-Json
$patch = $known.zh_patch
$claudePkg = Get-AppxPackage -Name 'Claude' -ErrorAction SilentlyContinue | Sort-Object Version -Descending | Select-Object -First 1
if (-not $claudePkg) { throw "Claude Desktop MSIX package is not installed. Install Claude Desktop first." }
$currentVersion = [string]$claudePkg.Version
$knownClaude = [string]$known.claude_desktop.version
$logDir = Join-Path $env:LOCALAPPDATA 'ClaudeLauncher\logs'
$cacheDir = Join-Path $env:LOCALAPPDATA 'ClaudeLauncher\cache'
if (-not (Test-Path -LiteralPath $logDir)) { New-Item -ItemType Directory -Path $logDir -Force | Out-Null }
if (-not $LogPath) { $LogPath = Join-Path $logDir ("install-zh-{0}-{1}.log" -f $Action, (Get-Date -Format 'yyyyMMdd-HHmmss')) }
if (-not $DryRun -and $NoElevate) {
    try { Start-Transcript -LiteralPath $LogPath -Force | Out-Null } catch { }
}

function Write-Step([string]$Message) { Write-Output ("[install-zh] " + $Message) }
function Test-Admin {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    $p = [Security.Principal.WindowsPrincipal]::new($id)
    return $p.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}
function Get-ArgsForChild {
    $child = @('-NoProfile','-ExecutionPolicy','Bypass','-File', ('"' + $PSCommandPath + '"'), '-NoElevate', '-Action', $Action, '-Language', $Language, '-LogPath', ('"' + $LogPath + '"'))
    if ($ArchivePath) { $child += @('-ArchivePath', ('"' + $ArchivePath + '"')) }
    if ($RepoDir) { $child += @('-RepoDir', ('"' + $RepoDir + '"')) }
    if ($AllowTakeOwnership) { $child += '-AllowTakeOwnership' }
    if ($AllowArchiveHashMismatch) { $child += '-AllowArchiveHashMismatch' }
    if ($AllowUnverifiedVersion) { $child += '-AllowUnverifiedVersion' }
    if ($DryRun) { $child += '-DryRun' }
    return $child
}

if ($currentVersion -ne $knownClaude -and -not $AllowUnverifiedVersion) {
    throw "Installed Claude Desktop $currentVersion differs from the tested version $knownClaude. The localization patch is version-specific; use manual mode or pass -AllowUnverifiedVersion only after checking the patch repository for compatibility."
}
Write-Step "Claude Desktop $currentVersion; Chinese patch expected $($patch.version); action=$Action; language=$Language"
if ($DryRun) {
    Write-Step "DRY RUN: would verify/download patch archive $($patch.archive_url) (sha256 $($patch.archive_sha256))"
    Write-Step "DRY RUN: would run the patch installer as administrator: -Action $Action -Language $Language" + ($(if ($AllowTakeOwnership) { ' -AllowTakeOwnership' } else { '' }))
    Write-Step "DRY RUN: no files were changed."
    exit 0
}
if (-not (Test-Admin)) {
    if (-not $Elevate) {
        throw "Administrator rights are required for the Chinese patch installer (it modifies WindowsApps resources). Re-run with -Elevate for a UAC prompt, or use manual mode."
    }
    Write-Step "Requesting administrator rights (UAC prompt)..."
    $childArgs = Get-ArgsForChild
    try {
        $proc = Start-Process -FilePath 'powershell.exe' -ArgumentList ($childArgs -join ' ') -Verb RunAs -PassThru -Wait -ErrorAction Stop
        Write-Step "Elevated patch installer exited with code $($proc.ExitCode). Log: $LogPath"
        exit ([int]$proc.ExitCode)
    } catch {
        throw "Elevation failed or was cancelled. No patch changes were made. Log: $LogPath"
    }
}

# Resolve the installer directory (local repo, provided archive, or pinned download).
$installer = $null
$workRoot = $null
if ($RepoDir) {
    $candidate = Join-Path $RepoDir 'scripts\install_windows.ps1'
    if (-not (Test-Path -LiteralPath $candidate)) { throw "install_windows.ps1 not found under RepoDir: $RepoDir" }
    $installer = $candidate
    $workRoot = $RepoDir
} else {
    if (-not (Test-Path -LiteralPath $cacheDir)) { New-Item -ItemType Directory -Path $cacheDir -Force | Out-Null }
    $zip = $ArchivePath
    $stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
    if (-not $zip) {
        $zip = Join-Path $cacheDir ("claude-desktop-zh-cn-{0}.zip" -f $patch.version)
        if (-not (Test-Path -LiteralPath $zip)) {
            Write-Step "Downloading Chinese patch archive $($patch.archive_url)..."
            $curl = Get-Command curl.exe -ErrorAction SilentlyContinue
            if ($curl) {
                & curl.exe -L --fail --retry 3 --connect-timeout 30 -o $zip ([string]$patch.archive_url)
                if ($LASTEXITCODE -ne 0) { throw "curl failed to download the patch archive (exit $LASTEXITCODE). Use manual mode or pass -ArchivePath." }
            } else {
                $ProgressPreference = 'SilentlyContinue'
                Invoke-WebRequest -Uri ([string]$patch.archive_url) -OutFile $zip -TimeoutSec 900
            }
        } else {
            Write-Step "Using cached patch archive: $zip"
        }
    }
    if (-not (Test-Path -LiteralPath $zip)) { throw "Patch archive not found: $zip" }
    $actualSha = (Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actualSha -ne ([string]$patch.archive_sha256).ToLowerInvariant()) {
        if (-not $AllowArchiveHashMismatch) {
            throw "Patch archive SHA-256 mismatch. Expected $($patch.archive_sha256) but got $actualSha. Refusing to run an unverified installer. Use manual mode or pass -AllowArchiveHashMismatch only after verifying provenance."
        }
        Write-Step "WARNING: patch archive hash mismatch allowed by -AllowArchiveHashMismatch ($actualSha)."
    }
    $extractRoot = Join-Path $cacheDir ("zh-extract-$stamp")
    New-Item -ItemType Directory -Path $extractRoot -Force | Out-Null
    Expand-Archive -LiteralPath $zip -DestinationPath $extractRoot -Force
    $found = Get-ChildItem -LiteralPath $extractRoot -Recurse -Filter 'install_windows.ps1' -File | Where-Object { $_.FullName -match '\\scripts\\' } | Select-Object -First 1
    if (-not $found) { throw "install_windows.ps1 was not found inside the patch archive." }
    $installer = $found.FullName
    $workRoot = Split-Path -Parent (Split-Path -Parent $found.FullName)
}

# Verify critical files against known-good hashes when present.
$rootForVerify = $workRoot
foreach ($prop in $patch.critical_file_sha256.PSObject.Properties) {
    $rel = $prop.Name
    $expected = ([string]$prop.Value).ToLowerInvariant()
    $full = Join-Path $rootForVerify ($rel -replace '/', '\')
    if (-not (Test-Path -LiteralPath $full)) { throw "Patch archive is missing a critical file: $rel" }
    $actual = (Get-FileHash -LiteralPath $full -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actual -ne $expected) {
        if (-not $AllowArchiveHashMismatch) { throw "Critical patch file $rel does not match the pinned hash. Refusing to run an unverified installer." }
        Write-Step "WARNING: critical file hash mismatch allowed for $rel."
    }
}
Write-Step "Patch installer: $installer"
if (-not $installer) { throw "Patch installer was not located." }

$env:CLAUDE_ZH_SKIP_UPDATE_CHECK = '1'
$installerArgs = @('-NoProfile','-ExecutionPolicy','Bypass','-File', $installer, '-Action', $Action, '-Language', $Language)
if ($Action -eq 'install' -and $AllowTakeOwnership) { $installerArgs += '-AllowTakeOwnership' }
Write-Step "Running patch installer (this can take about 20-60 seconds)..."
& powershell.exe @installerArgs
$code = $LASTEXITCODE
Write-Step "Patch installer exit code: $code"
if ($code -ne 0) { throw "Chinese patch installer failed with exit code $code. See $LogPath and the installer's own install-windows.log." }

if ($Action -eq 'install') {
    $after = Get-AppxPackage -Name 'Claude' -ErrorAction SilentlyContinue | Sort-Object Version -Descending | Select-Object -First 1
    if (-not $after) {
        Write-Step "WARNING: Claude Desktop package was not found after the patch installer finished."
    } else {
        $res = Join-Path $after.InstallLocation 'app\resources'
        if (Test-Path -LiteralPath (Join-Path $res 'zh-CN.json')) {
            Write-Step "Chinese resources detected after install: $(Join-Path $res 'zh-CN.json')"
        } else {
            Write-Step "WARNING: installer returned 0 but zh-CN.json was not detected. Check the installer log and verify the UI language."
        }
    }
}
Write-Step "Done. Log: $LogPath"
exit 0
