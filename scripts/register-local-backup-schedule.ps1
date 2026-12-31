#Requires -Version 5.1
# Windows Task Scheduler registration. Preview by default; no task starts immediately.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$BackupDirectory,
    [ValidatePattern('^[a-z0-9][a-z0-9_-]*$')][string]$ComposeProject = 'ai-engineering-cloud-platform',
    [ValidatePattern('^([01][0-9]|2[0-3]):[0-5][0-9]$')][string]$DailyAt = '03:30',
    [switch]$VerifyRestore,
    [switch]$Register
)
$ErrorActionPreference = 'Stop'
function Test-AbsoluteBackupPath([string]$Path) {
    if ($PSVersionTable.PSVersion.Major -ge 7) { return [IO.Path]::IsPathFullyQualified($Path) }
    return ($Path -match '^[A-Za-z]:[\\/]' -and $Path -notmatch '[\r\n]')
}
function Test-Within([string]$Child, [string]$Parent) {
    if ($PSVersionTable.PSVersion.Major -ge 7) {
        $relative = [IO.Path]::GetRelativePath([IO.Path]::GetFullPath($Parent), [IO.Path]::GetFullPath($Child))
        return (-not [IO.Path]::IsPathRooted($relative) -and $relative -ne '..' -and -not $relative.StartsWith('..' + [IO.Path]::DirectorySeparatorChar))
    }
    $childFull = [IO.Path]::GetFullPath($Child).TrimEnd([char[]]'\/')
    $parentFull = [IO.Path]::GetFullPath($Parent).TrimEnd([char[]]'\/')
    return ($childFull.Equals($parentFull, [StringComparison]::OrdinalIgnoreCase) -or $childFull.StartsWith($parentFull + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase))
}

if (-not (Test-AbsoluteBackupPath $BackupDirectory)) { throw 'Absolute backup path required.' }
$directory = [IO.Path]::GetFullPath($BackupDirectory)
$root = [IO.Path]::GetFullPath((Split-Path -Parent $PSScriptRoot))
foreach ($path in @($directory, $root)) {
    if ($path -match '["\r\n]' -or $path -match '^[\\/]{2}') { throw 'Unsupported local path.' }
}
foreach ($forbidden in @($root, $env:OneDrive, $env:OneDriveConsumer, $env:OneDriveCommercial)) {
    if ($forbidden) {
        if (Test-Within $directory $forbidden) {
            throw 'Backup destination must be outside repository and known OneDrive directories.'
        }
    }
}
$runner = Join-Path $PSScriptRoot 'run-local-backup.ps1'
if (-not (Test-Path -LiteralPath $runner -PathType Leaf)) { throw 'Backup runner missing.' }
$exe = Join-Path $PSHOME $(if ($PSVersionTable.PSVersion.Major -ge 7) { 'pwsh.exe' } else { 'powershell.exe' })
$arguments = '-NoLogo -NoProfile -NonInteractive -File "' + $runner + '" -ConfirmLocalBackup -BackupDirectory "' + $directory + '" -ComposeProject ' + $ComposeProject
if ($VerifyRestore) { $arguments += ' -VerifyRestore' }
$name = "AICloud-Backup-$ComposeProject"
if (-not $Register) {
    [pscustomobject]@{task_name=$name; daily_local_time=$DailyAt; arguments=$arguments; registered=$false; scope='local_compose'; requires_logged_on_user=$true}
    return
}
if ($env:OS -ne 'Windows_NT') { throw 'Registration requires Windows Task Scheduler.' }
if (-not (Test-Path -LiteralPath $exe -PathType Leaf)) { throw 'PowerShell executable missing.' }
if (-not (Test-Path -LiteralPath $directory -PathType Container)) { throw 'Create and protect the destination directory first.' }
if (Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue) { throw 'Task already exists; refusing replacement.' }
$at = [DateTime]::Today.Add([TimeSpan]::ParseExact($DailyAt, 'hh\:mm', [Globalization.CultureInfo]::InvariantCulture))
$action = New-ScheduledTaskAction -Execute $exe -Argument $arguments -WorkingDirectory $root
$trigger = New-ScheduledTaskTrigger -Daily -At $at
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 2)
$user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Description 'Local AI Cloud backup; optional isolated restore verification; requires logged-on user and running Docker.' -ErrorAction Stop | Out-Null
$task = Get-ScheduledTask -TaskName $name -ErrorAction Stop
if ($task.Actions.Count -ne 1 -or $task.Actions[0].Arguments -ne $arguments) { throw 'Task readback mismatch; inspect manually.' }
[pscustomobject]@{task_name=$name; daily_local_time=$DailyAt; registered=$true; scope='local_compose'; requires_logged_on_user=$true}
