"""Duplicate window, templates, copy and paste of layers, texts and arrows: a copy must be what the original is."""
import os, re, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from file_dialogs import *
from PyQt6 import QtGui

Q = QtTest.QTest


def block(w):
    """The window as the project file tells it, without its name, dates and place."""
    f = tmpfile("dup.sciprj")
    M.rootFolder().save(f)
    text = open(f, encoding="utf-8").read()
    for tag in ("multiLayer", "SurfacePlot"):
        for b in re.findall(r"<%s>\n(.*?)</%s>" % (tag, tag), text, re.S):
            if b.split("\t")[0] == w.name():
                return [l for l in b.splitlines()[1:] if not l.startswith("geometry")]
    raise AssertionError("not saved: " + w.name())


def different(a, b):
    out = ["-" + l for l in a if l not in b] + ["+" + l for l in b if l not in a]
    return out or ([] if len(a) == len(b) else ["%d lines and %d" % (len(a), len(b))])


def duplicate(w):
    activate(w)
    new = new_windows(lambda: call("clone"), w.metaObject().className())
    return new[0] if new else None


def close(*ws):
    for w in ws:
        w.confirmClose(False)
        w.close()
    Q.qWait(10)


def tests():
    t = M.newTable("D", 5, 6)
    for r in range(6):
        for c, v in enumerate((r + 1, (r - 2) ** 2 + 1, 3 * r + 1, 0.5, r % 3 + 1)):
            t.setCell(c + 1, r + 1, v)
    cap = lambda l: [x for x in l if x]

    def same(name, w):
        d = duplicate(w)
        check(name + ": a copy is made", d is not None and d.name() != w.name())
        a, b = block(w), block(d)
        diff = different(a, b)
        check(name + ": the copy is the same", not diff, diff[:6])
        close(d)

    @case
    def kinds_of_graphs():
        for style, name in ((0, "line"), (1, "symbols"), (2, "line and symbols"), (3, "vertical bars"), (4, "area"), (5, "pie"), (6, "drop lines"), (7, "spline"),
                            (8, "steps"), (9, "histogram"), (10, "horizontal bars"), (13, "box")):
            w = M.plot(t, ("2",) if style in (5, 9) else ("2", "3"), style)
            if w is None:
                check(name + ": drawn", False)
                continue
            w.show(); Q.qWait(20)
            same(name, w)
            close(w)

    @case
    def everything_on_one_graph():
        w = M.plot(t, ("2", "3"), 2)
        w.resize(640, 520); w.show(); Q.qWait(30)
        l = w.activeLayer()
        l.setTitle("A title"); l.setXTitle("time"); l.setYTitle("speed"); l.setRightTitle("right"); l.setTopTitle("top")
        l.setTitleFont(QtGui.QFont("Arial", 17)); l.setAxisTitleFont(0, QtGui.QFont("Arial", 9)); l.setAxisFont(2, QtGui.QFont("Arial", 7))
        l.setBackgroundColor(QtGui.QColor("#ffeeee")); l.setCanvasColor(QtGui.QColor("#eeffee")); l.setFrame(2, QtGui.QColor("red")); l.setMargin(7)
        l.setAxesColor(QtGui.QColor("#0000aa")); l.setAxesLinewidth(2)
        l.enableAxis(1); l.enableAxis(3)
        l.setScale(0, 0.5, 200, 0.0, 5, 5, 1); l.setScale(2, 0, 8, 2.0)
        l.setAxisNumericFormat(0, 2, 3)
        a = l.newLegend("rotated"); a.setTextColor(QtGui.QColor("green")); a.setBackgroundColor(QtGui.QColor(10, 20, 30, 40))
        l.addErrorBars("D_2", t, "4")
        l.showCurve(1, False)
        l.insertFunctionCurve("3*x+1", 0, 5, 77)
        l.replot()
        same("titles, fonts, colours, axes, texts, error bars, function, hidden curve", w)
        f = tmpfile("again.sciprj")
        M.rootFolder().save(f)
        new = new_windows(lambda: M.app.appendProject(f), "MultiLayer")
        diff = [x for x in different(block(w), block(new[-1])) if re.match("[+-](Margin|Border|CanvasFrame|Background)", x)]
        check("margins and frames do not grow when a project is opened", len(new) == 1 and not diff, (new, diff))
        close(*new)
        l2 = w.addLayer(); l2.insertCurve(t, "5", 0)
        w.arrangeLayers(True, False)
        same("two layers", w)
        close(w)

    @case
    def maps():
        m = M.newMatrix("Dm", 4, 5)
        for r in range(4):
            for c in range(5):
                m.setCell(r + 1, c + 1, r * c + r)
        for command in ("plotGrayScale", "plotColorMap", "plotContour"):
            activate(m)
            w = new_windows(lambda: call(command), "MultiLayer")[0]
            same(command, w)
            close(w)
        d = duplicate(m)
        check("a matrix", [[d.cell(r, c) for c in range(1, 6)] for r in range(1, 5)] == [[m.cell(r, c) for c in range(1, 6)] for r in range(1, 5)])

    @case
    def table_and_note():
        x = M.newTable("Dt", 3, 3)
        x.column(1).setColumnMode("Text")
        x.setColName(1, "time")
        x.column(2).setPlotDesignation("yErr") if False else None
        x.setCell(1, 1, 1.5); x.setText(2, 2, "text"); x.setWindowLabel("a label")
        d = duplicate(x)
        rows = lambda q: [[q.text(c, r) for c in (1, 2, 3)] for r in (1, 2, 3)]
        check("cells, an empty cell stays empty", rows(d) == rows(x) == [["1.5", "", ""], ["", "text", ""], ["", "", ""]], rows(d))
        check("names of the columns, label", [d.colName(c) for c in (1, 2, 3)] == [x.colName(c) for c in (1, 2, 3)] and d.windowLabel() == "a label")
        d.setCell(1, 1, 9.0)
        check("the original is another table", x.cell(1, 1) == 1.5)
        n = M.newNote("Dn"); n.setText("1+1\nsecond")
        d = duplicate(n)
        check("a note", d.text() == n.text(), d.text())

    @case
    def templates():
        w = M.plot(t, ("2", "3"), 2)
        w.resize(640, 520); w.show(); Q.qWait(30)          # not the size of a new window
        l = w.activeLayer()
        l.setTitle("From a template"); l.setXTitle("abscissa"); l.setCanvasColor(QtGui.QColor("#eeffee")); l.setScale(2, 0, 8, 2.0)
        l.replot()
        f = tmpfile("graph.qpt")
        activate(w)
        drive(lambda: call("saveAsTemplate"), choose_files(f))
        check("a template is saved", os.path.exists(f) and "From a template" in open(f, encoding="utf-8").read())
        new = new_windows(lambda: drive(lambda: call("openTemplate"), choose_files(f)), "MultiLayer")
        Q.qWait(50)
        check("a graph from the template", len(new) == 1, new)
        keep = lambda ls: [x for x in ls if re.match("PlotTitle|Background|XTitle|YTitle|AxesTitleColors|TitleFont|CanvasBackground|scale|grid|Margins|Spacing", x)]
        diff = different(keep(block(w)), keep(block(new[0])))
        check("titles, colours and scales of the template, no curves", not diff and new[0].activeLayer().numCurves() == 0, (diff, new[0].activeLayer().numCurves()))
        x = M.newTable("Tt", 3, 7)
        x.setColName(2, "speed")
        names = [x.colName(c) for c in (1, 2, 3)]
        f = tmpfile("table.qtt")
        activate(x)
        drive(lambda: call("saveAsTemplate"), choose_files(f))
        new = new_windows(lambda: drive(lambda: call("openTemplate"), choose_files(f)), "Table")
        check("a table from a template", len(new) == 1 and (new[0].numRows(), new[0].numCols()) == (7, 3) and [new[0].colName(c) for c in (1, 2, 3)] == names,
              new and [(new[0].numRows(), new[0].numCols()), [new[0].colName(c) for c in range(1, new[0].numCols() + 1)], names])
        m = M.newMatrix("Tm", 4, 5); m.setCoordinates(1, 2, 3, 4); m.setFormula("i+\nj")
        f = tmpfile("matrix.qmt")
        activate(m)
        drive(lambda: call("saveAsTemplate"), choose_files(f))
        new = new_windows(lambda: drive(lambda: call("openTemplate"), choose_files(f)), "Matrix")
        n = new and new[0]
        check("a matrix from a template", n and (n.numRows(), n.numCols()) == (4, 5) and (n.xStart(), n.xEnd(), n.yStart(), n.yEnd()) == (1, 2, 3, 4) and n.formula() == "i+\nj",
              n and (n.numRows(), n.numCols(), n.xStart(), n.xEnd(), n.yStart(), n.yEnd()))
        for name, text in (("empty.qpt", ""), ("foreign.qpt", "something else\n"), ("cut.qpt", open(tmpfile("graph.qpt"), encoding="utf-8").read()[:900])):
            f = tmpfile(name); open(f, "w", encoding="utf-8").write(text)
            new = new_windows(lambda: drive(lambda: call("openTemplate"), choose_files(f)))
            check("%s: no hang, no crash" % name, name == "cut.qpt" or (not new and len(boxes) == 1), (new, boxes))
            check("%s: no waiting cursor" % name, W.QApplication.overrideCursor() is None)

    @case
    def paste_of_layers_and_texts():
        w = M.plot(t, "2", 1); w.resize(640, 520); w.show(); Q.qWait(30)
        l = w.activeLayer()
        l.removeLegend(); l.replot()
        texts = lambda q: [x for x in block(q) if x.startswith("<text>") or x.startswith("<legend>")]
        activate(w)
        call("pasteSelection")
        check("nothing was copied: nothing is pasted", not texts(w), texts(w))
        a = l.newLegend("Marked"); a.setTextColor(QtGui.QColor("#ff0000")); a.setOrigin(QtCore.QPoint(60, 60)); l.replot()
        c = l.canvas()
        Q.mouseClick(c, QtCore.Qt.MouseButton.LeftButton, pos=QtCore.QPoint(75, 72)); Q.qWait(30)
        call("copySelection")
        call("pasteSelection")
        x = [q.split("\t") for q in texts(w)]
        check("a text is copied with its colour and angle", len(x) == 2 and x[0][3:] == x[1][3:], x)
        c.setFocus()
        l2 = M.plot(t, "3", 1); l2.show(); Q.qWait(20); activate(l2)
        call("copySelection")                                   # the layer
        e = M.newGraph()
        activate(e)
        had = e.numLayers()
        call("pasteSelection")
        check("a layer is pasted with its curve", e.numLayers() == had + 1 and "D_3" in e.layer(e.numLayers()).curveNames(), e.numLayers())

    @case
    def names_that_contain_others():
        a, b = M.newTable("T1", 3, 3), M.newTable("T10", 3, 3)
        for x in (a, b):
            for r in range(3):
                x.setCell(1, r + 1, r); x.setCell(2, r + 1, r + 1); x.setCell(3, r + 1, 2 * r)
        w = M.plot(b, ("2", "3"), 1); w.show(); Q.qWait(20)
        l = w.activeLayer(); l.setLegend("\\l(1)T10_2\nT1 and T1_2, xT1_2")
        activate(a)

        def name(new):
            def f(d):
                d.findChildren(W.QLineEdit)[0].setText(new); button(d, "OK").click()
            return f
        drive(lambda: call("renameActiveWindow"), name("Other"))
        check("the curves of T10 are not those of T1", list(l.curveNames()) == ["T10_2", "T10_3"], l.curveNames())
        lines = "\n".join(block(w))
        check("only names of columns change in the legend", "T10_2\t" in lines and "T1 and Other_2, xT1_2" in lines, [x for x in block(w) if "<legend>" in x])
        b.column(1).setName("2-a")
        b.column(2).setName("2")
        check("columns renamed", list(l.curveNames()) == ["T10_2-a", "T10_2"], l.curveNames())
        activate(b)
        b.removeCol(["T10_2"])
        Q.qWait(20)
        check("a removed column takes its own curve only", list(l.curveNames()) == ["T10_2-a"], l.curveNames())

    @case
    def paste_after_the_table_is_gone():
        x = M.newTable("Gone", 2, 4)
        for r in range(4):
            x.setCell(1, r + 1, r); x.setCell(2, r + 1, r)
        w = M.plot(x, "2", 1); w.show(); Q.qWait(20); activate(w)
        call("copySelection")
        close(x)
        activate(w)
        call("pasteSelection")
        Q.qWait(30)
        w.activeLayer().replot()
        block(w)
        check("a layer copied before its table was deleted", "Gone_2" not in w.activeLayer().curveNames(), w.activeLayer().curveNames())


start(tests, lang="en")
