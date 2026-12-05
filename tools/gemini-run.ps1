# Runs one task on Gemini through the Antigravity CLI (agy) in headless mode.
# Usage:
#   gemini-run.ps1 -Prompt "..." [-Dir <path>] [-Edit] [-HideSecrets] [-Model <id>] [-TimeoutSec 600] [-WaitSec 900]
# Without -Edit Gemini runs in plan mode (read-only). With -Edit it may edit files.
# With -HideSecrets, secret files (.env*, *.key, *.pem, ...) are moved out of the folder
# for the run and put back afterwards, so Gemini cannot see them at all.
# Only one run at a time: a second run waits up to -WaitSec for the first, then exits 4.
# A prompt longer than $promptFileLimit characters is passed through a temporary file in -Dir.
param(
    [Parameter(Mandatory = $true)][string]$Prompt,
    [string]$Dir = (Get-Location).Path,
    [switch]$Edit,
    [switch]$HideSecrets,
    [string]$Model = 'gemini-3.8-flash-medium',
    [int]$TimeoutSec = 600,
    [int]$WaitSec = 900
)

$agy = Get-Command agy -ErrorAction SilentlyContinue
if (-not $agy) { Write-Error 'agy (Antigravity CLI) not found on PATH.'; exit 127 }
if (-not (Test-Path -LiteralPath $Dir -PathType Container)) { Write-Error "Directory not found: $Dir"; exit 2 }
$Dir = (Resolve-Path -LiteralPath $Dir).Path

# --- One run at a time -----------------------------------------------------------
# agy rewrites one shared cli.log per run (the denial check reads it), and a second run could
# restore secrets that a running one has hidden. An exclusively opened lock file prevents both;
# Windows releases it when this process ends, even if it is killed.
$stateDir = Join-Path $env:LOCALAPPDATA 'gemini-delegate'
New-Item -ItemType Directory -Force -Path $stateDir | Out-Null
$lockPath = Join-Path $stateDir 'run.lock'
$runLock = $null
$deadline = (Get-Date).AddSeconds($WaitSec)
$waitNoted = $false
while (-not $runLock) {
    try { $runLock = [IO.File]::Open($lockPath, 'OpenOrCreate', 'ReadWrite', 'None') }
    catch [IO.IOException] {
        if ((Get-Date) -ge $deadline) {
            Write-Error "Another Gemini run is still going (waited $WaitSec s). Try again later."
            exit 4
        }
        if (-not $waitNoted) { Write-Warning 'Another Gemini run is going; waiting for it to finish.'; $waitNoted = $true }
        Start-Sleep -Seconds 3
    }
}

# --- Secret hiding -------------------------------------------------------------
# Each hidden run gets a stash folder with manifest.json (project dir + relative paths).
# A stash left behind by a killed run is restored at the start of the next run for that folder.
$stashRoot = Join-Path $stateDir 'hidden'
$secretNames = '.env', '.env.*', '*.key', '*.pem', '*.p12', '*.pfx', 'credentials*.json', 'secrets*.json', 'id_rsa*'

# One line per event in runs.log, so a secret file that went missing can be traced later.
$runLog = Join-Path $stateDir 'runs.log'
function Write-RunLog([string]$msg) {
    Add-Content -LiteralPath $runLog -Value ("{0:yyyy-MM-dd HH:mm:ss} pid={1} {2}" -f (Get-Date), $PID, $msg) -Encoding UTF8
}

# Puts hidden files back; returns how many were moved back.
function Restore-Stash([string]$stash) {
    $man = Get-Content -LiteralPath (Join-Path $stash 'manifest.json') -Raw | ConvertFrom-Json
    $failed = @()
    $moved = 0
    foreach ($rel in @($man.files)) {
        $src = Join-Path $stash "files\$rel"
        $dst = Join-Path $man.dir $rel
        if (-not (Test-Path -LiteralPath $src)) { continue }
        if (Test-Path -LiteralPath $dst) { $failed += "$rel (a file with that name exists again; hidden copy kept in $stash)"; continue }
        New-Item -ItemType Directory -Force -Path (Split-Path $dst) | Out-Null
        Move-Item -LiteralPath $src -Destination $dst
        $moved++
    }
    if ($failed) { Write-Warning ("Could not restore: " + ($failed -join '; ')); Write-RunLog "restore-failed $stash $($failed -join '; ')" }
    else { Remove-Item -LiteralPath $stash -Recurse -Force }
    $moved
}

