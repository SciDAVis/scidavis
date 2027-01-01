"""Commands of the main window: open dialog, recent data, command line, showing and hiding of the windows of a folder,
history, titles of the axes, exports, defaults, tools, fit tables; the rest of the preferences."""
import os, shutil, sys, tempfile
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from context_menu import *
from PyQt6 import QtGui

TMP = tempfile.mkdtemp(prefix="scidavis-cmd-").replace("\\", "/")
path = lambda *p: "/".join((TMP,) + p)
flag = lambda x: QtCore.Q_ARG(bool, x)


def tests():
    t = table("Data", [1, 2, 3, 4], [1, 4, 9, 16])
    g = M.plot(t, ("2",), 2); g.show()
    layer = g.activeLayer()
    n = M.newNote("Words"); n.setText("some text")
    m = matrix("Mat", [[1, 2], [3, 5]])
    call("modifiedProject")
    root = M.rootFolder()
    names = lambda ws: sorted(w.name() for w in ws)

    def bar(title):
        return [x for x in M.app.findChildren(W.QMenu) if plain(x.title()) == title][0]

    def item(menu_, text):
        found = [a for a in menu_.actions() if text in plain(a.text())]
        if not found:
            raise AssertionError((text, [a.text() for a in menu_.actions()]))
        return found[0]

    def tabs(on):
        call("applyTabbedWindows", flag(on))
        Q.qWait(20)

    @case
    def open_dialog():
        f = path("part.sciprj")
        root.save(f)
        before = names(M.app.windows())
        drive(lambda: call("open"), lambda d: d.reject())
        check("open: Cancel", names(M.app.windows()) == before)

        def as_folder(d):
            combo(d, "New Folder").setCurrentIndex(1)
        new = new_windows(lambda: drive(lambda: call("open"), choose_files(f, options=as_folder)))
        check("open as a new folder", len(new) == len(before), names(new))
        M.app.setActiveFolder(root)
        bad = path("words.txt")
        open(bad, "w").write("no project")
        drive(lambda: call("open"), choose_files(bad, filter="All files (*)"))
        check("not a project: a message", len(boxes) == 1 and "words.txt" in boxes[0], boxes)
        check("the dialogs are deleted", not M.app.findChildren(W.QFileDialog), len(M.app.findChildren(W.QFileDialog)))

    @case
    def recent_data():
        f = path("a & b.csv")
        open(f, "w").write("1\t2\n3\t4\n")
        activate(t)

        def as_new(d):
            for c in d.findChildren(W.QComboBox):
                if c.findText("New Table") >= 0 or c.findText("New Tables") >= 0:
                    c.setCurrentIndex(max(c.findText("New Table"), c.findText("New Tables")))
        got = new_windows(lambda: drive(lambda: call("importASCII"), choose_files(f, options=as_new, filter="All files (*)")), "Table")
        check("import", len(got) == 1, got)
        first = cells(got[0])                                   # with the first line as names, or not
        r = bar("Recent Data Files")
        check("the file is in the list, with its &", r.actions()[0].text() == "&1 a && b.csv", [a.text() for a in r.actions()])
        got = new_windows(lambda: drive(r.actions()[0].trigger), "Table")
        check("once more from the list", len(got) == 1 and cells(got[0]) == first and first[1][-1] == "4", got and (cells(got[0]), first))
        os.remove(f)
        got = new_windows(lambda: drive(r.actions()[0].trigger), "Table")
        Q.qWait(20)
        check("the file is gone: a message, not in the list any more", len(boxes) == 1 and not got and all("a && b" not in a.text() for a in r.actions()), (boxes, [a.text() for a in r.actions()]))

    @case
    def command_line():
        run = lambda *a: drive(lambda: call("parseCommandLineArguments", QtCore.Q_ARG("QStringList", list(a))))
        for args, want in ((["-a", path("x.sciprj")], "-a"), (["--nothing"], "--nothing"), (["--lang=xx"], "xx"),
                           ([path("missing.sciprj")], "doesn't exist"), ([TMP], "is a directory")):
            run(*args)
            check("command line %s" % args[0].split("/")[-1][:14], want in " ".join(boxes), boxes)
        n0 = names(M.app.windows())
        run()
        run("--lang=en")
        check("a right language, nothing to open", not boxes and names(M.app.windows()) == n0, boxes)

    @case
    def folder_windows():
        tabs(False)
        M.app.setActiveFolder(root)
        call("addFolder")
        sub = root.folders()[-1]
        M.app.setActiveFolder(sub)
        inside = table("Inside", [1])
        M.app.setActiveFolder(root)
        Q.qWait(20)
        mine = lambda: [w.name() for w in (t, g, n, m) if not w.isHidden()]
        call("hideAllFolderWindows"); call("hideAllFolderWindows")
        check("hide all", not mine(), mine())
        call("showAllFolderWindows"); Q.qWait(20)
        check("show all, not those of the folder in it", len(mine()) == 4 and inside.isHidden(), (mine(), inside.isHidden()))

    @case
    def tree_menu():
        tree = [x for x in M.app.findChildren(W.QTreeWidget) if x.topLevelItemCount() and x.topLevelItem(0).text(0) == root.name()][0]
        M.app.setActiveFolder(root)
        inside = [w for w in M.app.windows() if w.name() == "Inside"][0]
        it = tree.topLevelItem(0)

        def policy(text):
            tree.setCurrentItem(it)
            menu(lambda: tree.customContextMenuRequested.emit(tree.visualItemRect(it).center()), "View Windows", text)
            Q.qWait(20)
        seen = menu(lambda: tree.customContextMenuRequested.emit(tree.visualItemRect(it).center()))
        check("menu of the project folder", "Show All Windows" in seen and "Hide All Windows" in seen, seen)
        policy("Windows in Active Folder  Subfolders")
        check("windows of the folders in it, too", not inside.isHidden() and not t.isHidden(), (inside.isHidden(), t.isHidden()))
        call("hideAllFolderWindows")
        check("hide all of them", inside.isHidden() and t.isHidden())
        call("showAllFolderWindows"); Q.qWait(20)
        check("and show", not inside.isHidden() and not t.isHidden())
        policy("None")
        check("no windows", all(w.isHidden() for w in (inside, t, g, n, m)))
        policy("Windows in Active Folder")
        check("windows of the open folder", inside.isHidden() and not t.isHidden() and not g.isHidden(), (inside.isHidden(), t.isHidden()))

    @case
    def windows_menu():
        tabs(False)
        for w in (t, n, m):
            w.showNormal()
        w = bar("Windows")
        now = lambda: M.app.findChild(W.QMdiArea).activeSubWindow()
        for x in (n, t):
            activate(x)
            w.aboutToShow.emit()
            other = t if x is n else n
            item(w, other.name()).trigger(); Q.qWait(20)
            check("the window %s from the menu" % other.name(), now() is other or now().name() == other.name(), now() and now().name())
        activate(m); m.showMinimized(); activate(t)
        w.aboutToShow.emit()
        item(w, m.name()).trigger(); Q.qWait(20)
        check("a minimized window is shown", not m.isMinimized() and now().name() == m.name())
        t.showMaximized(); Q.qWait(20)
        w.aboutToShow.emit()
        item(w, t.name()).trigger(); Q.qWait(20)
        check("a maximized window stays so", t.isMaximized())
        t.showNormal(); activate(t)

        def size(d):
            [c.setChecked(False) for c in d.findChildren(W.QCheckBox)]
            b = d.findChildren(W.QSpinBox)
            for x, v in zip(b, (30, 40, 555, 333)):
                x.setValue(v)
            [x for x in d.findChildren(W.QPushButton) if plain(x.text()).upper() == "OK"][0].click()
            if d.isVisible():
                d.reject()
        drive(lambda: call("resizeWindow"), size)
        got = t.geometry().getRect()
        check("window geometry", sorted(got) == [30, 40, 333, 555], got)
        call("minimizeWindow"); a = t.isMinimized()
        activate(t); call("maximizeWindow"); b = t.isMaximized()
        t.showNormal()
        check("minimize, maximize", a and b, (a, b))

    @case
    def history():
        activate(t)
        was = cells(t)
        t.setCell(1, 1, 50.0); t.setCell(1, 2, 60.0)

        def back(d):
            v = d.findChild(W.QUndoView)
            v.setCurrentIndex(v.model().index(v.stack().index() - 2, 0))
            return cells(t)
        got = drive(lambda: call("showHistory"), lambda d: (back(d), d.reject())[0])
        check("two steps back in the list", got[0] == was, got)
        check("Cancel takes it back", cells(t)[0][:2] == ["50", "60"], cells(t))
        drive(lambda: call("showHistory"), lambda d: (back(d), d.accept()))
        check("OK keeps it", cells(t) == was, cells(t))

    @case
    def undo_in_fields():
        activate(n)
        e = [c for c in n.findChildren(W.QWidget) if c.metaObject().className() == "CodeEdit"][0]
        was = n.text()
        e.setFocus()
        Q.keyClicks(e, "new")
        changed = n.text()
        call("undo"); back = n.text()
        call("redo")
        check("Undo and Redo in a note", (back, n.text()) == (was, changed) and was != changed, (was, changed, back, n.text()))
        call("undo")

    @case
    def axis_titles():
        activate(g)
        for k, (slot, axis) in enumerate((("showXAxisTitleDialog", 2), ("showYAxisTitleDialog", 0), ("showRightAxisTitleDialog", 1), ("showTopAxisTitleDialog", 3))):
            def work(d):
                d.findChildren(W.QTextEdit)[0].setPlainText("axis %d" % k)
                combo(d, "Left").setCurrentIndex(1)
                button(d, "OK").click()
            layer.enableAxis(axis) if hasattr(layer, "enableAxis") else None
            drive(lambda: call(slot), work)
            check(slot, layer.axisTitle(axis) == "axis %d" % k, layer.axisTitle(axis))
            got = drive(lambda: call(slot), lambda d: (d.findChildren(W.QTextEdit)[0].toPlainText(), combo(d, "Left").currentIndex(), d.reject())[:2])
            check(slot + ": opened again", got[0] == ("axis %d" % k, 1), got)
        drive(lambda: call("showTitleDialog"), lambda d: (d.findChildren(W.QTextEdit)[0].setPlainText("above"), button(d, "OK").click()))
        got = drive(lambda: call("showTitleDialog"), lambda d: (d.findChildren(W.QTextEdit)[0].toPlainText(), d.reject())[0])
        check("title of the graph", got == ["above"], got)

    @case
    def legend_default():
        def look(d):
            return combo(d, "Shadow").currentIndex(), d.findChildren(W.QSpinBox)[0].value()

        def fresh():
            p = M.plot(t, ("2",), 2); p.show(); activate(p)
            p.activeLayer().removeLegend()
            c = p.activeLayer().canvas()
            p.activeLayer().newLegend("words here").setOrigin(QtCore.QPoint(20, 20))
            Q.qWait(30)
            Q.mouseClick(c, BTN.LeftButton, MOD.NoModifier, QtCore.QPoint(30, 30))
            Q.qWait(20)
            got = drive(lambda: call("showTextDialog"), lambda d: (look(d), d.reject())[0])[0]
            return p, got
        p, was = fresh()

        def put(frame, opacity):
            def work(d):
                combo(d, "Shadow").setCurrentIndex(frame)
                d.findChildren(W.QSpinBox)[0].setValue(opacity)
                button(d, "Set As Default").click()
                d.reject()
            drive(lambda: call("showTextDialog"), work)
        new = (was[0] + 1) % 3, 100
        put(*new)
        q, got = fresh()
        check("the default of texts is used by a new one", got == new, (was, new, got))
        put(*was)
        r, got = fresh()
        check("and set back", got == was, (was, got))
        for x in (p, q, r):
            x.confirmClose(False); x.close()

    @case
    def tools():
        activate(g)
        bars = {x.windowTitle(): x for x in M.app.findChildren(W.QToolBar)}
        lock = [a for x in M.app.findChildren(W.QMenu) for a in x.actions() if "Lock Toolbars" in plain(a.text())][0]
        was = lock.isChecked()
        lock.setChecked(True)
        movable = lambda: [x.isMovable() for k, x in bars.items() if k in ("File", "Edit", "Table", "Graph", "Plot")]
        a = movable()
        lock.setChecked(False)
        check("lock the toolbars", not any(a) and all(movable()) and a, (a, movable(), list(bars)))
        lock.setChecked(was)
        group = [x for x in M.app.findChildren(QtGui.QActionGroup) if any("Zoom" in plain(a.text()) for a in x.actions())][0]
        for a in group.actions() + group.actions()[:1]:
            drive(a.trigger)
            activate(t); activate(g)
            now = group.checkedAction()
            if a.isEnabled() and "Zoom Out" not in plain(a.text()) and "Rescale" not in plain(a.text()):
                check("tool %s is still on after another window" % plain(a.text()).strip(), now is a or now.text() == a.text(), (now and now.text(), boxes))
        group.actions()[0].trigger()
        enabled = lambda: sorted(k for k, x in bars.items() if x.isEnabled() and k in ("Table", "Graph", "Matrix Plot", "Plot"))
        got = {}
        for w in (t, g, m, n):
            activate(w)
            got[w.name()] = enabled()
        check("every window has its toolbars", got[t.name()] == ["Plot", "Table"] and "Graph" in got[g.name()] and got[n.name()] == [], got)

    @case
    def exports():
        activate(g)
        f = path("run.1")
        drive(lambda: call("exportPDF"), choose_files(f))
        check("PDF: a name with a dot gets its ending", os.path.exists(f + ".pdf") and open(f + ".pdf", "rb").read(5) == b"%PDF-" and not os.path.exists(f), os.listdir(TMP))
        open(f + ".pdf", "wb").write(b"old")
        answers[:] = ["No"]
        drive(lambda: call("exportPDF"), choose_files(f))
        check("PDF: a question before a file is replaced", len(boxes) == 1 and open(f + ".pdf", "rb").read() == b"old", boxes)
        for w, name in ((t, "t"), (m, "m"), (n, "n")):
            activate(w)
            drive(lambda: call("exportPDF"), choose_files(path(name + ".pdf")))
            check("PDF of " + w.name(), open(path(name + ".pdf"), "rb").read(5) == b"%PDF-")
        d = path("all")
        os.mkdir(d)
        graphs = names(windows("MultiLayer"))

        def folder(x):
            k = [s for s in x.nameFilters() if "png" in s.lower()][0]
            x.selectNameFilter(k)
            x.setDirectory(d)
            x.findChild(W.QLineEdit, "fileNameEdit").setText(d)
            x.accept()
        drive(lambda: call("exportAllGraphs"), folder)
        check("all the graphs", sorted(os.listdir(d)) == [x + ".png" for x in graphs], (os.listdir(d), graphs, boxes))
        for x in os.listdir(d):
            open(d + "/" + x, "wb").write(b"old")
        left = lambda: [x for x in os.listdir(d) if open(d + "/" + x, "rb").read() == b"old"]
        answers[:] = ["Cancel"]
        drive(lambda: call("exportAllGraphs"), folder)
        check("files that are there: Cancel", len(left()) == len(graphs) and len(boxes) == 1, (left(), boxes))
        check("no hourglass is left", W.QApplication.overrideCursor() is None)
        answers[:] = ["All"]
        drive(lambda: call("exportAllGraphs"), folder)
        check("files that are there: All, one question", not left() and len(boxes) == 1, (left(), boxes))
        check("no hourglass is left", W.QApplication.overrideCursor() is None)

    @case
    def picture_and_time():
        activate(g)
        img = QtGui.QImage(20, 10, QtGui.QImage.Format.Format_RGB32)
        img.fill(QtGui.QColor("red"))
        f = path("red.png")
        img.save(f)

        def reds():
            p = g.grab().toImage()
            return sum(p.pixelColor(x, y) == QtGui.QColor("red") for x in range(0, p.width(), 2) for y in range(0, p.height(), 2))
        a = reds()
        drive(lambda: call("addImage"), choose_files(f, filter=None))
        Q.qWait(30)
        check("a picture is added", reds() > a + 20, (a, reds()))
        stamps = lambda f: (root.save(path(f)), open(path(f), encoding="utf-8").read())[1].count("<text>")
        a = stamps("x.sciprj")
        call("addTimeStamp")
        check("time stamp", stamps("y.sciprj") == a + 1, (a, stamps("y.sciprj")))

    @case
    def fit_tables():
        from math import exp
        x = [k / 5 for k in range(60)]
        d = table("Peaks", x, [3 * exp(-(v - 3) ** 2) + 2 * exp(-(v - 8) ** 2) for v in x])
        p = M.plot(d, ("2",), 1); p.show()
        f = M.MultiPeakFit(M.app, p.activeLayer(), M.MultiPeakFit.PeakProfile.Gauss, 2)
        f.setDataFromCurve("Peaks_2")
        f.setInitialValues(4, 3, 1.5, 3, 8, 1.5, 0)
        f.generateFunction(False, 50)
        made = new_windows(lambda: f.fit(), "Table")
        curves = p.activeLayer().numCurves()
        check("a fit with a table of its peaks", len(made) >= 1 and curves >= 3, (names(made), curves))
        call("deleteFitTables"); Q.qWait(50)
        check("the tables and curves of the fit are gone", p.activeLayer().numCurves() == 1 and not [w for w in windows("Table") if w.name() in names(made)] if made else False, (p.activeLayer().numCurves(), names(windows("Table"))))
        check("the data stay", cells(d)[0][1] == "0.2")

    @case
    def separators():
        open_ = lambda work: with_dialog(lambda: call("showPreferencesDialog"), work)
        box_ = lambda d: [c for c in d.findChildren(W.QComboBox) if c.findText(";TAB") >= 0][0]

        def put(d, k=None, text=None):
            c = box_(d)
            show_page(c)
            old = c.currentText()
            c.setCurrentIndex(k) if text is None else c.setEditText(text)
            button(d, "Apply").click()
            return old
        first = open_(lambda d: put(d, 0))
        for k in range(8):
            open_(lambda d: put(d, k))
            got = open_(lambda d: box_(d).currentIndex())
            check("column separator %d is kept" % k, got == k, got)
        open_(lambda d: put(d, text="|\\s"))
        got = open_(lambda d: box_(d).currentText())
        check("a separator of the user", got == "|\\s", got)
        messages.clear()
        open_(lambda d: put(d, text="5"))
        got = open_(lambda d: box_(d).currentText())
        check("a digit is no separator: a message", len(messages) >= 1 and got == "|\\s", (messages, got))
        open_(lambda d: put(d, text=first))

        style = lambda d: [c for c in d.findChildren(W.QComboBox) if c.findText(" Vertical drop lines") >= 0][0]
        was = open_(lambda d: style(d).currentIndex())
        for k in range(10):
            open_(lambda d: (show_page(style(d)), style(d).setCurrentIndex(k), button(d, "Apply").click()))
            got = open_(lambda d: style(d).currentIndex())
            check("default curve style %d is kept" % k, got == k, got)
        open_(lambda d: (style(d).setCurrentIndex(was), button(d, "Apply").click()))


start(tests, lang="en")
