"""Curves of a graph: the kind of a curve is changed by the menu, every style of lines, areas and boxes is the same after
the project is opened, functions are changed in their dialog, pictures and arrows are copied."""
import os, re, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from table_case import *
from PyQt6 import QtGui

Q = QtTest.QTest
INT = lambda v: QtCore.Q_ARG(int, v)
LINE, SCATTER, LINES, VBARS, AREA, PIE, DROPS, SPLINE, HSTEPS, HISTOGRAM, HBARS, XYXY, ERRORS, BOX, XYAM, VSTEPS = range(16)
SIMPLE = {"line": LINE, "scatter": SCATTER, "line and symbols": LINES, "area": AREA, "drop lines": DROPS, "spline": SPLINE, "horizontal steps": HSTEPS, "vertical steps": VSTEPS,
          "vertical bars": VBARS, "horizontal bars": HBARS}


def close(*ws):
    for w in ws or M.app.windows():
        w.confirmClose(False); w.close()
    Q.qWait(10)


def project():
    f = tmpfile("graph_curves.sciprj")
    M.rootFolder().save(f)
    # without folders: each opening leaves one, and they would be opened again and again
    return re.sub(r"^</?folder>.*\n", "", open(f, encoding="utf-8").read(), flags=re.M)


def block(w):
    """The lines of the graph in the project."""
    return [b for b in project().split("<multiLayer>")[1:] if b.lstrip().startswith(w.name() + "\t")][0].split("</multiLayer>")[0].splitlines()


def curves(w):
    return [l.split("\t") for l in block(w) if re.match(r"curve\t|FunctionCurve\t|ErrorBars\t|PieCurve\t", l)]


def reopened(text, name):
    """All windows are closed, the project is opened; the window with this name."""
    M.app.setActiveFolder(M.rootFolder())
    close()
    f = tmpfile("graph_curves_2.sciprj")
    open(f, "w", encoding="utf-8").write(text)
    boxes.clear()
    drive(lambda: M.app.appendProject(f))
    Q.qWait(20)
    got = [w for w in windows() if w.name() == name]
    return got[0] if got else None


