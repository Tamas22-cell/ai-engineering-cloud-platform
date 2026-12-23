# Disposable PostgreSQL fixture only. No application database or hosted credentials.
[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
# Parse all scripts before creating disposable Docker resources.
foreach ($scriptName in @('backup-postgres.ps1', 'verify-postgres-restore.ps1', 'run-local-backup.ps1')) {
    $tokens = $null
    $parseErrors = $null
    $null = [System.Management.Automation.Language.Parser]::ParseFile(
        (Join-Path $PSScriptRoot $scriptName), [ref]$tokens, [ref]$parseErrors)
    if ($parseErrors.Count -gt 0) {
        throw "PowerShell syntax validation failed for ${scriptName}: $($parseErrors[0].Message)"
    }
}

$id = [Guid]::NewGuid().ToString('N')
$project = "backup-ci-$id"
$work = Join-Path ([IO.Path]::GetTempPath()) $project
$composeFile = Join-Path $work 'docker-compose.yml'
$backupDir = Join-Path ([IO.Path]::GetTempPath()) "$project-archives"
$oldFile = $env:COMPOSE_FILE
$oldProject = $env:COMPOSE_PROJECT_NAME
$oldEnvFiles = $env:COMPOSE_ENV_FILES

function Invoke-TestDocker {
    & docker @args
    if ($LASTEXITCODE -ne 0) { throw "Docker fixture command failed (exit $LASTEXITCODE)." }
}
function Assert-FixtureValue {
    param([string]$Database)
    $value = Invoke-TestDocker compose exec -T postgres psql -X -v ON_ERROR_STOP=1 -U postgres -d $Database -Atc "SELECT label || ':' || embedding::text FROM backup_probe WHERE id = 1;"
    if (($value -join '').Trim() -ne 'restore-fixture:[1,2,3]') {
        throw 'Restored fixture row or vector did not match.'
    }
}

try {
    New-Item -ItemType Directory -Path (Join-Path $work 'scripts') -Force | Out-Null
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'backup-postgres.ps1') -Destination (Join-Path $work 'scripts')
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'verify-postgres-restore.ps1') -Destination (Join-Path $work 'scripts')
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'run-local-backup.ps1') -Destination (Join-Path $work 'scripts')
    @'
services:
  postgres:
    image: pgvector/pgvector:pg16
    environment:
      POSTGRES_USER: postgres
      POSTGRES_DB: aiplatform
      POSTGRES_HOST_AUTH_METHOD: trust
    healthcheck:
      test: ["CMD", "pg_isready", "-h", "127.0.0.1", "-U", "postgres", "-d", "aiplatform"]
      interval: 2s
      timeout: 3s
      retries: 30
