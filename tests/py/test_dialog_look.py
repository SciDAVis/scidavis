"""Settings dialogs that are only looked at: every page, every line of every list, then Cancel, and then OK without
a change. The project must stay as it was. (Looking at the axes once made their numbers white.)"""
import gzip, os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *
from dialog_fields import *
from PyQt6.QtGui import QColor

INT = lambda v: QtCore.Q_ARG(int, v)
X, X2, Y, Y2 = 2, 3, 0, 1


def case_later(fn):
    """As @case, but it runs when it is called."""
    return lambda: case(fn)


def state():
    f = tmpfile("look.sciprj")
    M.rootFolder().save(f)
    with open(f, "rb") as h:
        s = h.read()
    s = gzip.decompress(s) if s[:2] == b"\x1f\x8b" else s
    s = s.decode("utf-8", "replace")
    # the script itself is saved too; the time of the save is not a change
    return [l for l in s[s.index("<multiLayer>"):s.rindex("</multiLayer>")].split("\n") if not l.startswith("geometry")]


def graph(style=2):
    """A graph where the axes, the grid, the frame, the layers and the curves are all different."""
    t = M.newTable("Look", 3, 12)
    for i in range(12):
        for c in range(3):
            t.setCell(c + 1, i + 1, (i + 1) ** c / (c + 1))
    g = M.plot(t, ("2", "3"), style)
    g.addLayer()
    l = g.activeLayer()
    l.insertCurve(t, "Look_2", 1)
    l.insertCurve(t, "Look_3", 0)
    l.addFunction("sin(x)", 0, 10) if hasattr(l, "addFunction") else None
    l.enableAxis(X2)
    l.enableAxis(Y2)
    l.setScale(Y, -3, 40)
    l.setScale(X, 1, 11, 2.5)
    l.setAxesLinewidth(2)
    l.setFrame(3, QColor("#00aa00"))
    l.setBackgroundColor(QColor("#ffffe0"))
    l.setCanvasColor(QColor("#e0ffff"))
    l.showGrid(X)
    l.setXTitle("time")
    l.setRightTitle("other")
    l.setAxisNumericFormat(X, 1, 3)
    l.setAxisNumericFormat(Y, 2, 1, "2*y")
    g.show()
    g.setFocus()
    QtTest.QTest.qWait(80)
    return g


def look(d):
    for tabs in d.findChildren(W.QTabWidget):
        for i in range(tabs.count()):
            tabs.setCurrentIndex(i)
            QtTest.QTest.qWait(2)
    for l in d.findChildren(W.QListWidget):
        show_page(l)
        for r in list(range(l.count())) + [0]:
            l.setCurrentRow(r)
            QtTest.QTest.qWait(2)
    for tree in d.findChildren(W.QTreeWidget):
        it = W.QTreeWidgetItemIterator(tree)
        while it.value():
            tree.setCurrentItem(it.value())
            for tabs in d.findChildren(W.QTabWidget):
                for i in range(tabs.count()):
                    tabs.setCurrentIndex(i)
            QtTest.QTest.qWait(2)
            it += 1


def ok(d):
    look(d)
    [b for b in d.findChildren(W.QPushButton) if b.text().replace("&", "").lower() == "ok"][0].click()


def apply_pages(d):
    """Apply without a change on each page."""
    b = [b for b in d.findChildren(W.QPushButton) if b.text().replace("&", "") == "Apply"]
    for tabs in d.findChildren(W.QTabWidget) if b else []:
        for i in range(tabs.count()):
            tabs.setCurrentIndex(i)
            b[0].click()
            QtTest.QTest.qWait(2)


HOW = (("Cancel", look), ("OK", ok), ("Apply on every page", apply_pages))


def difference(a, b):
    return [(x[:300], y[:300]) for x, y in zip(a, b) if x != y][:4] + ([len(a), len(b)] if len(a) != len(b) else [])


def tests():
    g = graph()
    for name, opener in (("Axes and Grid", lambda: call("showAxisDialog")), ("Plot details, layer", lambda: call("showGeneralPlotDialog")),
                         ("Plot details, curve", lambda: call("showPlotDialog", INT(1))), ("Curves", lambda: call("showCurvesDialog")),
                         ("Layer geometry", lambda: call("showPlotGeometryDialog")), ("Title", lambda: call("showTitleDialog")),
                         ("X title", lambda: call("showXAxisTitleDialog")), ("Associations", lambda: call("showPlotAssociations", INT(0))),
                         ("Preferences", lambda: call("showPreferencesDialog"))):
        for how, work in HOW:
            try:
                before = state()
                with_dialog(opener, work)
                QtTest.QTest.qWait(20)
                after = state()
                check("%s: looked at, %s: nothing is changed" % (name, how), before == after, difference(before, after))
            except Exception as x:
                check("%s: looked at, %s" % (name, how), False, repr(x))
            g.setFocus()
    line_and_text()
    plot3d()


def compare(name, opener, prepare=lambda: None):
    for how, work in HOW:
        prepare()
        before = state()
        with_dialog(opener, work)
        QtTest.QTest.qWait(20)
        check("%s: looked at, %s: nothing is changed" % (name, how), before == state(), difference(before, state()))


@case_later
def line_and_text():
    from PyQt6.QtCore import QPoint, Qt
    Q, L, N = QtTest.QTest, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
    g = graph(0)
    c = g.activeLayer().canvas()
    call("drawArrow")
    Q.mousePress(c, L, N, QPoint(40, 40))
    Q.mouseRelease(c, L, N, QPoint(140, 90))
    Q.mouseClick(c, L, Qt.KeyboardModifier.ShiftModifier, QPoint(90, 65))
    compare("Line", lambda: call("showLineDialog"))
    unit = with_dialog(lambda: call("showLineDialog"), lambda d: [n for n, w in fields(d) if isinstance(w, W.QComboBox) and w.itemText(1) == "Pixels"][0])
    kept, n = round_trip(lambda: call("showLineDialog"), skip=(unit,))      # the unit is only how the numbers are shown
    check("Line: all %d fields are kept" % n, n >= 4 and not kept, kept)


@case_later
def plot3d():
    m = M.newMatrix("Look3", 8, 8)
    for r in range(8):
        for c in range(8):
            m.setCell(c + 1, r + 1, r * c - 9)
    m.show()
    m.setFocus()
    QtTest.QTest.qWait(50)
    call("plot3DPolygons")
    QtTest.QTest.qWait(100)
    g = [w for w in M.app.windows() if w.metaObject().className() == "Graph3D"][-1]
    g.setFocus()

    def here():
        f = tmpfile("look3.sciprj")
        M.rootFolder().save(f)
        with open(f, "rb") as h:
            s = h.read()
        s = gzip.decompress(s) if s[:2] == b"\x1f\x8b" else s
        s = s.decode("utf-8", "replace")
        return [l for l in s[s.rindex("<SurfacePlot>"):s.rindex("</SurfacePlot>")].split("\n") if not l.startswith("geometry")]
    for how, work in HOW:
        before = here()
        with_dialog(lambda: call("showPlot3dDialog"), work)
        QtTest.QTest.qWait(20)
        check("3D plot: looked at, %s: nothing is changed" % how, before == here(), difference(before, here()))
    bad, n = round_trip(lambda: call("showPlot3dDialog"))
    check("3D plot: %d fields are tried" % n, n >= 10, n)
    check("3D plot: all fields are kept", not bad, bad)


start(tests, "muParser")
