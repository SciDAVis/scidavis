"""Error bars: they are in the project file under the full name of their column; and a PDF has only what is seen."""
import os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *
from PyQt6 import QtCore, QtGui

PROJ = tmpfile("errorbars.sciprj")
D = QtCore.Qt.ConnectionType.DirectConnection


def bars():
    M.rootFolder().save(PROJ)
    return [l.split("\t")[1:5] for l in open(PROJ, encoding="utf-8").read().splitlines() if l.startswith("ErrorBars")]


def table(name, n=9):
    t = M.newTable(name, 3, n)
    t.setColName(1, "x"); t.setColName(2, "y"); t.setColName(3, "err")
    for i in range(1, n + 1):
        t.setCell(1, i, i); t.setCell(2, i, i * i); t.setCell(3, i, 0.5)
    return t


def tests():
    @case
    def names_in_the_file():
        t = table("E1")
        l = M.plot(t, "y", 1).activeLayer()
        l.addErrorBars("E1_y", t, "err")
        check("a short name of the column", bars() == [["1", "E1_x", "E1_y", "E1_err"]], bars())
        n = l.numCurves()
        l.addErrorBars("E1_y", t, "nothing")
        check("a column that is not there: no curve", l.numCurves() == n, l.curveNames())

    @case
    def not_over_the_symbol():
        def through(path):
            return [l.split("\t")[8] for l in open(path, encoding="utf-8").read().splitlines() if l.startswith("ErrorBars") and "E5_" in l]
        t = table("E5")
        g = M.plot(t, "y", 1)
        g.activeLayer().addErrorBars("E5_y", t, "err")
        g.activeLayer().addErrorBars("E5_y", t, "err", 1, 1, 8, QtGui.QColor("black"), True)
        bars()
        check("new error bars do not go through the symbol, unless asked", through(PROJ) == ["0", "1"], through(PROJ))
        lines = lambda: [l.split("\t") for l in open(PROJ, encoding="utf-8").read().splitlines() if l.startswith("ErrorBars")]
        before = lines()
        M.app.appendProject(PROJ)                               # the same graphs once more, now from the file
        bars()
        new = [l for l in lines() if l not in before]
        check("the error bars are opened, and belong to the tables that came with them", len(new) == len(before)
              and all(len({x.rsplit("_", 1)[0] for x in l[2:5]}) == 1 for l in new), new)
        got = [l[8] for l in new][-2:]
        check("a saved project keeps both kinds", got == ["0", "1"], got)

    @case
    def from_the_menu():
        t = table("E2")
        M.plot(t, "y", 1)
        QtCore.QMetaObject.invokeMethod(M.app, "defineErrorBars", D, QtCore.Q_ARG(str, "E2_y"), QtCore.Q_ARG(int, 0),
                                        QtCore.Q_ARG(str, "10"), QtCore.Q_ARG(int, 1))
        b = [x for x in bars() if x[2] == "E2_y"]
        check("percent of the data: a new column", len(b) == 1 and b[0][3].startswith("E2_") and t.numCols() == 4, b)

    @case
    def pdf_of_a_part():
        n = 20000
        t = table("E3", n)
        l = M.plot(t, "y", 1).activeLayer()
        l.addErrorBars("E3_y", t, "err")

        def size(name):
            f = tmpfile(name)
            l.exportVector(f)
            return os.path.getsize(f)
        full = size("full.pdf")
        l.setScale(2, 100, 110); l.setScale(0, 9000, 13000); l.replot()
        part = size("part.pdf")
        check("10 of 20000 points: a small file", part < full / 10, (part, full))
        l.setScale(2, 100000, 100010); l.replot()
        none = size("none.pdf")
        check("the 10 points are in it", part > none + 100, (part, none))


start(tests)
