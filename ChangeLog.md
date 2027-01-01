# SciDAVis changelog (main changes)

=== Unreleased ===
- Import of text files with the default decimal separator: a number with a comma is left empty and a message tells about it; for files with decimal commas choose "Decimal Separators" in the import window. The program guessed before: `0,25` was read as 0.25, but `0,125` in the same column as 125. Reloading such a file does not change the table.
- Fixes: "Convert to Table", "Convert to Matrix" and the choice of another matrix for a 3D plot check the kind of the window in front.
- Fixes: a curve keeps its place among the others when its kind is changed: before, the legend, the removal by name and the list of the curves for the analysis could take another curve.
- Fixes: Add/Remove Curves: matrices stay in the list after "Show current folder only"; of two curves with one name the chosen one is removed.
- Fixes: Integrate: the limits can be expressions (`1+1` was taken as 0), `min` and `max` work at once.
- Fixes: Plot Associations: with a function on the graph another curve was chosen and shown than the one asked for; error bars follow their curve to its new column, also in the list, and are no longer deleted with a curve they had been moved away from; histograms, pies and boxes show their one column; the space key works; tables and columns with alike names.
- Fixes: moving a point of a function (or a histogram, a pie, a box) with the mouse closed the program; now a message tells why it cannot be moved.
- Fixes: vectors are drawn from the numbers of the table, not from the rounded texts of its cells; the data reader names their rows.
- Fixes: a click on the graph takes away the frame around the title of an axis.
- Fixes: the report of a crash is also offered when the program is started with a project file; `CrashReports=false` in scidavis.ini is no longer switched on again; the report of a call of a null pointer shows the way back.
- Fixes: another theme or style changes neither the size of the graphs nor the fonts of their axes; checked buttons of the tool bars can be seen in the style of Windows 11; the console opened for the first time gets the larger part beside the project explorer.
- The project explorer is open at the first start of the program; who has closed it keeps it closed
- Fixes: chosen cells of tables and matrices are blue in every style: the styles of Windows took the accent colour of the system, which can be nearly black, and without the focus a pale grey
- Fixes: empty check boxes and radio buttons can be seen, on the dark theme too; the text of what cannot be used is less pale
- Fixes: Ctrl+W closes the window again: Qt has the same key in the menu of the title, and with two owners nothing happened
- Fixes: in an empty folder, or when the last window was hidden, the menus of the window before stayed; their commands and Ctrl+W changed or deleted a window nobody saw
- Fixes: after a floating window is hidden the next one becomes the current one
- Fixes: a crash when the question "hide or delete" went away without an answer; the question about saving keeps the program open then
- Fixes: after a change of the language "Lock Toolbars", "Undo/Redo History", the export to pgfplots and gnuplot and the entries of the recent files are translated; no two menus of the bar with the same Alt letter; the toolbars Graph and Plot have different names
- Fixes: "&" in the names of windows in the menu Windows; "Recalculate" of a matrix without a formula; exports that do not fit the window cannot be chosen; the zoom of a 3D plot is not rounded by Apply
- Fixes: Fit plugins: Rational0 had a wrong derivative and stopped far from the right parameters; Rational1 calculated with the square root of PI instead of PI^2 of its formula: parameters t found with it before were wrong.
- Fixes: Fit dialog: limits set with the range selectors while the dialog is open were read wrongly in languages with a decimal comma; error bars are not offered as a curve after a curve is lost.
- Fixes: 3D plots: limits were saved with six digits, so points at the edge were lost after opening; an empty title of an axis or an empty plot closed the program when the project was opened; a surface of a matrix whose coordinates go down was mirrored after opening; limits between the points of a matrix no longer stretch the surface; a logarithmic axis, the opacity of a colour map and colours chosen after a map are kept in the project.
- Fixes: 3D plots: export to SVG, PDF or EPS of a plot that has not been on the screen yet gave an empty file and could close the program; some thousand points of a table took gigabytes of memory; a table with a similar name changed the plot of another one; after another data set was chosen the limits were taken from the old table; a copy of a maximized plot has the same fonts; the choice of a coarse resolution hid the points of a table.
- Fixes: Coordinates of a matrix are saved with all digits.
- Fixes: With the standard style of Windows (as at the first start) windows and dialogs had the beige background of Windows 2000; they have the colours of the system now.
- Fixes: The lists of columns and functions on the Formula page of a table opened downwards and then jumped above the field.
- Fixes: Fit plugins (category "Plugins" of the fit dialog) were not found in a copy without an installer: they are looked for beside the program when the saved folder does not exist. "Delete Fit Curves" put error bars into the list of curves.
- Fixes: Axes dialog: Apply on the page of the scale rounded the limits to six digits (a graph from 123456.789 to 123457.125 became empty) and spoiled the limits of axes with times and dates, which are now written as such; a wrong date gives a message; an axis or its labels switched off and on lost their dates or texts; a date after a time began in the year -4714.
- Fixes: Kinds of curves: a function changed to bars, or a curve with error bars, could crash the program; the curve keeps its axis (right, top), stays hidden when it was, and keeps its error bars; vertical bars become horizontal ones; a second curve made into bars was shifted by a whole bar.
- Fixes: A project whose line ends were changed to those of Windows (by git, mail or an editor) lost its tables; a function with a comma in its name was lost; an unknown style of a line or a pattern stopped the opening; a curve without a line can be saved.
- Fixes: Export by a script: the end of the name tells the format (run.pdf.png is a picture). A wrong formula in the function dialog changed the number of points.
- IPython console: it can run in another Python with its packages (a venv, uv, conda or a system one): Scripting > IPython Console > Python of the console. table(), newTable(), plot() and the rest work with the open project as before. ipykernel is needed there; nothing is installed or downloaded by itself. The choice belongs to the project: a new project always starts with the built-in Python.
- The IPython console with its helper panel is a plugin now (`plugins/console`): switched off or removed in Scripting > Plugins > Manage plugins, it leaves no menu, button or window. It is installed and switched on as before; scripts, notes and the scripting console do not need it.
- Plugins can have a submenu, entries in the View menu and the toolbar, their own windows in the explorer, and can be told about saving, closing and a change of the theme (`plugins/README.md`). The console uses nothing else.
- Fixes: The FFT filters (low, high, band pass, band block) weakened high frequencies that they had to keep, and their frequency limits were off by one part in the number of points. Evenly spaced data are now filtered as they are, and the result has the same x values; only uneven data are put on an even grid first. Results differ a little from those of older versions.
- Figure style and panel labels moved from the Analysis menu to the Graph menu. Plugins can put entries there (`"menu": "graph"`).
- Figure style: a style "Default, as in a new graph", which brings back the look set in Preferences > 2D Plots.
- Fixes: A figure style painted error bars in a colour of their own; they take the colour of their curve now.
- New error bars start at the edge of the symbol and are not drawn over it ("Through Symbol" is off); in saved projects nothing changes.
- Export to gnuplot and pgfplots: bars, histograms, areas and error bars are exported as such, not as lines; curves of the right and top axes go to these axes; axes with dates, months, days and texts keep their labels. Curves that cannot be exported (pie charts, box plots, vectors, maps) are named in a message.
- Fixes: Formulas (muParser): cell(1, i+1) in the last row, or any empty cell read by its row, crashed the program; an empty cell counted as 0 and now gives an empty cell; a comment or an empty line before the formula, a semicolon after it, spaces before the name of a column and names with ";" or "#" are accepted.
- Fixes: Tables: Remove Rows and Insert Empty Rows with rows that are not side by side took wrong rows; opening a cell and pressing Enter rounded its number to the shown digits; the page "Type" turned names of months and days into empty cells, an empty number into a date; name and comment of a column are one step of Undo.
- Fixes: Matrices: a misprint in a cell put 0 there; Undo of removed rows and columns brings their sizes back; "Add Columns" counted the selected rows; a column that is resized no longer changes the selected ones when it is not one of them (tables too); column(), row(), setColumn() and setRow() in a script give an error outside of the matrix instead of a crash.
- Fixes: Projects of SciDAVis 2.8, 2.9 and older: bold titles, axis labels, legends and texts became the thinnest ones (the same with the fonts of an old scidavis.ini); the backup copy of a QtiPlot project (.qti~) crashed the program.
- Fixes: Projects: a function curve lost its line ends and its own dash pattern, and its formula grew by an empty line with each opening; a pie chart got a second frame; a pie chart made by a script with the short name of a column was lost. The windows of the folders that were not open stayed in memory after their project was closed. close() twice in a script crashed the program.
- Fixes: The title font of the preferences is used for a title that is added to a graph without one; graphs with several layers and all four axes had other ticks on the right than on the left.
- Fixes: The font dialog began with the first font of the list when the present one is not in it (the standard font of Windows dialogs is not); a change of the size alone replaced the font.
- Fixes: Main window: "Delete Fit Tables" crashed after a fit of several peaks; the Windows menu made a maximized window small; a minimized window was not maximized at the first try; windows that were hidden twice stayed marked as hidden; "Reopen last project" closed the program when the project could not be read.
- Fixes: Export to PDF: a name with a dot (run.1) got no ending; names with & in the lists of recent files are shown whole; the command line tells a missing file from one that must not be read.
- Fixes: The description of log() promised a decimal logarithm; it is and was the natural one, as in Python (log10 is the decimal one). The condition ()?():() is inserted without brackets around; one Undo in a formula field takes back one change; in the fit dialog a formula with "==" is not cut.
- Fixes: Main window: dropped files with a dot in the name (run.1.csv, photo.2026.png) were ignored; Cascade showed windows of other folders; the properties of the project were those of the open folder.
- Fixes: A project file without its end (a full disk, no power) or that is not a project could hang or crash the program; now its complete windows are opened, with a message. A project in a folder like "data.org" was taken for a file of Origin.
- Fixes: The largest value was missing in a histogram when it was a whole number.
- Fixes: Labels of axes: a text of a row appeared also between the rows, names of days and months could be one off, a formula with exp(y) gave zeros, a saved axis with dates and no beginning could crash the program.
- Fixes: Context menus: nothing appeared over a hidden curve; Properties in the menu of a window showed another window; the lists "Depends on" and "Depending Graphs" had wrong or empty entries (functions, matrices with "_" in the name, similar names); a pie has no empty menu Analyze.
- Fixes: The legend of a copied layer was selected without a sign of it: the right button gave its menu, Delete removed it. A note with text (.md) could be run as code by the keys and the menu of the program.
- Fixes: Layers: Alt+wheel did not change the width, the wheel took a layer beside the mouse; F10 and F12 in a graph without layers could crash the program; the cursor stayed changed when a graph was closed before the place of a new text was chosen.
- Fixes: The program crashed when a column became one of months or days, also when it was saved; an empty number became "December" or "Sunday".
- Fixes: Export of a table to TeX: %, &, _ and # are written so that TeX accepts them, ".tex" is not added twice, the program asks before it replaces a file.
- Fixes: Fit dialog: the program hung when a formula used a function of the user; limits and first guesses that are expressions (2*pi) or misprints were silently taken as 0; removing one function removed the parameters of others; a crash after a fit with too few points.
- Fixes: Duplicate window and copied layers: a histogram got random bins, the frame of a pie chart and the size of the layers were lost; a pasted text had a random angle; Paste with nothing copied added an empty text; a copied layer does not keep curves of a deleted table.
- Fixes: The margin of a graph with a border grew each time when the project was opened.
- Fixes: Renamed or removed tables and columns: legends and 3D plots of other tables with similar names ("T1", "T10") are left alone; a deleted matrix takes all its maps with it.
- Fixes: Templates: the fonts of a graph keep their size; a matrix template keeps coordinates, formula and number format; an empty or cut template file gives a message.
- Fixes: Find: the program crashed when nothing was found and the current folder had no folders in it; folders beside the current one are not searched.
- Fixes: Tables: "Clear" of cells that are not one rectangle also cleared cells between them; row numbers, random values and "Normalize" turned empty cells into zeros, "Normalize" wiped out a column without positive numbers; sorting puts empty cells at the end.
- Fixes: Copy and paste in tables and matrices: an empty first cell shifted the row, a text with spaces was split into columns, a line end after the last row added a row to a matrix; numbers are copied with all their digits.
- Fixes: 3D surface of a matrix: x and y were exchanged (a matrix that is not square was drawn wrong), the plot looked different after opening the project; matrices with coordinates that go down; the last row or column does not get lost.
- Fixes: Maps of a matrix (gray, colour, contours): the lowest row was drawn as the row above it, cells were shifted when the coordinates do not begin at a multiple of the step; contour lines: a level more after each change of the matrix.
- Fixes: Append project: maps and 3D surfaces use the matrices of the appended project; a 3D plot gets a name of its own.
- Fixes: Tables whose columns have different lengths: a row that a column does not have is empty, not a zero.
- Fixes: Export of graphs: the ending typed in the name chooses the format, a question before an existing file is overwritten, "Export all" uses the options of the dialog and writes 3D plots as SVG, no empty files are left; .ps is written like .eps.
- Fixes: Import ASCII: the "default" decimal separator is the one that the dialog shows; import of an image that cannot be read says so.
- Fixes: Plot wizard: columns with similar names of tables, curves in the order of the list, a message for a curve without Y or Z.
- Fixes: Error bars dialog: percentage with a decimal comma, positive errors for negative values, standard deviation of the filled cells only.
- Fixes: Line profile of an image: pixels outside of the image are not averaged; a message if no image is selected.
- Fixes: Fits: "Scale Errors with sqrt(Chi^2/doF)" for data without Y errors multiplied the errors of the parameters by that factor twice. The tables of parameters and covariances now have the scaled errors too, when scaling is on.
- Fixes: Fits of Lorentz peaks with the Nelder-Mead Simplex returned the start values with Chi^2 = 0 and R^2 = 1.
- Fixes: Fits with Y errors: when the data had empty cells, the errors were taken from wrong rows. A column of errors with an empty cell or a zero for a fitted point is refused.
- Fixes: Fits: a sigmoid over a wide range of x (thousands) could not be fitted; no curve was drawn when the start values were the exact answer already; errors() of a linear or polynomial fit kept the values of the first fit() after a second one.
- Fixes: Correlation and autocorrelation: for large lags the end of the data was mixed with their beginning, depending on the number of rows.
- Fixes: Convolution and deconvolution added rows to the table, up to a power of two, with numbers that do not belong to the result.
- Fixes: Column and row statistics were saved as a plain table: after the project was opened they did not follow the data any more. They do now; projects saved before keep the plain table.
- Fixes: With statistics open, Undo changed them instead of the table, and Redo was lost.
- Fixes: After a column was removed or moved the statistics lost the line of another column or did not follow the data; a column that was emptied kept its old numbers. Undo of a removed column brings its line back. One value has an empty standard deviation, not "nan".
- Fixes: File > Append Project: a graph took the data of the open table when its own table was renamed because the name was in use.
- Fixes: A project was called corrupted when the table with the names on an axis of a graph had been deleted.
- Fixes: FFT smoothing kept frequencies up to twice the limit, 1 / (points * step), since 3.5.0, so it smoothed less than it had to. It works as in 3.4 again.
- Fixes: `app.windows()` in scripts listed hidden windows twice.
- Fixes: The console was shown as a tab and another folder was chosen in the explorer: its line disappeared, and closing the tab could crash the program.
- Fixes: A column formula in Python was compiled again for every row: 100000 rows took 16 s.
- Fixes: After another folder was chosen in the explorer the program took another window for the active one: double clicks and menus of the graph on the screen did nothing, and the wrong tab was marked.
- Fixes: Windows lost their tabs when the folder was changed. A tab could become a floating frame with another window under it, and the tab, the window on the screen and the marked line of the explorer could be three different ones.
- Fixes: Error bars were lost in the project file when their column was given without the name of its table (Graph > Add Error Bars with percent or standard deviation, scripts); the curves after them lost their colours.
- One click on a folder in the list of the explorer opens it. A double click on a window there shows the window and no longer its properties: they are in the menu of the right button.
- Fixes: After the menu of a folder in the list of the explorer (Properties and others) a click on this folder did not open it; after a rename was cancelled with Esc no folder could be opened. A renamed or deleted folder counts as a change of the project.
- Fixes: The screen blinked when a project was opened or a new one was started; the project that is open could be opened once more.
- PDF and SVG have only the points that are seen: a zoomed graph of a large table makes a small file.
- The data tools (statistical tests, LOWESS, baseline, digitizer) are a plugin too, `plugins/datatools`, in the same place of the menu; `import scidavisTools` works in scripts as before.
- The Python files are no longer next to the program: they are in `pylib` and `plugins`. The files left there by an older version are moved to `update/old-python` at the first start. The history, the settings and the error log of the console are in the folder `userdata/console` (the old files are moved there); updating or removing the plugin leaves them.
- Helper panel (project, variables, cheat sheet): it is a part of the IPython console now and goes with it into a window, a tab or the bottom panel; the narrow button beside the console folds it, as at a table. Its width and state are kept, its tabs are at the top. The button of the toolbar and the line of the View menu that switched the panel now open and close the console itself.
- Fixes: The helper panel lost its place at every start and could not be opened after another project was opened. The console, too, comes back where it was.
- Fixes: When the project file could not be written (a full disk, a read-only file) the project counted as saved, and the program could close without it. It stays "not saved" now, and the old file is put back. Saving a compressed project (.sciprj.gz) closed the whole program at such an error, and it did not work in a folder with letters outside of the code page of the system.
- Fixes: The program stayed open after "Save changes?" - "Yes" for a project that had no file yet, although the project was saved.
- Fixes: A project opened from the start page left the old window under the new one: the close button seemed to close only the IPython console, or nothing. The old window is closed now, as with File > Open; so is an unused window when a project is dropped on it.
- Fixes: The first command after a restart of another Python of the console could wait for ever at `table()` or `input()`.
- Fixes: Every project opened with the IPython console left 10 MB of memory and two threads behind.
- Fixes: The close button did nothing while a command ran in the built-in Python of the console. The command is interrupted now, and the program closes as usual.
- Fixes: After a change of the language the helper panel and the lines written by the console stayed in the old one.
- Notes: a note can run in the Python of the IPython console, with its packages and variables (the button in the bar of the note; saved with the project). The output comes back as `#>` lines, the program does not wait, "Stop" interrupts. The built-in Python stays the default.
- Python of the console: the open dialog notices a project saved or opened meanwhile and an environment made next to it.
- Rare crash when a window of the program was closed (for example the old one after opening another project). Fixed.
- With the IPython console created, opening another project left a part of the Python tools with the closed window ("no tables"), and a kernel in another Python without `table()`, `newTable()` and `plot()`. Fixed; the kernel of the closed window ends too.
- Translations of the Python parts (console, helper panel, data tools, plugins) are in files of their own: `pylib/lang/<language>.json` and `lang/<language>.json` of a plugin. A new language needs no change of the code.
- Fixes: A project that was opened, saved and opened again showed "Invalid creation time" for its tables, and the time of their creation was lost.
- Tables: every other row is shaded.
- Symbolic regression: numbers chosen by the search count as fitted constants in AICc, BIC and MDL (the rank of the Jacobian); the bank of textbook forms can be switched off (seed_bank="none").
- Symbolic regression: PySR as an optional search engine. It runs in its own Python, a virtual environment `.venv` next to the project file (or a chosen folder), and sees only the packages of that environment; its formulas are refitted and scored by SciDAVis. Only y = f(x) from a table, with errors or a covariance matrix.
- Figure style: more ready styles (two columns of a journal, minimal, graph paper, slides on a dark background) and your own ones: change font, sizes, colours, grid, frame and background, or take them from the active graph, and save. Your styles are files in `graph-styles` next to the program; they can be exported and imported.
- Fit workbench: a Python function `def f(x, a, b=2)` as the model, for what a formula cannot say: differential equations, integrals, conditions. It runs only on "Apply the function" or "Fit"; a slow fit can be stopped.
- Scripts: Layer has setAxesColor(), axisColor(), axisFont(), axisTitleFont(), axesLinewidth(), setAxesLinewidth(), frameWidth(), canvasColor(), backgroundColor().
- Export: a graph window whose layers have the same background is exported without a white border.
- Fixes: Error propagation lost unit prefixes: U [V] / I [mA] was labelled as ohms. The written unit is kept (V mA^-1); adding values with different prefixes, and functions of values in deg, % or mV/V, are refused.
- Fixes: The program could crash when a graph, a layer, a curve or its table was deleted while "Plot details", "Add/remove curve", "Add function" or another dialog of that graph was open. The dialogs close with their graph, and "Plot details" takes the removed curves out of its list.
- Fixes: A script could crash the program when it created a table while no window was open in the work area.

