"""Printing: every kind of window gives pages with something on them (into a PDF file instead of a printer)."""
import os, re, sys, zlib
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *
from dialog_fields import opengl, call, W, QtCore, QtTest


def printed(name, action):
    """(number of pages, bytes of the drawing commands of the pages) of what action() prints."""
    f = tmpfile("print-%s.pdf" % name)
    if os.path.exists(f):
        os.remove(f)
    app = W.QApplication.instance()
    app.setProperty("printToFile", f)
    try:
        action()
    finally:
        app.setProperty("printToFile", "")
    if not os.path.exists(f):
        return 0, 0
    with open(f, "rb") as h:
        raw = h.read()
    size = 0
    for s in re.findall(rb"stream\r?\n(.*?)\r?\nendstream", raw, re.S):
        try:
            size += len(zlib.decompress(s))
        except zlib.error:
            size += len(s)
    return len(re.findall(rb"/Type\s*/Page\b(?!s)", raw)), size


def by_menu(w):
    """The window is the active one and Print is chosen."""
    w.show()
    w.setFocus()
    QtTest.QTest.qWait(50)
    call("print")


def table(rows, name="Pr"):
    t = M.newTable(name, 2, rows)
    for i in range(rows):
        t.setCell(1, i + 1, i)
        t.setCell(2, i + 1, i * i)
    return t


def tests():
    @case
    def tables():
        t = table(20)
        few = printed("table", lambda: by_menu(t))
        check("a table: one page", few[0] == 1, few)
        long = table(400, "Long")
        many = printed("long", lambda: by_menu(long))
        check("a long table: several pages", many[0] > 1, many)
        check("a long table: more is drawn than for a short one", many[1] > 5 * few[1], (few, many))

    @case
    def matrix():
        m = M.newMatrix("PrM", 12, 12)
        for r in range(12):
            for c in range(12):
                m.setCell(c + 1, r + 1, r * c)
        p = printed("matrix", lambda: by_menu(m))
        check("a matrix: a page with the numbers", p[0] == 1 and p[1] > 500, p)

    @case
    def notes():
        for name in ("plain", "script.py", "text.md"):
            n = M.newNote(name)
            n.setText("first line\nx = 1\n" * 10)
            p = printed("note", lambda: by_menu(n))
            check("a note %s: a page with the text" % name, p[0] == 1 and p[1] > 300, p)
            n.setText("line\n" * 500)
            p = printed("note", lambda: by_menu(n))
            check("a long note %s: several pages" % name, p[0] > 1, p)

    @case
    def graphs():
        g = M.plot(table(8, "G1"), "2", 1)
        one = printed("graph", lambda: by_menu(g))
        check("a graph: a page", one[0] == 1 and one[1] > 1000, one)
        layer = printed("layer", g.activeLayer().printDialog)
        check("one layer: a page", layer[0] == 1 and layer[1] > 1000, layer)
        g.addLayer()
        g.activeLayer().insertCurve(M.app.table("G1"), "G1_2", 1)
        g.arrangeLayers(True)
        for w in g.layers():
            check("a layer is on the page of the window after Arrange", w.x() >= 0 and w.y() >= 0 and w.width() > 50 and w.height() > 50, w.geometry().getRect())
        two = printed("layers", lambda: by_menu(g))
        check("two layers: on the same page, more is drawn", two[0] == 1 and two[1] > one[1], (one, two))

    @case
    def all_plots():
        n = len([w for w in M.app.windows() if w.metaObject().className() == "MultiLayer"])
        M.plot(table(8, "G2"), "2", 1)
        p = printed("all", lambda: call("printAllPlots"))
        check("all plots: each on its own page, no empty one", p[0] == n + 1, (p, n + 1))

    @case
    def plot3d():
        if W.QApplication.platformName() == "offscreen":        # no OpenGL there, not even a window
            return
        m = M.newMatrix("Surf", 10, 10)
        for r in range(10):
            for c in range(10):
                m.setCell(c + 1, r + 1, (r - 5) ** 2 + (c - 5) ** 2)
        m.show()
        QtTest.QTest.qWait(50)
        call("plot3DWireframe")
        g = [w for w in M.app.windows() if w.metaObject().className() == "Graph3D"][0]
        here = os.path.join(os.getcwd(), "scidavis.png")
        before = os.path.exists(here)
        found = []

        def close():
            b = W.QApplication.activeModalWidget()
            if isinstance(b, W.QMessageBox):
                found.append(b.text()); b.close()
        timer = QtCore.QTimer(); timer.timeout.connect(close); timer.start(50)
        p = printed("3d", lambda: by_menu(g))
        timer.stop()
        if opengl():
            check("a 3D plot: a page with the picture", p[0] == 1 and p[1] > 5000 and not found, (p, found))
        else:                                                   # the machines of GitHub
            check("a 3D plot without OpenGL: a message, no crash", len(found) == 1 and g.name() in found[0], (p, found))
        check("a 3D plot leaves no file in the current folder", os.path.exists(here) == before)


start(tests, None)
