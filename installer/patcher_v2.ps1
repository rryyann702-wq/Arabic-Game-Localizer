param([ValidateSet('install','uninstall')][string]$Mode = 'install')
# GTA VI Arabic Translation Patch - installer / uninstaller (v2: main text + story dialogue)
# Writes only the Korean text archives and the Korean font library (Arabic is hosted there):
#   data.rpf                    -> menus / world text / font
#   pack\story000\story000.rpf  -> story & mission dialogue
# English and every other language stay untouched. Original bytes are backed up first.
$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$man = Get-Content (Join-Path $here 'manifest.json') -Raw | ConvertFrom-Json

function Say($ar, $en) { Write-Host $ar -ForegroundColor Cyan; if ($en) { Write-Host "  $en" -ForegroundColor DarkGray } }
function Fail($ar, $en) { Write-Host ""; Write-Host $ar -ForegroundColor Red; Write-Host "  $en" -ForegroundColor DarkGray; Write-Host ""; Read-Host 'Enter'; exit 1 }
function Sha([byte[]]$b) { ([BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash($b))).Replace('-', '') }
function ReadRegion($path, [long]$off, [int]$len) {
    $fs = [IO.File]::Open($path, 'Open', 'Read', 'ReadWrite')
    try { $buf = New-Object byte[] $len; $fs.Position = $off; $n = 0
          while ($n -lt $len) { $r = $fs.Read($buf, $n, $len - $n); if ($r -le 0) { break }; $n += $r }
          return ,$buf } finally { $fs.Close() }
}
function WriteRegion($path, [long]$off, [byte[]]$buf) {
    $fs = [IO.File]::Open($path, 'Open', 'ReadWrite', 'None')
    try { $fs.Position = $off; $fs.Write($buf, 0, $buf.Length); $fs.Flush() } finally { $fs.Close() }
}
function RegionState($p, $f, $r) {
    $h = Sha (ReadRegion (Join-Path $p $f.path) $r.offset $r.length)
    if ($h -eq $r.sha256_original) { 'original' } elseif ($h -eq $r.sha256_arabic) { 'arabic' } else { 'unknown' }
}

Write-Host ""
Write-Host "  =============================================" -ForegroundColor Green
Write-Host "        GTA VI  -  Arabic Translation Patch" -ForegroundColor Green
Write-Host "  =============================================" -ForegroundColor Green
Write-Host ""

# 1) game path (the only question)
while ($true) {
    $p = (Read-Host 'Game folder path / مسار مجلد اللعبة').Trim().Trim('"')
    if ($p -match '\.rpf$') { $p = Split-Path -Parent $p }
    if (Test-Path (Join-Path $p 'data.rpf')) { break }
    Say 'لم أجد الملف data.rpf في هذا المسار، حاول مرة أخرى.' 'data.rpf not found in that folder, try again.'
}
if (Get-Process larp, 'GTA VI - Darner' -ErrorAction SilentlyContinue) { Fail 'أغلق اللعبة أولًا ثم شغّل المثبّت من جديد.' 'Close the game first, then run again.' }
foreach ($f in $man.files) {
    $fp = Join-Path $p $f.path
    if (-not (Test-Path $fp)) { Fail "الملف غير موجود: $($f.path)" "File not found: $($f.path)" }
    if ((Get-Item $fp).Length -ne [long]$f.size) { Fail 'نسخة اللعبة مختلفة عن النسخة المدعومة، لم يتم تعديل أي شيء.' "Unsupported game version ($($f.path) size differs). Nothing was changed." }
    try { $fi = Get-Item $fp; if ($fi.IsReadOnly) { $fi.IsReadOnly = $false } } catch { Fail 'لا توجد صلاحية للكتابة على ملفات اللعبة. شغّل المثبّت كمسؤول.' 'No write access. Run as administrator.' }
}
Say 'جارٍ فحص ملفات اللعبة...' 'Checking game files...'
$items = @()
foreach ($f in $man.files) { foreach ($r in $f.regions) { $items += [pscustomobject]@{ f = $f; r = $r; s = (RegionState $p $f $r) } } }
$bk = Join-Path $p 'ArabicPatch_backup'

