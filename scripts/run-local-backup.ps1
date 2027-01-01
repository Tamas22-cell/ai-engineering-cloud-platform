#Requires -Version 5.1
# Explicitly opted-in local backup job; never provisions a scheduler or remote storage.
[CmdletBinding()]
param(
    [switch]$ConfirmLocalBackup,
    [string]$BackupDirectory,
    [ValidatePattern('^[a-z0-9][a-z0-9_-]*$')]
    [string]$ComposeProject = 'ai-engineering-cloud-platform',
    [switch]$VerifyRestore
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

if (-not $ConfirmLocalBackup) { throw 'Refusing backup without -ConfirmLocalBackup.' }
if (-not $BackupDirectory -or -not (Test-AbsoluteBackupPath $BackupDirectory)) {
    throw 'Provide an absolute BackupDirectory on a trusted local encrypted volume.'
}
$root = [IO.Path]::GetFullPath((Split-Path -Parent $PSScriptRoot))
$directory = [IO.Path]::GetFullPath($BackupDirectory)
foreach ($forbidden in @($root, $env:OneDrive, $env:OneDriveConsumer, $env:OneDriveCommercial)) {
    if ($forbidden -and (Test-Within $directory $forbidden)) {
        throw 'BackupDirectory must be outside the repository and known OneDrive directories.'
    }
}
if ($directory -match '^[\\/]{2}') { throw 'Network share backup destinations are not supported.' }
if ($env:DOCKER_HOST -and $env:DOCKER_HOST -notmatch '^(unix|npipe)://') { throw 'Remote Docker hosts are not allowed.' }
$context = (& docker context show | Out-String).Trim()
if ($LASTEXITCODE -ne 0 -or -not $context) { throw 'Cannot determine Docker context.' }
$endpoint = (& docker context inspect $context --format '{{.Endpoints.docker.Host}}' | Out-String).Trim()
if ($LASTEXITCODE -ne 0 -or $endpoint -notmatch '^(unix|npipe)://') { throw 'A local Docker socket is required.' }
$composeFile = Join-Path $root 'docker-compose.yml'
if (-not (Test-Path -LiteralPath $composeFile -PathType Leaf)) { throw 'Local Compose file is missing.' }

New-Item -ItemType Directory -Force -Path $directory | Out-Null
$dirItem = Get-Item -LiteralPath $directory
# Reject redirected directories, including ancestors, where the filesystem exposes a reparse point.
for ($item = $dirItem; $null -ne $item; $item = $item.Parent) {
    if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'BackupDirectory must not traverse symlinks or junctions.' }
}
$lockPath = Join-Path $directory '.backup.lock'
if ((Test-Path -LiteralPath $lockPath) -and ((Get-Item -LiteralPath $lockPath -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
    throw 'Invalid backup lock path.'
}
try { $lock = [IO.File]::Open($lockPath, [IO.FileMode]::OpenOrCreate, [IO.FileAccess]::ReadWrite, [IO.FileShare]::None) }
catch { throw 'Backup job already running or lock unavailable.' }
$oldFile = $env:COMPOSE_FILE
$oldProject = $env:COMPOSE_PROJECT_NAME
$oldEnvFiles = $env:COMPOSE_ENV_FILES
$report = [ordered]@{
    schema_version = 1; scope = 'local_compose'; compose_project = $ComposeProject
    started_at = [DateTime]::UtcNow.ToString('o'); completed_at = $null
    status = 'failed'; archive = $null; sha256 = $null; bytes = $null
    restore_status = 'not_requested'; restore_seconds = $null; public_tables = $null
    expired_candidate_count = $null; retention_days = 30; automatic_deletion = $false
    production_rpo_rto_verified = $false
}
$reportPath = Join-Path $directory 'backup-status.json'
$tempReport = Join-Path $directory ("backup-status-" + [Guid]::NewGuid().ToString('N') + ".partial")
try {
    $env:COMPOSE_FILE = $composeFile
    $env:COMPOSE_PROJECT_NAME = $ComposeProject
    $env:COMPOSE_ENV_FILES = $null
    $running = @(& docker compose -f $composeFile -p $ComposeProject ps --status running --services)
    if ($LASTEXITCODE -ne 0 -or 'postgres' -notin $running) { throw 'Expected local PostgreSQL service is not running.' }
    $archive = & (Join-Path $PSScriptRoot 'backup-postgres.ps1') -BackupDirectory $directory -PassThru
    if (-not $archive.path -or -not $archive.sha256 -or $archive.bytes -le 0) { throw 'Backup result missing.' }
    $report.archive = [IO.Path]::GetFileName($archive.path)
    $report.sha256 = $archive.sha256
    $report.bytes = $archive.bytes
    if ($VerifyRestore) {
        $report.restore_status = 'failed'
        $restored = & (Join-Path $PSScriptRoot 'verify-postgres-restore.ps1') -BackupPath $archive.path -PassThru
        if ($restored.public_tables -lt 1 -or $null -eq $restored.elapsed_seconds) { throw 'Restore evidence missing.' }
        $report.restore_status = 'verified'
        $report.public_tables = $restored.public_tables
        $report.restore_seconds = $restored.elapsed_seconds
    }
    # Report retention candidates only. Never remove backups automatically.
    $cutoff = [DateTime]::UtcNow.AddDays(-30)
    $report.expired_candidate_count = @(Get-ChildItem -LiteralPath $directory -File -Filter 'aiplatform-*.dump' |
        Where-Object { $_.LastWriteTimeUtc -lt $cutoff }).Count
    $report.status = 'completed'
} finally {
    $report.completed_at = [DateTime]::UtcNow.ToString('o')
    try {
        $report | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $tempReport -Encoding utf8
        if ([IO.File]::Exists($reportPath)) {
            # Windows PowerShell 5.1 can coerce a null string argument to an empty path.
            # Use an explicit sibling backup path to keep replacement atomic on both runtimes.
            $previousReport = "$tempReport.previous"
            [IO.File]::Replace($tempReport, $reportPath, $previousReport)
            Remove-Item -LiteralPath $previousReport -ErrorAction Stop
        } else {
            [IO.File]::Move($tempReport, $reportPath)
        }
    } finally {
        Remove-Item -LiteralPath $tempReport -ErrorAction SilentlyContinue
        $env:COMPOSE_FILE = $oldFile
        $env:COMPOSE_PROJECT_NAME = $oldProject
        $env:COMPOSE_ENV_FILES = $oldEnvFiles
        $lock.Dispose()
    }
}
Write-Output "Local backup completed. Evidence: $reportPath"
