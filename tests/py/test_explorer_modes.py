"""The project explorer: what is saved, undone and refused, and the less usual ways to look at a project."""
import os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from explorer_case import *

DIRECT = Qt.ConnectionType.DirectConnection


def call(w, name, *args):
    return QtCore.QMetaObject.invokeMethod(w, name, DIRECT, *args)


def during(fn, answer=None):
    """Runs fn; texts of the message boxes that it shows, answered with this button (or closed)."""
    seen = []

    def reply():
        d = QtWidgets.QApplication.activeModalWidget()
        if isinstance(d, QtWidgets.QMessageBox):
            seen.append(d.text())
            b = [b for b in d.buttons() if b.text().replace("&", "") == answer]
            b[0].click() if b else d.close()
    timer = QtCore.QTimer()
    timer.timeout.connect(reply)
    timer.start(80)
    fn()
    wait(150)
    timer.stop()
    return seen


def open_project(w, path):
    m = QtCore.QMimeData()
    m.setUrls([QtCore.QUrl.fromLocalFile(path)])
    a = (Qt.DropAction.CopyAction, m, LEFT, NONE)
    QtWidgets.QApplication.sendEvent(w, QtGui.QDragEnterEvent(QtCore.QPoint(5, 5), *a))
    QtWidgets.QApplication.sendEvent(w, QtGui.QDropEvent(QtCore.QPointF(5, 5), *a))
    wait(1000)
    return [x for x in windows() if str(x.property("projectFile")).endswith(os.path.basename(path))][0]


