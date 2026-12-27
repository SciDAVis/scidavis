<#
 Crash report test: a script makes the program crash on purpose (reads address 0); the test checks that
 a report with a backtrace and a minidump are written next to the exe, and that CrashReports=false in
 scidavis.ini switches the reports off.   pwsh tests/crash-test.ps1 [-Exe path\to\scidavis.exe]
#>
param([string]$Exe = (Join-Path $PSScriptRoot '..\dist\scidavis.exe'))
$Exe = (Resolve-Path $Exe).Path
$dir = Split-Path $Exe; $ini = Join-Path $dir 'scidavis.ini'; $crash = Join-Path $dir 'crash'
$bak = Join-Path ([IO.Path]::GetTempPath()) 'scidavis-crash-ini.bak'
if (Test-Path $ini) { Copy-Item $ini $bak -Force }
$script = Join-Path ([IO.Path]::GetTempPath()) 'scidavis-crash-test.py'
Set-Content $script "import ctypes`nctypes.string_at(0)`n"
$fail = 0
function Check($n, $ok, $d = '') { if ($ok) { Write-Host "PASS $n" } else { Write-Host "FAIL ${n}: $d"; $script:fail++ } }
function Crash { $p = Start-Process $Exe -ArgumentList '-x', $script -PassThru; if (-not $p.WaitForExit(60000)) { Stop-Process -Id $p.Id -Force; return $null }; $p.ExitCode }
function SetIni($v) {                  # the program keeps the key in the [%General] group (QSettings escaping)
    $t = @(); if (Test-Path $ini) { $t = @(Get-Content $ini | Where-Object { $_ -notmatch '^CrashReports=' }) }
    $i = [array]::IndexOf($t, '[%General]')
    if ($i -lt 0) { $t = @('[%General]') + $t; $i = 0 }
    $out = @($t[0..$i]) + "CrashReports=$v"; if ($t.Count -gt $i + 1) { $out += $t[($i + 1)..($t.Count - 1)] }
    Set-Content $ini $out }
try {
    $before = @(Get-ChildItem $crash -Filter *.txt -ErrorAction SilentlyContinue).Count
    SetIni 'true'
    $code = Crash
    Check 'the program dies on the crash' ($code -ne 0 -and $null -ne $code) "exit $code"
    $reports = @(Get-ChildItem $crash -Filter *.txt -ErrorAction SilentlyContinue | Sort-Object LastWriteTime)
    Check 'a new report was written' ($reports.Count -eq $before + 1) "$($reports.Count) vs $before"
    if ($reports.Count) {
        $txt = Get-Content $reports[-1].FullName -Raw
        Check 'report has the version, exception and a backtrace' (($txt -match 'Version: SciDAVis') -and ($txt -match 'Exception: 0xC0000005') -and ($txt -match 'Backtrace:') -and ($txt -match 'scidavis\.exe\+0x'))
        Check 'minidump is not empty' ((Get-Item ([IO.Path]::ChangeExtension($reports[-1].FullName, '.dmp'))).Length -gt 10000)
    }
    $n1 = @(Get-ChildItem $crash -Filter *.txt).Count
    SetIni 'false'
    Crash | Out-Null
    Check 'CrashReports=false writes no report' (@(Get-ChildItem $crash -Filter *.txt).Count -eq $n1)
}
finally { if (Test-Path $bak) { Copy-Item $bak $ini -Force }; Remove-Item $script -ErrorAction SilentlyContinue
    if (Test-Path $crash) { Get-ChildItem $crash | Remove-Item -Force } ; if ((Test-Path $crash) -and -not (Get-ChildItem $crash)) { Remove-Item $crash } }
Write-Host "CRASH TOTAL failed: $fail"; exit ([int]($fail -gt 0))
