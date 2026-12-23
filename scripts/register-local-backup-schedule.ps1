#Requires -Version 7.0
# Windows Task Scheduler registration. Preview by default; no task starts immediately.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$BackupDirectory,
    [ValidatePattern('^[a-z0-9][a-z0-9_-]*$')][string]$ComposeProject = 'ai-engineering-cloud-platform',
    [ValidatePattern('^([01][0-9]|2[0-3]):[0-5][0-9]$')][string]$DailyAt = '03:30',
    [switch]$Register
)
$ErrorActionPreference = 'Stop'
if (-not [IO.Path]::IsPathFullyQualified($BackupDirectory)) { throw 'Absolute backup path required.' }
$directory = [IO.Path]::GetFullPath($BackupDirectory)
$root = [IO.Path]::GetFullPath((Split-Path -Parent $PSScriptRoot))
foreach ($path in @($directory, $root)) {
    if ($path -match '["\r\n]' -or $path -match '^[\\/]{2}') { throw 'Unsupported local path.' }
}
foreach ($forbidden in @($root, $env:OneDrive, $env:OneDriveConsumer, $env:OneDriveCommercial)) {
    if ($forbidden) {
        $relative = [IO.Path]::GetRelativePath([IO.Path]::GetFullPath($forbidden), $directory)
        if (-not [IO.Path]::IsPathRooted($relative) -and $relative -ne '..' -and -not $relative.StartsWith('..' + [IO.Path]::DirectorySeparatorChar)) {
            throw 'Backup destination must be outside repository and known OneDrive directories.'
        }
    }
}
$runner = Join-Path $PSScriptRoot 'run-local-backup.ps1'
if (-not (Test-Path -LiteralPath $runner -PathType Leaf)) { throw 'Backup runner missing.' }
$exe = Join-Path $PSHOME 'pwsh.exe'
$arguments = '-NoLogo -NoProfile -NonInteractive -File "' + $runner + '" -ConfirmLocalBackup -BackupDirectory "' + $directory + '" -ComposeProject ' + $ComposeProject + ' -VerifyRestore'
$name = "AICloud-Backup-$ComposeProject"
if (-not $Register) {
    [pscustomobject]@{task_name=$name; daily_local_time=$DailyAt; arguments=$arguments; registered=$false; scope='local_compose'; requires_logged_on_user=$true}
    return
}
if (-not $IsWindows) { throw 'Registration requires Windows Task Scheduler.' }
if (-not (Test-Path -LiteralPath $exe -PathType Leaf)) { throw 'PowerShell executable missing.' }
if (-not (Test-Path -LiteralPath $directory -PathType Container)) { throw 'Create and protect the destination directory first.' }
if (Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue) { throw 'Task already exists; refusing replacement.' }
$at = [DateTime]::Today.Add([TimeSpan]::ParseExact($DailyAt, 'hh\:mm', [Globalization.CultureInfo]::InvariantCulture))
$action = New-ScheduledTaskAction -Execute $exe -Argument $arguments -WorkingDirectory $root
$trigger = New-ScheduledTaskTrigger -Daily -At $at
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 2)
$user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Description 'Local AI Cloud backup with isolated restore verification; requires logged-on user and running Docker.' -ErrorAction Stop | Out-Null
$task = Get-ScheduledTask -TaskName $name -ErrorAction Stop
if ($task.Actions.Count -ne 1 -or $task.Actions[0].Arguments -ne $arguments) { throw 'Task readback mismatch; inspect manually.' }
[pscustomobject]@{task_name=$name; daily_local_time=$DailyAt; registered=$true; scope='local_compose'; requires_logged_on_user=$true}
