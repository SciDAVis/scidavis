# SciDAVis tests

They test the functions of the program itself; Python only calls them.

| What | How to run | Covers |
|---|---|---|
| Script tests `tests/py/test_*.py` | `pwsh tests/run-tests.ps1 [-Filter fits]` | tables (cells, names, sort, ASCII export/import, clone), column formulas typed through the Formula tab (muParser: `i`, `col()`, functions, `?:`), matrices (determinant, transpose, inverse, formulas), fits (linear, polynomial, exponential, Gauss, custom formula, error bars, range) with known answers, analysis (integration, derivative, interpolation, smoothing, FFT, FFT filter), saved project contents, IPython console history and the session note (`test_ipython_session.py`, `test_ipython_program.py`: history file, Up/Down list, note creation and appending, magics commented, real console run, save and the close question) |
| Real clicks `tests/gui/gui-test.ps1` | `pwsh tests/gui/gui-test.ps1 [-ShotsDir folder]` | mouse and keyboard on the real window: column select, toolbar plot, Del, explorer double click (tabbed mode); results are read from the program through UI Automation |
| Crash report `tests/crash-test.ps1` | `pwsh tests/crash-test.ps1` | forced crash writes report + minidump; `CrashReports=false` switches it off |

All of them take `-Exe path\to\scidavis.exe` (default `dist\scidavis.exe`), save and restore `scidavis.ini`,
and stop only the program they started (by process id). The GUI test clicks only while the foreground
window belongs to that program and is on the primary monitor.

Known behaviour found by the tests: Savitzky-Golay smoothing pads the first and last points with zeros
(legacy behaviour in `SmoothFilter::smoothSavGol`), so a constant signal is changed at the edges.