'@ | Set-Content -LiteralPath $composeFile -Encoding utf8
    $env:COMPOSE_FILE = $composeFile
    $env:COMPOSE_PROJECT_NAME = $project
    $env:COMPOSE_ENV_FILES = $null
    Push-Location $work
    try {
        Invoke-TestDocker compose up -d --wait --wait-timeout 90
        # Start before the durable fixture marker is written: conservative marker age.
        $fixturePoint = [System.Diagnostics.Stopwatch]::StartNew()
        Invoke-TestDocker compose exec -T postgres psql -X -v ON_ERROR_STOP=1 -U postgres -d aiplatform -c "CREATE EXTENSION vector; CREATE TABLE backup_probe (id integer PRIMARY KEY, label text NOT NULL, embedding vector(3)); INSERT INTO backup_probe VALUES (1, 'restore-fixture', '[1,2,3]');"
        $runner = Join-Path $work 'scripts/run-local-backup.ps1'
        $refused = $false
        try { & $runner } catch {
            if ($_.Exception.Message -notmatch 'Refusing backup') { throw }
            $refused = $true
        }
        if (-not $refused) { throw 'Missing backup opt-in guard.' }
        & $runner -ConfirmLocalBackup -BackupDirectory $backupDir -ComposeProject $project -VerifyRestore
        $report = Get-Content -LiteralPath (Join-Path $backupDir 'backup-status.json') -Raw | ConvertFrom-Json
        if ($report.status -ne 'completed' -or $report.restore_status -ne 'verified' -or $report.public_tables -lt 1 -or $report.production_rpo_rto_verified -ne $false) {
            throw 'Invalid backup status evidence.'
        }
        $archives = @(Get-ChildItem -LiteralPath $backupDir -Filter '*.dump' -File)
        if ($archives.Count -ne 1 -or $archives[0].Length -le 0) { throw 'Expected one nonempty archive.' }
        $archive = $archives[0]
        if ($report.archive -ne $archive.Name -or $report.bytes -ne $archive.Length) { throw 'Archive evidence mismatch.' }
        $lock = [IO.File]::Open((Join-Path $backupDir '.backup.lock'), 'Open', 'ReadWrite', 'None')
        try {
            $locked = $false
            try { & $runner -ConfirmLocalBackup -BackupDirectory $backupDir -ComposeProject $project } catch {
                if ($_.Exception.Message -notmatch 'lock unavailable') { throw }
                $locked = $true
            }
            if (-not $locked) { throw 'Parallel backup was not blocked.' }
        } finally { $lock.Dispose() }
        $sidecar = "$($archive.FullName).sha256"
        $recorded = ((Get-Content -LiteralPath $sidecar -Raw).Trim() -split '\s+')[0]
        if ((Get-FileHash -LiteralPath $archive.FullName -Algorithm SHA256).Hash -ne $recorded) {
            throw 'Backup checksum does not match.'
        }
        $output = & (Join-Path $work 'scripts/verify-postgres-restore.ps1') -BackupPath $archive.FullName
        $output | Write-Output
        if (($output -join ' ') -notmatch 'RESTORE VERIFIED:') { throw 'Restore success was not reported.' }

        # Optional real encrypted database restore, enabled in the DR workflow.
        if ($env:CI_ENCRYPTED_BACKUP_DRILL -eq 'disposable-fixture-only') {
            $encryptedDir = Join-Path $work 'encrypted'
            $decryptedDir = Join-Path $work 'decrypted'
            New-Item -ItemType Directory -Path $encryptedDir, $decryptedDir | Out-Null
            & chmod 700 $encryptedDir $decryptedDir
            if ($LASTEXITCODE -ne 0) { throw 'Private fixture directory setup failed.' }
            $identity = Join-Path $encryptedDir 'identity.txt'
            & age-keygen -o $identity 2>$null
            if ($LASTEXITCODE -ne 0) { throw 'Fixture key generation failed.' }
            $recipient = (& age-keygen -y $identity).Trim()
            if ($LASTEXITCODE -ne 0) { throw 'Fixture recipient derivation failed.' }
            $crypto = Join-Path $PSScriptRoot 'encrypted-backup.py'
            $cipher = Join-Path $encryptedDir 'fixture.dump.age'
            $plain = Join-Path $decryptedDir 'fixture.dump'
            & python3 $crypto $archive.FullName $cipher --recipient $recipient
            if ($LASTEXITCODE -ne 0) { throw 'Fixture encryption failed.' }
            # A committed post-backup row models a write unavailable at the backup point.
            # The source database stays online; this is not a real outage or failover.
            Invoke-TestDocker compose exec -T postgres psql -X -v ON_ERROR_STOP=1 -U postgres -d aiplatform -c "INSERT INTO backup_probe VALUES (2, 'post-backup-fixture', '[4,5,6]');"
            $markerAgeSeconds = $fixturePoint.Elapsed.TotalSeconds
            $recoveryWatch = [System.Diagnostics.Stopwatch]::StartNew()
            & python3 $crypto $cipher $plain --identity $identity
            if ($LASTEXITCODE -ne 0) { throw 'Fixture decryption failed.' }
            if ((Get-FileHash -LiteralPath $plain).Hash -ne (Get-FileHash -LiteralPath $archive.FullName).Hash) {
                throw 'Decrypted fixture differs from original.'
            }
            Invoke-TestDocker compose cp $plain postgres:/tmp/ci-encrypted.dump
            Invoke-TestDocker compose exec -T postgres createdb -U postgres ci_encrypted
            Invoke-TestDocker compose exec -T postgres pg_restore --exit-on-error --no-owner --no-acl -U postgres -d ci_encrypted /tmp/ci-encrypted.dump
            Assert-FixtureValue -Database ci_encrypted
            $restoredCount = (Invoke-TestDocker compose exec -T postgres psql -X -v ON_ERROR_STOP=1 -U postgres -d ci_encrypted -Atc "SELECT count(*) FROM backup_probe;") -join ''
            $liveCount = (Invoke-TestDocker compose exec -T postgres psql -X -v ON_ERROR_STOP=1 -U postgres -d aiplatform -Atc "SELECT count(*) FROM backup_probe WHERE (id=1 AND label='restore-fixture') OR (id=2 AND label='post-backup-fixture' AND embedding='[4,5,6]'::vector);") -join ''
            if ($restoredCount.Trim() -ne '1' -or $liveCount.Trim() -ne '2') {
                throw 'Expected pre-backup marker recovered and post-backup marker absent from restore.'
            }
            $recoveryWatch.Stop()
            $objectiveEvidence = [ordered]@{
                status = 'passed'
                scope = 'disposable_ci_encrypted_fixture'
                marker_age_upper_bound_seconds = [Math]::Round($markerAgeSeconds, 3)
                decrypt_to_verified_restore_seconds = [Math]::Round($recoveryWatch.Elapsed.TotalSeconds, 3)
                committed_fixture_rows = 2
                restored_fixture_rows = 1
                post_backup_fixture_rows_not_recovered = 1
                pre_backup_marker_verified = $true
                production_rpo_verified = $false
                production_rto_verified = $false
            }
            $objectiveEvidence | ConvertTo-Json | Set-Content -LiteralPath (Join-Path (Split-Path -Parent $PSScriptRoot) 'recovery-objectives-results.json') -Encoding utf8
            Write-Output ("RECOVERY OBJECTIVES FIXTURE: " + ($objectiveEvidence | ConvertTo-Json -Compress))
            Write-Output 'ENCRYPTED BACKUP RESTORE: PASS (disposable fixture)'
        }

        # Independently inspect a restored fixture row and its pgvector value.
        Invoke-TestDocker compose cp $archive.FullName postgres:/tmp/ci-roundtrip.dump
        Invoke-TestDocker compose exec -T postgres createdb -U postgres ci_roundtrip
        Invoke-TestDocker compose exec -T postgres pg_restore --exit-on-error --no-owner --no-acl -U postgres -d ci_roundtrip /tmp/ci-roundtrip.dump
        Assert-FixtureValue -Database ci_roundtrip
        Assert-FixtureValue -Database aiplatform

        # A modified archive must be rejected before attempting restoration.
        $tampered = Join-Path $work 'tampered.dump'
        Copy-Item -LiteralPath $archive.FullName -Destination $tampered
        Copy-Item -LiteralPath $sidecar -Destination "$tampered.sha256"
        [IO.File]::AppendAllText($tampered, 'changed')
        $rejected = $false
        try {
            & (Join-Path $work 'scripts/verify-postgres-restore.ps1') -BackupPath $tampered
        } catch {
            if ($_.Exception.Message -notmatch 'SHA-256 mismatch') { throw }
            $rejected = $true
        }
        if (-not $rejected) { throw 'Tampered archive was not rejected.' }
        # Simulate transfer corruption only inside this disposable Compose fixture.
        # The scoped wrapper delegates to the original Docker executable.
        & {
            $dockerExecutable = (Get-Command docker -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
            function docker {
                & $dockerExecutable @args
                $code = $LASTEXITCODE
                if ($code -eq 0 -and $args.Count -eq 4 -and $args[0] -eq 'compose' -and $args[1] -eq 'cp') {
                    if ($args[2] -match '^postgres:/tmp/aiplatform-.*\.dump$' -and $args[3] -like '*.partial') {
                        [IO.File]::AppendAllText($args[3], 'transfer-corruption')
                    }
                }
                $global:LASTEXITCODE = $code
            }
            $rejectedCopy = $false
            try {
                & (Join-Path $work 'scripts/backup-postgres.ps1') -BackupDirectory $backupDir
            } catch {
                if ($_.Exception.Message -notmatch 'Backup transfer SHA-256 mismatch') { throw }
                $rejectedCopy = $true
            }
            if (-not $rejectedCopy) { throw 'Corrupted backup transfer was not rejected.' }
            Write-Output 'BACKUP TRANSFER CORRUPTION REJECTED'
        }
        if (@(Get-ChildItem -LiteralPath $backupDir -Filter '*.dump' -File).Count -ne 1 -or
            @(Get-ChildItem -LiteralPath $backupDir -Filter '*.sha256' -File).Count -ne 1) {
            throw 'Rejected backup transfer published an archive or checksum.'
        }

        & {
            $dockerExecutable = (Get-Command docker -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
            function docker {
                if ($args -contains 'createdb') { throw 'Corrupted restore must not create a database.' }
                & $dockerExecutable @args
                $code = $LASTEXITCODE
                if ($code -eq 0 -and $args.Count -eq 4 -and $args[0] -eq 'compose' -and $args[1] -eq 'cp' -and
                    $args[3] -match '^postgres:/tmp/restore-[a-f0-9]{32}\.dump$') {
                    $remoteCopy = $args[3].Substring('postgres:'.Length)
                    & $dockerExecutable compose exec -T postgres sh -c 'printf corruption >> "$1"' sh $remoteCopy
                    $code = $LASTEXITCODE
                }
                $global:LASTEXITCODE = $code
            }
            $rejectedCopy = $false
            try {
                & (Join-Path $work 'scripts/verify-postgres-restore.ps1') -BackupPath $archive.FullName
            } catch {
                if ($_.Exception.Message -notmatch 'Restore transfer SHA-256 mismatch') { throw }
                $rejectedCopy = $true
            }
            if (-not $rejectedCopy) { throw 'Corrupted restore transfer was not rejected.' }
            Write-Output 'RESTORE TRANSFER CORRUPTION REJECTED'
        }
        Assert-FixtureValue -Database aiplatform
        $left = Invoke-TestDocker compose exec -T postgres psql -X -v ON_ERROR_STOP=1 -U postgres -d postgres -Atc "SELECT count(*) FROM pg_database WHERE datname LIKE 'aiplatform_verify_%';"
        if (($left -join '').Trim() -ne '0') { throw 'Temporary restore database was not removed.' }
        if (@(Get-ChildItem -LiteralPath $backupDir -Filter '*.partial').Count -ne 0) {
            throw 'Partial backup files remain.'
        }
        Write-Output 'BACKUP CI VERIFIED: checksum, isolated restore, fixture row/vector integrity, tamper rejection and cleanup.'
    } finally {
        Pop-Location
    }
} finally {
    try {
        if (Test-Path -LiteralPath $composeFile) {
            Invoke-TestDocker compose -f $composeFile -p $project down --volumes --remove-orphans
        }
    } finally {
        $env:COMPOSE_FILE = $oldFile
        $env:COMPOSE_PROJECT_NAME = $oldProject
        $env:COMPOSE_ENV_FILES = $oldEnvFiles
        if (Test-Path -LiteralPath $backupDir) {
            Remove-Item -LiteralPath $backupDir -Recurse -Force
        }
        if (Test-Path -LiteralPath $work) {
            Remove-Item -LiteralPath $work -Recurse -Force
        }
    }
}