=== Release 3.6.0 - 2026-12-24 ===
- Plugins: Plugins are folders `plugins/<id>/` with a `plugin.json` and Python code; SciDAVis is not rebuilt for them. Scripting > Plugins > Manage plugins: switch on/off, install from a zip, remove. A plugin (also its DLL) is built and packed on its own with `plugins/build-plugin.sh`; see `plugins/README.md`.
- Plugins: Symbolic regression is now a plugin. New plugins in the Analysis menu:
  - Fit workbench: several data sets with shared parameters, residuals, confidence and prediction bands, LaTeX table.
  - Error propagation: a column from a formula with its error (derivatives or Monte Carlo) and a check of the units given as `[unit]` in the column comments.
  - Peak fitting: Gauss, Lorentz, pseudo-Voigt with a baseline; peaks are added and removed by mouse.
  - Batch fit of files: one function for many text files, the parameters in one table.
  - Figure style and panel labels: fonts and lines for print, axis titles with the units of the columns, labels (a), (b), (c).
- Find a command (Ctrl+Shift+P): search over all menus in a box at the top of the window, the last used commands first; it can be switched off in Preferences.
- Start page with recent projects, import and examples; it can be switched off.
- Graph properties panel (View menu): curve, symbols, axes and titles, applied at once.
- Jupyter notebooks (.ipynb) open as a note with `# %%` cells (File > Open, drop, import in a note) and a note is exported as a notebook; results are not shown, but stay in a notebook that is saved over for the cells that did not change.
- Find and replace in notes and scripts (Ctrl+F, Ctrl+H, F3).
- Statistics of the selected cells in the status bar.
- Text files dropped on the window: preview with the guessed separator, decimal sign and header.
- Tables remember the file they were imported from; Table > Reload from the source file reads it again and recalculates the formulas.
- Record steps to a journal (Scripting menu): imports, formulas, renames, reloads and fits as Python code that repeats them.
- Fixes: The previews of LOWESS and baseline correction were empty without matplotlib, which the portable package does not have.
- Fixes: Line numbers in notes and scripts were cut at the left edge: the margin now grows with the number of lines and with the zoom. The "has been run" mark of a line goes away when the line is edited.
- Fixes: The grid of a matrix made in the dark theme and the grey hint texts of input fields are visible in the dark theme.
- Message boxes have the layout of Windows: a 32-pixel icon, text aligned on the left, buttons on a strip below.
- Fixes: Icons in a selected row of the project explorer are drawn in the colour of the selected text.
- Fixes: A Python error in a button or a timer of a script or a plugin closed the program at once, without saving; now the error is shown and the program goes on.
- Fixes: The hourglass cursor stayed over the formula error box.

