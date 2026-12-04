$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$previousApiBase = $env:VITE_API_BASE_URL
Push-Location (Join-Path $projectRoot 'frontend')
try {
    $env:VITE_API_BASE_URL = '/api/v1'
    & npm.cmd ci
    if ($LASTEXITCODE -ne 0) { throw 'npm ci failed.' }
    & npm.cmd run build
    if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed.' }
    $commit = (& git -C $projectRoot rev-parse HEAD).Trim()
    if ($LASTEXITCODE -ne 0) { throw 'Could not identify source commit.' }
    $sourceStatus = & git -C $projectRoot status --porcelain
    if ($LASTEXITCODE -ne 0) { throw 'Could not identify source working-tree state.' }
    $metadata = @{ apiBase = '/api/v1'; sourceCommit = $commit; sourceDirty = [bool]$sourceStatus; builtAtUtc = [DateTime]::UtcNow.ToString('o') } | ConvertTo-Json
    [IO.File]::WriteAllText((Join-Path $projectRoot 'frontend/dist/deployment-build.json'), $metadata, [Text.UTF8Encoding]::new($false))
} finally {
    $env:VITE_API_BASE_URL = $previousApiBase
    Pop-Location
}
