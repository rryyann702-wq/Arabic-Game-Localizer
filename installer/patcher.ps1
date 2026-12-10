param([ValidateSet('install','uninstall')][string]$Mode = 'install')
# Arabic Game Localizer - installer / uninstaller
# Writes only the host-language text archive and its font library inside the data archive (Arabic is hosted there).
# English and every other language stay untouched. Original bytes are backed up first.
$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$man = Get-Content (Join-Path $here 'manifest.json') -Raw | ConvertFrom-Json

function Say($ar, $en) { Write-Host $ar -ForegroundColor Cyan; if ($en) { Write-Host "  $en" -ForegroundColor DarkGray } }
function Fail($ar, $en) { Write-Host ""; Write-Host $ar -ForegroundColor Red; Write-Host "  $en" -ForegroundColor DarkGray; Write-Host ""; Read-Host 'Enter'; exit 1 }
function Sha([byte[]]$b) { ([BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash($b))).Replace('-', '') }
function ReadRegion($path, $off, $len) {
    $fs = [IO.File]::Open($path, 'Open', 'Read', 'ReadWrite')
    try { $buf = New-Object byte[] $len; $fs.Position = $off; $n = 0
          while ($n -lt $len) { $r = $fs.Read($buf, $n, $len - $n); if ($r -le 0) { break }; $n += $r }
          return ,$buf } finally { $fs.Close() }
}
function WriteRegion($path, $off, [byte[]]$buf) {
    $fs = [IO.File]::Open($path, 'Open', 'ReadWrite', 'None')
    try { $fs.Position = $off; $fs.Write($buf, 0, $buf.Length); $fs.Flush() } finally { $fs.Close() }
}
function State($rpf) {
    $orig = 0; $ar = 0
    foreach ($r in $man.regions) {
        $h = Sha (ReadRegion $rpf $r.offset $r.length)
        if ($h -eq $r.sha256_original) { $orig++ } elseif ($h -eq $r.sha256_arabic) { $ar++ }
    }
    if ($orig -eq $man.regions.Count) { 'original' } elseif ($ar -eq $man.regions.Count) { 'arabic' } else { 'unknown' }
}

Write-Host ""
Write-Host "  =============================================" -ForegroundColor Green
Write-Host "          Arabic Game Localizer" -ForegroundColor Green
Write-Host "  =============================================" -ForegroundColor Green
Write-Host ""

# 1) game path (the only question)
while ($true) {
    $p = (Read-Host 'Game folder path / مسار مجلد اللعبة').Trim().Trim('"')
    if ($p -match '\.rpf$') { $p = Split-Path -Parent $p }
    $rpf = Join-Path $p 'data.rpf'
    if (Test-Path $rpf) { break }
    Say 'لم أجد الملف data.rpf في هذا المسار، حاول مرة أخرى.' 'data.rpf not found in that folder, try again.'
}
# the file must not be in use (game closed): try an exclusive open
try { $lk = [IO.File]::Open($rpf, 'Open', 'Read', 'None'); $lk.Close() } catch { Fail 'أغلق اللعبة أولًا ثم شغّل المثبّت من جديد.' 'Close the game first (the file is in use), then run again.' }
if ((Get-Item $rpf).Length -ne $man.file_size) { Fail 'نسخة اللعبة مختلفة عن النسخة المدعومة، لم يتم تعديل أي شيء.' 'Unsupported game version (size differs). Nothing was changed.' }

try { $fi = Get-Item $rpf; if ($fi.IsReadOnly) { $fi.IsReadOnly = $false } } catch { Fail 'لا توجد صلاحية للكتابة على ملف اللعبة. شغّل المثبّت كمسؤول.' 'No write access to data.rpf. Run as administrator.' }
Say 'جارٍ فحص ملف اللعبة...' 'Checking game file...'
$state = State $rpf
$bk = Join-Path $p 'ArabicPatch_backup'

if ($Mode -eq 'install') {
    if ($state -eq 'arabic') { Say 'الترجمة العربية مثبّتة مسبقًا.' 'Arabic patch already installed.' }
    elseif ($state -ne 'original') { Fail 'ملف اللعبة معدّل أو مختلف، لم يتم تعديل أي شيء.' 'data.rpf is modified or a different version. Nothing was changed.' }
    else {
        Say 'جارٍ أخذ نسخة احتياطية...' 'Backing up original data...'
        New-Item -ItemType Directory -Force $bk | Out-Null
        foreach ($r in $man.regions) { [IO.File]::WriteAllBytes((Join-Path $bk ($r.name + '.bin')), (ReadRegion $rpf $r.offset $r.length)) }
        Say 'جارٍ تثبيت الترجمة العربية...' 'Installing Arabic...'
        foreach ($r in $man.regions) { WriteRegion $rpf $r.offset ([IO.File]::ReadAllBytes((Join-Path $here ($r.name + '.bin')))) }
        if ((State $rpf) -ne 'arabic') {
            foreach ($r in $man.regions) { WriteRegion $rpf $r.offset ([IO.File]::ReadAllBytes((Join-Path $bk ($r.name + '.bin')))) }
            Fail 'فشل التحقق، تمت استعادة الملف الأصلي.' 'Verification failed, original restored.'
        }
        Say 'تم تثبيت الترجمة وتم التحقق منها.' 'Arabic installed and verified.'
    }
    # language plugin for the LARP layer (maps Arabic Windows locale to the Arabic text slot)
    $parent = Split-Path -Parent $p
    $cands = @((Join-Path $p 'larp\mods'), (Join-Path $parent 'larp\mods')) +
             @(Get-ChildItem $parent -Directory -ErrorAction SilentlyContinue | ForEach-Object { Join-Path $_.FullName 'larp\mods' })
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
    if ($state -eq 'original') { Say 'اللعبة أصلية بالفعل، لا شيء لإزالته.' 'Already original.' }
    elseif (-not (Test-Path $bk)) { Fail 'لا توجد نسخة احتياطية في مجلد اللعبة.' 'No backup found in the game folder.' }
    else {
        foreach ($r in $man.regions) { WriteRegion $rpf $r.offset ([IO.File]::ReadAllBytes((Join-Path $bk ($r.name + '.bin')))) }
        if ((State $rpf) -ne 'original') { Fail 'تعذّر التحقق من الاستعادة.' 'Restore could not be verified.' }
        Say 'تمت إزالة الترجمة واستعادة الملف الأصلي.' 'Arabic removed, original restored.'
    }
}
Write-Host ""
Read-Host 'Enter'
