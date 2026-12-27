<#
 Runs the script tests of SciDAVis (tests/py/test_*.py) with a built program.

   pwsh tests/run-tests.ps1 [-Exe path\to\scidavis.exe] [-Filter formulas]

Each file runs in its own program start (python scidavis.exe -x file). scidavis.ini next to the exe
is saved and put back. Exit code 0 = everything passed.
#>
param([string]$Exe = (Join-Path $PSScriptRoot '..\dist\scidavis.exe'), [string]$Filter = '*', [int]$TimeoutSec = 180, [switch]$StopOnTimeout, [string]$ShotDir = '')
$Exe = (Resolve-Path $Exe).Path
$dir = Split-Path $Exe
$ini = Join-Path $dir 'scidavis.ini'
$bak = Join-Path ([IO.Path]::GetTempPath()) 'scidavis-ini.bak'
Remove-Item $bak -ErrorAction SilentlyContinue
if (Test-Path $ini) { Copy-Item $ini $bak -Force }
# a console that was open at the end is opened again 1.2 s after the start, in the middle of a test
if (Test-Path $ini) { [IO.File]::WriteAllText($ini, ([IO.File]::ReadAllText($ini) -replace '(?m)^(HelperPanel|IPythonOpen)=true', '$1=false')) }
# the tests look for English texts
$t = if (Test-Path $ini) { [IO.File]::ReadAllText($ini) } else { '' }
$t = $t -replace '(?m)^Language=.*\r?\n?', ''
# and all plugins, also those that are switched off in this copy
$t = $t -replace '(?m)^Disabled=.*\r?\n?', ''
[IO.File]::WriteAllText($ini, $(if ($t -match '(?m)^\[%General\]') { $t -replace '(?m)^\[%General\]\r?\n?', "[%General]`nLanguage=en`n" } else { "[%General]`nLanguage=en`n" + $t }))
$clean = [IO.File]::ReadAllText($ini)
# a crash in a test is reported here, not in a system box on the screen of the user (inherited by the program)
Add-Type -Namespace SciDAVis -Name Err -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetErrorMode(uint mode);'
[void][SciDAVis.Err]::SetErrorMode(0x8003)
$env:SCIDAVIS_TESTS_DIR = Join-Path $PSScriptRoot 'py'
$failed = 0; $total = 0
try {
    foreach ($f in Get-ChildItem (Join-Path $PSScriptRoot 'py') -Filter "test_$Filter.py") {
        $out = Join-Path ([IO.Path]::GetTempPath()) ("scidavis-test-" + $f.BaseName + ".txt")
        Remove-Item $out -ErrorAction SilentlyContinue
        $env:SCIDAVIS_TEST_OUT = $out
        [IO.File]::WriteAllText($ini, $clean)       # what one test leaves (an open console) is not for the next one
        $p = Start-Process $Exe -ArgumentList '-x', $f.FullName -PassThru
        if (-not $p.WaitForExit($TimeoutSec * 1000)) {
            # what is the program waiting for? window titles of the process, and a screenshot of the screen
            Get-Process -Id $p.Id -ErrorAction SilentlyContinue | ForEach-Object { Write-Host "  main window: '$($_.MainWindowTitle)' responding=$($_.Responding)" }
            if ($ShotDir) {
                try {
                    Add-Type -AssemblyName System.Windows.Forms, System.Drawing
                    $b = [System.Windows.Forms.SystemInformation]::VirtualScreen
                    $bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
                    [System.Drawing.Graphics]::FromImage($bmp).CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
                    New-Item -ItemType Directory -Force $ShotDir | Out-Null
                    $bmp.Save((Join-Path $ShotDir ($f.BaseName + '.png')))
                } catch { Write-Host "  screenshot failed: $_" }
            }
            Stop-Process -Id $p.Id -Force; Write-Host "TIMEOUT $($f.Name)"; $failed++
            if ($StopOnTimeout) { break } else { continue }
        }
        if (-not (Test-Path $out)) { Write-Host "NO RESULT $($f.Name) (exit $($p.ExitCode))"; $failed++; continue }
        $lines = Get-Content $out
        $bad = $lines | Where-Object { $_ -like 'FAIL *' }
        Write-Host ("{0}: {1}" -f $f.Name, ($lines | Select-Object -Last 1))
        $show = $false # with the lines after it: the end of a traceback says what happened
        foreach ($l in $lines) {
            if ($l -match '^(PASS|FAIL|SUMMARY) ') { $show = $l -like 'FAIL *' }
            if ($show) { Write-Host "  $l" }
        }
        $total += ($lines | Where-Object { $_ -like 'PASS *' -or $_ -like 'FAIL *' }).Count
        $failed += @($bad).Count
    }
} finally {
    if (Test-Path $bak) { Copy-Item $bak $ini -Force } else { Remove-Item $ini -ErrorAction SilentlyContinue }
}
Write-Host "TOTAL $total checks, $failed failed"
exit ([int]($failed -gt 0))
