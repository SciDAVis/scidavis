"""Layers of a graph: adding, removing, arranging, choosing and resizing them with the mouse, the wheel and the keys."""
import os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from file_dialogs import *
from PyQt6 import QtGui

Q = QtTest.QTest
MOD, KEY, BTN = QtCore.Qt.KeyboardModifier, QtCore.Qt.Key, QtCore.Qt.MouseButton


def tests():
    t = M.newTable("L", 5, 5)
    for r in range(5):
        for c in range(5):
            t.setCell(c + 1, r + 1, r * (c + 1) + 1)

    def graph(n):
        w = M.plot(t, "2", 1)
        w.resize(600, 480)
        for k in range(1, n):
            w.addLayer().insertCurve(t, "L_%d" % (k + 2), 1)
        w.arrangeLayers(True)
        w.show(); activate(w); Q.qWait(30)
        return w

    def answer(command, text):
        answers[:] = [text]
        drive(lambda: call(command))
        check(command + ": the question was asked", len(boxes) == 1 and not answers, boxes)

    curves = lambda w: [w.layer(k + 1).curveNames()[0] for k in range(w.numLayers())]
    rects = lambda w: [w.layer(k + 1).geometry() for k in range(w.numLayers())]
    buttons = lambda w: [b for b in w.findChildren(W.QPushButton) if b.metaObject().className() == "LayerButton" and not b.isHidden()]
    chosen = lambda w: [b.text() for b in buttons(w) if b.isChecked()]
    canvas = lambda w: w.layer(1).parentWidget()
    apart = lambda w: all(not a.intersects(b) for i, a in enumerate(rects(w)) for b in rects(w)[:i])
    inside = lambda w: all(canvas(w).rect().adjusted(-2, -2, 2, 2).contains(r) for r in rects(w))

    @case
    def arranging():
        for n in (2, 3, 4):
            w = graph(n)
            check("%d layers do not overlap and are inside" % n, apart(w) and inside(w), rects(w))
            w.setCols(1); w.setRows(n); w.arrangeLayers(False); Q.qWait(10)
            r = rects(w)
            check("%d layers in a column" % n, apart(w) and all(a.bottom() <= b.top() for a, b in zip(r, r[1:])), r)
            w.confirmClose(False); w.close()

    @case
    def removing():
        w = graph(4)
        w.setActiveLayer(w.layer(2))
        answer("deleteLayer", "Cancel")
        check("Cancel", curves(w) == ["L_2", "L_3", "L_4", "L_5"], curves(w))
        old = rects(w)
        answer("deleteLayer", "No")
        check("the active layer is removed, the others stay in place", curves(w) == ["L_2", "L_4", "L_5"] and rects(w) == [old[0], old[2], old[3]], (curves(w), rects(w)))
        check("the buttons are numbered again", [b.text() for b in buttons(w)] == ["1", "2", "3"] and chosen(w) == ["2"], ([b.text() for b in buttons(w)], chosen(w)))
        w.setActiveLayer(w.layer(3))
        answer("deleteLayer", "Yes")
        Q.qWait(10)
        check("the last one is removed, the others are arranged", curves(w) == ["L_2", "L_4"] and apart(w) and w.activeLayer().curveNames()[0] == "L_4", (curves(w), rects(w)))
        answer("deleteLayer", "No")
        call("deleteLayer")
        check("no layers", w.numLayers() == 0, w.numLayers())
        for k in (KEY.Key_F10, KEY.Key_F12):
            Q.keyClick(w, k)
        call("deleteLayer"); call("autoArrangeLayers")
        w.repaint(); Q.qWait(20)
        check("a graph without layers stands the keys and the commands", w.numLayers() == 0)
        answer("addLayer", "Guess")
        check("and takes a new layer", w.numLayers() == 1 and w.activeLayer() is not None)
        answer("addLayer", "Top-left corner")
        check("a layer in the corner", w.numLayers() == 2 and w.layer(2).pos() == QtCore.QPoint(0, 0), rects(w))
        answer("addLayer", "Cancel")
        check("Cancel adds nothing", w.numLayers() == 2)

    @case
    def keys_and_buttons():
        w = graph(3)
        w.setActiveLayer(w.layer(1))
        seen = []
        for k in (KEY.Key_F12, KEY.Key_F12, KEY.Key_F12, KEY.Key_F10):
            Q.keyClick(w, k)
            seen.append((w.activeLayer().curveNames()[0], chosen(w)))
        check("F12 goes to the next layer, F10 to the previous", seen == [("L_3", ["2"]), ("L_4", ["3"]), ("L_2", ["1"]), ("L_4", ["3"])], seen)
        Q.mouseClick(buttons(w)[1], BTN.LeftButton)
        check("the button chooses its layer", w.activeLayer().curveNames()[0] == "L_3" and chosen(w) == ["2"], chosen(w))

    @case
    def wheel():
        w = graph(2)
        c = canvas(w)

        def turn(layer, mod, delta):
            g = w.layer(layer)
            p = QtCore.QPointF(c.mapTo(w, g.geometry().center()))
            before = g.size()
            e = QtGui.QWheelEvent(p, QtCore.QPointF(w.mapToGlobal(p.toPoint())), QtCore.QPoint(), delta, BTN.NoButton, mod, QtCore.Qt.ScrollPhase.NoScrollPhase, False)
            W.QApplication.sendEvent(w, e)
            return g.width() - before.width(), g.height() - before.height()
        up, side = QtCore.QPoint(0, 120), QtCore.QPoint(120, 0)
        check("Ctrl: height", turn(1, MOD.ControlModifier, up) == (0, 5) and turn(1, MOD.ControlModifier, -up) == (0, -5))
        check("Alt: width (Qt turns the wheel sideways)", turn(2, MOD.AltModifier, side) == (5, 0) and turn(2, MOD.AltModifier, -side) == (-5, 0))
        check("Shift: both", turn(1, MOD.ShiftModifier, up) == (5, 5), rects(w))
        check("no key: nothing", turn(1, MOD.NoModifier, up) == (0, 0))
        for _ in range(200):
            turn(1, MOD.ShiftModifier, -up)
        check("never smaller than nothing", w.layer(1).width() >= 20 and w.layer(1).height() >= 20, rects(w))
        g = w.layer(2)
        r = g.geometry()
        g.move(r.x(), 0)
        p = c.mapTo(w, QtCore.QPoint(r.center().x(), 3))
        e = QtGui.QWheelEvent(QtCore.QPointF(p), QtCore.QPointF(w.mapToGlobal(p)), QtCore.QPoint(), up, BTN.NoButton, MOD.ControlModifier, QtCore.Qt.ScrollPhase.NoScrollPhase, False)
        W.QApplication.sendEvent(w, e)
        check("the layer under the mouse, also at its edge", g.height() == r.height() + 5, (g.height(), r.height()))

    @case
    def with_the_mouse():
        w = graph(2)
        c = canvas(w)
        selector = lambda: [x for x in c.findChildren(W.QWidget) + w.findChildren(W.QWidget) if x.metaObject().className() == "SelectionMoveResizer"]

        def press(g, mod=MOD.NoModifier):
            Q.mouseClick(w, BTN.LeftButton, mod, c.mapTo(w, g.geometry().topLeft() - QtCore.QPoint(2, 2)))
        press(w.layer(1))
        check("a click on the edge of a layer selects it", len(selector()) >= 1 and chosen(w) == ["1"], (selector(), chosen(w)))
        s = selector()[0]
        old = rects(w)
        m = s.mapFrom(c, old[0].center())
        Q.mousePress(s, BTN.LeftButton, MOD.NoModifier, m)
        Q.mouseMove(s, m + QtCore.QPoint(10, 6)); Q.qWait(10)
        Q.mouseMove(s, m + QtCore.QPoint(20, 12)); Q.qWait(10)
        Q.mouseRelease(s, BTN.LeftButton, MOD.NoModifier, m + QtCore.QPoint(20, 12)); Q.qWait(10)
        now = rects(w)
        check("dragging moves the layer, not its size, not the other one", now[0].topLeft() - old[0].topLeft() == QtCore.QPoint(20, 12) and now[0].size() == old[0].size() and now[1] == old[1], (old, now))
        press(w.layer(2), MOD.ShiftModifier)
        old = rects(w)
        for k in (KEY.Key_Right, KEY.Key_Down, KEY.Key_Return):
            Q.keyClick(selector()[0], k)
        now = rects(w)
        check("both layers move with the arrows and Enter", all(b.topLeft() - a.topLeft() == QtCore.QPoint(1, 1) for a, b in zip(old, now)), (old, now))
        answer("deleteLayer", "No")
        Q.qWait(30)
        if selector():
            Q.keyClick(selector()[0], KEY.Key_Right)
        c.repaint(); Q.qWait(20)
        check("a selected layer can be removed", w.numLayers() == 1)
        call("deleteLayer"); Q.qWait(30)
        check("and the last selected one", w.numLayers() == 0 and not selector(), selector())

    @case
    def a_layer_of_text():
        w = graph(1)
        answer("addText", "Cancel")
        check("Cancel: no text", w.numLayers() == 1 and W.QApplication.overrideCursor() is None)
        c, old = canvas(w), rects(w)[0]
        answer("addText", "On New Layer")

        def write(d):
            d.findChildren(W.QTextEdit)[0].setPlainText("written by the test")
            button(d, "OK").click()
        drive(lambda: Q.mouseClick(c, BTN.LeftButton, MOD.NoModifier, QtCore.QPoint(60, 70)), write)
        Q.qWait(30)
        g = w.layer(w.numLayers())
        check("a layer where the mouse was pressed", w.numLayers() == 2 and g.pos() == QtCore.QPoint(60, 70) and rects(w)[0] == old, rects(w))
        f = tmpfile("text.sciprj")
        M.rootFolder().save(f)
        check("the text of the dialog is on it", "written by the test" in open(f, encoding="utf-8").read())
        check("the mouse is free again", W.QWidget.mouseGrabber() is None and W.QApplication.overrideCursor() is None, (W.QWidget.mouseGrabber(), W.QApplication.overrideCursor()))
        answer("addText", "On New Layer")
        w.confirmClose(False); w.close(); Q.qWait(30)
        check("the graph is closed instead: the mouse is free too", W.QWidget.mouseGrabber() is None and W.QApplication.overrideCursor() is None, (W.QWidget.mouseGrabber(), W.QApplication.overrideCursor()))
        while W.QApplication.overrideCursor():
            W.QApplication.restoreOverrideCursor()


start(tests, lang="en")
