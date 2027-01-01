"""Work with the mouse on a graph: lines, arrows, texts, zoom, readers, ranges, moving and removing points."""
import gzip, os, re, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *
from dialog_fields import W, QtCore, QtTest, DIRECT, button, with_dialog

Q = QtTest.QTest
LEFT = QtCore.Qt.MouseButton.LeftButton
NONE = QtCore.Qt.KeyboardModifier.NoModifier
SHIFT = QtCore.Qt.KeyboardModifier.ShiftModifier
CTRL = QtCore.Qt.KeyboardModifier.ControlModifier
KEY = QtCore.Qt.Key
X, Y = 2, 0                                     # QwtPlot::xBottom, yLeft


def call(name, answer=0):
    """A command of the menu; a question gets the button number `answer`."""
    asked = []

    def reply():
        m = W.QApplication.activeModalWidget()
        if isinstance(m, W.QMessageBox):
            asked.append(m.text())
            m.buttons()[answer].click()
    t = QtCore.QTimer()
    t.timeout.connect(reply)
    t.start(50)
    QtCore.QMetaObject.invokeMethod(M.app, name, DIRECT)
    t.stop()
    return asked


class Plot:
    """A graph with the axes 0..10, and what is on it as the project file tells."""

    def __init__(self, ys=(1, 2, 3, 4, 5, 6, 7, 8, 9)):
        self.t = M.newTable("T", 2, len(ys))
        for i, y in enumerate(ys):
            self.t.setCell(1, i + 1, i + 1)
            self.t.setCell(2, i + 1, y)
        self.w = M.plot(self.t, "2", 1)
        self.w.resize(700, 560)
        self.g = self.w.activeLayer()
        self.g.enableAutoscaling(False)
        self.g.setScale(X, 0, 10)
        self.g.setScale(Y, 0, 10)
        self.g.replot()
        self.w.show()
        self.w.setFocus()
        Q.qWait(100)
        self.c = self.g.canvas()

    def px(self, x, y):
        r = self.c.contentsRect()
        return QtCore.QPoint(r.left() + round(x / 10 * (r.width() - 1)), r.top() + round((1 - y / 10) * (r.height() - 1)))

    def drag(self, a, b, mod=NONE, on=None):
        w = on or self.c
        a, b = self.px(*a), self.px(*b)
        Q.mousePress(w, LEFT, NONE, a)
        for k in range(1, 5):
            p = a + (b - a) * k / 4
            send_move(w, p, mod)
        Q.mouseRelease(w, LEFT, mod, b)
        Q.qWait(30)

    def click(self, a, mod=NONE, on=None):
        Q.mouseClick(on or self.c, LEFT, mod, self.px(*a))
        Q.qWait(20)

    def double(self, a):
        Q.mouseClick(self.c, LEFT, NONE, self.px(*a))
        Q.mouseDClick(self.c, LEFT, NONE, self.px(*a))
        Q.qWait(20)

    def saved(self, tag):
        f = tmpfile("mouse.sciprj")
        M.rootFolder().save(f)
        with open(f, "rb") as h:
            raw = h.read()
        if raw[:2] == b"\x1f\x8b":
            raw = gzip.decompress(raw)
        txt = raw.decode("utf-8", "replace")
        txt = txt[txt.index("<multiLayer>\n" + self.w.name()):] if "<multiLayer>\n" + self.w.name() in txt else txt
        txt = txt.split("</multiLayer>")[0]
        return [m.split("\t") for m in re.findall("<%s>\t(.*?)</%s>" % (tag, tag), txt, re.S)]

    def lines(self):
        return [[float(v) for v in l[:4]] for l in self.saved("line")]


    def handles(self):
        return [w for w in self.c.findChildren(W.QWidget) if w.metaObject().className() == "SelectionMoveResizer"]

    def data(self):
        return column(self.t, 1), column(self.t, 2)

    def close(self):
        W.QApplication.restoreOverrideCursor()
        call("pickPointerCursor")