def tests():
    w = windows()[0]
    e = explorer(w)
    root = e.root

    def undo():
        e.lv.setFocus()
        call(w, "undo")
        wait()

    def clean():
        """Only the note of the test is left."""
        call(w, "applyTabbedWindows", QtCore.Q_ARG(bool, True))
        e.go(root)
        e.lv.clearSelection()
        for i in range(e.lv.topLevelItemCount()):
            it = e.lv.topLevelItem(i)
            it.setSelected(not it.text(0).endswith(".py"))
        if e.lv.selectedItems():
            e.lv.setFocus()
            for b in ("Yes", "Delete"):
                e.key(Key.Key_Delete, answer=b)
        check("(a clean start)", e.mine() == [] and e.structure() == {}, (e.names(), e.structure()))

    @case
    def refused():
        for f, parent in (("A", root), ("B", root)):
            e.sub(parent, f)
        e.sub(e.folder("A"), "Same"); e.sub(e.folder("B"), "Same"); e.sub(e.folder("A"), "Free")
        e.go(root)
        before = e.structure()
        seen = during(lambda: e.drag(e.tree, [e.branch("A")], e.tree, e.branch("Free")))
        check("a folder into its own subfolder: a message, nothing moves", len(seen) == 1 and e.structure() == before, (seen, e.structure()))
        e.go(e.folder("A"))
        seen = during(lambda: e.drag(e.lv, [e.item("Same"), e.item("Free")], e.tree, e.branch("B")))
        check("a folder of this name is there: skipped, the other one moves", len(seen) == 1 and "Same" in seen[0]
              and e.structure() == {"A": {"Same": {}}, "B": {"Same": {}, "Free": {}}}, (seen, e.structure()))
        check("a message does not change the open folder", e.tree.currentItem().text(0) == "A" and e.mine() == ["Same"], e.names())
    clean()

    @case
    def undone():
        t = {n: e.table(n) for n in ("U1", "U2", "U3")}
        g = M.plot(t["U1"], "2", 1).name()
        wait()
        e.click(e.lv, e.item("U1"))
        asked = e.key(Key.Key_Delete, answer="Delete")
        check("the table of a graph is deleted, the graph stays", len(asked) == 1 and "U1" not in e.names() and g in e.names(), (asked, e.names()))
        e.click(e.lv, e.item(g), double=True)
        undo()
        check("Undo: the table is back with its data", "U1" in e.names() and M.table("U1").text(1, 3) == "3", e.names())
        e.click(e.lv, e.item("U1")); e.click(e.lv, e.item("U2"), CTRL)
        e.key(Key.Key_Delete, answer="Yes")
        check("two are deleted", e.mine() == sorted([g, "U3"]), e.names())
        undo()
        check("one Undo brings both back", {"U1", "U2"} <= set(e.names()) and M.table("U2").text(1, 2) == "2", e.names())
        e.click(e.lv, e.item("U2"))
        asked = e.key(Key.Key_Delete, answer="Cancel")
        check("and the program asks about them again", len(asked) == 1 and "U2" in e.names(), asked)

        e.sub(root, "F"); e.sub(e.folder("F"), "G")
        e.go(e.folder("F")); e.table("InF"); e.go(e.folder("G")); e.table("InG"); M.newMatrix("MG", 2, 2); M.newNote("NG")
        e.go(root)
        e.click(e.tree, e.branch("F"))
        e.key(Key.Key_Delete, answer="Yes")
        check("a folder is deleted with everything", e.structure() == {} and not {"InF", "InG", "MG", "NG"} & {x.name() for x in M.app.windows()}, e.structure())
        n = M.newTable("InF", 2, 2)
        check("the names of its tables are free", n.name() == "InF", n.name())
        undo()
        check("(the new table is gone)", "InF" not in e.names(), e.names())
        undo()
        check("one Undo: its tables and matrices come to the open folder", {"InF", "InG", "MG"} <= set(e.names()) and M.table("InG").text(1, 3) == "3", e.names())
        call(w, "redo"); wait()
        check("Redo deletes them again", not {"InF", "InG", "MG"} & set(e.names()), e.names())
    clean()

    @case
    def hidden():
        e.table("H1"); e.table("H2"); e.sub(root, "HF"); e.go(root)
        e.click(e.lv, e.item("H1"))
        call(w, "hideActiveWindow"); wait()
        check("a hidden table stays in the list", "H1" in e.names() and not M.table("H1").isVisible(), e.names())
        e.lv.clearSelection(); e.lv.setCurrentItem(e.item("H1")); e.lv.setFocus()
        ok = e.drag(e.lv, [e.item("H1")], e.tree, e.branch("HF"))
        check("it can be moved", ok and e.content(e.folder("HF")) == ["H1"], e.content(e.folder("HF")))
        e.go(e.folder("HF"))
        check("only hidden windows: the list shows them", e.mine() == ["H1"], e.names())
        e.lv.setCurrentItem(e.item("H1")); e.lv.setFocus()
        e.key(Key.Key_Return)
        check("Enter shows it", M.table("H1").isVisible() and e.shown_name() == "H1", e.shown_name())
        e.lv.setFocus()
        call(w, "hideActiveWindow"); wait()
        e.lv.setCurrentItem(e.item("H1")); e.lv.setFocus()
        asked = e.key(Key.Key_Delete, answer="Delete")
        check("Del deletes it", len(asked) == 1 and e.mine() == [], (asked, e.names()))
    clean()

    @case
    def plugin_line():
        """A window of a plugin (the console): a line that is not a part of the project."""
        import types
        e.table("P1"); e.sub(root, "PF"); e.go(root)
        shows = [a for a in w.findChildren(QtGui.QAction) if a.text().replace("&", "").startswith("In a tab")]
        if not shows:
            shows = [a for a in w.findChildren(QtGui.QAction) if "tab" in a.text().lower() and "ipython" in (a.text() + a.toolTip()).lower()]
        check("the console opens as a tab", bool(shows), [a.text() for a in w.findChildren(QtGui.QAction) if "onsole" in a.text()])
        if not shows:
            return
        shows[0].trigger(); wait(1500)
        lines = [n for n in e.names() if "IPython" in n]
        check("its line is in the list", len(lines) == 1, e.names())
        if not lines:
            return
        during(lambda: e.drag(e.lv, [e.item(lines[0]), e.item("P1")], e.tree, e.branch("PF")))
        check("dragged with a table: only the table moves", e.content(e.folder("PF")) == ["P1"] and lines[0] in e.names(), (e.names(), e.content(e.folder("PF"))))
        e.table("P2"); wait()
        e.click(e.lv, e.item("P2"))
        e.click(e.lv, e.item(lines[0]))
        check("a click shows it", e.area.activeSubWindow() is not None and "IPython" in e.area.activeSubWindow().windowTitle(), e.area.activeSubWindow() and e.area.activeSubWindow().windowTitle())
        e.lv.clearSelection(); e.lv.setCurrentItem(e.item(lines[0])); e.lv.setFocus()
        e.key(Key.Key_F2)
        check("F2 does not rename it", not isinstance(QtWidgets.QApplication.focusWidget(), QtWidgets.QLineEdit))
        e.lv.setFocus()
        e.key(Key.Key_Delete, answer="Yes"); wait(600)
        check("Del closes it, the tables stay", not [n for n in e.names() if "IPython" in n] and "P2" in e.names(), e.names())
    clean()

    @case
    def floating():
        dock = w.findChild(QtWidgets.QDockWidget, "explorerWindow")
        t = e.table("D1"); e.table("D2"); wait()
        dock.setFloating(True); dock.resize(600, 300); dock.show(); wait()
        try:
            def press(name):
                dock.activateWindow()
                p = e.lv.viewport().mapTo(dock, e.spot(e.lv, e.item(name)))
                QtTest.QTest.mouseClick(dock.windowHandle(), LEFT, NONE, p); wait()
            t.findChildren(QtWidgets.QTableView)[0].selectAll()
            press("D1")
            check("explorer in its own window: a click shows the table", e.shown_name() == "D1", e.shown_name())
            dock.activateWindow(); e.lv.setFocus(); wait(50)
            seen = during(lambda: QtTest.QTest.keyClick(dock.windowHandle(), Key.Key_Delete), "Delete")
            check("Del deletes the table and clears nothing", len(seen) == 1 and "D1" in seen[0] and "D1" not in e.names() and "D2" in e.names(), (seen, e.names(), t.text(1, 1)))
        finally:
            dock.setFloating(False); wait()
    clean()

    @case
    def no_tabs():
        a, b = e.table("W1"), e.table("W2")
        call(w, "applyTabbedWindows", QtCore.Q_ARG(bool, False)); wait()
        try:
            a.showNormal(); b.showNormal(); wait()
            before = e.shown_name()
            e.click(e.lv, e.item("W1" if before == "W2" else "W2"))
            check("separate windows: a click only chooses", e.shown_name() == before, (before, e.shown_name()))
            other = "W1" if before == "W2" else "W2"
            e.click(e.lv, e.item(other), double=True)
            check("a double click shows the window", e.shown_name() == other, e.shown_name())
            for t in (a, b):
                t.findChildren(QtWidgets.QTableView)[0].selectAll()
            e.click(e.lv, e.item(before))
            asked = e.key(Key.Key_Delete, answer="Delete")
            check("Del deletes the chosen one", len(asked) == 1 and before in asked[0] and e.mine() == [other] and M.table(other).text(1, 1) == "1", (asked, e.names()))
            e.sub(root, "WF"); e.go(root)
            e.drag(e.lv, [e.item(other)], e.tree, e.branch("WF"))
            check("dragged into a folder: it leaves the screen", e.content(e.folder("WF")) == [other] and not M.table(other).isVisible(), e.names())
            e.go(e.folder("WF"))
            check("and is shown in that folder", M.table(other).isVisible(), e.names())
        finally:
            call(w, "applyTabbedWindows", QtCore.Q_ARG(bool, True)); wait()
    clean()

    @case
    def languages():
        for code, yes in (("uk", "Видалити"), ("ru", "Удалить")):
            call(w, "switchToLanguage", QtCore.Q_ARG(str, code)); wait()
            try:
                t = e.table("L" + code); e.table("K" + code); wait()
                e.click(e.lv, e.item("L" + code))
                asked = e.key(Key.Key_Delete)
                check(code + ": Del asks in this language", len(asked) == 1 and not asked[0].startswith("Do you"), asked)
                e.click(e.lv, e.item("K" + code), CTRL)
                asked = e.key(Key.Key_Delete, answer="No")
                check(code + ": the question about several is translated", len(asked) == 1 and asked[0].startswith(yes) and "2" in asked[0], asked)
                check(code + ": nothing was deleted", {"L" + code, "K" + code} <= set(e.names()) and t.text(1, 1) == "1", e.names())
            finally:
                call(w, "switchToLanguage", QtCore.Q_ARG(str, "en")); wait()
    clean()

    @case
    def saved():
        """Moved, renamed and deleted: the same after the project is opened again; nothing goes between projects."""
        t = {n: e.table(n) for n in ("S1", "S2", "S3")}
        g = M.plot(t["S1"], "2", 1).name()
        for f, parent in (("X", None), ("Y", None)):
            e.sub(root, f)
        e.sub(e.folder("X"), "X1"); e.sub(e.folder("X"), "X2")
        e.go(e.folder("X2")); e.table("SX"); e.go(root)
        e.drag(e.lv, [e.item("S1"), e.item(g)], e.lv, e.item("X"))
        e.drag(e.lv, [e.item("X")], e.tree, e.branch("Y"))
        e.click(e.lv, e.item("S2")); e.key(Key.Key_Delete, answer="Delete")
        e.click(e.lv, e.item("S3")); e.key(Key.Key_F2); e.type_name("Renamed")
        want = {"Y": {"X": {"X1": {}, "X2": {}}}}
        curves = e.folder("X").graph(g).activeLayer().numCurves()
        check("(before saving)", e.structure() == want and curves == 1, (e.structure(), curves))
        path = tmpfile("explorer.sciprj")
        if os.path.exists(path):
            os.remove(path)
        root.save(path)
        settle(w)
        n = open_project(w, path)
        o = explorer(n)
        check("opened: the same folders", o.structure() == want, o.structure())
        check("the same windows in them", o.content(o.folder("X")) == sorted(["S1", g]) and o.content(o.folder("X2")) == ["SX"] and o.content(o.folder("X1")) == [] and "Renamed" in o.names() and "S2" not in o.names(),
              ([(f, o.content(o.folder(f))) for f in ("X", "X1", "X2")], o.names()))
        o.go(o.folder("X"))
        check("with their data and the curve", o.folder("X").table("S1").text(1, 3) == "3" and o.folder("X").graph(g).activeLayer().numCurves() == 1,
              ([o.folder("X").table("S1").text(1, i) for i in (1, 2, 3)], o.folder("X").graph(g).activeLayer().numCurves()))
        if w in windows():
            before = (o.structure(), e.structure())
            e.go(root)
            e.lv.dragItems.emit([e.item("Renamed")])
            it = o.branch("Y")
            o.tree.dropItems.emit(it); wait()
            check("a table is not dropped into another project", (o.structure(), e.structure()) == before and "Renamed" in e.names() and o.content(o.folder("Y")) == [], o.content(o.folder("Y")))
        settle(n)
    for x in windows():
        settle(x)


start(tests, None)