=== Release 3.5.1 - 2026-12-23 ===
- Fits: the error of the time constant t in exponential fits (one, two and three exponentials, growth) was the error of the rate 1/t; now t gets its own error (linear error propagation), also in the Results Log, the parameter table and the covariance matrix. The Lorentz fit's area and centre errors were wrong too (wrong derivative, area not scaled); fixed. The errors of a second fit() no longer repeat the first fit's.
- Tables with underscores in their names (rc_discharge) are found by fits, plots and the project loader: the table is matched by its real name, not by the text before the first "_".
- Exponential decay dialog: the initial time is the first data point and the offset is the smallest y, without the margin for the symbols. Integration, interpolation and polynomial fit limits use the same exact data range.
- Scripts: setYErrorSource() and setAlgorithm() accept the plain numbers (0-3, 0-2) besides Fit.ErrorSource / Fit.Algorithm; a wrong number raises ValueError.
- QT_QPA_PLATFORM=offscreen works (the platform plugin is in the portable package): scripts run without a window.
- Translation: Ukrainian and Russian for strings that were in English (Existing column, Show/Hide comments, Vectors XYXY, function descriptions in the wizard); Qt's own strings (file dialog, OK/Cancel) are translated in 13 languages.
- Data tools menu: Symbolic regression (physics-informed), experimental; with its own scripts in symreg/.
- New test tests/py/test_fit_errors.py (errors against an independent numerical Jacobian).

