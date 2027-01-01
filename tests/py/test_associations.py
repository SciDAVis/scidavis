"""Plot Associations: which columns a curve is drawn from, changed with the check boxes of the dialog."""
import os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *
from dialog_fields import W, QtCore, QtTest, call, with_dialog, button

Q = QtTest.QTest
X, Y, XERR, YERR = 1, 2, 3, 4                       # the columns of the table with the check boxes
LEFT = QtCore.Qt.MouseButton.LeftButton
KEY = QtCore.Qt.Key


def table(name="T", cols=("1", "2", "3", "4", "5"), rows=6):
    """Column c, row r holds 10 * c + r: a value tells where it comes from."""
    t = M.newTable(name, len(cols), rows)
    t.setColNames(list(cols)) if hasattr(t, "setColNames") else [t.setColName(i + 1, c) for i, c in enumerate(cols)]
    for c in range(1, len(cols) + 1):
        for r in range(1, rows + 1):
            t.setCell(c, r, 10 * c + r)
    return t


class Dialog:
    def __init__(self, d):
        self.d = d
        self.list = d.findChildren(W.QListWidget)[0]
        self.boxes = d.findChildren(W.QTableWidget)[0]

    def curves(self):
        return [self.list.item(i).text() for i in range(self.list.count())]

    def select(self, row):
        self.list.setCurrentRow(row)

    def row(self, column):
        return [i for i in range(self.boxes.rowCount()) if self.boxes.item(i, 0).text() == column][0]

    def box(self, column, kind):
        return self.boxes.cellWidget(self.row(column), kind)

    def set(self, column, kind):
        b = self.box(column, kind)
        Q.mouseClick(b, LEFT, pos=QtCore.QPoint(8, b.height() // 2))

    def ticks(self):
        """The ticked columns for every visible kind."""
        return [[self.boxes.item(i, 0).text() for i in range(self.boxes.rowCount()) if self.boxes.cellWidget(i, k).isChecked()]
                for k in range(1, 5) if not self.boxes.isColumnHidden(k)]

    def heads(self):
        return [self.boxes.horizontalHeaderItem(k).text() for k in range(1, 5) if not self.boxes.isColumnHidden(k)]


def associations(work, curve=0):
    return with_dialog(lambda: call("showPlotAssociations", QtCore.Q_ARG(int, curve)), lambda d: work(Dialog(d)))


def xy(g, curve):
    c = g.curve(curve)
    return [c.x(i) for i in range(c.dataSize())], [c.y(i) for i in range(c.dataSize())]


def titles(g):
    """The curves of the graph as the dialog Add/Remove Curves lists them."""
    return with_dialog(lambda: call("showCurvesDialog"), lambda d: [d.findChildren(W.QListWidget)[1].item(i).text() for i in range(g.numCurves())])


def col(c, rows=6):
    return [10 * c + r for r in range(1, rows + 1)]


def tests():
    @case
    def another_column():
        t = table()
        w = M.plot(t, ("2", "3"), 1)
        g = w.activeLayer()

        def look(d):
            check("every curve is in the list", d.curves() == ["T: 1(X),2(Y)", "T: 1(X),3(Y)"], d.curves())
            check("curves without errors: only X and Y", d.heads() == ["X", "Y"], d.heads())
            check("the ticks are the columns of the curve", d.ticks() == [["1"], ["2"]], d.ticks())
            d.select(1)
            check("and follow the chosen curve", d.ticks() == [["1"], ["3"]], d.ticks())
            d.set("4", Y)
            check("a click moves the tick", d.ticks() == [["1"], ["4"]], d.ticks())
            check("the list tells it", d.curves()[1] == "T: 1(X),4(Y)", d.curves())
            check("the graph waits for the button", xy(g, 1)[1] == col(3), xy(g, 1))
            button(d.d, "Update curves").click()
            check("Update curves: the curve is drawn from the other column", xy(g, 1) == (col(1), col(4)), xy(g, 1))
            check("the other curve stays", xy(g, 0) == (col(1), col(2)), xy(g, 0))
            d.set("4", Y)
            check("a tick cannot be taken away, only moved", d.ticks() == [["1"], ["4"]], d.ticks())
            d.select(0)
            d.set("5", X)
            button(d.d, "OK").click()
        associations(look)
        check("OK: another X", xy(g, 0) == (col(5), col(2)), xy(g, 0))
        check("the title of the curve follows", titles(g) == ["T_2", "T_4"], titles(g))

        def cancel(d):
            check("the dialog opens at the curve it is asked for", d.list.currentRow() == 1, d.list.currentRow())
            d.set("2", Y)
            button(d.d, "Cancel").click()
        associations(cancel, 1)
        check("Cancel changes nothing", xy(g, 1) == (col(1), col(4)), xy(g, 1))
        t.setCell(4, 1, 77)
        check("a curve follows its new column", xy(g, 1)[1][0] == 77, xy(g, 1))

    @case
    def keyboard():
        t = table("K")
        g = M.plot(t, "2", 1).activeLayer()

        def look(d):
            b = d.box("3", Y)
            b.setFocus()
            Q.keyClick(b, KEY.Key_Space)
            check("the space key ticks like a click", d.ticks() == [["1"], ["3"]] and d.curves() == ["K: 1(X),3(Y)"], (d.ticks(), d.curves()))
            Q.keyClick(d.box("3", Y), KEY.Key_Space)
            check("and cannot leave a curve without a column", d.ticks() == [["1"], ["3"]], d.ticks())
            button(d.d, "OK").click()
        associations(look)
        check("the graph has it", xy(g, 0)[1] == col(3), xy(g, 0))

    @case
    def error_bars():
        t = table("E")
        g = M.plot(t, "2", 1).activeLayer()
        g.addErrorBars("E_2", t, "4")

        def look(d):
            check("the error bars are in the list with their curve", d.curves() == ["E: 1(X),2(Y)", "E: 1(X),2(Y),4(yErr)"], d.curves())
            d.select(1)
            check("two more kinds of columns", d.heads() == ["X", "Y", "xErr", "yErr"], d.heads())
            check("the tick is in yErr", d.ticks() == [["1"], ["2"], [], ["4"]], d.ticks())
            d.set("5", YERR)
            check("another column of the errors", d.curves()[1] == "E: 1(X),2(Y),5(yErr)", d.curves())
            d.set("4", XERR)
            check("xErr takes the place of yErr", d.ticks() == [["1"], ["2"], ["4"], []], d.ticks())
            check("the list too", d.curves()[1] == "E: 1(X),2(Y),4(xErr)", d.curves())
            button(d.d, "Update curves").click()
            d.select(0)
            check("a curve without errors has two kinds again", d.heads() == ["X", "Y"], d.heads())
        associations(look)
        associations(lambda d: check("horizontal bars were set", d.curves()[1] == "E: 1(X),2(Y),4(xErr)", d.curves()))

        def master(d):
            d.set("3", Y)
            check("the error bars follow their curve in the list", d.curves() == ["E: 1(X),3(Y)", "E: 1(X),3(Y),4(xErr)"], d.curves())
            button(d.d, "OK").click()
        associations(master)
        check("the curve has the new column", xy(g, 0)[1] == col(3), xy(g, 0))
        check("the error bars stand at its points", xy(g, 1) == xy(g, 0), (xy(g, 0), xy(g, 1)))
        associations(lambda d: check("the dialog opened again tells the same", d.curves() == ["E: 1(X),3(Y)", "E: 1(X),3(Y),4(xErr)"], d.curves()))

    @case
    def error_bars_of_another_curve():
        t = table("O")
        g = M.plot(t, ("2", "3"), 1).activeLayer()
        g.addErrorBars("O_2", t, "4", 1)

        def move(d):
            d.select(2)
            d.set("3", Y)
            button(d.d, "OK").click()
        associations(move)
        check("the error bars went to the other curve", xy(g, 2)[1] == col(3), xy(g, 2))
        g.removeCurve("O_2")
        check("they stay when the first curve is deleted", titles(g) == ["O_3", "O_4"], titles(g))
        g.removeCurve("O_3")
        check("and go with the curve they belong to", g.numCurves() == 0, g.numCurves())

    @case
    def vectors():
        for name, heads, kinds in (("V", ["X", "Y", "xEnd", "yEnd"], "XY"), ("A", ["X", "Y", "Angle", "Magn."], "AM")):
            t = table(name)
            select_columns(t, [1, 2, 3, 4])
            call("plotVectXYXY" if kinds == "XY" else "plotVectXYAM")
            g = [x for x in M.app.windows() if x.metaObject().className() == "MultiLayer"][-1].activeLayer()
            first = "%s: 1(X),2(Y),3(%s),4(%s)" % ((name,) + tuple(kinds))

            def look(d):
                check(name + ": the four columns", d.curves() == [first], d.curves())
                check(name + ": their names", d.heads() == heads, d.heads())
                check(name + ": the ticks", d.ticks() == [["1"], ["2"], ["3"], ["4"]], d.ticks())
                d.set("5", XERR)
                d.set("3", YERR)
                d.set("4", Y)
                check(name + ": every one can be moved", d.ticks() == [["1"], ["4"], ["5"], ["3"]], d.ticks())
                button(d.d, "OK").click()
            associations(look)
            want = "%s: 1(X),4(Y),5(%s),3(%s)" % ((name,) + tuple(kinds))
            associations(lambda d: check(name + ": it is there when the dialog is opened again", d.curves() == [want], (d.curves(), want)))
            check(name + ": the points are of the new column", xy(g, 0) == (col(1), col(4)), xy(g, 0))

    @case
    def function_between():
        t = table("F")
        g = M.plot(t, "2", 1).activeLayer()
        g.insertFunctionCurve("x", 0, 50, 10)
        g.insertCurve(t, "F_3", 1)
        g.insertCurve(t, "F_4", 1)
        for i, name in ((0, "2"), (2, "3"), (3, "4")):
            associations(lambda d: check("curve %d of the graph is the chosen one" % i, d.list.currentItem().text() == "F: 1(X),%s(Y)" % name, d.list.currentItem().text()), i)

        def last(d):
            check("a function is not in the list", len(d.curves()) == 3, d.curves())
            d.select(2)
            d.set("5", Y)
            button(d.d, "OK").click()
        associations(last)
        check("the right curve is changed", xy(g, 3)[1] == col(5) and xy(g, 2)[1] == col(3), (xy(g, 2), xy(g, 3)))

    @case
    def only_a_function():
        t = table("N")
        g = M.plot(t, "2", 1).activeLayer()
        g.insertFunctionCurve("x", 0, 50, 10)
        g.removeCurve(0)

        def look(d):
            check("nothing to choose from", d.curves() == [], d.curves())
            button(d.d, "Update curves").click()
            button(d.d, "OK").click()
        associations(look)
        check("the function stays", g.numCurves() == 1, g.numCurves())

    @case
    def odd_names():
        t = table("T_", ("T__x", "a_b", "T_", "2"))
        g = M.plot(t, "a_b", 1).activeLayer()

        def look(d):
            check("names that repeat the name of the table", d.curves() == ["T_: T__x(X),a_b(Y)"], d.curves())
            d.set("T_", Y)
            button(d.d, "OK").click()
        associations(look)
        check("the column named like its table", xy(g, 0) == (col(1), col(3)), xy(g, 0))
        associations(lambda d: check("and in the dialog", d.ticks() == [["T__x"], ["T_"]], (d.curves(), d.ticks())))

    @case
    def two_tables():
        a, b = table("Pa"), table("Pb", ("1", "2", "z"))
        g = M.plot(a, "2", 1).activeLayer()
        g.insertCurve(b, "Pb_2", 1)

        def look(d):
            check("the first table has five columns", d.boxes.rowCount() == 5, d.boxes.rowCount())
            d.select(1)
            names = [d.boxes.item(i, 0).text() for i in range(d.boxes.rowCount())]
            check("the columns of the table of the curve", names == ["1", "2", "z"], names)
            check("its name is written", any(l.text() == "Pb" for l in d.d.findChildren(W.QLabel)))
            d.set("z", Y)
            d.select(0)
            d.set("5", Y)
            button(d.d, "OK").click()
        associations(look)
        check("both are changed, each from its table", (xy(g, 0)[1], xy(g, 1)[1]) == (col(5), col(3)), (xy(g, 0), xy(g, 1)))

    @case
    def curves_without_x():
        for name, style in (("Hist", 9), ("Pie", 5), ("Box", 13)):
            t = table(name)
            g = M.plot(t, "2", style).activeLayer()

            def look(d):
                check(name + ": one column", d.curves() == [name + ": 2"], d.curves())
                check(name + ": no X", d.heads() == ["Y"] and d.ticks() == [["2"]], (d.heads(), d.ticks()))
                d.set("3", Y)
                button(d.d, "OK").click()
            associations(look)
            if name != "Pie":                                           # this list is not for pies
                check(name + ": another column is taken", titles(g) == [name + "_3"], titles(g))
            associations(lambda d: check(name + ": also in the dialog", d.ticks() == [["3"]], (d.curves(), d.ticks())))

    @case
    def bars_of_another_table():
        a, b = table("Ma"), table("Mb")
        g = M.plot(a, ("2", "3"), 1).activeLayer()
        g.addErrorBars("Ma_2", b, "4")

        def look(d):
            check("the columns of the curve are named with their table", d.curves()[2] == "Mb: Ma_1(X),Ma_2(Y),4(yErr)", d.curves())
            d.select(2)
            d.set("5", YERR)
            button(d.d, "OK").click()
        associations(look)
        associations(lambda d: check("another column of errors, the same curve", d.curves()[2] == "Mb: Ma_1(X),Ma_2(Y),5(yErr)", d.curves()))


start(tests, "en")
