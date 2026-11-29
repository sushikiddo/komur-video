# Safe one-command deploy from dev repo to live Windows installation.
# Copies only tracked source files via git archive; NEVER touches live .env,
# .voice-cache, app/draft, .studio, .engagement, assets/support, assets/music, or out.
param(
    [string]$Source = "C:\Users\PC\Documents\Codex\2026-11-27\git\work\komur-video",
    [string]$Target = "C:\Users\PC\Projects\komur-video",
    [switch]$SkipTests
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path (Join-Path $Source ".git"))) {
    throw "Source is not a git repository: $Source"
}
if (-not (Test-Path $Target)) {
    throw "Target live folder does not exist: $Target"
}

$dirty = git -C $Source status --porcelain
if ($dirty) {
    throw "Source repo has uncommitted changes. Commit or stash before deploying:`n$dirty"
}

if (-not $SkipTests) {
    Write-Host "Running test suite before deploy..."
    Push-Location $Source
    try {
        $env:PYTHONPATH = "."
        python -m pytest tests -q --tb=short
        if ($LASTEXITCODE -ne 0) { throw "Tests failed; deploy aborted." }
    } finally {
        Pop-Location
    }
}

$commit = (git -C $Source rev-parse HEAD).Trim()
Write-Host "Deploying commit $commit from $Source -> $Target"

# Preserve live runtime state explicitly by syncing only git-tracked commits via fetch + fast-forward / checkout
git -C $Target fetch $Source main:refs/remotes/local-dev/main
$liveDirty = git -C $Target status --porcelain --untracked-files=no
if ($liveDirty) {
    throw "Live folder has modified tracked files; inspect before deploy:`n$liveDirty"
}

git -C $Target merge --ff-only refs/remotes/local-dev/main
if ($LASTEXITCODE -ne 0) {
    throw "Live folder could not fast-forward cleanly."
}

Write-Host "Deploy complete. Live HEAD is now: $(git -C $Target rev-parse --short HEAD)"
Write-Host "Preserved untouched: .env, .voice-cache/, app/draft/, .studio/, .engagement/, assets/support/, out/"