=== Release 3.5.0 - 2026-12-23 ===
- The program now runs on Qt 6.12 and Qwt 6.3 (Qt 5 is out of support); Python scripting on PyQt6. The Qt 5 line (3.4.x) stays on the branch `qt5`.
- Notes and scripts are edited in QScintilla: line numbers, folding, invisible characters, several cursors, Alt+Up/Down moves lines, comment/indent commands, cells with markers, context menu by note kind, Run buttons; new .py / .md notes (New Aspect menu); script editor font in Settings.
- New SVG icon set (sharp at any size, follows the light/dark theme); the program's own theme decides light/dark; plots stay light in the dark theme.
- Table column header like Origin (coloured role tag, comment line); window tabs can be put above the windows; Help menu; Unicode (Cyrillic) names.
- Graphs: graph-paper default look, bigger symbols, curve styles keep their numbers in files, export button with a format menu, pgfplots export without width/height.
- Fixes: crash on theme change, random crash with the IPython thread (GIL), plot-type buttons did nothing, endless loop in tab close buttons.
- All 167 script checks pass on the Qt 6 build.

=== Release 3.4.0 - 2026-12-23 ===
- IPython console: nothing typed is lost any more. Every command goes to `ipython-history.py` next to the
  program (Up/Down also reach earlier sessions) and, when the project is saved, into the note
  "IPython_session" (cells `# %%`, shown in the explorer, saved with the project, runs as a script).
  Closing the project with unsaved console commands asks whether to keep them in the note;
  Scripting > IPython Console > Save the console commands to a note does it by hand.
