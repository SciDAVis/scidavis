"""Maps and contours of a matrix: the colour of each cell is where the cell is; levels, saving; profile of an image."""
import os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from file_dialogs import *
from PyQt6 import QtGui

ROWS, COLS = 3, 4


def matrix(name, f, rows=ROWS, cols=COLS, xy=(1, 5, 10, 13)):
    m = M.newMatrix(name, rows, cols)
    for r in range(rows):
        for c in range(cols):
            m.setCell(r + 1, c + 1, float(f(r, c)))
    m.setCoordinates(*xy)
    return m


def plot(m, command):
    activate(m)
    return new_windows(lambda: call(command), "MultiLayer")[0]


def colours(g, rows=ROWS, cols=COLS):
    """The colours of the middles of the cells on the screen, the lowest row first."""
    canvas = [w for w in g.findChildren(W.QWidget) if w.metaObject().className() == "QwtPlotCanvas"][0]
    im = canvas.grab().toImage()
    k = im.width() / canvas.width()
    w, h = canvas.width(), canvas.height()
    # not on the lines of the grid, which are in the middles
    return [[im.pixelColor(int(k * ((c + .53) * w / cols)), int(k * ((rows - 1 - r + .47) * h / rows))) for c in range(cols)] for r in range(rows)]


def saved(name):
    f = tmpfile(name)
    M.rootFolder().save(f)
    return f, open(f, encoding="utf-8").read()


def opened(f):
    before = [w.name() for w in windows()]
    M.app.appendProject(f)
    QtTest.QTest.qWait(50)
    return [w for w in windows("MultiLayer") if w.name() not in before]


