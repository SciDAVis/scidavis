"""Matrices by hand: the menus of the right button, rows and columns, control tabs, widths, dialogs, images, wrong input."""
import os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from context_menu import *

ROWS = [[1, 2, 3, 4], [5, 6, 7, 8], [9, 10, 11, 12]]
P = QtCore.QPoint


def tests():
    old = clipboard()

    def fresh(name, rows=ROWS):
        return matrix(name, rows)

    def field(m, name):
        return m.findChild(W.QWidget, name)

    def cell_pos(v, r, c):
        return v.visualRect(v.model().index(r - 1, c - 1)).center()

    @case
    def menus():
        m = fresh("Mm")
        v = view(m)
        select(m, (1, 1, 2, 1))
        got = menu(lambda: right_click(v, cell_pos(v, 1, 1)), "Clear")
        check("menu of the cells", all(x in got for x in ("Cut", "Copy", "Paste", "Clear", "Select All", "Clear Matrix", "Assign Formula", "Go to Cell")), got)
        check("clear by the menu", values(m) == [[0, 0, 3, 4]] + ROWS[1:], values(m))
        undone("clear by the menu", m, values, ROWS)
        call("undo")
        h = v.horizontalHeader()
        select(m, (2, 1, 2, 3))
        got = menu(lambda: right_click(h, P(h.sectionViewportPosition(1) + 5, 5)), "Remove Columns")
        check("menu of the columns", got == ["Insert Empty Columns", "Remove Columns", "Clear Columns", "Set Coordinates"], got)
        check("remove a column by the menu", values(m) == [[r[0]] + r[2:] for r in ROWS], values(m))
        call("undo")
        h = v.verticalHeader()
        select(m, (1, 2, 4, 2))
        got = menu(lambda: right_click(h, P(5, h.sectionViewportPosition(1) + 5)), "Insert Empty Rows")
        check("menu of the rows", got == ["Insert Empty Rows", "Remove Rows", "Clear Rows", "Set Coordinates"], got)
        check("insert a row by the menu", values(m) == [ROWS[0], [0] * 4, ROWS[1], ROWS[2]], values(m))
        call("undo")

    @case
    def rows_and_columns():
        m = fresh("Mr")
        cut = lambda gone: [r for i, r in enumerate(ROWS) if i not in gone]
        col = lambda f: [f(r) for r in ROWS]
        for text, sel, want in (
                ("Insert Empty Rows", ((1, 1, 4, 1), (1, 3, 4, 3)), [[0] * 4, ROWS[0], ROWS[1], [0] * 4, ROWS[2]]),
                ("Remove Rows", ((1, 1, 4, 1), (1, 3, 4, 3)), cut((0, 2))),
                ("Remove Rows", ((1, 2, 4, 3),), cut((1, 2))),
                ("Clear Rows", ((1, 1, 4, 1), (1, 3, 4, 3)), [[0] * 4, ROWS[1], [0] * 4]),
                ("Insert Empty Columns", ((1, 1, 1, 3), (3, 1, 4, 3)), col(lambda r: [0, r[0], r[1], 0, 0, r[2], r[3]])),
                ("Remove Columns", ((1, 1, 1, 3), (3, 1, 3, 3)), col(lambda r: [r[1], r[3]])),
                ("Clear Columns", ((2, 1, 2, 1), (4, 1, 4, 3)), col(lambda r: [r[0], 0, r[2], 0])),
                ("Add Rows", ((1, 1, 1, 2),), ROWS + [[0] * 4] * 2),
                ("Add Columns", ((1, 1, 1, 2),), col(lambda r: r + [0])),
                ("Add Columns", ((1, 1, 3, 1),), col(lambda r: r + [0] * 3))):
            select(m, *sel)
            entry(m, text)
            check(text, values(m) == want, values(m))
            undone(text, m, values, ROWS)
            call("undo")
        select(m, (1, 1, 4, 3))
        entry(m, "Remove Columns")
        check("all the columns are removed", m.numCols() == 0, m.numCols())
        call("undo")
        check("and come back", values(m) == ROWS, values(m))

    @case
    def cut_and_paste():
        m = fresh("Mu")
        select(m, (2, 1, 3, 2))
        entry(m, "Cut")
        check("cut", clipboard() == "2\t3\n6\t7" and values(m) == [[1, 0, 0, 4], [5, 0, 0, 8], ROWS[2]], (clipboard(), values(m)))
        undone("cut", m, values, ROWS)
        call("undo")
        select(m, (4, 3))
        entry(m, "Paste")
        check("paste makes the matrix larger", values(m) == [[1, 2, 3, 4, 0], [5, 6, 7, 8, 0], [9, 10, 11, 2, 3], [0, 0, 0, 6, 7]], values(m))
        undone("paste", m, values, ROWS)
        call("undo")
        select(m, (1, 1, 2, 3))
        clipboard("7\nx\t8\n\t9\n5")
        entry(m, "Paste")
        check("paste into a selection: only there, no number is 0", values(m) == [[7, 2, 3, 4], [0, 8, 7, 8], [0, 9, 11, 12]], values(m))
        call("undo")

    @case
    def copied_part():
        m = fresh("Ms")
        select(m, (1, 1), (3, 2))
        entry(m, "Copy")
        check("cells that are not selected are empty in the clipboard", clipboard() == "1\t\t\n\t\t7", repr(clipboard()))

    @case
    def whole():
        m = fresh("Mw")
        select(m, (1, 1))
        entry(m, "Select All")
        check("select all", len(view(m).selectionModel().selectedIndexes()) == 12)
        entry(m, "Go to Cell", *[lambda d, x=x: (d.setIntValue(x), d.accept()) for x in (4, 3)])
        i = view(m).currentIndex()
        check("go to a cell", (i.row(), i.column()) == (2, 3), (i.row(), i.column()))
        entry(m, "Go to Cell", lambda d: d.reject())
        i = view(m).currentIndex()
        check("go to a cell: Cancel", (i.row(), i.column()) == (2, 3))
        size = lambda m: (m.numRows(), m.numCols())
        entry(m, "Dimensions", *[lambda d, x=x: (d.setIntValue(x), d.accept()) for x in (2, 5)])
        check("dimensions", size(m) == (5, 2) and values(m)[2] == [9, 10], (size(m), values(m)))
        undone("dimensions", m, values, ROWS)
        call("undo")

    @case
    def tabs():
        m = fresh("Mt")
        tab, box = field(m, "tab_widget"), field(m, "tab_widget").parentWidget()
        for text, n in (("Set Coordinates", 0), ("Set Display Format", 1), ("Assign Formula", 2)):
            box.setVisible(False)
            entry(m, text)
            check(text + " shows its page", box.isVisibleTo(m) and tab.currentIndex() == n, (box.isVisibleTo(m), tab.currentIndex()))
        entry(m, "Hide Controls")
        check("hide the controls", not box.isVisibleTo(m))
        entry(m, "Show Controls")
        check("show the controls", box.isVisibleTo(m))
        xy = lambda m: [m.xStart(), m.xEnd(), m.yStart(), m.yEnd()]
        was = xy(m)
        for name, x in (("first_col_spinbox", -1.5), ("last_col_spinbox", 6), ("first_row_spinbox", 2), ("last_row_spinbox", 0)):
            field(m, name).setValue(x)
        field(m, "button_set_coordinates").click()
        head = lambda m: [view(m).model().headerData(k, o, QtCore.Qt.ItemDataRole.DisplayRole) for o, n in ((QtCore.Qt.Orientation.Horizontal, 4), (QtCore.Qt.Orientation.Vertical, 3)) for k in range(n)]
        check("coordinates", xy(m) == [-1.5, 6, 2, 0], xy(m))
        undone("coordinates", m, xy, was)
        call("undo")
        check("the fields follow Undo", [field(m, n).value() for n in ("first_col_spinbox", "last_col_spinbox", "first_row_spinbox", "last_row_spinbox")] == was, was)
        call("redo")
        f = field(m, "format_box")
        looks = lambda m: (m.text(1, 2), head(m)[1])
        before = looks(m)
        f.setCurrentIndex(1)
        field(m, "digits_box").setValue(3)
        check("the example", "1.001e+02" in field(m, "type_info").toPlainText(), field(m, "type_info").toPlainText())
        field(m, "button_set_format").click()
        check("format", looks(m) == ("2.000e+00", "2 (1.000e+00)"), looks(m))
        undone("format, one step", m, looks, before)
        check("the fields follow the format", (f.currentIndex(), field(m, "digits_box").value()) == (1, 3), (f.currentIndex(), field(m, "digits_box").value()))

    @case
    def widths():
        m = fresh("Ml")
        activate(m)
        v = view(m)
        h, u = v.horizontalHeader(), v.verticalHeader()
        look = lambda o: [o.sectionSize(k) for k in range(o.count())]
        w, t = h.sectionSize(0), u.sectionSize(0)
        select(m, (1, 1, 2, 3))
        h.resizeSection(0, w + 30)
        check("a selected column takes the others along", look(h) == [w + 30] * 2 + [w] * 2, look(h))
        h.resizeSection(3, w + 50)
        check("another column is alone", look(h) == [w + 30] * 2 + [w, w + 50], look(h))
        select(m, (1, 1, 4, 2))
        u.resizeSection(1, t + 9)
        check("selected rows", look(u) == [t + 9, t + 9, t], look(u))
        u.resizeSection(2, t + 20)
        check("another row is alone", look(u) == [t + 9, t + 9, t + 20], look(u))
        sizes = look(h), look(u)
        select(m, (2, 1, 2, 3))
        entry(m, "Remove Columns")
        check("a column is removed with its width", look(h) == [w + 30, w, w + 50], look(h))
        call("undo")
        select(m, (1, 2, 4, 2))
        entry(m, "Remove Rows")
        call("undo")
        check("Undo brings the sizes back", (look(h), look(u)) == sizes, (look(h), look(u), sizes))
        f = tmpfile("sizes.sciprj")
        M.rootFolder().save(f)
        n = [x for x in new_windows(lambda: M.app.appendProject(f), "Matrix") if x.numCols() == 4 and x.text(1, 1) == m.text(1, 1)]
        v2 = [view(x) for x in n]
        check("the sizes are saved", any((look(x.horizontalHeader()), look(x.verticalHeader())) == sizes for x in v2), [(look(x.horizontalHeader()), look(x.verticalHeader())) for x in v2])

    @case
    def typing():
        m = matrix("Mk", [[1 / 3, 2], [3, 4]])
        activate(m)
        v = view(m)
        edit = lambda r, c, text: v.model().setData(v.model().index(r - 1, c - 1), text, QtCore.Qt.ItemDataRole.EditRole)
        edit(1, 1, m.text(1, 1))
        check("a cell that was only opened keeps its digits", m.cell(1, 1) == 1 / 3, m.cell(1, 1))
        edit(1, 2, "2.5")
        check("a number", m.cell(1, 2) == 2.5, m.cell(1, 2))
        edit(1, 2, "i+j*10")
        check("a formula", m.cell(1, 2) == 21, m.cell(1, 2))
        drive(lambda: edit(1, 2, "2*(3"))
        check("a mistake leaves the old number", m.cell(1, 2) == 21, (m.cell(1, 2), boxes))
        v.setCurrentIndex(v.model().index(0, 0))
        Q.keyClick(v, KEY.Key_Return)
        a = v.currentIndex()
        Q.keyClick(v, KEY.Key_Return)
        b = v.currentIndex()
        check("Enter goes down and stops at the last row", (a.row(), b.row(), b.column()) == (1, 1, 0), (a.row(), b.row()))

    @case
    def images():
        from PyQt6 import QtGui as G
        img = G.QImage(4, 3, G.QImage.Format.Format_RGB32)
        grey = [[10, 20, 30, 40], [50, 60, 70, 80], [90, 100, 110, 120]]
        for y, r in enumerate(grey):
            for x, g in enumerate(r):
                img.setPixelColor(x, y, G.QColor(g, g, g))
        f = tmpfile("grey.png")
        img.save(f)
        m = matrix("Mi", [[1, 2], [3, 4]])
        activate(m)
        entry(m, "Import Image", choose_files(f))
        check("a picture into the matrix", sorted(values(m)) == sorted(grey) and [r[0] for r in values(m)] == [90, 50, 10], values(m))
        undone("a picture", m, values, [[1, 2], [3, 4]])
        call("undo")
        bad = tmpfile("bad.png")
        open(bad, "w").write("no picture")
        entry(m, "Import Image", choose_files(bad))
        check("not a picture: a message, nothing is changed", len(boxes) == 1 and "bad.png" in boxes[0] and values(m) == [[1, 2], [3, 4]], boxes)
        entry(m, "Import Image", lambda d: d.reject())
        check("Cancel", values(m) == [[1, 2], [3, 4]])

    @case
    def scripts():
        m = fresh("Mp")
        check("a column and a row", list(m.column(1, 0, 2)) == [2, 6, 10] and list(m.row(2, 1, 3)) == [10, 11, 12], (list(m.column(1, 0, 2)), list(m.row(2, 1, 3))))
        m.setColumn(0, 1, [50.0, 90.0])
        m.setRow(0, 2, [30.0, 40.0])
        check("set them", values(m) == [[1, 2, 30, 40], [50, 6, 7, 8], [90, 10, 11, 12]], values(m))
        for name, f in (("column", lambda: m.column(9, 0, 1)), ("rows of a column", lambda: m.column(0, 0, 9)), ("row", lambda: m.row(-1, 0, 1)),
                        ("set a column", lambda: m.setColumn(0, 2, [1.0, 2.0])), ("set a row", lambda: m.setRow(7, 0, [1.0]))):
            try:
                f()
                got = "no error"
            except (ValueError, IndexError):
                got = "error"
            check("outside of the matrix: " + name, got == "error", got)
        check("nothing is changed by the mistakes", values(m) == [[1, 2, 30, 40], [50, 6, 7, 8], [90, 10, 11, 12]], values(m))

    clipboard(old)


start(tests, lang="en")