if ($Mode -eq 'install') {
    if ($items | Where-Object { $_.s -eq 'unknown' }) { Fail 'ملفات اللعبة معدّلة أو مختلفة، لم يتم تعديل أي شيء.' 'Game files are modified or a different version. Nothing was changed.' }
    $todo = @($items | Where-Object { $_.s -eq 'original' })
    if ($todo.Count -eq 0) { Say 'الترجمة العربية مثبّتة مسبقًا.' 'Arabic patch already installed.' }
    else {
        Say 'جارٍ أخذ نسخة احتياطية...' 'Backing up original data...'
        New-Item -ItemType Directory -Force $bk | Out-Null
        foreach ($it in $todo) {
            $b = Join-Path $bk ($it.r.name + '.bin')
            [IO.File]::WriteAllBytes($b, (ReadRegion (Join-Path $p $it.f.path) $it.r.offset $it.r.length))
        }
        Say 'جارٍ تثبيت الترجمة العربية...' 'Installing Arabic...'
        foreach ($it in $todo) { WriteRegion (Join-Path $p $it.f.path) $it.r.offset ([IO.File]::ReadAllBytes((Join-Path $here ($it.r.name + '.bin')))) }
        $bad = @($items | Where-Object { (RegionState $p $_.f $_.r) -ne 'arabic' })
        if ($bad.Count) {
            foreach ($it in $todo) { WriteRegion (Join-Path $p $it.f.path) $it.r.offset ([IO.File]::ReadAllBytes((Join-Path $bk ($it.r.name + '.bin')))) }
            Fail 'فشل التحقق، تمت استعادة الملفات الأصلية.' 'Verification failed, original restored.'
        }
        Say 'تم تثبيت الترجمة (القوائم + حوارات القصة) وتم التحقق منها.' 'Arabic installed (menus + story dialogue) and verified.'
    }
    # language plugin for the LARP layer (maps Arabic Windows locale to the Arabic text slot)
    $cands = @((Join-Path (Split-Path -Parent $p) 'Darner-Launcher\larp\mods'), (Join-Path $p 'larp\mods'), (Join-Path (Split-Path -Parent $p) 'larp\mods'))
    $mods = $cands | Where-Object { Test-Path $_ } | Select-Object -First 1
    if (-not $mods) {
        $l = (Read-Host 'LARP folder (Enter to skip) / مسار مجلد larp (اضغط Enter للتخطي)').Trim().Trim('"')
        if ($l) { $mods = if ((Split-Path -Leaf $l) -eq 'mods') { $l } else { Join-Path $l 'mods' } }
    }
    if ($mods) {
        New-Item -ItemType Directory -Force $mods | Out-Null
        Copy-Item (Join-Path $here 'ArabicLocale.asi') $mods -Force
        Say "تم نسخ إضافة اللغة إلى: $mods" "Language plugin copied."
    } else { Say 'لم يتم نسخ إضافة اللغة (ArabicLocale.asi). انسخها يدويًا إلى مجلد larp\mods.' 'Copy data\ArabicLocale.asi into larp\mods manually.' }
    Write-Host ""
    Say 'ملاحظة: تظهر العربية عندما تكون لغة ويندوز عربية (الإضافة تحوّلها تلقائيًا).' 'Arabic shows when the Windows display language/locale is Arabic.'
} else {
    $ar = @($items | Where-Object { $_.s -eq 'arabic' })
    if ($ar.Count -eq 0) { Say 'اللعبة أصلية بالفعل، لا شيء لإزالته.' 'Already original.' }
    else {
        foreach ($it in $ar) { if (-not (Test-Path (Join-Path $bk ($it.r.name + '.bin')))) { Fail 'لا توجد نسخة احتياطية في مجلد اللعبة.' "No backup found for $($it.r.name)." } }
        foreach ($it in $ar) { WriteRegion (Join-Path $p $it.f.path) $it.r.offset ([IO.File]::ReadAllBytes((Join-Path $bk ($it.r.name + '.bin')))) }
        if (@($items | Where-Object { (RegionState $p $_.f $_.r) -ne 'original' }).Count) { Fail 'تعذّر التحقق من الاستعادة.' 'Restore could not be verified.' }
        Say 'تمت إزالة الترجمة واستعادة الملفات الأصلية.' 'Arabic removed, originals restored.'
    }
}
Write-Host ""
Read-Host 'Enter'
