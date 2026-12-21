#Requires -Version 7.0
# Explicitly opted-in local Docker Compose recovery drill. Never run on production.
[CmdletBinding()]
param(
    [switch]$ConfirmLocalChaos,
    [ValidateRange(10,300)]
    [int]$RecoveryTimeoutSeconds = 90
)
$ErrorActionPreference = 'Stop'
if (-not $ConfirmLocalChaos) {
    throw 'Refusing to stop services without -ConfirmLocalChaos. Use only a disposable local stack.'
}
$root = Split-Path -Parent $PSScriptRoot
$composeFile = Join-Path $root 'docker-compose.yml'
$base = 'http://127.0.0.1:8000'
$pending = @()

function Invoke-ChaosDocker {
    & docker compose -f $composeFile @args
    if ($LASTEXITCODE -ne 0) { throw "Docker Compose command failed (exit $LASTEXITCODE)." }
}
function Assert-LocalDocker {
    if ($env:DOCKER_HOST -and $env:DOCKER_HOST -notmatch '^(unix|npipe)://') {
        throw 'Remote Docker hosts are not allowed.'
    }
    $context = (& docker context show | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or -not $context) { throw 'Cannot determine Docker context.' }
    $endpoint = (& docker context inspect $context --format '{{.Endpoints.docker.Host}}' | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or $endpoint -notmatch '^(unix|npipe)://') {
        throw 'A local Docker socket is required.'
    }
}
function Wait-Health {
    param([string]$Path, [int]$ExpectedStatus, [hashtable]$ExpectedBody)
    $watch = [Diagnostics.Stopwatch]::StartNew()
    $last = 'unavailable'
    do {
        try {
            $r = Invoke-WebRequest -Uri "$base$Path" -SkipHttpErrorCheck -TimeoutSec 10
            $last = "HTTP $($r.StatusCode)"
            $body = $r.Content | ConvertFrom-Json -AsHashtable
            $match = [int]$r.StatusCode -eq $ExpectedStatus
            foreach ($key in $ExpectedBody.Keys) {
                if ($body[$key] -cne $ExpectedBody[$key]) { $match = $false }
            }
            if ($match) {
                Write-Host "$Path ${last}: expected state confirmed ($($watch.Elapsed.TotalSeconds.ToString('F1')) s)"
                return
            }
        } catch {
            $last = 'unavailable or invalid response'
        }
        Start-Sleep -Seconds 2
    } while ($watch.Elapsed.TotalSeconds -lt $RecoveryTimeoutSeconds)
    throw "$Path did not reach expected HTTP $ExpectedStatus and health state within $RecoveryTimeoutSeconds s (last: $last)."
}
function Assert-Live {
    Wait-Health -Path '/health/live' -ExpectedStatus 200 -ExpectedBody @{status='ok'}
}
function Assert-Ready {
    Wait-Health -Path '/health/ready' -ExpectedStatus 200 -ExpectedBody @{status='ready';database='connected'}
}
function Assert-Redis {
    param([string]$State)
    Wait-Health -Path '/health/integrations' -ExpectedStatus 200 -ExpectedBody @{redis=$State}
}

Push-Location $root
try {
    Assert-LocalDocker
    $running = @(Invoke-ChaosDocker ps --status running --services)
    foreach ($service in @('backend','postgres','redis')) {
        if ($service -notin $running) { throw "Local Compose service '$service' is not running." }
    }
    $port = @(Invoke-ChaosDocker port backend 8000)
    if (-not ($port -match ':8000$')) { throw 'Expected local backend port 8000 is not published.' }

    Write-Host 'BASELINE'
    Assert-Live
    Assert-Ready
    Assert-Redis 'connected'

    Write-Host 'POSTGRESQL FAILURE'
    $pending += 'postgres'
    Invoke-ChaosDocker stop postgres
    Assert-Live
    Wait-Health -Path '/health/ready' -ExpectedStatus 503 -ExpectedBody @{status='not_ready';database='disconnected'}

    Write-Host 'POSTGRESQL RECOVERY'
    Invoke-ChaosDocker start postgres
    Assert-Ready
    Assert-Live
    $pending = @($pending | Where-Object { $_ -ne 'postgres' })

    Write-Host 'REDIS FAILURE'
    $pending += 'redis'
    Invoke-ChaosDocker stop redis
    Assert-Redis 'disconnected'
    Assert-Live
    Assert-Ready

    Write-Host 'REDIS RECOVERY'
    Invoke-ChaosDocker start redis
    Assert-Redis 'connected'
    Assert-Ready
    Assert-Live
    $pending = @($pending | Where-Object { $_ -ne 'redis' })
} finally {
    $cleanupFailed = $false
    try {
        foreach ($service in $pending) {
            try { Invoke-ChaosDocker start $service }
            catch {
                $cleanupFailed = $true
                Write-Warning "Could not restart $service; inspect the local stack immediately."
            }
        }
    } finally { Pop-Location }
    if ($cleanupFailed) { throw 'Chaos cleanup failed; manual restart required.' }
}
Write-Output 'CHAOS VERIFIED: PostgreSQL and Redis failure states and recovery confirmed.'