- IPython console, fixes from the review: a damaged or non-UTF-8 history file (or one with a BOM) no longer
  stops the console; with two projects open the commands go to the project they were typed for; saving does
  not switch to the new note; a table/graph called IPython_session is left alone (the note gets the next
  free name); a renamed session note is still found; a `# %%` line inside a command no longer splits it,
  `%`/`!` lines inside long strings are not commented; the console uses the colours and a 10 pt font of the
  theme, has a context-menu entry "Save the commands to the note", the close question has the buttons
  "Keep in the note" / "Do not keep" / Cancel.
- Matrix > Invert on a singular matrix says so and leaves the matrix as it was (it was silently filled with garbage).
- Table > Export ASCII writes numbers with all their digits (it cut them to the 6 shown in the cell).
- Look: the 3D-surface and matrix-plot tool bars are shown only when they can be used; disabled tool buttons
  on the dark theme are subtle; the column description box follows the theme; Axes and Grid dialog: buttons in
  the order OK, Cancel, Apply, title "Axes and Grid"; View > "Scripting Console"; the side panel is switched
  in the View menu only; wider project tree in the explorer; long window names are cut in the middle in tabs;
  more room around the text of notes.
- Explorer: notes have their own icon and type by name: Python script (P), Markdown (M), IPython session (I), plain note.
- Notes: a Run / Run all / To IPython bar over the text; blank lines at the end of a note are kept.
- Dark theme: tool bar icons are drawn light (no more light "chips"); other icons are brought to one size.
- New graphs: axes are named after the plotted columns (placeholders if the columns have default names), no "Title" placeholder by default.
- Fit wizard: buttons of equal width, Fit and Close on the right.
- Scripts run with -x: calculation errors (singular matrix, fit without data) go to stderr instead of a modal box.
- Tests: test_ipython_conflict.py, more checks in test_ipython_session.py / test_ipython_program.py,
  tables (export digits) and matrix (singular).

=== Release 3.3.3 - 2026-12-23 ===
- Tables: an empty cell is shown empty (no dash, no red letters), as in Origin.
- Tables: a click or drag on a column header selects columns; a column is moved with Alt+drag.
- Formula tab (tables and matrices): the function and column lists are typed with a search instead of a
  drop-down as tall as the screen.
- Project explorer: one click on a window shows it (windows as tabs); F2 / Rename Project on the project
  root saves the project under a new name.
- Windows menu: "Windows as tabs" and "Equal-width tabs" moved to Preferences > General; the menu only
  arranges and lists windows.
- The executable now has the new icon (the resource file was not rebuilt after the icon changed).
- Helper panel: the empty description line under the cheat sheet no longer takes the space.
- Russian/Ukrainian: Table > Dimensions is "Table size" (it was read as a window size).
- Tests for tables, formulas, matrices, fits, analysis and projects, a real-click GUI test, a crash
  report test (tests/); Savitzky-Golay smoothing is exact at the edges.

=== Release 3.3.2 - 2026-12-23 ===
- Updater: the release notes in the update dialog are shown as tidy text; the update script waits for
  helper processes, retries locked files longer and logs the files it could not replace
  (update/update.log).
- Crash reports: after a crash the program writes crash/crash-<date>.txt (a backtrace) and a minidump
  next to the exe; at the next start a dialog offers to report it on GitHub, open the folder or close.
  tools/resolve-crash.py turns the addresses into function names. Switch off with CrashReports=false in
  the [General] group of scidavis.ini.
- Savitzky-Golay smoothing: the first and last points are no longer padded with zeros; the polynomial
  fitted to the edge window is used, so constants and polynomials up to the chosen order stay exact.
- Project explorer in tabbed mode: no Minimize / Maximize / Resize in the context menu, and a double
  click no longer toggles the window size.
- Icons: new application icon (the project logo), an icon for File > Export table.
- Tests: script tests (tables, formulas, matrices, fits, analysis, projects), a real-click GUI test and
  a crash report test in tests/.

=== Release 3.3.1 - 2026-12-23 ===
Replaces 3.3: in 3.3 the plot buttons and menus did nothing in the default tabbed-windows mode.

- Fixed: with "Windows as tabs" (the default) commands that work on the current window did nothing
  after a click in a toolbar or menu: no graph was drawn by Graph > Line / Points / ..., Del did not
  clear the selected data, and about 250 more commands (copy, paste, fit, ...) were affected.
