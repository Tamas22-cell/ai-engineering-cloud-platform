#Requires -Version 5.1
# Run from Windows PowerShell or PowerShell 7. No installations without explicit opt-in.
[CmdletBinding()]
param([switch]$Install, [switch]$PrepareRag)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root '.venv312/Scripts/python.exe'
Push-Location $root
try {
    if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
        if (-not $Install) { throw 'Python 3.12 environment missing. Run this script with -Install once.' }
        & py -3.12 -m venv (Join-Path $root '.venv312')
        if ($LASTEXITCODE -ne 0) { throw 'Python 3.12 environment creation failed.' }
    }
    & $python -c 'import sys; sys.exit(0 if sys.version_info[:2] == (3, 12) else 1)'
    if ($LASTEXITCODE -ne 0) { throw 'Expected Python 3.12.' }
    if ($Install) {
        & $python -m pip install -r backend/requirements.txt
        if ($LASTEXITCODE -ne 0) { throw 'Backend dependency installation failed.' }
    }
    # Python reports missing imports on stderr; Windows PowerShell 5.1 can turn
    # native stderr into a terminating error before LASTEXITCODE is checked.
    # Catch the import failure inside Python and emit diagnostics on stdout.
    $importProbe = @'
import sys
try:
    import numpy, pydantic_settings, httpx, asyncpg
except Exception as exc:
    print("Dependency import failed: " + type(exc).__name__)
    sys.exit(1)
'@
    & $python -c $importProbe
    if ($LASTEXITCODE -ne 0) { throw 'Backend dependencies missing. Run with -Install.' }
    & $python -m pip check
    if ($LASTEXITCODE -ne 0) { throw 'Dependency conflicts detected. Use a separate environment for optional evaluators.' }
    $env:OLLAMA_BASE_URL = 'http://127.0.0.1:11434'
    $env:LLM_PROVIDER = 'ollama'
    $env:EMBEDDING_PROVIDER = 'ollama'
    $env:OLLAMA_RAG_MODEL = 'qwen2.5:7b'
    $env:OLLAMA_EMBEDDING_MODEL = 'nomic-embed-text'
    $env:RAG_OLLAMA_TIMEOUT = '180'
    $models = @( (Invoke-RestMethod -Uri "$env:OLLAMA_BASE_URL/api/tags" -TimeoutSec 5).models | ForEach-Object { $_.name } )
    foreach ($model in @('qwen2.5:7b', 'nomic-embed-text:latest')) {
        if ($model -notin $models) { throw "Required local model missing: $model" }
    }
    Write-Output 'Python 3.12, backend dependencies and local Ollama: READY'
    if ($PrepareRag) {
        $output = Join-Path $root 'backend/ragas_benchmark_50.json'
        $retrieval = Join-Path $root 'backend/rag_retrieval_50.json'
        if ((Test-Path -LiteralPath $output) -or (Test-Path -LiteralPath $retrieval)) {
            throw 'Existing benchmark output will not be overwritten. Move it explicitly before regenerating.'
        }
        & $python -u backend/prepare_ragas_benchmark.py --output $output --retrieval-output $retrieval
        if ($LASTEXITCODE -ne 0) { throw 'Benchmark generation failed.' }
    }
} finally { Pop-Location }
