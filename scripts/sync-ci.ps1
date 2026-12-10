<#
.SYNOPSIS
Sync staged GitHub Actions workflow files from ci/*.yml into .github/workflows/,
push to remote, watch the triggered run, and auto-extract failed logs on failure.
#>
param(
    [string]$Branch = "main",
    [string]$StageDir = "ci",
    [string]$Tag = "",
    [switch]$CopyFailedLogToClipboard
)

$ErrorActionPreference = "Stop"

Write-Host "[1/4] Pulling latest remote commits with rebase..."
git pull --rebase origin $Branch
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$stagedFiles = @()
if (Test-Path $StageDir) {
    $stagedFiles = @(Get-ChildItem -Path $StageDir -File | Where-Object { $_.Extension -in @(".yml", ".yaml") })
}

if ($stagedFiles.Count -gt 0) {
    Write-Host "[2/4] Syncing $($stagedFiles.Count) workflow file(s) into .github/workflows/..."
    New-Item -ItemType Directory -Force -Path ".github/workflows" | Out-Null
    $names = @()
    foreach ($file in $stagedFiles) {
        $dest = ".github/workflows/$($file.Name)"
        git mv -f $file.FullName $dest
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        $names += $file.Name
    }
    git commit -m "ci: sync workflow(s) ($($names -join ', '))"
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} else {
    Write-Host "[2/4] No staged workflow files found in $StageDir/. Skipping move."
}

Write-Host "[3/4] Pushing branch $Branch..."
git push origin $Branch
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

if ($Tag) {
    Write-Host "Creating and pushing tag $Tag..."
    git tag $Tag
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    git push origin $Tag
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

if (-not (Get-Command gh -ErrorAction SilentlyContinue)) {
    Write-Host "gh CLI not found; skipping workflow watch."
    exit 0
}

Write-Host "[4/4] Waiting for latest GitHub Actions run..."
Start-Sleep -Seconds 3

$runId = (gh run list --limit 1 --json databaseId -q '.[0].databaseId' 2>$null)
if (-not $runId) {
    Write-Host "No workflow run found yet. Run 'gh run watch' manually."
    exit 0
}

gh run watch $runId --exit-status
if ($LASTEXITCODE -ne 0) {
    Write-Host ""
    Write-Host "Workflow run $runId failed. Extracting failed step logs..."
    $failedLog = gh run view $runId --log-failed
    $failedLog
    if ($CopyFailedLogToClipboard) {
        $failedLog | Set-Clipboard
        Write-Host "(Failed logs copied to clipboard.)"
    }
    exit 1
}

Write-Host "Workflow run $runId passed!"
