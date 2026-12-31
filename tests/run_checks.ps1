$ErrorActionPreference = 'Continue'
$repo = Split-Path -Parent $PSScriptRoot
$failures = 0
function Step([string]$Name, [scriptblock]$Body) {
    Write-Output ("== " + $Name + " ==")
    $global:LASTEXITCODE = 0
    try {
        & $Body
        if ($LASTEXITCODE -ne 0 -and $null -ne $LASTEXITCODE) {
            Write-Output ("FAILED (exit " + $LASTEXITCODE + "): " + $Name)
            $script:failures++
        }
    } catch {
        Write-Output ("FAILED: " + $Name + " :: " + $_.Exception.Message)
        $script:failures++
    }
}

$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) {
    Write-Output 'Python not found; skipping Python checks.'
} else {
    Step 'Python compile' {
        $files = Get-ChildItem -LiteralPath (Join-Path $repo 'scripts') -Filter '*.py' | ForEach-Object { $_.FullName }
        & $python.Source -m py_compile @files
    }
    Step 'Python unit tests' {
        Push-Location $repo
        try { & $python.Source -m unittest discover -s tests -p 'test_*.py' } finally { Pop-Location }
    }
}

$node = Get-Command node -ErrorAction SilentlyContinue
if (-not $node) {
    Write-Output 'Node.js not found; skipping bundle packaging checks.'
} else {
    Step 'Node bundle tests' {
        & $node.Source (Join-Path $repo 'tests\test_bundle.mjs')
    }
}

Step 'PowerShell syntax' {
    $files = @(Get-ChildItem -LiteralPath (Join-Path $repo 'scripts') -Filter '*.ps1' -File)
    foreach ($f in $files) {
        $tokens = $null; $errors = $null
        [void][System.Management.Automation.Language.Parser]::ParseFile($f.FullName, [ref]$tokens, [ref]$errors)
        if ($errors -and $errors.Count -gt 0) { throw ("Parse errors in " + $f.Name + ": " + $errors[0].Message) }
    }
    $tmplDir = Join-Path $repo 'scripts\templates'
    $tmp = Join-Path $env:TEMP ("cn-llm-proxy-syntax-" + [guid]::NewGuid().ToString('N') + '.ps1')
    try {
        $start = (Get-Content -LiteralPath (Join-Path $tmplDir 'start-gateway.ps1.tmpl') -Raw).Replace('@@PORT@@', '4000').Replace('@@REQUIRED_KEYS@@', "'LITELLM_MASTER_KEY'")
        Set-Content -LiteralPath $tmp -Value $start -Encoding ascii
        $tokens = $null; $errors = $null
        [void][System.Management.Automation.Language.Parser]::ParseFile($tmp, [ref]$tokens, [ref]$errors)
        if ($errors -and $errors.Count -gt 0) { throw ("Parse errors in start template: " + $errors[0].Message) }
    } finally { Remove-Item -LiteralPath $tmp -Force -ErrorAction SilentlyContinue }
}

Step 'Claude installer dry run' {
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $repo 'scripts\install_claude.ps1') -DryRun | Out-Host
}
Step 'Chinese patch installer dry run' {
    $claudePkg = Get-AppxPackage -Name 'Claude' -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $claudePkg) {
        Write-Output 'Claude Desktop is not installed on this machine; skipping the Chinese patch dry run.'
        return
    }
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $repo 'scripts\install_zh_patch.ps1') -DryRun | Out-Host
}

$tmpRoot = Join-Path $env:TEMP ("cn-llm-proxy-test-" + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $tmpRoot -Force | Out-Null
$oldDeepSeek = $env:DEEPSEEK_API_KEY
$oldKimi = $env:KIMI_API_KEY
try {
    Step 'Gateway dry run' {
        & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $repo 'scripts\install_gateway.ps1') -Providers 'deepseek,kimi' -GatewayDir (Join-Path $tmpRoot 'gw') -DryRun | Out-Host
    }
    Step 'Secrets in sandbox (dummy values)' {
        $env:DEEPSEEK_API_KEY = 'dummy-deepseek-key-1234567890'
        $env:KIMI_API_KEY = 'dummy-kimi-key-1234567890'
        & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $repo 'scripts\setup_secrets.ps1') -Providers 'deepseek,kimi' -GatewayDir (Join-Path $tmpRoot 'gw') -FromEnv -NoAcl | Out-Host
    }
    Step 'Gateway sandbox apply without venv/start/task/probe' {
        & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $repo 'scripts\install_gateway.ps1') -Providers 'deepseek,kimi' -GatewayDir (Join-Path $tmpRoot 'gw') -SkipVenv -NoStart -SkipTask -SkipProbe | Out-Host
    }
} finally {
    if ($null -eq $oldDeepSeek) { Remove-Item Env:DEEPSEEK_API_KEY -ErrorAction SilentlyContinue } else { $env:DEEPSEEK_API_KEY = $oldDeepSeek }
    if ($null -eq $oldKimi) { Remove-Item Env:KIMI_API_KEY -ErrorAction SilentlyContinue } else { $env:KIMI_API_KEY = $oldKimi }
    Remove-Item -LiteralPath $tmpRoot -Recurse -Force -ErrorAction SilentlyContinue
}

if ($failures -gt 0) {
    Write-Output ("FAILED: " + $failures + " check group(s).")
    exit 1
}
Write-Output 'All checks passed.'
exit 0
