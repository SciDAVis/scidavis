"""Add/Remove Curves: every style, maps, ranges, the context menus; and that a curve whose kind was changed keeps its
place among the others."""
import os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *
from context_menu import menu
from dialog_fields import W, QtCore, QtTest, call, with_dialog, button, show_page
from PyQt6 import QtGui

Q = QtTest.QTest
KEY = QtCore.Qt.Key


def table(name, ys=3, rows=5):
    t = M.newTable(name, ys + 1, rows)
    for c in range(1, ys + 2):
        for r in range(1, rows + 1):
            t.setCell(c, r, 10 * (c - 1) + r)
    return t


class Dialog:
    def __init__(self, d):
        self.d = d
        self.available, self.contents = d.findChildren(W.QListWidget)
        self.style, self.map = d.findChildren(W.QComboBox)
        self.add, self.remove = [b for b in d.findChildren(W.QPushButton) if not b.text()]

    def offered(self):
        return [self.available.item(i).text() for i in range(self.available.count())]

    def curves(self):
        return [self.contents.item(i).text() for i in range(self.contents.count())]

    def choose(self, box, *names):
        box.clearSelection()
        for n in names:
            i = box.findItems(n, QtCore.Qt.MatchFlag.MatchExactly)[0]
            box.setCurrentItem(i)
            i.setSelected(True)

    def tick(self, text, on):
        [b for b in self.d.findChildren(W.QCheckBox) if b.text().replace("&", "") == text][0].setChecked(on)

    def buttons(self):
        """What can be done with the chosen curve."""
        return [b.text().replace("&", "")[:6] for b in self.d.findChildren(W.QPushButton) if b.isEnabled() and b.text().startswith(("&Plot", "Edit &R", "&Edit"))]


def dialog(work):
    return with_dialog(lambda: call("showCurvesDialog"), lambda d: work(Dialog(d)))


def points(c):
    return [(c.x(i), c.y(i)) for i in range(c.dataSize())]


def another_kind(g, title, kind="Scatter"):
    """Another kind of a curve, chosen in the dialog Plot Details."""
    def work(d):
        tree = d.findChildren(W.QTreeWidget)[0]
        item = [i for i in tree.findItems(title, QtCore.Qt.MatchFlag.MatchContains | QtCore.Qt.MatchFlag.MatchRecursive)][0]
        tree.setCurrentItem(item)
        box = [b for b in d.findChildren(W.QComboBox) if b.isVisible() and b.findText("Scatter") >= 0][0]
        box.setCurrentIndex(box.findText(kind))
        button(d, "Apply").click()
    with_dialog(lambda: call("showGeneralPlotDialog"), work)