def tests():
    def data():
        return table("T", [1, 2, 3, 4], [4, 1, 3, 2], [1, 2, 3, 5], [.1, .2, .3, .4])

    def graph(t, *cols, style=LINE):
        w = M.plot(t, cols or ("2",), style)
        w.show(); activate(w); Q.qWait(20)
        return w

    @case
    def kinds():
        """Another kind for the curve of the graph, from the menu Graph."""
        close()
        t = data()
        w = graph(t, "2", "3")
        l = w.activeLayer()
        l.enableAxis(1); l.setCurveAxes(1, 2, 1)
        for name, kind in list(SIMPLE.items()) * 2:
            call("selectPlotType", INT(kind))
            c = curves(w)
            check("the last curve becomes " + name, len(c) == 2 and c[1][3] == str(kind) and c[1][1:3] == ["T_1", "T_3"] and c[0][3] == "0", [x[:4] for x in c])
            check(name + ": it stays at the right axis", c[1][-5:-3] == ["2", "1"], c[1][-5:])
        l.showCurve(1, False)
        call("selectPlotType", INT(LINE)); call("selectPlotType", INT(VBARS))
        check("a hidden curve stays hidden", curves(w)[1][-1] == "0", curves(w)[1][-3:])
        for kind in (PIE, HISTOGRAM, BOX, XYXY):
            before = curves(w)
            call("selectPlotType", INT(kind))
            check("kind %d needs other columns: nothing is changed" % kind, curves(w) == before, curves(w))

    @case
    def errors():
        close()
        t = data()
        w = graph(t, "2")
        l = w.activeLayer()
        l.addErrorBars("T_2", t, "4")
        for name, kind in (("scatter", SCATTER), ("vertical bars", VBARS), ("line", LINE)):
            call("selectPlotType", INT(kind))
            l.replot(); Q.qWait(10)
            c = curves(w)
            check("%s: the curve that has error bars, not the bars" % name, len(c) == 2 and c[0][3] == str(kind) and c[1][0] == "ErrorBars" and c[1][4] == "T_4", [x[:5] for x in c])

    @case
    def functions():
        close()
        t = data()
        w = graph(t, "2")
        l = w.activeLayer()
        l.insertFunctionCurve("2*x", 1, 4, 10, "twice")
        for name, kind in SIMPLE.items():
            call("selectPlotType", INT(kind))
            l.replot(); Q.qWait(5)
            c = [x for x in curves(w) if x[0] == "FunctionCurve"]
            want = str(kind) if kind not in (VBARS, HBARS) else str(VSTEPS)
            check("a function as " + name, len(c) == 1 and c[0][5] == want and c[0][1].split(",")[1] == "twice", [x[:6] for x in curves(w)])
        check("the function is there", abs(l.curve(1).y(9) - 8) < 1e-12 and l.curve(1).dataSize() == 10)

    @case
    def styles():
        """Each style of lines, areas, symbols: opened, saved, the lines of the project are the same."""
        close()
        t = data()
        w = graph(t, "2", style=LINES)
        name = w.name()
        text = project()
        line = [l for l in text.splitlines() if l.startswith("curve\t")][0]

        def tried(what, **fields_):
            p = line.split("\t")
            for k, v in fields_.items():
                p[int(k[1:])] = str(v)
            new = "\t".join(p)
            w = reopened(text.replace(line, new), name)
            got = [l for l in block(w) if l.startswith("curve\t")] if w else []
            check(what, got == [new] and not boxes, ([(i, a, b) for i, (a, b) in enumerate(zip(new.split("\t"), got[0].split("\t"))) if a != b] if got else "no curve", boxes))
        for k in range(5):
            dash = {0: "", 1: "4 2", 2: "1 2", 3: "4 2 1 2", 4: "4 2 1 2 1 2"}[k]
            tried("line style %d" % k, _6=k, _18=dash, _7=2)
        tried("own dashes", _6=5, _18="5 1 2 1", _7=1)
        for k in range(14):
            tried("pattern of the area %d" % k, _12=1, _14=k, _13="#80ff0000")
        for k in range(16):
            tried("symbol %d" % k, _9=k, _8=11, _10="#ff00ff00", _11="#ff0000ff" if k % 2 else "-1", _15=3)
        for cap in (0, 16, 32):
            for join in (0, 64, 128):
                tried("line end %d, corner %d" % (cap, join), _16=cap, _17=join)
        w = reopened(text.replace(line, line.replace("\t" + line.split("\t")[6] + "\t", "\t-1\t", 1)), name)
        check("a line without a pen in the file does not stop the opening", w is not None and len(curves(w)) == 1, boxes)
        for field, value in ((6, "77"), (14, "99"), (9, "88"), (4, "33")):
            p = line.split("\t"); p[12] = "1"; p[field] = value
            w = reopened(text.replace(line, "\t".join(p)), name)
            check("a style that does not exist (field %d) does not stop the opening" % field, w is not None and len(curves(w)) == 1, boxes)

    @case
    def no_pen():
        """A script takes the line away."""
        close()
        w = graph(data(), "2", style=LINES)
        l, name = w.activeLayer(), w.name()
        l.curve(0).setPen(QtGui.QPen(QtCore.Qt.PenStyle.NoPen))
        w = reopened(project(), name)
        check("a curve without a line is without it after opening", w is not None and w.activeLayer().curve(0).pen().style() == QtCore.Qt.PenStyle.NoPen, boxes)

    @case
    def box_plots():
        close()
        t = table("B", [1, 2, 3, 4, 5, 6, 7, 8, 30], [2, 4, 4, 5, 6, 6, 7, 9, 11])
        w = M.plot(t, ("1", "2"), BOX)
        w.show(); Q.qWait(20)
        name = w.name()
        text = project()
        old = [l for l in text.splitlines() if l.startswith("curve\t")]
        check("two boxes", len(old) == 2 and all(l.split("\t")[3] == str(BOX) for l in old), old)
        for marks, box, width, range_, whiskers in (((1, 2, 3, 4, 5), 0, 40, (1, 2.5), (2, 1.25)), ((5, 4, 3, 2, 1), 1, 100, (3, 75), (4, 90)), ((0, 0, 0, 0, 0), 2, 0, (8, 3), (5, 95)), ((9, 9, 9, 9, 9), 3, 60, (4, 90), (0, 1))):
            new = []
            for l in old:
                p = l.split("\t")
                p[19:24] = map(str, marks); p[24:26] = [str(box), str(width)]; p[26:28] = ["%d" % range_[0], "%g" % range_[1]]; p[28:30] = ["%d" % whiskers[0], "%g" % whiskers[1]]
                new.append("\t".join(p))
            w = reopened(text.replace(old[0], new[0]).replace(old[1], new[1]), name)
            got = [l for l in block(w) if l.startswith("curve\t")]
            check("box style %d: the same after opening" % box, got == new, (got, new))
            activate(w)
            copy = new_windows(lambda: call("clone"), "MultiLayer")[0]
            check("box style %d: the same in a copy of the window" % box, [l for l in block(copy) if l.startswith("curve\t")] == new, [l for l in block(copy) if l.startswith("curve\t")])

    @case
    def function_dialog():
        close()
        w = graph(data(), "2")
        l = w.activeLayer()
        l.insertFunctionCurve("2*x", 1, 4, 10, "F1")
        l.insertPolarCurve("1+t", "t", 0, 3, "t", 20, "F2")
        l.insertParametricCurve("cos(t)", "sin(t)", 0, 6, "t", 30, "F3")
        spec = lambda: [c for c in curves(w) if c[0] == "FunctionCurve"]
        formulas = lambda: re.findall(r"<formula>\n(.*?)\n</formula>", "\n".join(block(w)), re.S)
        check("three kinds of functions", [c[1].split(",")[0] for c in spec()] == ["0", "2", "1"] and formulas() == ["2*x", "1+t", "t", "cos(t)", "sin(t)"], (spec(), formulas()))
        action = [a for a in M.app.findChildren(QtGui.QAction) if a.text() == "&Edit Function..."][0]

        def edit(formula, work):
            """The dialog of the function with this formula."""
            def look(d):
                page = d.findChildren(W.QStackedWidget)[0].currentWidget()     # the others have functions of before
                texts = [x.currentText() for x in page.findChildren(W.QComboBox)] + [x.toPlainText() for x in page.findChildren(W.QTextEdit)]
                if d.windowTitle() != "Edit function" or formula not in texts:
                    return "another"
                return work(d, page)
            for key in range(1, 12):
                action.setData(key)
                try:
                    got = with_dialog(lambda: call("showFunctionDialog"), look)
                except AssertionError:
                    continue
                if got != "another":
                    return got
            raise AssertionError("no function " + formula)
        lines_ = lambda p: [e for e in p.findChildren(W.QLineEdit) if not isinstance(e.parentWidget(), (W.QAbstractSpinBox, W.QComboBox))]
        messages.clear()

        def normal(d, p):
            seen = [e.text() for e in lines_(p)] + [p.findChildren(W.QSpinBox)[0].value()]
            p.findChildren(W.QTextEdit)[0].setPlainText("x^2")
            lines_(p)[1].setText("5"); p.findChildren(W.QSpinBox)[0].setValue(25)
            button(d, "Apply").click()
            return seen
        check("the dialog shows the function", edit("2*x", normal) == ["1", "4", 10])
        c = l.curve(1)
        check("another formula, limit and number of points", formulas()[0] == "x^2" and c.dataSize() == 25 and abs(c.y(24) - 25) < 1e-9 and abs(c.x(0) - 1) < 1e-12, (formulas(), c.dataSize(), c.y(24)))

        def bad(d, p):
            p.findChildren(W.QTextEdit)[0].setPlainText("x^2*(")
            p.findChildren(W.QSpinBox)[0].setValue(7)
            button(d, "Apply").click()
        messages.clear()
        edit("x^2", bad)
        check("a wrong formula: a message, the function is as it was", len(messages) == 1 and formulas()[0] == "x^2" and l.curve(1).dataSize() == 25, (messages, formulas()[0], l.curve(1).dataSize()))

        def limits(d, p):
            lines_(p)[0].setText("9")
            button(d, "Apply").click()
        messages.clear()
        edit("x^2", limits)
        check("limits in the wrong order: a message", len(messages) == 1 and spec()[0][1].split(",")[3:] == ["1", "5"], (messages, spec()[0][1]))

        def second(d, p):
            seen = [e.text() for e in lines_(p)], [x.currentText() for x in p.findChildren(W.QComboBox)], p.findChildren(W.QSpinBox)[0].value()
            p.findChildren(W.QComboBox)[0].setEditText("2+t"); lines_(p)[2].setText("2*pi")
            p.findChildren(W.QSpinBox)[0].setValue(41)
            button(d, "Apply").click()
            return seen
        got = edit("1+t", second)
        check("a polar function is shown", got == (["t", "0", "3"], ["1+t", "t"], 20), got)
        c = l.curve(2)
        check("a polar function is changed", formulas()[1:3] == ["2+t", "t"] and c.dataSize() == 41 and abs(c.x(40) - (2 + 6.283185307179586)) < 1e-6, (formulas(), messages))

        def third(d, p):
            seen = [e.text() for e in lines_(p)], [x.currentText() for x in p.findChildren(W.QComboBox)], p.findChildren(W.QSpinBox)[0].value()
            p.findChildren(W.QComboBox)[1].setEditText("2*sin(t)")
            button(d, "Apply").click()
            return seen
        got = edit("cos(t)", third)
        check("a parametric function is shown", got == (["t", "0", "6"], ["cos(t)", "sin(t)"], 30), got)
        check("a parametric function is changed", formulas()[3:] == ["cos(t)", "2*sin(t)"], formulas())
        old = spec()
        w = reopened(project(), w.name())
        check("functions after opening", spec() == old, (old, spec()))

    @case
    def names():
        """A name of a function with a comma (a script can give it)."""
        close()
        w = graph(data(), "2")
        name = w.name()
        w.activeLayer().insertFunctionCurve("2*x", 1, 4, 10, "sin, cos, and more")
        before = curves(w)
        w = reopened(project(), name)
        check("a function with commas in its name is opened", w is not None and curves(w) == before, (before[1][:3], w and [c[:3] for c in curves(w)], boxes))

    @case
    def pictures():
        """A picture, an arrow and a text of a graph: copied, pasted, cut, saved."""
        close()
        f = tmpfile("picture.png")
        im = QtGui.QImage(60, 40, QtGui.QImage.Format.Format_RGB32); im.fill(QtGui.QColor("#ff0000")); im.save(f)
        w = graph(data(), "2")
        l, name = w.activeLayer(), w.name()
        mark = l.addImage(f)
        l.setScale(2, 0, 10); l.setScale(0, 0, 10)
        mark.setCoordinates(3, 7, 5, 5); l.replot()
        images = lambda w: [x.replace("</image>", "").split("\t") for x in block(w) if x.startswith("<image>")]
        check("a picture is on the graph", len(images(w)) == 1 and images(w)[0][1] == f, images(w))
        Q.mouseClick(l.canvas(), QtCore.Qt.MouseButton.LeftButton, pos=QtCore.QPoint(int(l.canvas().width() * .4), int(l.canvas().height() * .4)))
        call("copySelection"); call("pasteSelection"); Q.qWait(10)
        i = images(w)
        size = lambda x: (float(x[4]) - float(x[2]), float(x[5]) - float(x[3]))
        check("a copy of the picture, of the same size", len(i) == 2 and i[1][1] == f and max(abs(a - b) for a, b in zip(size(i[0]), size(i[1]))) < .05, i)
        w2 = reopened(project(), name)
        check("pictures after opening", images(w2) == i and not boxes, (i, images(w2), boxes))
        os.rename(f, f + ".moved")
        w2 = reopened(project(), name)
        check("a picture that is lost: a message, the graph is there", len(boxes) == 2 and w2 is not None and len(curves(w2)) == 1, boxes)
        os.rename(f + ".moved", f)

    @case
    def exported():
        """The end of the name tells the format, not what is in the middle."""
        close()
        w = graph(data(), "2")
        l = w.activeLayer()
        for name, head in (("e.pdf.png", b"\x89PNG"), ("e.svg.pdf", b"%PDF"), ("e.png.svg", b"<?xml"), ("e.JPG", b"\xff\xd8"), ("e.bmp.jpg", b"\xff\xd8")):
            f = tmpfile(name)
            if os.path.exists(f):
                os.remove(f)
            drive(lambda: l.export(f))
            check("export to " + name, os.path.exists(f) and open(f, "rb").read(5).startswith(head), (boxes, os.path.exists(f) and open(f, "rb").read(5)))
        for name in ("", tmpfile("e.xyz"), tmpfile("png")):
            drive(lambda: l.export(name))
            check("export to %r: a message" % os.path.basename(name), len(boxes) == 1 and not (name and os.path.exists(name)), boxes)


start(tests, lang="en")