Write-RunLog "start dir=$Dir hide=$([bool]$HideSecrets) edit=$([bool]$Edit)"
if (Test-Path -LiteralPath $stashRoot) {
    foreach ($old in Get-ChildItem -LiteralPath $stashRoot -Directory) {
        $m = Join-Path $old.FullName 'manifest.json'
        if ((Test-Path -LiteralPath $m) -and ((Get-Content -LiteralPath $m -Raw | ConvertFrom-Json).dir -eq $Dir)) {
            $n = Restore-Stash $old.FullName
            if ($n -gt 0) {
                Write-Warning "Put back $n secret file(s) that an earlier interrupted run had left hidden ($($old.Name))."
            }
            Write-RunLog "leftover-stash $($old.Name) restored=$n"
        }
    }
}

$stash = $null
if ($HideSecrets) {
    # Match names here: Get-ChildItem -Include is ignored with -LiteralPath and would return every file.
    $found = Get-ChildItem -LiteralPath $Dir -Recurse -Force -File -ErrorAction SilentlyContinue |
        Where-Object {
            $n = $_.Name
            $_.FullName -notmatch '\\(\.git|node_modules)\\' -and @($secretNames | Where-Object { $n -like $_ }).Count -gt 0
        }
    if ($found) {
        $stash = Join-Path $stashRoot ([guid]::NewGuid().ToString('N'))
        $rels = @($found | ForEach-Object { $_.FullName.Substring($Dir.Length).TrimStart('\') })
        New-Item -ItemType Directory -Force -Path (Join-Path $stash 'files') | Out-Null
        # Write the manifest before moving anything, so an interrupted run can always be undone.
        @{ dir = $Dir; files = $rels } | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $stash 'manifest.json') -Encoding UTF8
        foreach ($rel in $rels) {
            $dst = Join-Path $stash "files\$rel"
            New-Item -ItemType Directory -Force -Path (Split-Path $dst) | Out-Null
            Move-Item -LiteralPath (Join-Path $Dir $rel) -Destination $dst
        }
        Write-Warning "Hid $($rels.Count) secret file(s) for this run: $($rels -join ', ')"
        Write-RunLog "hid $($rels.Count) stash=$(Split-Path $stash -Leaf) files=$($rels -join ',')"
    }
}

$mode = if ($Edit) { 'accept-edits' } else { 'plan' }
# Gemini's job here is reading (Claude writes code). The footer keeps runs short: few steps,
# parallel tool calls, grep-first searches, and only the tools headless mode can run.
$tools = if ($Edit) { 'list_dir, find_by_name, grep_search, view_file and the file edit tools' }
         else { 'list_dir, find_by_name, grep_search and view_file' }
$footer = @"

---
Rules (you are a helper; another agent checks your answer):
- Do the task yourself in this conversation, using only $tools. Never call run_workflow, subagents or skills, and never run a terminal or shell command (run_command, Bash, PowerShell, ls, dir, tree): nobody can approve them here and the run ends with no answer.
- Be quick: every step is a slow round trip. Put independent tool calls in the same step (several view_file or list_dir calls at once). Stop as soon as you can answer.
- Searches ("where is X defined/used", "which files mention Y"): grep_search first, then view_file only around the hits. Do not walk or read the whole project.
- Summaries, overviews and reviews: list_dir the tree (skip .git, node_modules and build/output folders), then read every source, config and doc file in scope; for a very large file read its outline and key parts. Never guess what an unread file does.
- Stay inside the working folder: anything outside needs approval and ends the run; just name such paths. Do not open binary files (images, audio, video, fonts) or secrets (.env, *.key, credentials); name them only.
$(if ($Edit) { "- Change only the files the task names.`n" })- Answer first, then a short report (at most 30 lines): the files you read$(if ($Edit) { ' and changed' }); for summaries and reviews also the files you saw but did not read and why, including dotfiles and binaries. Never write "nothing skipped" unless true.
- Cite path:line instead of pasting files. Plain paths relative to the working folder; no file:/// or markdown links.
"@

# Gemini sometimes ignores the plain-path rule; rewrite file:/// links to paths relative to $Dir.
$root = 'file:///' + ((Resolve-Path -LiteralPath $Dir).Path -replace '\\', '/').TrimEnd('/') + '/'
$fixLinks = {
    param([string]$line)
    $line = [regex]::Replace($line, '\[([^\]]*)\]\(file:///[^)]*\)', '$1')
    $line = $line.Replace($root, '')
    [regex]::Replace($line, 'file:///', '')
}

# agy logs denied tool calls to cli.log; each attempt checks only the lines it added.
$log = Join-Path $env:USERPROFILE '.gemini\antigravity-cli\cli.log'
function Get-NewLog([long]$start) {
    if (-not (Test-Path -LiteralPath $log)) { return '' }
    $fs = [IO.File]::Open($log, 'Open', 'Read', 'ReadWrite')
    try {
        if ($fs.Length -lt $start) { $start = 0 }  # log was rotated during the run
        [void]$fs.Seek($start, 'Begin')
        (New-Object IO.StreamReader($fs)).ReadToEnd()
    }
    finally { $fs.Dispose() }
}

# Headless agy cannot ask for approval. When Gemini calls a tool that needs it (run_workflow,
# Bash, a subagent), the run ends early with no real answer but still exits 0. Such a denial
# usually comes within the first minute, so retry once with the cause spelled out up front.
$retryNote = @'
IMPORTANT: your previous attempt at this task was cancelled because you called {0}, which cannot run here.
This time use only list_dir, find_by_name, view_file and grep_search{1}. No run_workflow, no shell or terminal commands, no subagents.

'@

# Windows limits a command line to 32767 characters; a long brief goes through a file that
# Gemini reads from the working folder (removed again in finally).
$promptFileLimit = 6000
$taskFile = $null
$body = $Prompt
if ($Prompt.Length -gt $promptFileLimit) {
    $taskFile = Join-Path $Dir ('.gemini-task-' + [guid]::NewGuid().ToString('N').Substring(0, 8) + '.md')
    [IO.File]::WriteAllText($taskFile, $Prompt, (New-Object Text.UTF8Encoding($false)))
    $body = "Your task is written in the file $(Split-Path $taskFile -Leaf) in the working folder. Read that file first with view_file and do exactly what it says. Do not edit or mention that file."
}

Push-Location -LiteralPath $Dir
try {
    $denied = $null
    for ($attempt = 1; $attempt -le 2; $attempt++) {
        $text = $body + $footer
        if ($denied) {
            $editTools = if ($Edit) { ' (plus the file edit tools)' } else { '' }
            $text = ($retryNote -f $denied, $editTools) + $text
        }
        # Windows PowerShell 5.1 splits native arguments on embedded double quotes; escape them.
        if ($PSVersionTable.PSVersion.Major -lt 7) { $text = $text -replace '(\\*)"', '$1$1\"' }
        $logStart = if (Test-Path -LiteralPath $log) { (Get-Item -LiteralPath $log).Length } else { 0 }
        $out = & $agy.Source -p $text --mode $mode --model $Model --print-timeout "$($TimeoutSec)s" 2>&1 |
            Where-Object { $_ -isnot [System.Management.Automation.ErrorRecord] -or "$_" -notmatch '^\s*$' } |
            ForEach-Object { & $fixLinks "$_" }
        $code = $LASTEXITCODE
        # A denial is logged as 'soft-denying tool confirmation "<Tool>"', or only as
        # 'Tool confirmation ... approved=false' (seen for Bash commands) before the run is cancelled.
        $newLog = Get-NewLog $logStart
        $m = [regex]::Match($newLog, 'soft-denying tool confirmation "([^"]+)"')
        $denied = if ($m.Success) { $m.Groups[1].Value }
                  elseif ($newLog -match 'Tool confirmation for conversation \S+ step \d+ \([^)]*approved=false\)' -or
                          ($out -join "`n") -match 'no output produced') { 'a tool that needs approval (likely a shell command)' }
                  else { $null }
        if (-not $denied) { break }
        if ($attempt -lt 2) { Write-Warning "Gemini called $denied, which headless mode denies; retrying once." }
    }
    $out
    if ($denied) {
        Write-Error "Gemini run ended without a real answer: it called $denied, which needs approval and was denied in headless mode."
        exit 3
    }
    exit $code
}
finally {
    Pop-Location
    if ($taskFile) { Remove-Item -LiteralPath $taskFile -Force -ErrorAction SilentlyContinue }
    if ($stash) {
        $n = Restore-Stash $stash
        Write-RunLog "restored $n stash=$(Split-Path $stash -Leaf)"
    }
    Write-RunLog "end exit=$LASTEXITCODE"
    $runLock.Dispose()
}
