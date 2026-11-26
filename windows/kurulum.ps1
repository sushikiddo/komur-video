# Komur video + Claude Code kota ayarlari - Windows kurulumu
# Calistir:  powershell -ExecutionPolicy Bypass -File windows\kurulum.ps1
$ErrorActionPreference = 'Stop'
$here   = $PSScriptRoot
$proje  = Split-Path -Parent $here
$claude = Join-Path $env:USERPROFILE '.claude'
$utf8   = New-Object System.Text.UTF8Encoding $false
New-Item -ItemType Directory -Force -Path $claude | Out-Null
function Yaz($m) { Write-Host "==> $m" -ForegroundColor Cyan }

# 1) Araclar (yoksa winget ile kur)
Yaz 'Araclar kontrol ediliyor'
$araclar = @(
  @{ cmd = 'python'; id = 'Python.Python.3.12' },
  @{ cmd = 'ffmpeg'; id = 'Gyan.FFmpeg' },
  @{ cmd = 'node';   id = 'OpenJS.NodeJS.LTS' },
  @{ cmd = 'git';    id = 'Git.Git' }
)
$yeni = $false
foreach ($a in $araclar) {
  if (Get-Command $a.cmd -ErrorAction SilentlyContinue) { Write-Host "   $($a.cmd): var" }
  else {
    Write-Host "   $($a.cmd): kuruluyor ($($a.id))"
    winget install -e --id $a.id --accept-source-agreements --accept-package-agreements
    $yeni = $true
  }
}
# Python dosyalari Turkce karakterleri UTF-8 okusun
[Environment]::SetEnvironmentVariable('PYTHONUTF8', '1', 'User')
# Bitmis videolar D diski varsa oraya gitsin (build.py KOMUR_OUT'u okur)
if (Test-Path 'D:\') { [Environment]::SetEnvironmentVariable('KOMUR_OUT', 'D:\Kömür Video', 'User') }

# 2) settings.json: kota ayarlari (yedek alinir, diger ayarlar korunur)
Yaz 'settings.json guncelleniyor'
$sp = Join-Path $claude 'settings.json'
if (Test-Path $sp) {
  Copy-Item $sp "$sp.yedek-$(Get-Date -Format yyyyMMdd-HHmmss)"
  $s = [IO.File]::ReadAllText($sp, $utf8) | ConvertFrom-Json
} else { $s = New-Object psobject }
foreach ($k in 'env', 'enabledPlugins') {
  if (-not $s.PSObject.Properties[$k]) { $s | Add-Member -NotePropertyName $k -NotePropertyValue (New-Object psobject) }
}
$envs = [ordered]@{
  ENABLE_TOOL_SEARCH              = 'true'
  CLAUDE_AUTOCOMPACT_PCT_OVERRIDE = '50'
  CLAUDE_CODE_SUBAGENT_MODEL      = 'claude-sonnet-5-5'
}
foreach ($k in $envs.Keys) { $s.env | Add-Member -Force -NotePropertyName $k -NotePropertyValue $envs[$k] }
foreach ($p in 'claude-mem@thedotmack', 'ecc@ecc') { $s.enabledPlugins | Add-Member -Force -NotePropertyName $p -NotePropertyValue $false }
[IO.File]::WriteAllText($sp, ($s | ConvertTo-Json -Depth 50), $utf8)

# 3) CLAUDE.md: alt ajan kurali (zaten varsa eklemez)
Yaz 'CLAUDE.md kontrol ediliyor'
$cm = Join-Path $claude 'CLAUDE.md'
$kural = [IO.File]::ReadAllText((Join-Path $here 'alt-ajan-kurali.md'), $utf8)
$mevcut = if (Test-Path $cm) { [IO.File]::ReadAllText($cm, $utf8) } else { '' }
if ($mevcut -notmatch 'CLAUDE_CODE_SUBAGENT_MODEL') {
  [IO.File]::WriteAllText($cm, $mevcut.TrimEnd() + "`r`n`r`n" + $kural, $utf8)
  Write-Host '   kural eklendi'
} else { Write-Host '   kural zaten var' }

# 4) Skill'ler: handoff ("bu konusma uzadi") ve teach
Yaz "Skill'ler kopyalaniyor"
$sk = Join-Path $claude 'skills'
New-Item -ItemType Directory -Force -Path $sk | Out-Null
Copy-Item -Recurse -Force (Join-Path $here 'skills\*') $sk

# 4b) HyperFrames skill'leri (/hyperframes vb.; yeni sahne tasarlamak icin)
Yaz "HyperFrames skill'leri kuruluyor"
& npx --yes hyperframes@0.9.40 skills update
if ($LASTEXITCODE -ne 0) { Write-Host '   kurulamadi: sonra elle calistir -> npx hyperframes skills update' -ForegroundColor Yellow }

# 5) ElevenLabs anahtari (.env yoksa sorar; bos birakirsan atlar)
$envf = Join-Path $proje '.env'
if (-not (Test-Path $envf) -and [Console]::IsInputRedirected) {
  Write-Host '   .env yok: ElevenLabs anahtarini sen ekle (.env icine ELEVENLABS_API_KEY=...)' -ForegroundColor Yellow
} elseif (-not (Test-Path $envf)) {
  $g = Read-Host 'ElevenLabs API anahtari (elevenlabs.io > API Keys; atlamak icin Enter)' -AsSecureString
  $k = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($g))
  if ($k) { [IO.File]::WriteAllText($envf, "ELEVENLABS_API_KEY=$k`n", $utf8); Write-Host '   .env yazildi' }
  else { Write-Host '   atlandi (sonra .env dosyasina ELEVENLABS_API_KEY=... yaz)' }
}

Yaz 'Bitti.'
if ($yeni) { Write-Host 'Yeni arac kuruldu: terminali kapatip yeniden ac.' -ForegroundColor Yellow }
Write-Host 'Claude Code uygulamasini yeniden baslat, sonra yeni bir oturum ac.'
