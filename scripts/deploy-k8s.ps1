param(
    [Parameter(Mandatory=$true)]
    [string]$Image
)

$ErrorActionPreference = "Stop"
$Context = "docker-desktop"
$Namespace = "default"
$Deployment = "ai-engineering-api"

function Kube {
    & kubectl --context $Context -n $Namespace @args

    if ($LASTEXITCODE -ne 0) {
        throw "Kubernetes command failed"
    }
}

$Revision = Kube get deployment $Deployment `
    -o 'jsonpath={.metadata.annotations.deployment\.kubernetes\.io/revision}'

if ($Revision -notmatch '^\d+$') {
    throw "Previous deployment revision unavailable"
}

Write-Host "Previous revision: $Revision"

Kube set image "deployment/$Deployment" "api=$Image"

try {
    Kube rollout status "deployment/$Deployment" --timeout=300s
    Write-Host "DEPLOYMENT SUCCESS"
}
catch {
    Write-Host "DEPLOYMENT FAILED - ROLLBACK"

    Kube rollout undo "deployment/$Deployment" "--to-revision=$Revision"
    Kube rollout status "deployment/$Deployment" --timeout=300s

    throw "Deployment failed. Previous revision restored."
}

Kube get pods -l "app=$Deployment"
