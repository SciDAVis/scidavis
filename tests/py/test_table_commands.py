"""Commands of the menus Table and Matrix and of the context menus: each does its work on the selected cells only,
an empty cell stays empty, and Undo brings everything back."""
import os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from table_case import *


def tests():
    A, B, C = [1, 2, None, 4], [10, None, 30, 40], ["a", "b", "c", "d"]
    old = clipboard()

    @case
    def clear_and_fill():
        t = table("Cl", A, B, C)
        was = cells(t)
        select(t, (1, 1), (2, 3))                               # two cells that are not in one rectangle
        call("clearSelection")
        want = [["", "2", "", "4"], ["10", "", "", "40"], C]
        check("clear: only the selected cells", cells(t) == want, cells(t))
        undone("clear", t, cells, was)
        call("undo")
        select(t, (1, 4), (3, 4))
        call("clearSelection")
        check("clear: cells of the last row", cells(t) == [["1", "2", "", ""], ["10", "", "30", "40"], ["a", "b", "c", ""]], cells(t))
        t = table("Fi", A, B, C)
        was = cells(t)
        select(t, (1, 1), (2, 4), (3, 2))
        command(t, "Row Numbers")
        check("row numbers: other cells stay, empty ones too", cells(t) == [["1", "2", "", "4"], ["10", "", "30", "4"], ["a", "2", "c", "d"]], cells(t))
        undone("row numbers", t, cells, was)
        call("undo")
        select(t, (1, 1), (1, 4))
        command(t, "Random Values")
        x = cells(t)
        check("random values: only the selected cells", x[1:] == was[1:] and x[0][1:3] == ["2", ""] and all(0 <= t.cell(1, r) < 1 for r in (1, 4)), x)

    @case
    def normalize():
        t = table("No", A, B, C)
        select(t, (1, 1, 2, 4))
        was = cells(t)
        entry(t, "Normalize Selection")
        check("normalize the selection by one maximum", cells(t)[:2] == [["0.025", "0.05", "", "0.1"], ["0.25", "", "0.75", "1"]], cells(t))
        undone("normalize the selection", t, cells, was)
        call("undo")
        entry(t, "Normalize Columns")
        check("normalize columns, each by its own", cells(t)[:2] == [["0.25", "0.5", "", "1"], ["0.25", "", "0.75", "1"]], cells(t))
        n = table("Ne", [-1, -2, -4], [0, 0, 0])
        select(n, (1, 1, 2, 3))
        entry(n, "Normalize Columns")
        check("a column without positive numbers is not wiped out", cells(n) == [["-1", "-2", "-4"], ["0", "0", "0"]], cells(n))

    @case
    def sorting():
        t = table("So", [3, None, -1, 2, 0], [30, 99, -10, 20, 0], ["c", "e", "a", "b", "z"])
        was = cells(t)

        def work(order, kind=None):
            def f(d):
                b = [x for x in d.findChildren(W.QComboBox)]
                for x in b:
                    for i in range(x.count()):
                        if x.itemText(i) in (order, "Together"):
                            x.setCurrentIndex(i)
                button(d, "Sort").click()
                if d.isVisible():
                    d.reject()
            return f
        command(t, "Sort Table", work("Ascending"))
        check("sort by the first column: an empty cell goes to the end", cells(t) == [["-1", "0", "2", "3", ""], ["-10", "0", "20", "30", "99"], ["a", "z", "b", "c", "e"]], cells(t))
        undone("sort", t, cells, was)
        call("undo")
        command(t, "Sort Table", work("Descending"))
        check("downwards: an empty cell is still at the end", cells(t) == [["3", "2", "0", "-1", ""], ["30", "20", "0", "-10", "99"], ["c", "b", "z", "a", "e"]], cells(t))

    @case
    def copy_and_paste():
        t = table("Co", A, B, ["one two", "b", "c", "d"])
        select(t, (1, 1, 3, 4))
        call("copySelection")
        text = clipboard()
        check("copied text", text == "1\t10\tone two\n2\t-\tb\n-\t30\tc\n4\t40\td", repr(text))
        n = table("Cn", [None] * 4, [None] * 4, ["", "", "", ""])
        n.column(2).setColumnMode("Text")
        select(n, (1, 1))
        call("pasteSelection")
        check("a copy is the same: spaces inside a text, empty cells", cells(n) == cells(t), cells(n))
        n = table("Pa", [7, 7, 7], [8, 8, 8], [9, 9, 9])
        was = cells(n)
        select(n, (1, 1))
        clipboard("\t1\r\n2\t3\r\n")                               # as Excel writes it
        call("pasteSelection")
        check("the first cell is empty: nothing is shifted", cells(n) == [["", "2", "7"], ["1", "3", "8"], ["9"] * 3], cells(n))
        undone("paste", n, cells, was)
        n = table("Pb", [7, 7], [8, 8])
        select(n, (2, 2))
        clipboard("1 2   3\n4 5 6\n7 8 9")
        call("pasteSelection")
        check("columns with spaces between them; the table grows", (n.numCols(), n.numRows()) == (4, 4)
              and cells(n)[1:] == [["8", "1", "4", "7"], ["", "2", "5", "8"], ["", "3", "6", "9"]], cells(n))
        names = [n.colName(c) for c in range(1, 5)] if hasattr(n, "colName") else []
        check("the new columns have different names", len(set(names)) == len(names), names)
        c = table("Cu", A, B)
        select(c, (1, 1, 1, 2))
        call("cutSelection")
        check("cut", clipboard() == "1\n2" and cells(c) == [["", "", "", "4"], ["10", "", "30", "40"]], (clipboard(), cells(c)))

    @case
    def rows_and_columns():
        t = table("Ro", A, B, C)
        was = cells(t)
        command(t, "Dimensions", lambda d: ([b.setValue(v) for b, v in zip(d.findChildren(W.QSpinBox), (2, 3))], d.accept()))
        check("dimensions", sorted((t.numRows(), t.numCols())) == [2, 3], (t.numRows(), t.numCols()))
        command(t, "Add Column")
        check("add a column", t.numCols() in (3, 4), t.numCols())
        command(t, "Clear Table")
        check("clear the table", all(x == "" for c in cells(t) for x in c), cells(t))
        g = table("Go", *[[1] * 30] * 6)
        command(g, "Go to Cell", *[lambda d, v=v: (d.setIntValue(v), d.accept()) for v in (5, 27)])
        i = view(g).currentIndex()
        check("go to a cell", (i.column(), i.row()) == (4, 26), (i.column(), i.row()))

    @case
    def matrix_commands():
        rows = [[1, 2, 3], [4, 5, 6]]
        m = matrix("Ma", rows)
        for text, want in (("Transpose", [[1, 4], [2, 5], [3, 6]]), ("Mirror Horizontally", [[3, 2, 1], [6, 5, 4]]), ("Mirror Vertically", [[4, 5, 6], [1, 2, 3]]),
                           ("Clear Matrix", [[0] * 3] * 2)):
            command(m, text)
            check(text, values(m) == want, values(m))
            undone(text, m, values, rows)
            call("undo")
        select(m, (1, 1), (3, 2))
        call("clearSelection")
        check("clear: only the selected cells", values(m) == [[0, 2, 3], [4, 5, 0]], values(m))
        call("undo")
        select(m, (1, 1, 3, 2))
        call("copySelection")
        n = matrix("Mb", [[0]])
        select(n, (1, 1))
        call("pasteSelection")
        check("copy and paste, the matrix grows", values(n) == rows, values(n))
        n = matrix("Mc", [[0, 0], [0, 0]])
        select(n, (1, 1))
        clipboard("1\t2\r\n3\t4\r\n")
        call("pasteSelection")
        check("the last line end of Excel is not a row", values(n) == [[1, 2], [3, 4]], values(n))
        for x in (0.1, 1 / 3, 1e-300, -2.5e17):
            n.setCell(1, 1, x)
            select(n, (1, 1)); call("copySelection")
            select(n, (2, 2)); call("pasteSelection")
            check("%r is copied with all its digits" % x, abs(n.cell(2, 2) - x) <= 1e-15 * abs(x), n.cell(2, 2))

    @case
    def conversions():
        rows = [[1, 2, 3], [4, 5, 6]]
        m = matrix("Cv", rows)
        t = [w for w in new_windows(lambda: command(m, "Convert to Table"), "Table")]
        check("matrix to table", len(t) == 1 and [[t[0].cell(c, r) for c in (1, 2, 3)] for r in (1, 2)] == rows, t)
        n = new_windows(lambda: command(t[0], "Convert to Matrix"), "Matrix")
        check("table to matrix", len(n) == 1 and values(n[0]) == rows, n and values(n[0]))
        for w, slot in ((t[0], "convertMatrixToTable"), (m, "convertTableToMatrix")):
            activate(w)
            check(slot + "() with a window of another kind does nothing", not new_windows(lambda: call(slot)))
        for w in (m, t[0]):                                     # not a 3D plot
            activate(w)
            got = drive(lambda: call("change3DMatrix"), lambda d: (d.windowTitle(), d.reject()))
            check("the choice of a matrix with a %s in front: no crash" % w.metaObject().className(), got[0][0] == "Choose matrix to plot", got)

    clipboard(old)


start(tests, lang="en")
