# Local Docker Compose backup only. Never points at a hosted database.
# Run from the repository root with PowerShell 7 or Windows PowerShell.
[CmdletBinding()]
param(
    [string]$BackupDirectory,
    [switch]$PassThru
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$stamp = [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssfffZ')
$name = "aiplatform-$stamp-$([Guid]::NewGuid().ToString('N').Substring(0,8)).dump"
$remote = "/tmp/$name"
$directory = if ($BackupDirectory) { [IO.Path]::GetFullPath($BackupDirectory) } else { Join-Path $root 'backups' }
$target = Join-Path $directory $name
$partial = "$target.partial"
$checksum = "$target.sha256"
$checksumPartial = "$checksum.partial"

function Invoke-DockerChecked {
    & docker @args
    if ($LASTEXITCODE -ne 0) { throw "Docker command failed (exit $LASTEXITCODE)." }
}
Push-Location $root
try {
    New-Item -ItemType Directory -Force -Path $directory | Out-Null
    Invoke-DockerChecked compose exec -T postgres pg_dump -U postgres -d aiplatform -Fc -f $remote | Out-Null
    Invoke-DockerChecked compose exec -T postgres pg_restore --list $remote | Out-Null
    $remoteDigest = ((Invoke-DockerChecked compose exec -T postgres sha256sum -- $remote) -join "").Trim() -split "\s+"
    if ($remoteDigest[0] -notmatch '^[a-fA-F0-9]{64}
    if ((Get-Item -LiteralPath $partial).Length -le 0) { throw 'Empty backup file.' }
    $hash = (Get-FileHash -LiteralPath $partial -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($hash -ne $remoteDigest[0]) { throw 'Backup transfer SHA-256 mismatch; archive refused.' }
    "$hash  $name" | Set-Content -LiteralPath $checksumPartial -Encoding ascii
    Move-Item -LiteralPath $partial -Destination $target
    Move-Item -LiteralPath $checksumPartial -Destination $checksum
    if ($PassThru) {
        [pscustomobject]@{ path = $target; sha256 = $hash; bytes = (Get-Item -LiteralPath $target).Length }
    } else {
        Write-Output "Local backup created: $target"
        Write-Output "SHA256: $hash"
    }
} finally {
    Remove-Item -LiteralPath $partial, $checksumPartial -ErrorAction SilentlyContinue
    try {
        Invoke-DockerChecked compose exec -T postgres rm -f -- $remote | Out-Null
    } catch {
        Write-Warning 'Temporary container backup cleanup failed; inspect manually.'
    }
    Pop-Location
}
) { throw 'Invalid container backup checksum.' }
    Invoke-DockerChecked compose cp "postgres:$remote" $partial | Out-Null
    if ((Get-Item -LiteralPath $partial).Length -le 0) { throw 'Empty backup file.' }
    $hash = (Get-FileHash -LiteralPath $partial -Algorithm SHA256).Hash.ToLowerInvariant()
    "$hash  $name" | Set-Content -LiteralPath $checksumPartial -Encoding ascii
    Move-Item -LiteralPath $partial -Destination $target
    Move-Item -LiteralPath $checksumPartial -Destination $checksum
    if ($PassThru) {
        [pscustomobject]@{ path = $target; sha256 = $hash; bytes = (Get-Item -LiteralPath $target).Length }
    } else {
        Write-Output "Local backup created: $target"
        Write-Output "SHA256: $hash"
    }
} finally {
    Remove-Item -LiteralPath $partial, $checksumPartial -ErrorAction SilentlyContinue
    try {
        Invoke-DockerChecked compose exec -T postgres rm -f -- $remote | Out-Null
    } catch {
        Write-Warning 'Temporary container backup cleanup failed; inspect manually.'
    }
    Pop-Location
}
