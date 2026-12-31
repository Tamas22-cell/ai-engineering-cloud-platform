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
