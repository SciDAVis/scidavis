"""Plot Wizard and the dialog of error bars: from the menu to the graph."""
import os, sys, math, statistics
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from file_dialogs import *

PROJ = tmpfile("wizard.sciprj")


def table(name, *columns, names=(), rows=0):
    t = M.newTable(name, len(columns), rows or max(len(c) for c in columns))
    for k, c in enumerate(columns):
        if k < len(names):
            t.setColName(k + 1, names[k])
        for i, v in enumerate(c):
            if v is not None:
                t.setCell(k + 1, i + 1, v)
    return t


def error_lines(name):
    """The error bars of a table in the saved project: (direction, x, y, errors)."""
    M.rootFolder().save(PROJ)
    return [tuple(l.split("\t")[1:5]) for l in open(PROJ, encoding="utf-8").read().splitlines() if l.startswith("ErrorBars") and name + "_" in l]


def press(d, letter):
    [b for b in d.findChildren(W.QPushButton) if b.text().replace("&", "") == "<->" + letter][0].click()


def lists(d):
    a, b = d.findChildren(W.QListWidget)
    return (a, b) if a.parent() is not d else (b, a)           # columns, curves


def wizard(*curves, close=True):
    """Curves as (table, (button, column), ...)."""
    def work(d):
        columns, plots = lists(d)
        for t, *parts in curves:
            c = d.findChildren(W.QComboBox)[0]
            c.setCurrentText(t); c.textActivated.emit(t)
            button(d, "New curve").click()
            for letter, name in parts:
                columns.setCurrentItem(columns.findItems(name, QtCore.Qt.MatchFlag.MatchExactly)[0])
                press(d, letter)
        text = [plots.item(i).text() for i in range(plots.count())]
        button(d, "Plot").click()
        if d.isVisible():
            d.reject()
        return text
    return work


