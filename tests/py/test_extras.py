"""Command palette, statistics of the selection, start page, graph properties panel, import preview,
reload from the source file, journal of steps."""
import os, sys, json
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *
from PyQt6 import QtCore, QtGui, QtTest, QtWidgets

wait = QtTest.QTest.qWait
Direct = QtCore.Qt.ConnectionType.DirectConnection


def slot(name, *a):
    QtCore.QMetaObject.invokeMethod(M.app, name, Direct, *a)


def top(name):
    return [w for w in QtWidgets.QApplication.topLevelWidgets() if w.objectName() == name and w.isVisible()]


def in_dialog(name, fn, start):
    """Run fn(dialog) inside the modal dialog that start() opens."""
    res = {}

    def go():
        d = top(name)
        if not d:
            res["err"] = "not shown"
            for w in QtWidgets.QApplication.topLevelWidgets():
                if isinstance(w, QtWidgets.QDialog) and w.isVisible():
                    w.reject()
            return
        try:
            fn(d[0])
        except Exception:
            res["err"] = traceback.format_exc()
            d[0].reject()
    QtCore.QTimer.singleShot(400, go)
    start()
    wait(100)
    return res.get("err")


def tests():
    @case
    def palette_finds_and_runs():
        n = len(M.app.windows())
        seen = {}

        def use(d):
            ed, li = d.findChild(QtWidgets.QLineEdit), d.findChild(QtWidgets.QListWidget)
            seen["all"] = li.count()
            act = [a for a in M.app.findChildren(QtGui.QAction) if a.shortcut().toString() == "Ctrl+T"]
            ed.setText("zzzz")
            seen["none"] = li.count()
            name = next(m for m in (a.text().replace("&", "") for a in act))
            seen["name"] = name
            ed.setText(name.lower())
            seen["first"] = li.item(0).text()
            QtTest.QTest.keyClick(ed, QtCore.Qt.Key.Key_Return)
        err = in_dialog("CommandPalette", use, lambda: slot("showCommandPalette"))
        check("palette opens", err is None, err)
        check("palette lists many commands", seen.get("all", 0) > 40, seen)
        check("nothing matches zzzz", seen.get("none") == 0, seen)
        check("the command is found by its name", seen.get("name", "?") in seen.get("first", ""), seen)
        check("Enter runs it (new table)", len(M.app.windows()) == n + 1, len(M.app.windows()) - n)

        def again(d):
            li = d.findChild(QtWidgets.QListWidget)
            seen["recent"] = li.item(0).text()
            seen["place"] = (d.geometry().center().x() - M.app.geometry().center().x(), d.y() - M.app.geometry().top())
            QtTest.QTest.keyClick(d.findChild(QtWidgets.QLineEdit), QtCore.Qt.Key.Key_Escape)
        in_dialog("CommandPalette", again, lambda: slot("showCommandPalette"))
        check("the last command leads the list", seen.get("recent") == seen.get("first"), seen)
        check("at the top, in the middle; Esc closes", abs(seen["place"][0]) < 5 and 0 <= seen["place"][1] < 80
              and len(M.app.windows()) == n + 1, seen)

    @case
    def palette_can_be_switched_off():
        act = [a for a in M.app.findChildren(QtGui.QAction) if a.shortcut().toString() == "Ctrl+Shift+P"][0]

        def switch(on):
            seen = {}

            def go():
                d = [w for w in QtWidgets.QApplication.topLevelWidgets() if isinstance(w, QtWidgets.QDialog) and w.isVisible()
                     and w.findChild(QtWidgets.QCheckBox, "boxCommandPalette")][0]
                box = d.findChild(QtWidgets.QCheckBox, "boxCommandPalette")
                seen["was"] = box.isChecked()
                box.setChecked(on)
                d.accept()
            QtCore.QTimer.singleShot(500, go)
            slot("showPreferencesDialog")
            return seen.get("was")
        check("on by default", act.isVisible() and switch(False) is True)
        check("off: no menu entry, no shortcut", not act.isVisible() and not act.isEnabled())
        shown = []

        def close_it():
            shown.extend(top("CommandPalette"))
            for d in shown:
                d.reject()
        QtCore.QTimer.singleShot(300, close_it)
        slot("showCommandPalette")
        wait(500)
        check("off: does not open", not shown, shown)
        check("the setting is kept and can be switched back", switch(True) is False and act.isVisible() and act.isEnabled())

    @case
    def selection_statistics():
        t = M.newTable("Sel", 2, 4)
        for i, v in enumerate((1e9 + 1, 1e9 + 2, 1e9 + 3)):
            t.setCell(1, i + 1, v)
        lab = M.app.findChild(QtWidgets.QLabel, "selectionInfo")
        select_columns(t, [1])
        wait(250)
        check("three numbers, the empty cell is not counted", lab.isVisible() and "n = 3" in lab.text() and ("sd = 1 " in lab.text() or "σ = 1 " in lab.text()), lab.text())
        t2 = M.newTable("Sel2", 2, 4)
        wait(250)
        check("hidden for a table without a selection", not lab.isVisible(), lab.text())

    @case
    def start_page():
        slot("showStartPage")
        wait(200)
        d = top("StartPage")
        check("start page shown, not blocking", len(d) == 1)
        ex = d[0].findChild(QtWidgets.QListWidget, "exampleList")
        check("examples are listed", ex.count() >= 1 and ex.item(0).text().endswith((".py", ".sciprj")), ex.item(0).text())
        n = len(M.app.windows())
        ex.itemActivated.emit(ex.item(0))
        wait(300)
        check("an example opens as a note", len(M.app.windows()) == n + 1)
        check("the page closes", not top("StartPage"))

    @case
    def property_panel():
        t = M.newTable("Prop", 2, 5)
        for i in range(5):
            t.setCell(1, i + 1, i)
            t.setCell(2, i + 1, 10.0 ** i)
        g = M.plot(t, "2", 2)
        wait(100)
        slot("showPropertyPanel", QtCore.Q_ARG(bool, True))
        wait(200)
        p = M.app.findChild(QtWidgets.QWidget, "PlotPropertyPanel")
        f = lambda cls, n: p.findChild(cls, n)
        check("panel is visible and knows the curve", p.isVisible() and f(QtWidgets.QComboBox, "curve").count() == 1)
        c = g.activeLayer().curve(0)
        f(QtWidgets.QDoubleSpinBox, "lineWidth").setValue(3.5)
        check("line width applied at once", abs(c.pen().widthF() - 3.5) < 1e-9, c.pen().widthF())
        color = c.pen().color().name()
        ls = f(QtWidgets.QComboBox, "lineStyle")
        ls.setCurrentIndex(2)
        ls.activated.emit(2)
        check("dashed line, colour unchanged", c.pen().style() == QtCore.Qt.PenStyle.DashLine and c.pen().color().name() == color)
        ax = f(QtWidgets.QComboBox, "axis")
        ax.setCurrentIndex(1)
        log = f(QtWidgets.QCheckBox, "axisLog")
        log.setChecked(True)
        lo = float(f(QtWidgets.QLineEdit, "axisFrom").text())
        check("log scale starts above zero", log.isChecked() and lo > 0, lo)
        ed = f(QtWidgets.QLineEdit, "axisTitle")
        ed.setText("Intensity")
        ed.editingFinished.emit()
        check("axis title applied", g.activeLayer().axisTitle(0) == "Intensity", g.activeLayer().axisTitle(0))
        to = f(QtWidgets.QLineEdit, "axisTo")
        to.setText("abc")
        to.editingFinished.emit()
        check("a text that is not a number is put back", to.text() != "abc", to.text())
        slot("showPropertyPanel", QtCore.Q_ARG(bool, False))

    def drop(files):
        md = QtCore.QMimeData()
        md.setUrls([QtCore.QUrl.fromLocalFile(f) for f in files])
        enter = QtGui.QDragEnterEvent(QtCore.QPoint(5, 5), QtCore.Qt.DropAction.CopyAction, md,
                                      QtCore.Qt.MouseButton.LeftButton, QtCore.Qt.KeyboardModifier.NoModifier)
        QtWidgets.QApplication.sendEvent(M.app, enter)      # without it Qt has no target for the drop
        ev = QtGui.QDropEvent(QtCore.QPointF(5, 5), QtCore.Qt.DropAction.CopyAction, md,
                              QtCore.Qt.MouseButton.LeftButton, QtCore.Qt.KeyboardModifier.NoModifier)
        QtWidgets.QApplication.sendEvent(M.app, ev)

    formats = {"semicolon": ("title\nx;y\n1,5;2,5\n2,5;3,5\n", ["x", "y"], [1.5, 2.5]),
               "comma": ("t,v\n1.5,2\n2.5,3\n", ["t", "v"], [1.5, 2.5]),
               "tab": ("1.5\t2\n2.5\t3\n", None, [1.5, 2.5]),
               "spaces": ("a   b\n 1.5   2\n 2.5   3\n", ["a", "b"], [1.5, 2.5])}

    @case
    def drop_with_preview():
        for key, (text, names, first) in formats.items():
            p = tmpfile("drop-%s.txt" % key)
            open(p, "w").write(text)
            n = {w.name() for w in M.app.windows()}
            err = in_dialog("ImportPreviewDialog", lambda d: d.accept(), lambda: (drop([p]), wait(900)))
            new = [w for w in M.app.windows() if w.name() not in n]
            check("drop %s: preview shown" % key, err is None and len(new) == 1, err)
            if new:
                check("drop %s: numbers and names" % key, list(new[0].col(1)[:2]) == first and new[0].numCols() == 2
                      and (names is None or new[0].names() == names), (new[0].names(), new[0].array().tolist()))

    @case
    def reload_and_journal():
        p = tmpfile("link.csv")
        open(p, "w").write("x,y\n1,10\n2,20\n3,30\n")
        src = json.dumps({"file": p, "separator": ",", "skip": 0, "header": True, "strip": True, "simplify": False,
                          "numeric": True, "locale": "C", "locale_options": 0})
        import scidavisPlugins as sp
        slot("setJournalEnabled", QtCore.Q_ARG(bool, True))
        t = sp.import_table("Linked", src)
        check("imported", t is not None and list(t.col("y")) == [10, 20, 30])
        t.setNumCols(3)
        t.column(2).setName("z")
        set_formula(t, 3, 'col("y")*2')
        check("formula", list(t.col("z")) == [20, 40, 60], t.col("z"))
        slot("reloadTableByName", QtCore.Q_ARG(str, "Linked"))      # nothing changed
        open(p, "w").write("x,y\n1,11\n2,21\n3,31\n4,41\n5,51\n")
        sp.reload_table("Linked")
        check("reload: new values and rows", list(t.col("y")) == [11, 21, 31, 41, 51], t.col("y"))
        check("reload: the formula covers the new rows", list(t.col("z")) == [22, 42, 62, 82, 102], t.col("z"))
        open(p, "w").write("x,y\n7,70\n8,80\n")
        sp.reload_table("Linked")
        check("reload: a shorter file", list(t.col("y")) == [70, 80] and list(t.col("z")) == [140, 160], t.array().tolist())
        c = tmpfile("commas.txt")
        open(c, "w").write("x;y\n1;2.5\n")
        slot("setJournalEnabled", QtCore.Q_ARG(bool, False))
        u = sp.import_table("Commas", json.dumps(dict(json.loads(src), file=c, separator=";")))
        open(c, "w").write("x;y\n1;2,5\n2;0,125\n")
        said = []

        def message():
            d = QtWidgets.QApplication.activeModalWidget()
            if d:
                said.append(d.text())
                d.accept()
        QtCore.QTimer.singleShot(300, message)
        slot("reloadTableByName", QtCore.Q_ARG(str, "Commas"))
        check("reload: numbers with a comma cannot be read, the table is not changed",
              u.array().tolist() == [[1, 2.5]] and len(said) == 1 and "2,5" in said[0], (u.array().tolist(), said))
        slot("setJournalEnabled", QtCore.Q_ARG(bool, True))
        t.column(0).setPlotDesignation("X")
        open(p, "w").write("x,y\n" + "".join("%g,%g\n" % (x, 3 + 2 * x + (-1) ** x * .1) for x in range(1, 9)))
        sp.reload_table("Linked")
        g = M.plot(t, "y", 1)
        f = M.NonLinearFit(g.activeLayer(), "Linked_y")
        f.setParameters("a", "b")
        f.setFormula("a+b*x")
        f.setInitialValues(1, 1)
        f.fit()
        slot("setJournalEnabled", QtCore.Q_ARG(bool, False))
        j = [w for w in M.app.windows() if w.name() == "Journal"]
        text = j[0].text() if j else ""
        steps = [ln.split("(")[0] for ln in text.splitlines() if ln.startswith("sp.")]
        check("journal has the steps in order", steps == ["sp.import_table", "sp.rename_column", "sp.set_formula"]
              + ["sp.reload_table"] * 4 + ["sp.fit"], text)
        # the project keeps the link; the journal repeats the work in a new project
        prj = tmpfile("link.sciprj")
        M.app.rootFolder().save(prj)
        check("the link is saved in the project", "<import_source>" in open(prj, encoding="utf-8").read())
        a, b = f.results()
        compile(text, "journal", "exec")
        t.confirmClose(False)
        t.setName("Old")
        g.setName("OldGraph")
        ns = {}
        exec(text.replace("sp.fit(", "r = sp.fit("), ns)      # the whole note, in a project without its windows
        t2 = sp.table("Linked")
        check("the journal repeats import and formula", t2 is not None and t2 is not t and list(t2.col("z")) == list(t.col("z")),
              t2 and t2.array().tolist())
        check("the journal repeats the fit", abs(ns["r"][0][0] - a) < 1e-6 and abs(ns["r"][0][1] - b) < 1e-6, (ns["r"], a, b))

    @case
    def find_replace():
        n = M.app.newNote("finder.py")
        n.setText("Alpha beta\nalpha = alphabet\nALPHA")
        n.show()
        ed = [w for w in n.findChildren(QtWidgets.QAbstractScrollArea) if w.metaObject().className() == "CodeEdit"][0]
        bar = n.findChild(QtWidgets.QWidget, "findBar")
        check("hidden at first", bar is not None and not bar.isVisible())
        before = len(M.app.windows())
        ed.setFocus()
        for ty in (QtCore.QEvent.Type.ShortcutOverride, QtCore.QEvent.Type.KeyPress):
            QtWidgets.QApplication.sendEvent(ed, QtGui.QKeyEvent(ty, QtCore.Qt.Key.Key_H, QtCore.Qt.KeyboardModifier.ControlModifier))
        rep = bar.findChild(QtWidgets.QLineEdit, "replaceText")
        check("Ctrl+H opens the replace row", bar.isVisible() and rep.isVisible() and len(M.app.windows()) == before)
        find = bar.findChild(QtWidgets.QLineEdit, "findText")
        case_box, word_box = bar.findChildren(QtWidgets.QCheckBox)[:2]
        find.setText("alpha")
        rep.setText("alpha2")                      # holds the searched text: must not loop
        case_box.setChecked(True)
        word_box.setChecked(True)
        bar.findChild(QtWidgets.QToolButton, "replaceAll").click()
        check("whole words, same case", n.text() == "Alpha beta\nalpha2 = alphabet\nALPHA", n.text())
        case_box.setChecked(False)
        word_box.setChecked(False)
        rep.setText("x")
        bar.findChild(QtWidgets.QToolButton, "replaceAll").click()
        check("any case, parts of words", n.text() == "x beta\nx2 = xbet\nx", n.text())
        QtWidgets.QApplication.sendEvent(find, QtGui.QKeyEvent(QtCore.QEvent.Type.KeyPress, QtCore.Qt.Key.Key_Escape,
                                                               QtCore.Qt.KeyboardModifier.NoModifier))
        check("Esc closes", not bar.isVisible())
        n.confirmClose(False)

    @case
    def line_numbers_are_not_cut():
        n = M.app.newNote("numbers.py")
        n.showMaximized()
        ed = [w for w in n.findChildren(QtWidgets.QAbstractScrollArea) if w.metaObject().className() == "CodeEdit"][0]

        def left_edge_is_empty():
            wait(200)
            im = ed.viewport().grab().toImage()
            return all(im.pixel(x, y) == im.pixel(0, 0) for x in range(3) for y in range(im.height() - 1))
        for lines in (15, 120, 1500):
            n.setText("\n".join(["x"] * lines))
            ed.verticalScrollBar().setValue(ed.verticalScrollBar().maximum())
            check("%d lines" % lines, left_edge_is_empty())
        pos = QtCore.QPoint(50, 50)
        for _ in range(6):
            QtWidgets.QApplication.sendEvent(ed.viewport(), QtGui.QWheelEvent(
                QtCore.QPointF(pos), QtCore.QPointF(ed.viewport().mapToGlobal(pos)), QtCore.QPoint(), QtCore.QPoint(0, 120),
                QtCore.Qt.MouseButton.NoButton, QtCore.Qt.KeyboardModifier.ControlModifier, QtCore.Qt.ScrollPhase.NoScrollPhase, False))
        ed.verticalScrollBar().setValue(ed.verticalScrollBar().maximum())
        check("1500 lines, larger by Ctrl+wheel", left_edge_is_empty())
        n.confirmClose(False)

    @case
    def error_in_a_slot_does_not_end_the_program():
        import sys
        check("the hook is installed", sys.excepthook is not sys.__excepthook__)

        def bad():
            raise ValueError("oops 42")
        for i in range(3):
            QtCore.QTimer.singleShot(50 * i, bad)
        wait(500)       # without the hook PyQt ends the program here
        boxes = top("scriptError")
        check("one box with the text of the error", len(boxes) == 1 and "oops 42" in boxes[0].text(), len(boxes))
        for b in boxes:
            b.close()

    @case
    def message_boxes():
        B = QtWidgets.QMessageBox

        def look(text):
            seen = {}

            def read():
                d = QtWidgets.QApplication.activeModalWidget()
                lab = d.findChild(QtWidgets.QLabel, "qt_msgbox_label")
                icon = d.findChild(QtWidgets.QLabel, "qt_msgboxex_icon_label")
                seen.update(text=d.text(), height=lab.height(), need=lab.heightForWidth(lab.width()) if lab.wordWrap() else lab.sizeHint().height(),
                            icon=icon.pixmap().deviceIndependentSize().width(), button=d.buttons()[0].width())
                d.done(0)
            QtCore.QTimer.singleShot(300, read)
            B.warning(M.app, "t", text)
            return seen
        a = look("Select two columns:\n the first is the signal")
        check("no crooked second line", a["text"] == "Select two columns:\nthe first is the signal", a)
        check("icon and button of the Windows size", a["icon"] == 32 and a["button"] >= 86, a)
        for name, t in (("two paragraphs", "Save <b>x</b>?<p>The changes are lost otherwise."), ("long text", "many words to wrap " * 40)):
            r = look(t)
            check("%s: nothing is cut" % name, r["height"] >= r["need"], r)


start(tests)
