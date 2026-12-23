# Local Compose restore drill. Only use a trusted archive created by this project.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)]
    [string]$BackupPath,
    [switch]$PassThru
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$archive = Get-Item -LiteralPath $BackupPath
if ($archive.PSIsContainer -or $archive.Extension -ne '.dump') { throw 'Expected a .dump file.' }
$sidecar = "$($archive.FullName).sha256"
$expected = (Get-Content -LiteralPath $sidecar -Raw).Trim() -split '\s+'
if ($expected.Count -lt 1 -or $expected[0] -notmatch '^[a-fA-F0-9]{64}$') { throw 'Invalid checksum sidecar.' }
$actual = (Get-FileHash -LiteralPath $archive.FullName -Algorithm SHA256).Hash
if ($actual -ne $expected[0]) { throw 'SHA-256 mismatch; restore refused.' }
$id = [Guid]::NewGuid().ToString('N')
$db = "aiplatform_verify_$id"
$remote = "/tmp/restore-$id.dump"
$created = $false
$watch = [System.Diagnostics.Stopwatch]::StartNew()

function Invoke-DockerChecked {
    & docker @args
    if ($LASTEXITCODE -ne 0) { throw "Docker command failed (exit $LASTEXITCODE)." }
}
Push-Location $root
try {
    Invoke-DockerChecked compose cp $archive.FullName "postgres:$remote" | Out-Null
    $remoteDigest = ((Invoke-DockerChecked compose exec -T postgres sha256sum -- $remote) -join "").Trim() -split "\s+"
    if ($remoteDigest[0] -notmatch '^[a-fA-F0-9]{64}
    Invoke-DockerChecked compose exec -T postgres pg_restore --list $remote | Out-Null
    Invoke-DockerChecked compose exec -T postgres createdb -U postgres $db | Out-Null
    $created = $true
    Invoke-DockerChecked compose exec -T postgres pg_restore --exit-on-error --no-owner --no-acl -U postgres -d $db $remote | Out-Null
    $result = Invoke-DockerChecked compose exec -T postgres psql -X -v ON_ERROR_STOP=1 -U postgres -d $db -Atc "SELECT count(*) FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE';"
    $count = 0
    if (-not [int]::TryParse(($result -join '').Trim(), [ref]$count) -or $count -lt 1) {
        throw 'Restore verification returned no public tables.'
    }
    $watch.Stop()
    if ($PassThru) {
        [pscustomobject]@{ public_tables = $count; elapsed_seconds = [Math]::Round($watch.Elapsed.TotalSeconds, 3) }
    } else {
        Write-Output "RESTORE VERIFIED: $count public tables; elapsed $($watch.Elapsed.TotalSeconds.ToString('F2')) seconds."
    }
} finally {
    try {
        if ($created -and $db -match '^aiplatform_verify_[a-f0-9]{32}$') {
            Invoke-DockerChecked compose exec -T postgres dropdb -U postgres $db | Out-Null
        }
    } finally {
        try {
            Invoke-DockerChecked compose exec -T postgres rm -f -- $remote | Out-Null
        } catch {
            Write-Warning 'Temporary archive cleanup failed; inspect manually.'
        }
        Pop-Location
    }
}
 -or $remoteDigest[0] -ne $actual) {
        throw 'Restore transfer SHA-256 mismatch; restore refused.'
    }
    Invoke-DockerChecked compose exec -T postgres pg_restore --list $remote | Out-Null
    Invoke-DockerChecked compose exec -T postgres createdb -U postgres $db | Out-Null
    $created = $true
    Invoke-DockerChecked compose exec -T postgres pg_restore --exit-on-error --no-owner --no-acl -U postgres -d $db $remote | Out-Null
    $result = Invoke-DockerChecked compose exec -T postgres psql -X -v ON_ERROR_STOP=1 -U postgres -d $db -Atc "SELECT count(*) FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE';"
    $count = 0
    if (-not [int]::TryParse(($result -join '').Trim(), [ref]$count) -or $count -lt 1) {
        throw 'Restore verification returned no public tables.'
    }
    $watch.Stop()
    if ($PassThru) {
        [pscustomobject]@{ public_tables = $count; elapsed_seconds = [Math]::Round($watch.Elapsed.TotalSeconds, 3) }
    } else {
        Write-Output "RESTORE VERIFIED: $count public tables; elapsed $($watch.Elapsed.TotalSeconds.ToString('F2')) seconds."
    }
} finally {
    try {
        if ($created -and $db -match '^aiplatform_verify_[a-f0-9]{32}$') {
            Invoke-DockerChecked compose exec -T postgres dropdb -U postgres $db | Out-Null
        }
    } finally {
        try {
            Invoke-DockerChecked compose exec -T postgres rm -f -- $remote | Out-Null
        } catch {
            Write-Warning 'Temporary archive cleanup failed; inspect manually.'
        }
        Pop-Location
    }
}
