$ErrorActionPreference = "Stop"
$base = "http://localhost:8000"

function Probe($path) {
    try {
        $r = Invoke-WebRequest `
            -Uri "$base$path" `
            -UseBasicParsing `
            -TimeoutSec 10

        Write-Host "$path HTTP $($r.StatusCode)"
        Write-Host $r.Content
    }
    catch {
        if ($_.Exception.Response) {
            Write-Host "$path HTTP $([int]$_.Exception.Response.StatusCode)"
        } else {
            Write-Host "$path unavailable"
        }
    }
}

try {
    Write-Host "BASELINE"
    Probe "/health/live"
    Probe "/health/ready"
    Probe "/health/integrations"

    Write-Host "POSTGRESQL FAILURE"
    docker compose stop postgres
    Probe "/health/live"
    Probe "/health/ready"

    docker compose start postgres
    Start-Sleep -Seconds 10

    Write-Host "POSTGRESQL RECOVERY"
    Probe "/health/ready"

    Write-Host "REDIS FAILURE"
    docker compose stop redis
    Probe "/health/integrations"

    docker compose start redis
    Start-Sleep -Seconds 25

    Write-Host "REDIS RECOVERY"
    Probe "/health/integrations"
}
finally {
    docker compose start postgres redis
}

Write-Host "Failure simulation finished"
