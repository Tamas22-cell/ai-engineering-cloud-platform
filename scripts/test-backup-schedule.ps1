#Requires -Version 5.1
# Test preview and guards only; never register a task.
$ErrorActionPreference = 'Stop'
$script = Join-Path $PSScriptRoot 'register-local-backup-schedule.ps1'
$tokens = $null
$errors = $null
$null = [System.Management.Automation.Language.Parser]::ParseFile($script, [ref]$tokens, [ref]$errors)
if ($errors.Count -ne 0) { throw 'Scheduler syntax invalid.' }
$directory = Join-Path ([IO.Path]::GetTempPath()) "scheduler-fixture-$([Guid]::NewGuid().ToString('N'))"
$preview = & $script -BackupDirectory $directory
if ($preview.registered -ne $false -or $preview.daily_local_time -ne '03:30' -or
    $preview.scope -ne 'local_compose' -or $preview.requires_logged_on_user -ne $true -or
    $preview.arguments -match '-VerifyRestore' -or $preview.arguments -notmatch '-ConfirmLocalBackup') {
    throw 'Unexpected scheduler preview.'
}
$restorePreview = & $script -BackupDirectory $directory -VerifyRestore
if ($restorePreview.arguments -notmatch '-VerifyRestore') { throw 'Explicit restore verification missing.' }
if (Test-Path -LiteralPath $directory) { throw 'Preview created backup directory.' }
$custom = & $script -BackupDirectory $directory -DailyAt '22:15' -ComposeProject 'fixture-test'
if ($custom.daily_local_time -ne '22:15' -or $custom.task_name -ne 'AICloud-Backup-fixture-test') { throw 'Custom schedule mismatch.' }
foreach ($case in @(
    @{ BackupDirectory = 'relative-path' },
    @{ BackupDirectory = (Split-Path -Parent $PSScriptRoot) },
    @{ BackupDirectory = $directory; DailyAt = '25:00' },
    @{ BackupDirectory = $directory; ComposeProject = 'bad project' }
)) {
    $rejected = $false
    try { & $script @case | Out-Null } catch { $rejected = $true }
    if (-not $rejected) { throw 'Invalid scheduler input accepted.' }
}
if ($env:OS -ne 'Windows_NT') {
    $rejected = $false
    try { & $script -BackupDirectory $directory -Register | Out-Null } catch {
        if ($_.Exception.Message -notmatch 'requires Windows') { throw }
        $rejected = $true
    }
    if (-not $rejected) { throw 'Non-Windows registration accepted.' }
}
Write-Output 'BACKUP SCHEDULER PREVIEW AND GUARDS: PASS'


# Exercise the real runner's first publication AND replacement without Docker or data.
# The same test runs under Windows PowerShell 5.1 and PowerShell 7 in DR CI.
$fixture = Join-Path ([IO.Path]::GetTempPath()) "backup-report-fixture-$([Guid]::NewGuid().ToString('N'))"
$oldHost = $env:DOCKER_HOST
try {
    $fixtureScripts = Join-Path $fixture 'repo/scripts'
    $fixtureBackups = Join-Path $fixture 'archives'
    New-Item -ItemType Directory -Path $fixtureScripts, $fixtureBackups -Force | Out-Null
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'run-local-backup.ps1') -Destination $fixtureScripts
    Set-Content -LiteralPath (Join-Path $fixture 'repo/docker-compose.yml') -Value 'services: {}'
    @'
param([string]$BackupDirectory, [switch]$PassThru)
$path = Join-Path $BackupDirectory ("aiplatform-fixture-" + [Guid]::NewGuid().ToString('N') + ".dump")
[IO.File]::WriteAllText($path, 'synthetic fixture only')
[pscustomobject]@{path=$path; sha256=(Get-FileHash -LiteralPath $path).Hash; bytes=(Get-Item -LiteralPath $path).Length}
'@ | Set-Content -LiteralPath (Join-Path $fixtureScripts 'backup-postgres.ps1') -Encoding utf8
    $env:DOCKER_HOST = $null
    & {
        function docker {
            $global:LASTEXITCODE = 0
            if ($args[0] -eq 'context' -and $args[1] -eq 'show') { return 'fixture' }
            if ($args[0] -eq 'context' -and $args[1] -eq 'inspect') { return 'unix:///fixture.sock' }
            if ($args[0] -eq 'compose' -and $args -contains 'ps') { return 'postgres' }
            throw 'Unexpected Docker command in report fixture.'
        }
        $runner = Join-Path $fixtureScripts 'run-local-backup.ps1'
        $reportFile = Join-Path $fixtureBackups 'backup-status.json'
        & $runner -ConfirmLocalBackup -BackupDirectory $fixtureBackups
        $first = Get-Content -LiteralPath $reportFile -Raw | ConvertFrom-Json
        & $runner -ConfirmLocalBackup -BackupDirectory $fixtureBackups
        $second = Get-Content -LiteralPath $reportFile -Raw | ConvertFrom-Json
        if ($first.status -ne 'completed' -or $second.status -ne 'completed' -or
            $first.archive -eq $second.archive -or
            @(Get-ChildItem -LiteralPath $fixtureBackups -Filter '*.dump').Count -ne 2) {
            throw 'Repeated backup status publication failed.'
        }
        foreach ($report in @($first, $second)) {
            if ((Get-FileHash -LiteralPath (Join-Path $fixtureBackups $report.archive)).Hash -ne $report.sha256) {
                throw 'Fixture archive checksum mismatch.'
            }
        }
        if (@(Get-ChildItem -LiteralPath $fixtureBackups -Filter 'backup-status-*').Count -ne 0) {
            throw 'Temporary report files remain.'
        }
    }
    Write-Output 'BACKUP REPORT FIRST PUBLICATION AND REPLACEMENT: PASS (synthetic fixture)'
} finally {
    $env:DOCKER_HOST = $oldHost
    if (Test-Path -LiteralPath $fixture) { Remove-Item -LiteralPath $fixture -Recurse -Force }
}
