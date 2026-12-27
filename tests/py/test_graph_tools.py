"""The tools on a graph beyond their first use in test_graph_mouse.py: data reader, moving and removing of points,
ranges, the frame around selected objects, axes and their titles under the mouse."""
import os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *
from context_menu import menu, right_click
from dialog_fields import W, QtCore, QtTest, DIRECT, show_page, with_dialog
from PyQt6 import QtGui

Q = QtTest.QTest
LEFT = QtCore.Qt.MouseButton.LeftButton
MOD, KEY = QtCore.Qt.KeyboardModifier, QtCore.Qt.Key
NONE = MOD.NoModifier
X, Y = 2, 0
VBARS, PIE, HIST, BOX, XYXY, XYAM = 3, 5, 9, 13, 11, 14     # Graph::CurveType
said = []                                                   # the messages that were closed


def call(name, answer=0):
    """A command; a question gets the button number `answer`."""
    with replies(answer):
        QtCore.QMetaObject.invokeMethod(M.app, name, DIRECT)


class replies:
    def __init__(self, answer=0):
        self.answer = answer

    def __enter__(self):
        del said[:]
        self.t = QtCore.QTimer()
        self.t.timeout.connect(self.reply)
        self.t.start(30)

    def reply(self):
        m = W.QApplication.activeModalWidget()
        if isinstance(m, W.QMessageBox):
            said.append(m.text())
            m.buttons()[self.answer].click()

    def __exit__(self, *_):
        self.t.stop()


def table(cols, name="T"):
    t = M.newTable(name, len(cols), len(cols[0]))
    for c, vs in enumerate(cols):
        for r, v in enumerate(vs):
            t.setCell(c + 1, r + 1, v)
    return t


class Plot:
    """A graph of the columns `ys` of a table, axes 0..10."""

    def __init__(self, t, ys=("2",), style=1, scale=True):
        self.t = t
        self.w = M.plot(t, ys, style)
        self.w.resize(700, 560)
        self.g = self.w.activeLayer()
        if scale:
            self.g.enableAutoscaling(False)
            self.g.setScale(X, 0, 10)
            self.g.setScale(Y, 0, 10)
        self.g.replot()
        self.w.show()
        self.w.setFocus()
        Q.qWait(80)
        self.c = self.g.canvas()

    def px(self, x, y):
        r = self.c.contentsRect()
        return QtCore.QPoint(r.left() + round(x / 10 * (r.width() - 1)), r.top() + round((1 - y / 10) * (r.height() - 1)))

    def click(self, x, y, mod=NONE):
        Q.mouseClick(self.c, LEFT, mod, self.px(x, y))
        Q.qWait(10)

    def double(self, x, y):
        with replies():
            Q.mouseClick(self.c, LEFT, NONE, self.px(x, y))
            Q.mouseDClick(self.c, LEFT, NONE, self.px(x, y))
            Q.qWait(20)

    def key(self, *keys, mod=NONE):
        with replies():
            for k in keys:
                Q.keyClick(self.c, k, mod)
        Q.qWait(5)

    def drag(self, a, b, mod=NONE):
        with replies():
            drag(self.c, self.px(*a), self.px(*b), mod)

    def done(self):
        W.QApplication.restoreOverrideCursor()
        call("pickPointerCursor")


def drag(w, a, b, mod=NONE):
    Q.mousePress(w, LEFT, NONE, a)
    for k in range(1, 5):
        p = QtCore.QPointF(a + (b - a) * k / 4)
        W.QApplication.sendEvent(w, QtGui.QMouseEvent(QtCore.QEvent.Type.MouseMove, p, w.mapToGlobal(p), QtCore.Qt.MouseButton.NoButton, LEFT, mod))
    Q.mouseRelease(w, LEFT, mod, b)
    Q.qWait(20)


def status(part):
    """Does the status bar tell this?"""
    return any(part in l.text() for l in M.app.findChildren(W.QLabel))


def shown():
    return [l.text() for l in M.app.findChildren(W.QLabel) if "[" in l.text() or "x=" in l.text()]


def near_list(a, b, tol=0.15):
    return len(a) == len(b) and all(abs(x - y) <= tol for x, y in zip(a, b))


def nine(name):
    return table([list(range(1, 10)), list(range(1, 10)), [9 - v / 2 for v in range(1, 10)]], name)