- Tabs: double click on a tab, or right click > Rename Window / Hide Window / Close Window.
- Window > Window Geometry is disabled while windows are tabs (it had no effect).
- An icon for File > Export Graph.

=== Release 3.3 - 2026-12-23 ===
Fixes found while recording the tutorial videos.

- Fixed a crash: Matrix.recalculate() called from a script with nothing selected now calculates the
  whole matrix.
- Notes in muParser now show the value of an executed line (Execute, Ctrl+J), as Python notes do.
- Table formulas: the label of the Formula tab shows the scripting language, for example
  "Formula (muParser):" or "Formula (Python):".
- Fit Wizard: choosing a function in the list now selects it for the fit (the "Fit using built-in
  function" box is ticked automatically); before, the fit silently used the default function.
- quick(): a table name with an underscore produced an empty graph; fixed.

=== Release 3.2 - 2026-12-22 ===
New data tools, written in Python (numpy / scipy), in the Analysis menu of tables and graphs. They
are also available as functions for scripts and the IPython console (import scidavisTools).

- Digitize image: read the data points of a graph from a picture (a file or the clipboard). Mark two
  points on each axis and type their values (linear or logarithmic axes), then click the points or
  trace a curve by its colour. The points go into a new table and, if you wish, into a graph.
- Statistical tests: one-sample, two-sample (also Welch) and paired t-tests, Mann-Whitney,
  Wilcoxon signed-rank, one-way ANOVA, Kruskal-Wallis, Shapiro-Wilk, chi-square (independence and
  goodness of fit), with the result in the window and, if you wish, in a note.
- LOWESS smoothing (robust local regression) and baseline correction (asymmetric least squares,
  iterative polynomial, straight line), both with a live preview; the results are added to the
  table as new columns.
- Project explorer: the new column "Changed" marks the windows changed since the project was saved.
- examples/nonlinear_fit.py (also in the zip): nonlinear regression with scipy in the IPython
  console, with parameter errors, R^2 and the fitted curve in a graph.
- Fixed the cheat sheet: newTable(name, columns, rows) and saving a project (rootFolder().save()).
- The fit dialog already remembers the user-defined functions (the Save button).

=== Release 3.1 - 2026-12-22 ===
Side panel and fixes after 3.0.

- Scripts > IPython Console > Side panel: a panel on the right with three tabs. Project lists the
  tables (with their columns), matrices, graphs and notes; Variables shows what the console has
  defined (name, type, size); Cheat sheet has the commands for tables, graphs, fits, matrices and
  export, with a filter. A double click inserts the code into the console input line. The texts
  follow the language of the program (English, Russian, Ukrainian).
- Help > Search for Updates follows redirects (the repository was moved) and shows the release
  notes as plain text instead of Markdown marks.
- Licences: the zip now contains both GPL texts, licenses/PACKAGES.md (every bundled library with
  version and licence), the licence texts of the libraries and a source offer.
- Cheat sheet: the plot styles are 0 line, 1 symbols, 2 line and symbols.

=== Release 3.0 - 2026-12-22 ===
Based on SciDAVis 2.8. Same license and same project file format.

Windows build and distribution
- Built with MSYS2 UCRT64 (build.cmd, dist.sh); the result is a portable folder dist/ with the
  program, Qt, the translations and the manual. Settings are kept in scidavis.ini next to the
  program, nothing is written to AppData or the registry.
- Optional bundled Python 3.14 (PyQt5, numpy, scipy, IPython and qtconsole; matplotlib with
  WITH_MATPLOTLIB=1). Without the dist/python folder the program works without Python scripting.
- Help > Search for Updates: looks at the latest GitHub release when you choose it (nothing is
  checked or sent by itself), downloads the portable zip, replaces the program files after the
  program has quit (scidavis.ini is kept) and starts it again.
- All links in the Help menu, in the issue templates and in the About box point to this
  repository.
- The About box is rewritten (version 3, who continues the project, licence, links that can be clicked,
  components used); README-portable.txt and THIRD-PARTY-NOTICES.md (licences of everything bundled)
  are part of the zip.

Interface
- HiDPI scaling; light and dark theme (Preferences), also for tables, menus, tool tips and tab
  close buttons; plots stay light in the dark theme.
- Windows as tabs along the bottom edge (Windows > Windows as tabs), optionally with fixed-width
  tabs and a close button; tab titles show file names; the main window title shows the project
  and its folder. In tab mode every window fills the whole area (windows no longer turn into
  floating frames after create, folder switch or script), a window hidden with Windows > Hide
  Window loses its tab and gets it back when shown again, and Cascade and Tile are disabled
  because they have no meaning for tabs.
- Hidden windows are shown dimmed and in italics in the project explorer.
- File > Recent Projects with "Reopen last project at startup" and "Clear list"; File > Recent
  Data Files.
- Drag and drop of data and project files onto the window.
- Grid: defaults in Preferences > 2D Plots > Grid (major and minor lines per axis, colour, line
  type, width) and a Grid tab in Plot Details, optionally for all layers. A new Axes tab in Plot
  Details (range, tick types, colours, tick lengths, line width). OK and Apply close the dialog
  correctly on the Grid and Axes tabs.

Plots
- New defaults: Okabe-Ito colours, thicker lines, better fonts and ticks, grid.
- LaTeX formulas ($...$) in titles, axis labels and legends (MicroTeX).
- Export as a gnuplot script (and open in gnuplot; the path is set in Preferences) and as
  pgfplots / LaTeX.
- Image export with figure-size presets for journals (width in mm); Python: Graph.exportFigure.

Data
- Text import: UTF-8 with or without BOM (falls back to the system code page), lines starting
  with #, % or // are comments, column names are taken from a "# x y" header comment; menu
  entries renamed to text/CSV.
- Decimal numbers are read with the dot first; the dot is the default decimal separator.
- Fixed an unbalanced QSettings group in ColumnPrivate.

Scripting
- Scripting Console: input line, history, persistent namespace, print output, the built-in
  round() is kept.
- Python helpers for tables: t.col(), t.setCol(), t.array(), t.setArray(), t.names(),
  t.setNames(), all without deprecated calls; quick(x, y) plots arrays in one call.
- IPython console (Scripts > IPython console) as a separate window, a tab or a panel at the
  bottom; the mode is remembered; the console keeps the focus after each command; the in-process
  kernel is synchronous, so printed output, tracebacks and results are never lost.
- Notes: cells separated by "# %%" run with Shift+Enter (and move on), Alt+Enter (stay) or are
  sent to the IPython console with Ctrl+Alt+Enter; the output is written as "#>" comment lines
  under the cell and replaced on the next run.
- Syntax highlighting in the script editor.
- Python API: MDIWindow.hideWindow().
- matplotlib (optional): run %matplotlib qt once in the IPython console to get interactive figure
  windows.

Documentation
- The handbook is built from doc/*.tex into one HTML page (doc/build-manual.py, run by dist.sh) and
  is opened by Help > Manual.
- New: "Interactive work" (console, cells, IPython), "Moving data between tables and numpy" and a
  tutorial "From a table to a figure in IPython" with tested examples; the wrong export method
  names in the scripting chapter are corrected.

Translations
- Full Ukrainian translation (new). Russian translation brought up to date. Strings added in
  this release are translated into both.

=== Release 2.1 ===
- Qt4 support was dropped

=== Release 1.26 ===
- Added simplified and traditional Chinese translations, courtesy of Anbang Li and Wen Li
- Updated Czech translation from Pavel Fric
- some bugs were fixed

=== Release 1.25 ===
- added support for Qt 5.x;
- liborigin updated;
- some bugs were fixed;
- color picker for symbol edge and fill colors was enhanced
- Color settings are saved as hex values in .sciprj files

=== Release 1.23 - 2018-06-04 ===
- Bug fix release;
- added Python 3 support
- dropped Qt3 support
- Russian translation updated
- Origin import support updated

# The events below are more for historical reference than for recording changes in SciDAVis

# Changelog between versions 1.D1 and 1.22

=== Release 1.22 - 2017-10-22 ===
- Bug fix release;
- add calculation and display of curve integral

=== Release 1.21 - 2017-08-08 ===
- Bug fix release

=== Release 1.18 - 2017-06-21 ===
- Bug fix release

=== Release 1.17 - 2017-05-31 ===
- Bug fix release

=== Release 1.14 - 2016-07-28 ===
- Bug fix release;
- new numbering format

=== Release 1.D13 - 2016-06-05 ===
- Bug fix release

=== Release 1.D9 - 2015-11-24 ===
- Bug fix release

=== Release 1.D8 - 2014-07-23 ===
- Bug fix release

=== Release 1.D5 - 2014-02-15 ===
- Bug fix release

=== Release 1.D4 - 2014-01-25 ===
- Bug fix release

=== Release 1.D1 - 2013-12-27 ===
- Bug fix release;
- New project leader;
- new numbering format;
- version bump

# Changelog before SciDAVis 1.D1

=== Release 0.2.4, 2010-03-12 ===
Most important changes (since 0.2.3)
- Some parts of the Python API have been marked as deprecated and generate warnings when used. This
  may be a bit unusual for a bugfix release; on the other hand, they won't be removed any time soon
  and inserting the deprecation warnings now will give everyone as much time as possible for getting
  accustomed to the API we're moving towards.
  Most prominently,
    Table.cell(column,row) and
	 Table.setCell(column,row,value)
  are deprecated in favour of
    Table.column(column - 1).valueAt(row - 1) and
    Table.column(column - 1).setValueAt(row - 1, value)
  (note that the column/row INDICES DIFFER BY ONE!); the same goes for
    Table.text(c,r) -> Table.column(c - 1).textAt(r - 1) and
    Table.setText(c,r,text) -> Table.column(c - 1).setTextAt(r - 1,text).
  This serves multiple purposes. It simplifies the interfaces by grouping all functionality specific
  to a certain column in the Column class; it allows column objects to be stored and passed around;
  and it moves from the unconventional 1-based indexing to the more conventional 0-based indexing.
  Future additions to the API will increasingly make use of the columns-as-objects paradigm.
- lots of bugfixes, again including crashes
- fixed compatibility issues with Qt 4.6 and SIP 4.9
- performance improvements
- substantially improved support for plots involving date/time data
- added two Czech translations: a default one by Pavel Fric (feedback requested via
  http://fripohled.blogspot.com) and an alternative one by Jan Helebrant
- updated Spanish translation, thanks to Mauricio Troviano; Brazilian Portuguese translation, thanks
  to Fellyp do Nascimento; and German translation
- fixed and extended many parts of the API for Python scripts, including the new methods
    Layer.pickPoint()
	 MDIWindow.clone()
	 Folder.save(filename)
	 newGraph(string)
	 Layer.printDialog()
	 Graph.printDialog()
	 Layer.setRightTitle(string)
	 Layer.setTopTitle(string)
	 Layer.grid() # => returns an instance of the new class Grid
	 Layer.insertFunctionCurve(formula,from=0,to=1,points=100,title="")
	 Layer.insertPolarCurve(radial_formula,angular_formula,from=0,to=2*pi,parameter="t",points=100,title="")
	 Layer.insertParametricCurve(x_formal,y_formula,from=0,to=1,parameter="t",points=100,title="")
	 Matrix.recalculate()
  the constants QwtPlot.yLeft, QwtPlot.yRight, QwtPlot.xBottom, QwtPlot.xTop for specifying axes
  and the Grid class
- multiple graphs can have active tools simultaneously
- based on user feedback, the default behaviour when importing ASCII files has been changed to
  interpret the data as numeric (only applies to fresh installations of SciDAVis)
- automatic resizing of table rows for multi-line cells intentionally dropped, because this seems
to be rarely needed and has a huge impact on performance for large tables

=== Release 0.2.3, 2009-07-05 ===
Most important changes (since 0.2.2)
- fixed many more bugs, including various crashes
- performance improvements
- improved pasting of cells from OpenOffice.org Calc and KSpread into tables
- Brazilian Portuguese and German translations improved
- Some build system fixes for building on MacOS X Tiger and detecting lupdate-qt4/lupdate
- now also compatible with Qwt 5.2.0
- main window remembers size from the last session instead of always displaying maximized
- added the following methods to the Python interface:
    MDIWindow.name()
	 MDIWindow.setName(string)
	 Note.text()
	 Note.setText(string)
	 Note.executeAll()
	 Note.setAutoexec(bool)
	 Note.exportASCII(filename)
	 Note.importASCII(filename)

=== Release 0.2.2, 2009-04-19 ===
Most important changes (since 0.2.1)
- added Brazilian Portuguese translation by Fellype do Nascimento
- fixed opening of legacy files with non-numeric data
- fixed various crashes
- fixed importing of numeric data as new rows or overwriting the current table
- fixed various issues with invalid/empty cells
- implemented a more sophisticated file-saving protocol, which is supposed to
  protect against data loss in the event of a system crash shortly after saving
  the file; see
  http://bugs.launchpad.net/ubuntu/+source/linux/+bug/317781/comments/54
- performance improvements
- Python function Table.importASCII() reimplemented, which was missing in
  SciDAVis 0.2.0 and 0.2.1.

=== Release 0.2.1, 2009-03-09 ===
Most important changes (since 0.2.0)
- fixed saving of project files with function/fit curves
- fixed opening of backup copy on discovery of a corrupt project file
- Spanish translation update by Mauricio Troviano
- fixed several regressions introduced by the table/matrix rewrites in 0.2.0
- added per mille and per ten thousand signs to SymbolDialog
- compatibility problems between SIP versions triggers a warning instead of a
  crash (happens sometimes when SIP version at runtime differs from the one
  used at compile time)

=== Release 0.2.0, 2009-02-14 ===
Most important changes (since 0.1.4)
- multi-level undo/redo for all operations on
  tables and matrices
- many operations on tables and matrices now support
  non-contiguous selections
- the important options/controls for matrices
  and tables are now integrated in a sidebar
  of control tabs which make working with
  column or matrix based data much more
  convenient (almost no more opening and closing of
  dialogs necessary)
- tables now support different formulas
  for each cell
- numeric values are now stored independent of
  their textual representation, i.e., you don't
  lose data when hiding decimal digits
- formula edit mode: tables feature a new
  mode which allows the user to individually edit
  the formula for each cell 
- invalid cells: tables now mark cells without
  input as invalid rather than treating them
  as 0; these cells are ignored in plots
- date/time values are now internally stored
  as QDateTime objects which opens up many
  new possibilities of date/time manipulation 
  using PyQt/Python scripting
- many bug fixes

=== Release 0.1.4, 2009-02-08 ===
Most important changes (since 0.1.3)

- Weighted linear and polynomial fits required actual weights
 (1/sigma^2) to be specified in place of standard errors, while all others
 (as well as error bar plots) needed the standard errors themselves.
 Solution:  Switched everything to using standard errors, eliminating the term
				"weighting" from the GUI and most of the source code.
 Rationale: Avoid confusion for users, especially given the previous
				inconsistent treatment of the matter. Avoid confusion for
				devs. Arbitrary weights don't work naturally with non-linear fits;
				and they almost certainly lead to nonsensical error estimates of
				results (unless you _really_ know what you're doing, in which case
				you can simply specify 1/sqrt(weight) as standard error).

- Fixed estimation of parameter errors in case of non-linear fitting with
  unknown Y errors.

- Fixed computation of R^2 in case of known Y errors.

- Fixed handling of parameters in fit curve formulas as well as constant
  fit parameters; both of which used naive string-substitution; i.e. if
  you used parameter names which appeared elsewhere as substrings of other
  parameter names or functions, you'd get weird errors. Unfortunately, the fix
  makes non-linear fitting with user-supplied formulas a bit slower; hopefully,
  we'll come up with a Really Good Solution(tm) for one of the next major
  releases.

- Fixed problem with FFT filters which could lead to incorrect results:
  Cutoffs could fall between real and imaginary part of a Fourier component,
  producing a reduced amplitude and bogus phase at this point.

- Fixed crash when creating bargraph with errorbars.

- New Russian translation by f0ma.

- Ported the hack that prevents axes gaps in graph vector exports
  (eps, pdf, svg) from QtiPlot.

- Numerous small tweaks and bug fixes.

=== Release 0.2.0-beta1, 2008-08-10 ===
Most important changes (since 0.1.3)
- multi-level undo/redo for all operations on
  tables and matrices
- many operations on tables and matrices now support
  non-contiguous selections
- the important options/controls for matrices
  and tables are now integrated in a sidebar
  of control tabs which make working with
  column or matrix based data much more
  convenient (almost no more opening and closing of
  dialogs necessary)
- tables now support different formulas
  for each cell
- numeric values are now stored independent of
  their textual representation, i.e., you don't
  lose data when hiding decimal digits
- date/time values are now internally stored
  as QDateTime objects which opens up many
  new possibilities of date/time manipulation 
  using PyQt/Python scripting

Known issues (to be fixed until 0.2.0 stable):
- the Python bindings for the new table
  features are not finished yet
- there is currently no way to display which
  formula has been assigned to which cell
  in a table
- the date/time column functionality has
  not been completely integrated and may
  lead to empty plots in many cases

=== Release 0.1.3, 2008-04-19 ===
Most important changes (since 0.1.2)
- page orientation for PDF/EPS export can now be chosen manually
- executing script code now gives a visual feedback
- new Windows installer
- many improvements to make compilation and Linux packaging easier
- fixed graph duplication
- fixed unnecessary graph rescaling
- several other bugs fixed

=== Release 0.1.2, 2008-02-03 ===
Most important changes (since 0.1.1)
- fixed crash when changing the type of a curve
- fixed crash when plotting an empty table
- fixed the fit wizard which did not accept function definition
- fixed pasting into tables
- fixed some other minor issues

=== Release 0.1.1, 2007-12-21 ===
Most important changes (since 0.1.0)
- several bugs fixed

=== Release 0.1.0, 2007-08-05 ===
Most important changes (since QtiPlot 0.9-rc2):
- improved handling of custom decimal separators
- many improvements/additions to Python scripting
- improved user interface: restructured menus and tool bars, several restructured dialogs
- script window removed since notes offer the same capabilities
- more stable project loading/saving
- easier ASCII import/export, improved appending of projects and Origin graphs
- lots of small improvements and bug fixes
- export to eps and pdf without large white borders