def tests():
    @case
    def columns_of_the_table():
        table("W", [1, 2, 3], [4, 5, 6], names=("x", "y")); table("W2", [1, 2], [3, 4], names=("p", "q")); table("W_a", [1, 2], [3, 4], names=("m", "n"))

        def work(d):
            columns, plots = lists(d)
            got = {}
            for t in ("W", "W2", "W_a"):
                c = d.findChildren(W.QComboBox)[0]
                c.setCurrentText(t); c.textActivated.emit(t)
                got[t] = [columns.item(i).text() for i in range(columns.count())]
            d.reject()
            return got
        got = drive(lambda: call("showPlotWizard"), work)[0]
        check("each table has its own columns, also with names alike", got == {"W": ["x", "y"], "W2": ["p", "q"], "W_a": ["m", "n"]}, got)

    @case
    def curves():
        table("C1", [1, 2, 3], [4, 5, 6], [7, 8, 9], names=("x", "y", "z")); table("C2", [1, 2], [30, 40], names=("p", "q"))
        new = new_windows(lambda: drive(lambda: call("showPlotWizard"), wizard(
            ("C1", ("X", "x"), ("Y", "y")), ("C1", ("X", "x"), ("Y", "z")), ("C2", ("X", "p"), ("Y", "q")))))
        check("one graph", len(new) == 1 and new[0].metaObject().className() == "MultiLayer", new)
        l = new[0].activeLayer()
        check("the curves in the order of the list", l.curveNames() == ["C1_y", "C1_z", "C2_q"], l.curveNames())
        c = l.curve(2)
        check("the points of the last one", [(c.x(i), c.y(i)) for i in range(c.dataSize())] == [(1, 30), (2, 40)], c.dataSize())

    @case
    def error_columns():
        table("E", [1, 2, 3], [4, 5, 6], [.1, .2, .3], names=("x", "y", "s"))
        new = new_windows(lambda: drive(lambda: call("showPlotWizard"), wizard(
            ("E", ("X", "x"), ("Y", "y"), ("yErr", "s")), ("E", ("X", "x"), ("Y", "y"), ("xErr", "s")))))
        check("the curve once, both error bars", len(new) == 1 and error_lines("E") == [("1", "E_x", "E_y", "E_s"), ("0", "E_x", "E_y", "E_s")]
              and new[0].activeLayer().curveNames().count("E_y") == 1, (error_lines("E"), new and new[0].activeLayer().curveNames()))

    @case
    def three_dimensions():
        if W.QApplication.platformName() == "offscreen":
            return
        table("Z", [1, 2, 3], [4, 5, 6], [7, 8, 9], names=("x", "y", "z"))
        new = new_windows(lambda: drive(lambda: call("showPlotWizard"), wizard(
            ("Z", ("X", "x"), ("Y", "y"), ("Z", "z")), ("Z", ("X", "x"), ("Z", "z")))), "Graph3D")
        check("a 3D plot and a ribbon", len(new) == 2, new)

    @case
    def wrong_steps():
        table("Q", [1, 2], [3, 4], names=("x", "y"))
        drive(lambda: call("showPlotWizard"), lambda d: (button(d, "Plot").click(), press(d, "X"), d.reject()))
        check("without a curve: messages", len(boxes) == 2, boxes)
        for name, parts in (("Y before X", (("Y", "y"),)), ("X twice", (("X", "x"), ("X", "y"))), ("Y twice", (("X", "x"), ("Y", "y"), ("Y", "x"))),
                            ("errors before Y", (("X", "x"), ("yErr", "y"))), ("Z before X", (("Z", "y"),)),
                            ("errors twice", (("X", "x"), ("Y", "y"), ("yErr", "y"), ("xErr", "y"))), ("errors in 3D", (("X", "x"), ("Y", "y"), ("Z", "y"), ("yErr", "y")))):
            def work(d):
                columns, plots = lists(d)
                c = d.findChildren(W.QComboBox)[0]
                c.setCurrentText("Q"); c.textActivated.emit("Q")
                button(d, "New curve").click()
                for letter, column_ in parts:
                    columns.setCurrentItem(columns.findItems(column_, QtCore.Qt.MatchFlag.MatchExactly)[0])
                    press(d, letter)
                d.reject()
            drive(lambda: call("showPlotWizard"), work)
            check(name + ": one message", len(boxes) == 1, boxes)
        n = len(windows())
        drive(lambda: call("showPlotWizard"), wizard(("Q",)))
        check("a curve without columns: a message, no graph", len(boxes) == 1 and len(windows()) == n, (boxes, len(windows()) - n))
        drive(lambda: call("showPlotWizard"), wizard(("Q", ("X", "x"))))
        check("a curve without Y: a message, no graph", len(boxes) == 1 and len(windows()) == n, (boxes, len(windows()) - n))

        def deleted(d):
            button(d, "New curve").click(); button(d, "Delete curve").click()
            n = lists(d)[1].count()
            d.reject()
            return n
        check("Delete curve", drive(lambda: call("showPlotWizard"), deleted) == [0])

    def bars(t, g, source, value=None, direction="Y Error Bars", column_=None):
        def work(d):
            box(d, source).setChecked(True)
            box(d, direction).setChecked(True)
            if value is not None:
                d.findChildren(W.QLineEdit)[0].setText(value)
            if column_:
                c = [c for c in d.findChildren(W.QComboBox) if c.findText(column_) >= 0][-1]
                c.setCurrentText(column_)
            button(d, "Add").click()
            d.reject()
        activate(g)
        drive(lambda: call("addErrorBars"), work)

    def text_of(t, c):
        return [t.text(c, r + 1) for r in range(t.numRows())]

    @case
    def percent():
        t = table("P", [1, 2, 3], [10, -20, 30], names=("x", "y"), rows=5)
        g = M.plot(t, "y", 1)
        for value, want in (("5", [.5, 1, 1.5]), ("2,5", [.25, .5, .75]), ("2.5", [.25, .5, .75])):
            n = t.numCols()
            bars(t, g, "Percent", value)
            check("%s percent: a new column" % value, t.numCols() == n + 1, t.numCols())
            got = [abs(t.cell(n + 1, r)) for r in (1, 2, 3)]
            near_list("%s percent of the values" % value, got, want, 1e-12)
            check("no errors for empty rows", text_of(t, n + 1)[3:] == ["", ""], text_of(t, n + 1))
        check("the errors are not negative", all(t.cell(3, r) >= 0 for r in (1, 2, 3)), text_of(t, 3))
        check("three error bars on the graph", len(error_lines("P")) == 3, error_lines("P"))
        n = t.numCols()
        bars(t, g, "Percent", "abc")
        check("not a number: a message, no column", t.numCols() == n and len(boxes) == 1, (t.numCols() - n, boxes))

    @case
    def deviation():
        ys = [10, 12, 15, 11]
        t = table("D", [1, 2, 3, 4], ys, names=("x", "y"), rows=30)
        g = M.plot(t, "y", 1)
        bars(t, g, "Standard")
        near("the standard deviation of the 4 values, not of 30 rows", t.cell(3, 1), statistics.stdev(ys), 1e-12)
        bars(t, g, "Standard", direction="X Error Bars")
        near("the deviation of x", t.cell(4, 1), statistics.stdev([1, 2, 3, 4]), 1e-12)
        check("directions", [e[0] for e in error_lines("D")] == ["1", "0"], error_lines("D"))

    @case
    def from_a_column():
        t = table("K", [1, 2, 3], [4, 5, 6], [.1, .2, .3], names=("x", "y", "s"))
        g = M.plot(t, "y", 1)
        bars(t, g, "Existing column", column_="s")
        check("errors from a column", error_lines("K") == [("1", "K_x", "K_y", "K_s")], error_lines("K"))
        t.column("s").setColumnMode("Text")
        bars(t, g, "Existing column", column_="s")
        check("a text column is refused, the message comes once", len(boxes) == 1, boxes)

    @case
    def nothing_to_do():
        g = M.newGraph("Empty0")
        activate(g)
        drive(lambda: call("addErrorBars"))
        check("a graph without curves: a message", len(boxes) == 1, boxes)


start(tests, lang="en")