def tests():
    @case
    def styles():
        t = table("S", 10)
        g = M.plot(t, "2", 1).activeLayer()
        want = [(t.cell(1, r), t.cell(3, r)) for r in range(1, 6)]

        def work(d):
            check("the columns that can be drawn", [n for n in d.offered() if n.startswith("S_")] == ["S_%d" % i for i in range(2, 12)], d.offered())
            check("nothing is chosen: nothing to add or to remove", not d.add.isEnabled() and not d.remove.isEnabled())
            for i in range(d.style.count()):
                d.style.setCurrentIndex(i)
                name = "S_%d" % (i + 2 if i else 2)
                d.choose(d.available, name)
                d.add.click()
            check("each column once", d.curves() == ["S_%d" % i for i in range(2, 12)], d.curves())
            d.choose(d.available, "S_3")
            d.add.click()
            check("a curve that is there is not added again", len(d.curves()) == 10, d.curves())
            d.choose(d.contents, "S_4", "S_5")
            d.remove.click()
            check("two chosen curves are removed", d.curves() == ["S_2", "S_3"] + ["S_%d" % i for i in range(6, 12)], d.curves())
            d.choose(d.contents, "S_6")
            Q.keyClick(d.d, KEY.Key_Delete)
            check("with the key Delete", "S_6" not in d.curves() and len(d.curves()) == 7, d.curves())
            d.choose(d.available, "S_4", "S_5")
            Q.keyClick(d.d, KEY.Key_Plus)
            check("two at once with the key +", d.curves()[-2:] == ["S_4", "S_5"], d.curves())
            Q.keyClick(d.d, KEY.Key_Minus)
        dialog(work)
        check("the graph has what the list told", g.curveNames()[:2] == ["S_2", "S_3"], g.curveNames())
        check("the points", points(g.curve(1)) == want, points(g.curve(1)))

    @case
    def the_place_of_a_curve():
        t = table("P")
        w = M.plot(t, ("2", "3", "4"), 1)
        g = w.activeLayer()
        another_kind(g, "P: 1(X),2(Y)")
        check("the changed curve keeps its place", g.curveNames() == ["P_2", "P_3", "P_4"], g.curveNames())
        check("the names and the curves agree", [points(g.curve(i))[0][1] for i in range(3)] == [11, 21, 31], [points(g.curve(i))[0] for i in range(3)])

        def work(d):
            check("also in the dialog", d.curves() == ["P_2", "P_3", "P_4"], d.curves())
            d.choose(d.contents, "P_2")
            d.remove.click()
            check("the chosen curve is removed", d.curves() == ["P_3", "P_4"], d.curves())
        dialog(work)
        check("and no other", [points(g.curve(i))[0][1] for i in range(g.numCurves())] == [21, 31], g.curveNames())
        another_kind(g, "P: 1(X),3(Y)")
        g.addErrorBars("P_4", t, "2")
        g.removeCurve("P_3")
        check("a script removes the one it names", "P_3" not in g.curveNames() and points(g.curve(0))[0][1] == 31, g.curveNames())

    @case
    def buttons():
        t = table("B")
        g = M.plot(t, ("2", "3"), 1).activeLayer()
        g.insertFunctionCurve("x", 0, 5, 10)
        g.addErrorBars("B_2", t, "4")

        def work(d):
            got = {}
            for i in range(d.contents.count()):
                d.contents.setCurrentRow(i)
                got[d.contents.item(i).text()] = d.buttons()
            f = [k for k in got if not k.startswith("B_")][0]
            check("a curve: associations and range", got["B_2"] == ["Plot A", "Edit R"], got)
            check("error bars: associations", got["B_4"] == ["Plot A"], got)
            check("a function: its own dialog", got[f] == ["Edit F"], got)
            return f
        dialog(work)

        def next_dialog(row, text, name):
            """The button closes this dialog and opens the next one."""
            seen = []

            def look():
                for x in W.QApplication.topLevelWidgets():
                    if x.isVisible() and x.metaObject().className() == name:
                        seen.append(x)
                        x.close()
            c = QtCore.QTimer()
            c.timeout.connect(look)

            def work(d):
                d.contents.setCurrentRow(row)
                c.start(20)
                [b for b in d.d.findChildren(W.QPushButton) if b.text().replace("&", "").startswith(text)][0].click()
                Q.qWait(80)
                c.stop()
            try:
                dialog(work)
            except RuntimeError:
                pass
            c.stop()
            check(text + " opens the next dialog", len(seen) == 1, seen)
        next_dialog(1, "Plot Associations", "AssociationsDialog")
        next_dialog(2, "Edit Function", "FunctionDialog")
        next_dialog(0, "Edit Range", "CurveRangeDialog")

    @case
    def shown_ranges():
        t = table("R")
        g = M.plot(t, ("2", "3"), 1).activeLayer()

        def work(d):
            d.tick("Show Range", True)
            check("the rows of the curves", d.curves() == ["R_2[1:5]", "R_3[1:5]"], d.curves())
            d.choose(d.contents, "R_2[1:5]")
            d.remove.click()
            check("a curve is removed while the ranges are shown", d.curves() == ["R_3[1:5]"], d.curves())
            d.choose(d.available, "R_4")
            d.add.click()
            check("and one is added", d.curves() == ["R_3[1:5]", "R_4[1:5]"], d.curves())
            d.tick("Show Range", False)
            check("the names again", d.curves() == ["R_3", "R_4"], d.curves())
        dialog(work)
        check("the graph", g.curveNames() == ["R_3", "R_4"], g.curveNames())

    @case
    def maps_and_folders():
        t = table("F")
        m = M.newMatrix("Field", 4, 4)
        for i in range(1, 5):
            for j in range(1, 5):
                m.setCell(i, j, i * j)
        g = M.plot(t, "2", 1).activeLayer()

        def work(d):
            check("matrices can be added too", "Field" in d.offered(), d.offered())
            d.tick("Show current folder only", True)
            check("this folder: its columns and its matrix", "F_3" in d.offered() and "Field" in d.offered(), d.offered())
            d.tick("Show current folder only", False)
            check("all folders: the matrix is still there", "Field" in d.offered() and len(d.offered()) == len(set(d.offered())), d.offered())
            for i in range(d.map.count()):
                d.map.setCurrentIndex(i)
                d.choose(d.available, "Field")
                d.add.click()
                check("map %d is added" % i, d.curves() == ["F_2", "Field"], d.curves())
                d.contents.setCurrentRow(1)
                check("map %d: nothing of a curve can be changed" % i, d.buttons() == [], d.buttons())
                d.remove.click()
                check("map %d is removed" % i, d.curves() == ["F_2"], d.curves())
        dialog(work)
        check("one curve is left", g.numCurves() == 1, g.numCurves())

    @case
    def context_menus():
        t = table("C")
        g = M.plot(t, "2", 1).activeLayer()

        def ask(d, box, names, *path):
            d.choose(box, *names)
            r = box.visualItemRect(box.currentItem())
            QtGui.QCursor.setPos(box.viewport().mapToGlobal(r.center()))
            Q.qWait(20)
            p = box.viewport().mapToGlobal(r.center())
            return menu(lambda: W.QApplication.sendEvent(box.viewport(), QtGui.QContextMenuEvent(QtGui.QContextMenuEvent.Reason.Mouse, r.center(), p)), *path)

        def work(d):
            check("one column", ask(d, d.available, ["C_3"], "Plot") == ["Plot"])
            check("it is drawn", d.curves() == ["C_2", "C_3"], d.curves())
            check("several columns", ask(d, d.available, ["C_3", "C_4"], "Plot Selection") == ["Plot Selection"])
            check("the new one is drawn", d.curves() == ["C_2", "C_3", "C_4"], d.curves())
            check("one curve", ask(d, d.contents, ["C_3"], "Delete Curve") == ["Delete Curve"])
            check("it is deleted", d.curves() == ["C_2", "C_4"], d.curves())
            check("several curves", ask(d, d.contents, ["C_2", "C_4"], "Delete Selection") == ["Delete Selection"])
            check("all are deleted", d.curves() == [], d.curves())
        dialog(work)


start(tests, "en")