def tests():
    @case
    def reader_keys():
        p = Plot(nine("T"), ("2", "3"))
        p.g.insertFunctionCurve("2", 0, 10, 11)
        call("showCursor")
        p.key(KEY.Key_Right)
        check("an arrow without a point begins with the first one", status("T_2[1]: x=1; y=1"), shown())
        p.key(KEY.Key_Left)
        check("before the first point is the last one", status("T_2[9]"), shown())
        p.key(KEY.Key_Plus)
        check("after the last is the first", status("T_2[1]"), shown())
        p.key(KEY.Key_Right, KEY.Key_Right, KEY.Key_Up)
        check("up: the same point of the next curve", status("T_3[3]: x=3; y=7.5"), shown())
        p.key(KEY.Key_Up)
        check("a function has points too", status("[3]: x=2; y=2"), shown())
        p.key(KEY.Key_Up)
        check("round to the first curve", status("T_2[3]"), shown())
        p.key(KEY.Key_Down, KEY.Key_Down)
        check("down goes back", status("T_3[3]"), shown())
        p.done()
        call("showCursor")
        p.key(KEY.Key_Left)
        check("the left arrow without a point begins at the last curve", status("[1]: x=0; y=2"), shown())
        p.done()

    @case
    def move_with_keys():
        t = nine("K")
        p = Plot(t)
        call("movePoints", 0)
        p.click(5, 5)
        r = p.c.contentsRect()
        dx, dy = 50 / (r.width() - 1), 50 / (r.height() - 1)        # 5 pixels on the axes
        x, y = t.cell(1, 5), t.cell(2, 5)
        for k, (i, j) in {KEY.Key_6: (1, 0), KEY.Key_8: (0, 1), KEY.Key_4: (-1, 0), KEY.Key_2: (0, -1), KEY.Key_9: (1, 1), KEY.Key_1: (-1, -1), KEY.Key_7: (-1, 1), KEY.Key_3: (1, -1)}.items():
            a, b = t.cell(1, 5), t.cell(2, 5)
            p.key(k)
            check("the key %d moves the point its own way" % (k - KEY.Key_0), abs(t.cell(1, 5) - a - i * dx) < 0.03 and abs(t.cell(2, 5) - b - j * dy) < 0.03, (a, b, t.cell(1, 5), t.cell(2, 5)))
        check("all the ways together end where they began", abs(t.cell(1, 5) - x) < 0.03 and abs(t.cell(2, 5) - y) < 0.03, (t.cell(1, 5), t.cell(2, 5)))
        p.drag((2, 2), (4, 7), MOD.AltModifier)
        check("with Alt only to the sides", near_list([t.cell(1, 2), t.cell(2, 2)], [4, 2]), (t.cell(1, 2), t.cell(2, 2)))
        check("the others stay", column(t, 2)[5:] == [6, 7, 8, 9], column(t, 2))
        p.done()

    @case
    def points_that_are_not_cells():
        t = nine("F")
        p = Plot(t)
        p.g.insertFunctionCurve("5", 0, 10, 11)
        before = column(t, 1), column(t, 2)
        call("movePoints", 0)
        p.drag((3, 5), (3, 8))
        check("a point of a function is not moved, a message tells why", len(said) == 1 and "function" in said[0], said)
        p.done()
        call("removePoints", 0)
        p.double(3, 5)
        check("nor removed", len(said) == 1 and "function" in said[0], said)
        p.done()
        check("the table is as it was", (column(t, 1), column(t, 2)) == before)
        t = table([[1, 2, 2, 3, 3, 3, 4, 4, 9]], "H")
        for name, style in (("histogram", HIST), ("box", BOX), ("pie", PIE)):
            p = Plot(t, ("1",), style, False)
            before = column(t, 1)
            c = p.g.curve(0)
            for command, act in (("movePoints", lambda a, b: p.drag(a, b)), ("removePoints", lambda a, b: p.double(*a)), ("showCursor", lambda a, b: p.key(KEY.Key_Right))):
                call(command, 0)
                p.key(KEY.Key_Right)
                p.key(KEY.Key_8)
                for i in range(min(c.dataSize(), 3)):
                    try:
                        at = p.g.canvas(), c.x(i), c.y(i)
                    except Exception:
                        break
                    x0, x1, y0, y1 = axis(p, X) + axis(p, Y)
                    if x0 == x1 or y0 == y1:
                        break
                    a = (at[1] - x0) / (x1 - x0) * 10, (at[2] - y0) / (y1 - y0) * 10
                    act(a, (a[0], a[1] / 2))
                p.done()
            check("the tools on a %s leave its table alone" % name, column(t, 1) == before, (before, column(t, 1)))

    @case
    def vectors():
        t = table([[1.234567, 5, 6], [2, 3.987654, 5], [4, 7, 8], [6, 7, 9]], "V")
        t.setNumericPrecision(1) if hasattr(t, "setNumericPrecision") else None
        select_columns(t, [1, 2, 3, 4])
        call("plotVectXYXY")
        g = [w for w in M.app.windows() if w.metaObject().className() == "MultiLayer"][-1]
        c = g.activeLayer().curve(0)
        check("vectors begin at the numbers, not at the rounded texts", (c.x(0), c.y(1)) == (1.234567, 3.987654), (c.x(0), c.y(1)))
        t.setText(1, 1, "")
        g.show()
        g.setFocus()
        g.activeLayer().canvas().setFocus()
        call("showCursor")
        Q.keyClick(g.activeLayer().canvas(), KEY.Key_Right)
        check("the data reader names the row of a vector", status("V_2[2]: x=5"), shown())
        call("pickPointerCursor")

    @case
    def arrows_of_vectors():
        """Angle and length: the point is the beginning, the middle or the end of the arrow."""
        t = table([[5, 5], [5, 5], [0, 0], [2, 2]], "W")
        select_columns(t, [1, 2, 3, 4])
        call("plotVectXYAM")
        w = [w for w in M.app.windows() if w.metaObject().className() == "MultiLayer"][-1]
        w.resize(700, 560)
        g = w.activeLayer()
        w.show(); w.setFocus()

        def drawn():
            """From where to where the row of the arrow is dark, on the axis."""
            g.enableAutoscaling(False); g.setScale(X, 0, 10); g.setScale(Y, 0, 10); g.replot(); Q.qWait(20)
            c = g.canvas(); r = c.contentsRect()
            img = c.grab().toImage(); k = img.devicePixelRatio()
            y = r.top() + round(.5 * (r.height() - 1))
            dark = lambda c: QtGui.QColor(c).lightness() < 100             # not the lines of the grid
            xs = [x for x in range(r.left() + 12, r.right() - 12) if any(dark(img.pixel(int(x * k), int((y + d) * k))) for d in (-1, 0, 1))]
            return [(x - r.left()) / (r.width() - 1) * 10 for x in (xs[0], xs[-1])] if xs else []
        for row, want in ((0, (5, 7)), (1, (4, 6)), (2, (3, 5)), (0, (5, 7))):
            def work(d):
                tree = d.findChildren(W.QTreeWidget)[0]
                item = [i for i in tree.findItems("W: ", QtCore.Qt.MatchFlag.MatchContains | QtCore.Qt.MatchFlag.MatchRecursive)][0]
                tree.setCurrentItem(item)
                box = [b for b in d.findChildren(W.QComboBox) if b.findText("Tail") >= 0][0]
                show_page(box)
                box.setCurrentIndex(row)
                [b for b in d.findChildren(W.QPushButton) if b.text().replace("&", "") == "Apply"][0].click()
                return box.currentText()
            name = with_dialog(lambda: call("showGeneralPlotDialog"), work)
            check("position %s of the arrow" % name, near_list(drawn(), want, .25), (drawn(), want))

    @case
    def ranges():
        t = nine("R")
        p = Plot(t, ("2", "3"))
        p.g.insertFunctionCurve("2", 0, 10, 11)
        call("showRangeSelectors")
        p.key(KEY.Key_Up)
        check("up chooses the next curve", status("Left <=> R_2[1]: x=1; y=1"), shown())
        p.key(KEY.Key_Right)
        check("an arrow takes the other end", status("Right <=> R_2[9]"), shown())
        p.key(KEY.Key_Left, mod=MOD.ControlModifier)
        check("with Ctrl the end goes to the point before", status("Right <=> R_2[8]"), shown())
        p.key(KEY.Key_Minus)
        check("the other end again", status("Left <=> R_2[1]"), shown())
        p.key(KEY.Key_Down)
        check("down: the curve before, a function", status("Left <=> ") and status("[1]: x=0; y=2"), shown())
        p.key(KEY.Key_Down)
        check("the ends begin anew on another curve", status("Left <=> R_3[1]"), shown())
        p.click(4, 4)
        check("a click takes the point of another curve", status("R_2[4]"), shown())
        p.click(9, 4.5)
        check("the last point of the other: the range goes to its first", status("Right <=> R_3[9]"), shown())
        p.click(1, 1)
        check("the first point: the range goes to the last", status("Left <=> R_2[1]"), shown())
        p.key(KEY.Key_Right)
        check("which is the other end", status("Right <=> R_2[9]"), shown())
        p.done()

    @case
    def frame_of_a_selection():
        p = Plot(nine("L"))
        call("drawLine")
        drag(p.c, p.px(2, 8), p.px(6, 4))

        def line():
            M.rootFolder().save(tmpfile("tools.sciprj"))
            import gzip, re
            raw = open(tmpfile("tools.sciprj"), "rb").read()
            raw = gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw
            txt = raw.decode("utf-8", "replace").split("<multiLayer>\n" + p.w.name())[1].split("</multiLayer>")[0]
            return [float(v) for v in re.findall("<line>\t(.*?)</line>", txt, re.S)[0].split("\t")[:4]]

        def frame():
            f = [w for w in p.c.findChildren(W.QWidget) if w.metaObject().className() == "SelectionMoveResizer"]
            if not f:
                Q.mouseClick(p.c, LEFT, MOD.ShiftModifier, p.px((line()[0] + line()[2]) / 2, (line()[1] + line()[3]) / 2))
                f = [w for w in p.c.findChildren(W.QWidget) if w.metaObject().className() == "SelectionMoveResizer"]
            return f[0]
        check("the line is where it was drawn", near_list(line(), [2, 8, 6, 4]), line())
        # a handle is 10 pixels inside of the corner
        steps = (("left", (2, 6), (1, 6), [1, 8, 6, 4]), ("right", (6, 6), (7, 6), [1, 8, 7, 4]), ("top", (4, 8), (4, 9), [1, 9, 7, 4]), ("bottom", (4, 4), (4, 3), [1, 9, 7, 3]),
                 ("left top", (1, 9), (2, 8), [2, 8, 7, 3]), ("right top", (7, 8), (8, 9), [2, 9, 8, 3]), ("right bottom", (8, 3), (7, 2), [2, 9, 7, 2]), ("left bottom", (2, 2), (1, 3), [1, 9, 7, 3]))
        for name, a, b, want in steps:
            f = frame()
            q = QtCore.QPoint(4 if "left" in name else -4 if "right" in name else 0, 4 if "top" in name else -4 if "bottom" in name else 0)
            drag(f, p.px(*a) + q, p.px(*b) + q)
            check("the handle " + name + " moves its side", near_list(line(), want), (line(), want))
        old = line()
        f = frame()
        shapes = []
        for x, y in ((1, 9), (7, 9), (4, 9), (1, 6), (4, 7.5)):
            q = p.px(x, y) + QtCore.QPoint(4 if x == 1 else -4 if x == 7 else 0, 4 if y == 9 else 0)
            W.QApplication.sendEvent(f, QtGui.QMouseEvent(QtCore.QEvent.Type.MouseMove, QtCore.QPointF(q), f.mapToGlobal(QtCore.QPointF(q)), QtCore.Qt.MouseButton.NoButton, QtCore.Qt.MouseButton.NoButton, NONE))
            shapes.append(f.cursor().shape())
        S = QtCore.Qt.CursorShape
        check("the pointer tells what a handle does", shapes == [S.SizeFDiagCursor, S.SizeBDiagCursor, S.SizeVerCursor, S.SizeHorCursor, S.SizeAllCursor], shapes)
        check("and moves nothing", line() == old, line())
        for k in (KEY.Key_Up, KEY.Key_Up, KEY.Key_Left):
            Q.keyClick(f, k)
        Q.keyClick(f, KEY.Key_Return)
        new = line()
        check("the arrow keys move up and to the left", new[1] > old[1] and new[0] < old[0], (old, new))
        f = frame()
        Q.keyClick(f, KEY.Key_Down)
        Q.keyClick(f, KEY.Key_Right)
        Q.keyClick(f, KEY.Key_Escape)
        Q.qWait(20)
        check("Esc leaves the line where it was", line() == new, (new, line()))
        p.done()

    @case
    def axes_under_the_mouse():
        p = Plot(nine("A"))

        def scales():
            return {s.objectName() or i: s for i, s in enumerate(p.g.findChildren(W.QWidget)) if s.metaObject().className() == "QwtScaleWidget"}.values()
        for side, title in (("bottom", "Bottom words"), ("left", "Left words")):
            (p.g.setXTitle if side == "bottom" else p.g.setYTitle)(title)
        p.g.replot()
        Q.qWait(50)
        visible = [s for s in scales() if s.isVisible()]
        bottom = max(visible, key=lambda s: s.mapTo(p.g, QtCore.QPoint(0, 0)).y())
        left = min(visible, key=lambda s: s.mapTo(p.g, QtCore.QPoint(0, 0)).x())
        spots = {"bottom": (bottom, QtCore.QPoint(bottom.width() // 2, bottom.height() - 6), QtCore.QPoint(bottom.width() // 2, 4)),
                 "left": (left, QtCore.QPoint(6, left.height() // 2), QtCore.QPoint(left.width() - 4, left.height() // 2))}
        for side, (s, title, ticks) in spots.items():
            words = "Bottom words" if side == "bottom" else "Left words"
            text = with_dialog(lambda: Q.mouseDClick(s, LEFT, NONE, title), lambda d: [e.toPlainText() for e in d.findChildren(W.QTextEdit)] + [e.text() for e in d.findChildren(W.QLineEdit)])
            check(side + ": a double click on the title opens its dialog", words in text, text)
            name = with_dialog(lambda: Q.mouseDClick(s, LEFT, NONE, ticks), lambda d: d.metaObject().className())
            check(side + ": on the axis the dialog of the axes", name == "AxesDialog", name)
            before = s.grab().toImage()
            Q.mouseClick(s, LEFT, NONE, title)
            check(side + ": a click puts a frame around the title", s.grab().toImage() != before)
            Q.mouseClick(p.c, LEFT, NONE, p.px(5, 1))
            check(side + ": a click elsewhere takes it away", s.grab().toImage() == before)
            Q.mouseClick(s, LEFT, NONE, title)
            Q.mouseClick(s, LEFT, NONE, ticks)
            check(side + ": also a click on the axis itself", s.grab().toImage() == before)
        s, title, ticks = spots["bottom"]
        press = lambda w, q: Q.mouseClick(w, QtCore.Qt.MouseButton.RightButton, NONE, q)
        entries = menu(lambda: press(s, title))
        check("the menu of a title", entries == ["Cut", "Copy", "Delete", "Properties..."], entries)
        entries = menu(lambda: press(s, ticks))
        check("the menu of an axis", entries == ["Rescale to show all", "Hide axis", "Show grids", "Scale...", "Properties..."], entries)
        menu(lambda: press(s, title), "Copy")
        check("Copy: the words are in the clipboard", W.QApplication.clipboard().text() == "Bottom words", W.QApplication.clipboard().text())
        menu(lambda: press(s, title), "Cut")
        Q.qWait(20)
        words = with_dialog(lambda: call("showXAxisTitleDialog"), lambda d: [e.toPlainText() for e in d.findChildren(W.QTextEdit)])
        check("Cut: the title is gone", words == [""], words)
        s, title, ticks = spots["left"]
        menu(lambda: press(s, title), "Delete")
        words = with_dialog(lambda: call("showYAxisTitleDialog"), lambda d: [e.toPlainText() for e in d.findChildren(W.QTextEdit)])
        check("Delete: the other title too", words == [""], words)
        ticks = QtCore.QPoint(s.width() - 4, s.height() // 2)
        menu(lambda: press(s, ticks), "Hide axis")
        Q.qWait(20)
        check("Hide axis", not s.isVisible())
        p.done()


def axis(p, which):
    """The limits of an axis as the dialog shows them."""
    r = p.c.contentsRect()
    out = []
    call("showScreenReader")
    import re
    for q in (QtCore.QPoint(r.left(), r.bottom()), QtCore.QPoint(r.right(), r.top())):
        Q.mouseClick(p.c, LEFT, NONE, q)
        Q.qWait(10)
        s = [l.text() for l in M.app.findChildren(W.QLabel) if re.match(r"\(?[-+0-9.eE]+\s*[,;]\s*[-+0-9.eE]+\)?$", l.text()) or "x=" in l.text()]
        v = [float(n) for n in re.findall(r"[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?", s[-1])] if s else [0, 0]
        out.append(v[0 if which == X else 1])
    call("pickPointerCursor")
    return out


start(tests, "en")