def send_move(w, p, mod=NONE):
    from PyQt6 import QtGui
    p = QtCore.QPointF(p)
    e = QtGui.QMouseEvent(QtCore.QEvent.Type.MouseMove, p, w.mapToGlobal(p), QtCore.Qt.MouseButton.NoButton, LEFT, mod)
    W.QApplication.sendEvent(w, e)


def status():
    """What the tools write in the status bar."""
    return [l.text() for l in M.app.findChildren(W.QLabel) if l.parentWidget() and (re.search(r"x\s*=|\[\d+\]", l.text()) or re.match(r"\(?[-+0-9.eE]+\s*[,;]\s*[-+0-9.eE]+\)?$", l.text()))]


def close_to(name, got, want, tol=0.12):
    ok = len(got) == len(want) and all(abs(a - b) <= tol for a, b in zip(got, want))
    check(name, ok, "got %r, want %r" % (got, want))


def tests():
    @case
    def line_and_arrow():
        p = Plot()
        call("drawLine")
        p.drag((2, 8), (6, 3))
        l = p.lines()
        check("a line is drawn", len(l) == 1, l)
        close_to("the line goes where the mouse went", l[0], (2, 8, 6, 3))
        p.drag((1, 1), (3, 9))
        check("the pointer is back: the next drag draws nothing", len(p.lines()) == 1, p.lines())
        call("drawArrow")
        p.drag((1, 9), (4, 9))
        a = p.saved("line")
        check("an arrow is a second line", len(a) == 2, a)
        check("only the arrow has a head", (a[0][7], a[1][7]) == ("0", "1"), a)
        # move the end, then the whole line
        p.click((4, 5.5))
        p.drag((6, 3), (8, 4))
        close_to("the end of the line follows the mouse", p.lines()[0], (2, 8, 8, 4))
        p.drag((5, 6), (6, 7))
        close_to("the whole line follows the mouse", p.lines()[0], (3, 9, 9, 5))
        p.close()

    @case
    def select_move_delete():
        p = Plot()
        call("drawLine")
        p.drag((2, 8), (4, 6))
        p.click((3, 7), SHIFT)
        h = p.handles()
        check("Shift and a click select the line", len(h) == 1, h)
        p.drag((3, 7), (5, 5), on=h[0])
        close_to("a selected line is dragged", p.lines()[0], (4, 6, 6, 4), 0.2)
        Q.keyClick(h[0], KEY.Key_Right)
        Q.keyClick(h[0], KEY.Key_Return)
        x = p.lines()[0][0]
        check("the arrow keys and Enter move it by a pixel", 4 < x < 4.2, x)
        call("clearSelection")
        check("Delete removes the line", p.lines() == [], p.lines())
        check("and the frame of the selection", not p.handles(), p.handles())
        p.close()

    @case
    def escape_ends_the_selection():
        p = Plot()
        call("drawLine")
        p.drag((2, 8), (4, 6))
        p.click((3, 7), SHIFT)
        Q.keyClick(p.handles()[0], KEY.Key_Escape)
        Q.qWait(20)
        check("Esc takes the frame away, the line stays", not p.handles() and len(p.lines()) == 1)
        p.click((3, 7), SHIFT)
        check("it can be selected again", len(p.handles()) == 1)
        p.close()

    @case
    def text():
        p = Plot()
        call("addText", 1)
        with_dialog(lambda: p.click((6, 2)), lambda d: (d.findChildren(W.QTextEdit)[0].setPlainText("my text"), button(d, "OK").click()))
        t = p.saved("text")
        check("a text is put on the graph", len(t) == 1, t)
        close_to("at the place of the click", [float(v) for v in t[0][:2]], (6, 2))
        check("the text of the dialog is on it", t and "my text" in t[0][-1], t)
        call("addText", 2)
        p.click((2, 2))
        check("Cancel: no text", len(p.saved("text")) == 1)
        p.close()

    @case
    def zoom():
        p = Plot()

        def shown():
            call("showScreenReader")
            out = []
            for a in ((0, 0), (10, 10)):
                p.click(a)
                s = [x for x in status()]
                out += [float(v) for v in re.findall(r"[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?", s[-1])] if s else []
            call("pickPointerCursor")
            return out
        before = shown()
        close_to("the screen reader gives the coordinates of the corners", before, (0, 0, 10, 10), 0.2)
        call("zoomIn")
        p.drag((2, 8), (6, 4))
        call("pickPointerCursor")
        close_to("the rectangle of the zoom fills the graph", shown(), (2, 4, 6, 8), 0.2)
        call("zoomOut")
        close_to("zoom out returns", shown(), before, 0.05)
        p.close()

    @case
    def data_reader():
        p = Plot()
        call("showCursor")
        p.click((4, 4))
        s = status()
        check("the data reader names the point", any("[4]" in x for x in s), s)
        Q.keyClick(p.c, KEY.Key_Right)
        check("the right arrow goes to the next point", any("[5]" in x for x in status()), status())
        p.click((2, 8))
        check("a click beside the curve changes nothing in the table", p.data()[1] == list(range(1, 10)))
        p.close()

    @case
    def move_points():
        p = Plot()
        asked = call("movePoints", 1)
        p.drag((5, 5), (5, 8))
        check("moving points is asked for; Cancel leaves the data", len(asked) == 1 and p.data()[1][4] == 5, (asked, p.data()))
        call("movePoints", 0)
        p.drag((5, 5), (6, 8))
        x, y = p.data()
        close_to("a point is moved with the mouse, the table follows", (x[4], y[4]), (6, 8))
        check("the other points stay", x[:4] + x[5:] == [1, 2, 3, 4, 6, 7, 8, 9] and y[:4] + y[5:] == [1, 2, 3, 4, 6, 7, 8, 9], (x, y))
        p.drag((2, 2), (4, 7), CTRL)
        x, y = p.data()
        close_to("with Ctrl only up and down", (x[1], y[1]), (2, 7))
        p.close()

    @case
    def remove_points():
        p = Plot()
        call("removePoints", 0)
        p.double((3, 3))
        c = p.t.column(2) if hasattr(p.t, "column") else None
        gone = c.isInvalid(2) if c is not None and hasattr(c, "isInvalid") else p.t.text(2, 3) == ""
        check("a double click removes the point", gone, p.t.text(2, 3))
        check("only this one", p.t.text(2, 2) != "" and p.t.text(2, 4) != "")
        p.double((8, 1))
        check("a double click beside the curve does nothing", p.t.text(2, 8) != "")
        p.close()

    @case
    def ranges():
        p = Plot()
        call("showRangeSelectors")
        p.click((3, 3))
        check("the range begins at the clicked point", any("[3]" in x for x in status()), status())
        Q.keyClick(p.c, KEY.Key_Right, CTRL)
        check("Ctrl and the right arrow: the next point", any("[4]" in x for x in status()), status())
        call("clearSelection")
        p.close()

    @case
    def translate():
        p = Plot()
        call("translateCurveVert")
        p.double((4, 4))
        p.double((4, 5))
        x, y = p.data()
        close_to("the curve is moved up", y, [v + 1 for v in range(1, 10)])
        check("x stays", x == list(range(1, 10)), x)
        call("translateCurveHor")
        p.double((4, 5))
        p.double((3, 5))
        x, y2 = p.data()
        close_to("the curve is moved to the left", x, [v - 1 for v in range(1, 10)])
        check("y stays", y2 == y)
        p.close()

    @case
    def window_closed_while_a_tool_is_on():
        for name in ("drawLine", "zoomIn", "showCursor", "showScreenReader", "showRangeSelectors", "movePoints", "removePoints"):
            p = Plot()
            call(name)
            Q.mousePress(p.c, LEFT, NONE, p.px(4, 4))
            send_move(p.c, p.px(5, 5))
            p.w.askOnCloseEvent(False) if hasattr(p.w, "askOnCloseEvent") else None
            w = p.w
            p.t.setCell(2, 4, 5)
            Q.mouseRelease(p.c, LEFT, NONE, p.px(5, 5))
            w.confirmClose(False) if hasattr(w, "confirmClose") else None
            w.close()
            Q.qWait(30)
        check("a graph is closed while a tool is on", True)


start(tests, None)
