<#
 Real mouse and keyboard test of SciDAVis (no scripting API: the clicks go to the real window).

   pwsh tests/gui/gui-test.ps1 [-Exe path\to\scidavis.exe]

Safety: every click is made only while the foreground window belongs to the program that was started
here and lies on the primary monitor; otherwise the test stops (it never clicks into other programs).
The program is stopped by its process id only. The coordinates are for the maximized window on a
1920x1080 primary monitor with the default layout.
#>
param([string]$Exe = (Join-Path $PSScriptRoot '..\..\dist\scidavis.exe'), [string]$ShotsDir = '')   # -ShotsDir: save a screenshot after every click
$Exe = (Resolve-Path $Exe).Path
Add-Type -AssemblyName System.Windows.Forms, System.Drawing, UIAutomationClient, UIAutomationTypes
Add-Type @"
using System; using System.Runtime.InteropServices;
public class W {
 [DllImport("user32.dll")] public static extern bool SetCursorPos(int x,int y);
 [DllImport("user32.dll")] public static extern void mouse_event(uint f,uint dx,uint dy,uint d,UIntPtr e);
 [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h,int c);
 [DllImport("user32.dll")] public static extern bool MoveWindow(IntPtr h,int x,int y,int w,int ht,bool r);
 [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
 [DllImport("user32.dll")] public static extern void keybd_event(byte vk, byte scan, uint flags, UIntPtr extra);
 [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
 [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
 [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
 public struct RECT { public int L,T,R,B; }
}
"@
$results = New-Object System.Collections.ArrayList
function Check($name, $ok, $detail = '') { [void]$results.Add([pscustomobject]@{Name=$name; Ok=[bool]$ok; Detail=$detail}) }

$ini = Join-Path (Split-Path $Exe) 'scidavis.ini'
$bak = Join-Path ([IO.Path]::GetTempPath()) 'scidavis-gui-ini.bak'
if (Test-Path $ini) { Copy-Item $ini $bak -Force }
$p = $null
try {
    $p = Start-Process $Exe -ArgumentList '-x', (Join-Path $PSScriptRoot 'setup.py') -PassThru
    $h = [IntPtr]::Zero
    for ($i = 0; $i -lt 60 -and $h -eq [IntPtr]::Zero; $i++) { Start-Sleep -Milliseconds 500; $p.Refresh(); $h = $p.MainWindowHandle }
    if ($h -eq [IntPtr]::Zero) { throw 'no program window' }
    Start-Sleep -Seconds 6
    $p.Refresh(); $h = $p.MainWindowHandle      # the first window may have been the splash screen
    [W]::ShowWindow($h, 1) | Out-Null                    # normal, then put on the primary monitor, then maximize
    [W]::MoveWindow($h, 50, 50, 1500, 900, $true) | Out-Null
    [W]::ShowWindow($h, 3) | Out-Null
    [W]::SetForegroundWindow($h) | Out-Null
    Start-Sleep -Seconds 1

    function Focus {                         # Windows refuses to hand the focus to a background program: the Alt key press lifts that
        $fpid = 0; [W]::GetWindowThreadProcessId([W]::GetForegroundWindow(), [ref]$fpid) | Out-Null
        if ($fpid -eq $p.Id) { return }           # already ours: do not touch the window (it would close an open menu)
        for ($i = 0; $i -lt 6; $i++) {
            [W]::keybd_event(0x12, 0, 0, [UIntPtr]::Zero); [W]::keybd_event(0x12, 0, 2, [UIntPtr]::Zero)
            [W]::ShowWindow($h, 9) | Out-Null; [W]::ShowWindow($h, 3) | Out-Null
            [W]::SetForegroundWindow($h) | Out-Null; Start-Sleep -Milliseconds 400
            $fpid = 0; [W]::GetWindowThreadProcessId([W]::GetForegroundWindow(), [ref]$fpid) | Out-Null
            if ($fpid -eq $p.Id) { return }
        }
    }
    function Guard {
        Focus
        $fg = [W]::GetForegroundWindow(); $fpid = 0
        [W]::GetWindowThreadProcessId($fg, [ref]$fpid) | Out-Null
        $r = New-Object W+RECT; [W]::GetWindowRect($fg, [ref]$r) | Out-Null
        if ($fpid -ne $p.Id) { throw "foreground window is not the test program (pid $fpid)" }
        if ($r.L -lt -20 -or $r.L -gt 1920 -or $r.T -lt -20) { throw "window is not on the primary monitor ($($r.L),$($r.T))" }
    }
    function Click($x, $y, [switch]$Right, [switch]$Double) {
        Guard
        [W]::SetCursorPos($x, $y) | Out-Null; Start-Sleep -Milliseconds 150
        $d = if ($Right) { 8 } else { 2 }; $u = if ($Right) { 16 } else { 4 }
        $n = if ($Double) { 2 } else { 1 }
        for ($i = 0; $i -lt $n; $i++) { [W]::mouse_event($d,0,0,0,[UIntPtr]::Zero); Start-Sleep -Milliseconds 40; [W]::mouse_event($u,0,0,0,[UIntPtr]::Zero); Start-Sleep -Milliseconds 80 }
        Start-Sleep -Milliseconds 500
        if ($ShotsDir) { $script:shotN++; $b = New-Object System.Drawing.Bitmap 1920,1080; $g = [System.Drawing.Graphics]::FromImage($b); $g.CopyFromScreen(0,0,0,0,$b.Size); $b.Save((Join-Path $ShotsDir ('click{0:00}_{1}_{2}.png' -f $script:shotN,$x,$y))); $g.Dispose(); $b.Dispose() }
    }
    function Keys($s) { Guard; [System.Windows.Forms.SendKeys]::SendWait($s); Start-Sleep -Milliseconds 500 }
    function Root { [System.Windows.Automation.AutomationElement]::FromHandle($h) }
    function Windows_ {                      # the document windows (tables, graphs, matrices, notes)
        $cond = New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty, [System.Windows.Automation.ControlType]::Window)
        @((Root).FindAll([System.Windows.Automation.TreeScope]::Descendants, $cond) | Where-Object { $_.Current.ClassName -ne 'QDockWidget' } |
            ForEach-Object { $_.Current.ClassName + ':' + $_.Current.Name })
    }
    function CellTexts {                     # the texts of the cells of the table, as the program shows them
        $cond = New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty, [System.Windows.Automation.ControlType]::DataItem)
        @((Root).FindAll([System.Windows.Automation.TreeScope]::Descendants, $cond) | ForEach-Object { $_.Current.Name })
    }
    function InkIn($x, $y, $w, $hgt) {        # number of non-background pixels in a screen rectangle
        $b = New-Object System.Drawing.Bitmap $w, $hgt
        $g = [System.Drawing.Graphics]::FromImage($b); $g.CopyFromScreen($x, $y, 0, 0, $b.Size); $g.Dispose()
        $n = 0
        for ($yy = 0; $yy -lt $hgt; $yy += 2) { for ($xx = 0; $xx -lt $w; $xx += 2) { $c = $b.GetPixel($xx, $yy); if (($c.R + $c.G + $c.B) -lt 600) { $n++ } } }
        $b.Dispose(); $n
    }

    $r = New-Object W+RECT; [W]::GetWindowRect($h, [ref]$r) | Out-Null
    Check 'window is maximized on the primary monitor' (($r.R - $r.L) -ge 1900 -and $r.L -ge -20 -and $r.L -le 20) "$($r.L),$($r.T),$($r.R),$($r.B)"
    $w0 = Windows_
    Check 'the data table is open' (@($w0 | Where-Object { $_ -eq 'Table:Data' }).Count -eq 1) ($w0 -join '|')
    $cells = CellTexts
    Check 'the table shows the squares from the data' (($cells -contains '441') -and ($cells -contains '900')) "$($cells.Count) cells"

    $inkBefore = InkIn 700 300 900 600
    # 1. select column 2 by its header and plot it with the toolbar
    Click 450 149                                           # header of column 2
    Click 1011 85                                           # plot drop-down button
    Click 1030 158                                          # Line + symbols
    Start-Sleep -Seconds 3
    $inkPlot = InkIn 700 300 900 600        # right of the table cells: empty for a table, the curve for a graph
    Check 'plot from the toolbar shows a graph with a curve' ($inkPlot -gt 150 -and $inkBefore -lt 20) "ink before $inkBefore, after $inkPlot"

    # 2. back to the table (tab click on the explorer item), select column 2, press Del
    Click 120 200 -Double | Out-Null
    $tbl = (Root).FindFirst([System.Windows.Automation.TreeScope]::Descendants, (New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::NameProperty, 'Data')))
    Click 450 149
    Keys '{DELETE}'
    $after = CellTexts
    Check 'Del clears the cells of the selected column' (-not ($after -contains '441') -and -not ($after -contains '900')) "$($after.Count) cells"
    Check 'Del leaves the other column alone' (($after -contains '29') -and ($after -contains '30')) "$($after.Count) cells"

    # 3. double click in the project explorer must not un-maximize the window (tabbed mode)
    Click 120 200 -Double
    [W]::GetWindowRect($h, [ref]$r) | Out-Null
    Check 'double click in the explorer keeps the window maximized' (($r.R - $r.L) -ge 1900) "width $($r.R - $r.L)"
    Check 'the program still responds' ($p.Responding)
}
catch { Check 'test run' $false $_.Exception.Message }
finally {
    if ($p -and -not $p.HasExited) { Stop-Process -Id $p.Id -Force }      # only our own process, by id
    if (Test-Path $bak) { Copy-Item $bak $ini -Force }
}
$bad = @($results | Where-Object { -not $_.Ok })
$results | ForEach-Object { Write-Host (("{0} {1}" -f $(if ($_.Ok) { 'PASS' } else { 'FAIL' }), $_.Name) + $(if (-not $_.Ok) { ': ' + $_.Detail } else { '' })) }
Write-Host "GUI TOTAL $($results.Count) checks, $($bad.Count) failed"
exit ([int]($bad.Count -gt 0))
