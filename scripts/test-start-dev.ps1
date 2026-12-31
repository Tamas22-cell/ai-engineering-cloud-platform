#Requires -Version 5.1
$ErrorActionPreference = 'Stop'
$root = Join-Path ([IO.Path]::GetTempPath()) ('dev-preflight-' + [Guid]::NewGuid().ToString('N'))
$original = Join-Path $PSScriptRoot 'start-dev.ps1'
$tokens = $null
$errors = $null
$null = [System.Management.Automation.Language.Parser]::ParseFile($original, [ref]$tokens, [ref]$errors)
if ($errors.Count -ne 0) { throw ($errors | Out-String) }
try {
    New-Item -ItemType Directory -Path (Join-Path $root 'scripts') -Force | Out-Null
    $fixture = Join-Path $root 'scripts/start-dev.ps1'
    Copy-Item -LiteralPath $original -Destination $fixture
    $refused = $false
    try { & $fixture } catch {
        if ($_.Exception.Message -notmatch 'Python 3.12 environment missing') { throw }
        $refused = $true
    }
    if (-not $refused -or (Test-Path (Join-Path $root '.venv312'))) {
        throw 'Missing environment was not safely rejected.'
    }
    # Use the actual runner interpreter without installing project packages.
    $systemPython = (Get-Command python.exe -ErrorAction Stop).Source
    & $systemPython -m venv (Join-Path $root '.venv312')
    if ($LASTEXITCODE -ne 0) { throw 'Fixture venv creation failed.' }
    $python = Join-Path $root '.venv312/Scripts/python.exe'
    & $python -c 'import sys; assert sys.version_info[:2] == (3, 12)'
    if ($LASTEXITCODE -ne 0) { throw 'Fixture Python version mismatch.' }
    $refused = $false
    try { & $fixture 2>$null } catch {
        if ($_.Exception.Message -notmatch 'Backend dependencies missing') { throw }
        $refused = $true
    }
    if (-not $refused) { throw 'Missing dependencies were not rejected.' }
    # The intentionally failing native probe leaves LASTEXITCODE=1.
    # GitHub's powershell wrapper propagates it even after a successful assertion.
    $global:LASTEXITCODE = 0
    Write-Output 'WINDOWS DEV PREFLIGHT GUARDS: PASS'
} finally {
    Remove-Item -LiteralPath $root -Recurse -Force -ErrorAction SilentlyContinue
}
