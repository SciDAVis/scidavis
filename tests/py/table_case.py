"""Tables and matrices for the tests: made from lists, selected, driven by the entries of their menus."""
from file_dialogs import *

SM = QtCore.QItemSelectionModel


def view(w):
    return [v for v in w.findChildren(W.QTableView) if v.metaObject().className() in ("TableViewWidget", "MatrixViewWidget")][0]


def select(w, *cells):
    """Cells (column, row), or ranges (column, row, column, row); all from 1."""
    activate(w)
    v = view(w)
    m, s = v.model(), v.selectionModel()
    v.setFocus()
    s.clear()
    for c in cells:
        a, b = c[:2], c[-2:]
        s.select(QtCore.QItemSelection(m.index(a[1] - 1, a[0] - 1), m.index(b[1] - 1, b[0] - 1)), SM.SelectionFlag.Select)
    s.setCurrentIndex(m.index(cells[0][1] - 1, cells[0][0] - 1), SM.SelectionFlag.NoUpdate)


def command(w, text, *works):
    """An entry of the menu of the window (Table or Matrix) or its context menus."""
    activate(w)

    def walk(menu):
        for a in menu.actions():
            if a.menu():
                yield from walk(a.menu())
            else:
                yield a
    for a in walk(M.app.menuBar()):
        if a.text().replace("&", "") == text:
            drive(a.trigger, *works)
            return
    raise AssertionError("no command " + text)


def entry(w, text, *works):
    """An entry of the context menu of the table: its actions belong to the view."""
    v = view(w)
    found = [a for o in (v, v.parent(), w) for a in o.actions() if a.text().replace("&", "") == text]
    if not found:
        raise AssertionError((text, [a.text() for o in (v, v.parent(), w) for a in o.actions()]))
    drive(found[0].trigger, *works) if works else found[0].trigger()


def cells(t):
    return [[t.text(c, r) for r in range(1, t.numRows() + 1)] for c in range(1, t.numCols() + 1)]


def table(name, *cols):
    """None is an empty cell, a column with strings is a column of text."""
    t = M.newTable(name, len(cols), max(len(c) for c in cols))
    for k, col in enumerate(cols):
        if any(isinstance(v, str) for v in col):
            t.column(k).setColumnMode("Text")
        for i, v in enumerate(col):
            if v is not None:
                (t.setText if isinstance(v, str) else t.setCell)(k + 1, i + 1, v)
    return t


def values(m):
    return [[m.cell(r, c) for c in range(1, m.numCols() + 1)] for r in range(1, m.numRows() + 1)]


def matrix(name, rows):
    m = M.newMatrix(name, len(rows), len(rows[0]))
    for r, row in enumerate(rows):
        for c, v in enumerate(row):
            m.setCell(r + 1, c + 1, float(v))
    return m


def undone(name, w, look, before):
    after = look(w)
    call("undo")
    check(name + ": Undo", look(w) == before, look(w))
    call("redo")
    check(name + ": Redo", look(w) == after, look(w))


def clipboard(text=None):
    c = W.QApplication.clipboard()
    if text is not None:
        c.setText(text)
    return c.text()