def tests():
    grey = lambda g: [[c.red() for c in row] for row in colours(g)]

    def near_grid(name, got, want, tol=6):
        check(name, max(abs(a - b) for x, y in zip(got, want) for a, b in zip(x, y)) <= tol, (got, want))

    @case
    def cells_are_in_their_places():
        value = lambda r, c: 20 * r + 5 * c
        want = [[round(value(r, c) / 55 * 255) for c in range(COLS)] for r in range(ROWS)]
        near_grid("the map: y goes up with the rows, x with the columns", grey(plot(matrix("Map", value), "plotGrayScale")), want)
        near_grid("other coordinates change nothing", grey(plot(matrix("Map2", value, xy=(-2, 2, -0.3, 0.3)), "plotGrayScale")), want)
        g = plot(matrix("Big", lambda r, c: 100 if (r, c) == (39, 0) else 0, 40, 30), "plotGrayScale")
        got = colours(g, 40, 30)
        white = [(r, c) for r in range(40) for c in range(30) if got[r][c].lightness() > 250]
        check("one cell in the corner of a large matrix", white == [(39, 0)], white)

    @case
    def the_map_follows_the_matrix():
        m = matrix("Fol", lambda r, c: 20 * r + 5 * c)
        g = plot(m, "plotGrayScale")
        m.setCell(1, 1, 110.0)
        QtTest.QTest.qWait(50)
        want = [[round((110 if (r, c) == (0, 0) else 20 * r + 5 * c) - 5) * 255 // 105 for c in range(COLS)] for r in range(ROWS)]
        near_grid("a changed cell and the new scale", grey(g), want)

    @case
    def a_saved_map():
        m = matrix("Sav", lambda r, c: 20 * r + 5 * c)
        for command in ("plotGrayScale", "plotColorMap", "plotContour"):
            g = plot(m, command)
            before = [[c.name() for c in row] for row in colours(g)]
            f, text = saved("map.sciprj")
            new = opened(f)
            check(command + ": the same picture after opening", [[c.name() for c in row] for row in colours(new[-1])] == before,
                  (before, [[c.name() for c in row] for row in colours(new[-1])]))
            m.setCell(1, 1, 500.0)                              # the first project changes, the appended one does not
            QtTest.QTest.qWait(50)
            check(command + ": the appended map has its own matrix", [[c.name() for c in row] for row in colours(new[-1])] == before)
            m.setCell(1, 1, 0.0)
            for w in new + [g]:
                w.confirmClose(False); w.close()

    @case
    def levels_of_contours():
        import re
        for low, high in ((0, 1), (0, 55), (-1, 0.7), (1e-6, 3e-6)):
            m = matrix("Lev", lambda r, c: low + (high - low) * (r * COLS + c) / (ROWS * COLS - 1))
            g = plot(m, "plotContour")
            seen = []
            for k in range(12):                                 # each change used to add a level
                m.setCell(2, 2, low + (high - low) * (0.3 + 0.01 * k))
                QtTest.QTest.qWait(5)
                seen.append(re.findall(r"<Levels>(\d+)<", saved("lev.sciprj")[1])[0])
            check("%g to %g: the number of levels does not grow" % (low, high), set(seen) == {"5"}, seen)
            g.confirmClose(False); g.close(); m.confirmClose(False); m.close()

    def image(name, f, w=40, h=30):
        img = QtGui.QImage(w, h, QtGui.QImage.Format.Format_RGB32)
        for y in range(h):
            for x in range(w):
                v = f(x, y)
                img.setPixelColor(x, y, QtGui.QColor(v, v, v))
        path = tmpfile(name)
        img.save(path)
        return path

    def on_a_graph(path):
        new = new_windows(lambda: drive(lambda: call("loadImage"), choose_files(path)), "MultiLayer")
        g = new[0]
        g.show(); QtTest.QTest.qWait(50)
        return g, g.activeLayer().canvas()

    @case
    def profile_of_an_image():
        g, canvas = on_a_graph(image("ramp.png", lambda x, y: 5 * x + y))
        activate(g)
        drive(lambda: call("pixelLineProfile"))
        check("no image is selected: a message", len(boxes) == 1, boxes)
        middle = QtCore.QPoint(20, 15)                          # a new image is in the corner
        QtTest.QTest.mouseClick(canvas, QtCore.Qt.MouseButton.LeftButton, pos=middle)
        QtTest.QTest.qWait(50)

        def width(d):
            d.setIntValue(41)                                   # more than the image has: only its pixels are averaged
            d.accept()
        before = [w.name() for w in windows()]
        drive(lambda: call("pixelLineProfile"), width)
        tool = [w for w in canvas.findChildren(W.QWidget) if w.metaObject().className() == "LineProfileTool"]
        check("the tool is on the graph", len(tool) == 1, tool)
        a, b = QtCore.QPoint(middle.x() - 15, middle.y()), QtCore.QPoint(middle.x() + 15, middle.y())
        QtTest.QTest.mousePress(tool[0], QtCore.Qt.MouseButton.LeftButton, pos=a)
        QtTest.QTest.mouseMove(tool[0], b)
        QtTest.QTest.mouseRelease(tool[0], QtCore.Qt.MouseButton.LeftButton, pos=b)
        QtTest.QTest.qWait(50)
        new = [w for w in windows() if w.name() not in before]
        t = [w for w in new if w.metaObject().className() == "Table"]
        check("a table and a graph", len(t) == 1 and len(new) == 2, new)
        x, v = column(t[0], 2), column(t[0], 4)
        want = [int(5 * i + 14.5) for i in x]
        check("intensities along the line, the whole height averaged", len(x) > 5 and all(abs(p - q) <= 1 for p, q in zip(v, want)), list(zip(x, v, want))[:6])

    @case
    def table_of_intensities():
        g, canvas = on_a_graph(image("small.png", lambda x, y: 10 * x + y, 4, 3))
        activate(g)
        QtTest.QTest.mouseClick(canvas, QtCore.Qt.MouseButton.LeftButton, pos=QtCore.QPoint(2, 1))
        QtTest.QTest.qWait(50)
        new = new_windows(lambda: call("intensityTable"), "Matrix")
        check("the matrix of an image on a graph", len(new) == 1 and [[new[0].cell(r, c) for c in range(1, 5)] for r in (3, 2, 1)]
              == [[10 * x + y for x in range(4)] for y in range(3)], new)


start(tests, lang="en")
