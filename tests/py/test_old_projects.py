"""Projects of old versions (QtiPlot up to 0.9.0, SciDAVis before 0.2.0) and of SciDAVis 0.2.0: what is in the file is
in the windows. The files of the oldest formats are written here."""
import os, re, sys, tempfile
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from context_menu import *
from PyQt6 import QtGui

TMP = tempfile.mkdtemp(prefix="scidavis-old-").replace("\\", "/")
path = lambda *p: "/".join((TMP,) + p)
MAIN = dict(vars(M))
TAB = lambda *a: "\t".join(str(x) for x in a)


def number(program, version):
    a, b, c = (int(x) for x in version.split("."))
    return 100 * a + 10 * b + c if program == "QtiPlot" else (a << 16) + (b << 8) + c


def table_lines(v, name="Old", label=True):
    out = ["<table>", TAB(name, 4, 5, "24.12.2006 10:11:12", 1, 0, 2) if v < 78 else TAB(name, 4, 5, "24.12.2006 10:11:12"),
           TAB("geometry", 10, 20, 400, 300),
           TAB("header", "x", "y", "when", "word", "err") if v < 78 else TAB("header", "x[X]", "y[Y]", "when", "word", "err[yEr]"),
           TAB("ColWidth", 110, 90, 130, 100, 100)]
    if v >= 80:
        out += ["<com>", '<col nr="1">', 'col("x")^2', "</col>", "</com>"]
    else:
        out += [TAB("com", "", 'col("x")^2', "", "", "")]
    if v > 65:
        out += [TAB("ColType", "0;0/13", "0;0/13", "2;dd.MM.yyyy", "1", "0;0/13")]
    if v > 71:
        out += [TAB("Comments", "the x", "", "", "", ""), TAB("WindowLabel", "a label", 2)]
    point = "." if v >= 0x000100 else ","                           # the decimal point was the one of the computer
    d = lambda s: s.replace(".", point if v < 90 else ".")
    out += ["<data>",
            TAB(0, d("1.5"), d("2.25"), "03.02.2007", "one", d("0.1")),
            TAB(1, 2, 4, "28.12.2007", "", d("0.2")),
            TAB(2, 3, 9, "", "three", ""),
            TAB(3, d("-1.5e-3"), 16, "", "four", d("0.4")), "</data>", "</table>"]
    return out


def matrix_lines(v):
    out = ["<matrix>", TAB("Grid", 2, 3, "24.12.2006 10:11:12"), TAB("geometry", 30, 40, 400, 300), TAB("ColWidth", 77)]
    out += ["<formula>", "i+j", "</formula>"] if v >= 90 else [TAB("Formula", "i+j")]
    out += [TAB("TextFormat", "f", 3)]
    if v > 71:
        out += [TAB("WindowLabel", "grid label", 2)]
    if v > 81:
        out += [TAB("Coordinates", 1, 5, 2, 8)]
    return out + ["<data>", TAB(0, 1.5, 2, 3), TAB(1, 4, "", 6), "</data>", "</matrix>"]


def note_lines(v):
    return ["<note>", TAB("Remarks", "24.12.2006 10:11:12"), TAB("geometry", 50, 60, 400, 300), TAB("WindowLabel", "", 2),
            TAB("AutoExec", 0), "<content>", "first line", "", "third line", "</content>", "</note>"]


def graph_lines(v, table="Old"):
    colour = lambda i, s: i                                     # numbers of the palette
    out = ["<multiLayer>", TAB("Plot", 1, 1, "24.12.2006 10:11:12"), TAB("geometry", 70, 80, 500, 400)]
    if v > 71:
        out += [TAB("WindowLabel", "", 2)]
    if v > 83:
        out += [TAB("Margins", 5, 5, 5, 5), TAB("Spacing", 5, 5), TAB("LayerCanvasSize", 400, 300), TAB("Alignement", 0, 0)]
    out += ["<graph>", TAB("ggeometry", 5, 5, 450, 330), TAB("PlotTitle", "Old title", "#ff0000", 4),
            TAB("TitleFont", "Arial", 14, 75, 0, 0, 0), TAB("Background", "#ffffee"), TAB("Margin", 0), TAB("Border", 0, "#000000"),
            TAB("grid", 1, 0, 1, 0, 0, 2, 0.5, 18, 2, 0.5, 0, 2, 0.5, 18, 2, 0.5, 0, 0, 2, 0),
            TAB("EnabledAxes", 1, 0, 1, 0), TAB("AxesTitles", "along", "up", "", ""),
            TAB("AxesTitleColors", "#000000", "#0000ff", "#000000", "#000000"),
            TAB("AxesTitleAlignment", 4, 4, 4, 4), TAB("TicksLength", 5, 9), TAB("EnabledTickLabels", 1, 0, 1, 0),
            TAB("LabelsFormat", 0, 4, 0, 4, 0, 4, 0, 4)]
    after = [TAB("EnabledTicks", -1, 1, 2, 1)] if v < 86 else [TAB("MajorTicks", 3, 1, 2, 1), TAB("MinorTicks", 2, 1, 2, 1)]
    if v < 88:
        after += [TAB("scale", 0, 5, 1, 5, 5, 1, 0, 0, 0, 20, 5, 4, 5, 1, 0, 0)]
    else:
        after += [TAB("scale", i, *([0, 20, 5] if i < 2 else [0, 5, 1]), 5, 5, 0, 0) for i in range(4)]
    curve = ["curve", "Old_x" if v >= 72 else 0, "Old_y", 2, 1, colour(1, "#ff0000"), 0, 2, 9, 0 if v <= 78 else 1,
             colour(2, "#00ff00"), colour(3, "#0000ff"), 0, colour(0, "#000000"), 0]
    if v >= 78:
        curve += [1]
    if v >= 88:
        curve += [2, 0]
    if v >= 90:
        curve += [0, 3, 1]
    out += [TAB(*curve)]
    form = "f=x*2,x,0,4" if v < 87 else "0,F1,x*2,x,0,4"
    if v >= 0x000105:
        form = "0,F1,x,0,4"
    f = ["FunctionCurve", form, 50, 0, 0, 0, 1, colour(4, "#ff00ff"), 0, 1, 5, 0, colour(0, "#000000"), -1, 0, colour(0, "#000000"), 0]
    if v >= 78:
        f += [1]
    if v >= 88:
        f += [2, 0]
    if v >= 90:
        f += [1]
    out += [TAB(*f)]
    if v >= 0x000105:
        out += ["<formula>", "x*2", "</formula>"]
    out += after
    look = ["Arial", 12, 50, 0, 0, 0]
    place = (60, 70) if v < 86 else (1.0, 15.0)
    if v < 71:
        look += ["#000000", 1, 0]
    elif v < 90:
        look += ["#0000ff", 1, 0, "#ffffff"]
    else:
        look += ["#0000ff", 1, 0, "#ffffff", 255]
    if v < 90:
        out += [TAB("Legend", *place, *look, "the legend", "second line"), TAB("textMarker", *place, *look, "a text")]
        out += [TAB("lineMarker", *((50, 60, 90, 100) if v < 86 else (1, 5, 3, 10)), 2, "#ff0000", "SolidLine", 1, 0)]
    else:
        out += [TAB("<legend>", *place, *look, "the legend", "second line</legend>"), TAB("<text>", *place, *look, "a text</text>")]
        out += [TAB("<line>", 1, 5, 3, 10, 2, "#ff0000", "SolidLine", 1, 0, 8, 30, "1</line>")]
    return out + ["</graph>", "</multiLayer>"]


def project(program, version):
    v = number(program, version)
    out = ["%s %s project file" % (program, version)] + (["the second line of the head"] if v < 73 else [])
    out += [TAB("<scripting-lang>", "muParser"), TAB("<windows>", 4)]
    out += ["<folder>\tInside\t24.12.2006 10:11:12\t24.12.2006 10:11:12"]
    return "\n".join(out + table_lines(v) + matrix_lines(v) + note_lines(v) + graph_lines(v) + ["</folder>", "<log>", "the old log", "</log>", ""])


OLD = [("QtiPlot", "0.6.5"), ("QtiPlot", "0.7.0"), ("QtiPlot", "0.7.7"), ("QtiPlot", "0.8.5"), ("QtiPlot", "0.8.9"), ("QtiPlot", "0.9.0"),
       ("SciDAVis", "0.1.0"), ("SciDAVis", "0.1.3"), ("SciDAVis", "0.1.5")]


def mains():
    return [w for w in W.QApplication.topLevelWidgets() if w.inherits("ApplicationWindow")]


def shut(*ws):
    for w in ws:
        QtCore.QMetaObject.invokeMethod(w, "savedProject", QtCore.Qt.ConnectionType.DirectConnection)
        w.close()
    Q.qWait(50)
    vars(M).update(MAIN)


def drop(f):
    """The file is dropped on the main window."""
    md = QtCore.QMimeData(); md.setUrls([QtCore.QUrl.fromLocalFile(f)])
    a = (QtCore.Qt.DropAction.CopyAction, md, BTN.LeftButton, MOD.NoModifier)
    W.QApplication.sendEvent(M.app, QtGui.QDragEnterEvent(QtCore.QPoint(5, 5), *a))
    W.QApplication.sendEvent(M.app, QtGui.QDropEvent(QtCore.QPointF(5, 5), *a))


def tests():
    call("modifiedProject")
    root = M.rootFolder()

    def look(ws, what, v):
        """The windows of an old project: everything the file told."""
        by = {w.metaObject().className(): w for w in ws}
        if not check_kinds(what, by):
            return
        t, m, n, g = by["Table"], by["Matrix"], by["Note"], by["MultiLayer"]
        near_list(what + ": numbers", [t.cell(c, r) for c in (1, 2) for r in range(1, 5)], [1.5, 2, 3, -1.5e-3, 2.25, 4, 9, 16])
        check(what + ": names of the columns", [t.colName(i) for i in range(1, 6)] == ["x", "y", "when", "word", "err"], [t.colName(i) for i in range(1, 6)])
        if v > 65:
            check(what + ": words", [t.text(4, r) for r in range(1, 5)] == ["one", "", "three", "four"], [t.text(4, r) for r in range(1, 5)])
            check(what + ": dates", [t.text(3, r)[:10] for r in range(1, 5)] == ["2007-02-03", "2007-12-28", "", ""], [t.text(3, r) for r in range(1, 5)])
        check(what + ": an empty cell stays empty", t.text(5, 3) == "", t.text(5, 3))
        check(what + ": the formula", t.column("y").formula(1) == 'col("x")^2', t.column("y").formula(1))
        if v > 71:
            check(what + ": the label", t.windowLabel() == "a label" and m.windowLabel() == "grid label", (t.windowLabel(), m.windowLabel()))
            check(what + ": the comment", t.column("x").comment() == "the x", t.column("x").comment())
        near_list(what + ": matrix", [m.cell(r, c) for r, c in ((1, 1), (1, 2), (1, 3), (2, 1), (2, 3))], [1.5, 2, 3, 4, 6])
        if v > 81:
            near_list(what + ": coordinates", [m.xStart(), m.xEnd(), m.yStart(), m.yEnd()], [1, 5, 2, 8])
        check(what + ": note", n.text().replace("\r", "").strip("\n") == "first line\n\nthird line", repr(n.text()))
        l = g.activeLayer()
        check(what + ": the curves", l is not None and l.numCurves() == 2, l and l.curveNames())
        if l is None or l.numCurves() < 2:
            return
        c = l.curve(0)
        near_list(what + ": the curve", [c.x(0), c.y(0), c.x(2), c.y(2)], [-1.5e-3, 16, 2, 4] if c.x(0) < 0 else [1.5, 2.25, 3, 9])
        f = l.curve(1)
        near(what + ": the function", f.y(f.dataSize() - 1), 8, 1e-6)
        s = saved(g)
        row = [x for x in s if x.startswith("curve\t")][0].split("\t")
        check(what + ": colours of the curve", [row[5], row[10], row[11]] == ["#ffff0000", "#ff00ff00", "#ff0000ff"], row)
        check(what + ": the symbol is an ellipse", row[8:10] == ["9", "1"], row)
        title = [x for x in s if x.startswith("PlotTitle")][0]
        check(what + ": title", title.split("\t")[1:3] == ["Old title", "#ffff0000"], title)
        font = [x for x in s if x.startswith("TitleFont")][0].split("\t")
        check(what + ": a bold title is bold", font[3] == "700", font)
        check(what + ": titles of the axes", [x for x in s if x.startswith("AxesTitles")][0].split("\t")[1:3] == ["along", "up"], [x for x in s if x.startswith("AxesTitles")])
        legend = [x for x in s if x.startswith("<legend>")]
        check(what + ": legend", len(legend) == 1 and "the legend\tsecond line" in legend[0], legend)
        check(what + ": text and arrow", len([x for x in s if x.startswith("<text>")]) == 1 and len([x for x in s if x.startswith("<line>")]) == 1)
        scale = [x.split("\t")[1:4] for x in s if x.startswith("scale\t")]
        check(what + ": scales", [(float(a), float(b)) for i, a, b in scale] == [(0, 20), (0, 20), (0, 5), (0, 5)], scale)
        ticks = [x for x in s if x.startswith("MajorTicks")]
        check(what + ": ticks", ticks and ticks[0].split("\t")[1:5] == ["3", "1", "2", "1"], ticks)

    def check_kinds(what, by):
        return check(what + ": all windows", sorted(by) == ["Matrix", "MultiLayer", "Note", "Table"], sorted(by)) or len(by) == 4

    def saved(w):
        f = path("now.sciprj")
        w.folder().save(f)
        return open(f, encoding="utf-8").read().split("\n")

    @case
    def appended():
        for program, version in OLD:
            f = path("%s-%s%s" % (program, version.replace(".", ""), ".qti" if program == "QtiPlot" else ".sciprj"))
            open(f, "w", encoding="utf-8").write(project(program, version))
            M.app.setActiveFolder(root)
            new = new_windows(lambda: drive(lambda: M.app.appendProject(f)))
            what = program + " " + version
            check(what + ": no message", not boxes, boxes)
            try:
                look(new, what, number(program, version))
            except Exception as x:
                import traceback; check(what, False, traceback.format_exc()[-300:])
            M.app.setActiveFolder(root)
            for w in new:
                w.confirmClose(False); w.close()
            Q.qWait(20)

    @case
    def backup_and_newer():
        f = path("backup.qti~")
        open(f, "w", encoding="utf-8").write(project("QtiPlot", "0.7.0"))
        M.app.setActiveFolder(root)
        new = new_windows(lambda: drive(lambda: M.app.appendProject(f)))
        look(new, "the backup copy of QtiPlot 0.7.0", 70)
        f = path("newer.qti")
        open(f, "w", encoding="utf-8").write(project("QtiPlot", "0.9.0").replace("0.9.0", "0.9.8", 1))
        M.app.setActiveFolder(root)
        new = new_windows(lambda: drive(lambda: M.app.appendProject(f)))
        check("a QtiPlot that is too new: a message, nothing is added", len(boxes) == 1 and not new, (boxes, new))

    @case
    def own_window():
        M.app.setActiveFolder(root)
        for program, version in (("QtiPlot", "0.6.5"), ("QtiPlot", "0.9.0"), ("SciDAVis", "0.1.3")):
            f = path("window-%s%s" % (version.replace(".", ""), ".qti" if program == "QtiPlot" else ".sciprj"))
            open(f, "w", encoding="utf-8").write(re.sub("</?folder>.*\n", "", project(program, version)))
            before = mains()
            call("modifiedProject")                             # a window without work would be closed
            drive(lambda: (drop(f), Q.qWait(400)))
            new = [w for w in mains() if w not in before]
            check("%s %s opens in its window" % (program, version), len(new) == 1 and not boxes, (new, boxes))
            if new:
                ws = new[0].findChild(W.QMdiArea).subWindowList()
                check("with its windows", len(ws) == 4, [type(w) for w in ws])
                log = [e.toPlainText() for e in new[0].findChildren(W.QTextEdit) if "the old log" in e.toPlainText()]
                check("with its log", len(log) == 1, log)
            shut(*new)

    @case
    def examples():
        """The projects of the tutorial, saved by SciDAVis 0.2.0."""
        folder = os.path.join(os.path.dirname(os.path.dirname(os.environ["SCIDAVIS_TESTS_DIR"].rstrip("/\\"))), "doc", "tutorial")
        want = {"simple-2dplot": ["MultiLayer", "Table"], "2axes-2dplot": ["Matrix", "MultiLayer", "Table"],
                "exemple-session": ["Table"], "3d-plot-from-matrix": ["Graph3D", "Matrix"]}
        for name, kinds in want.items():
            f = os.path.join(folder, name + ".sciprj")
            if not os.path.exists(f):
                check(name + " is there", False, f)
                continue
            M.app.setActiveFolder(root)
            new = new_windows(lambda: drive(lambda: M.app.appendProject(f.replace("\\", "/"))))
            got = sorted(w.metaObject().className() for w in new)
            check(name, (set(kinds) - {"Graph3D"}) <= set(got) and not boxes, (got, boxes))
            for g in [w for w in new if w.metaObject().className() == "MultiLayer"]:
                check(name + ": the graph has its curves", g.activeLayer().numCurves() >= 1, g.activeLayer().curveNames())
            # git, mail and editors change the ends of the lines
            text = open(f, "rb").read().replace(b"\r\n", b"\n")
            seen = {}
            for ends, end in (("Unix", b"\n"), ("Windows", b"\r\n")):
                copy = tmpfile("ends_%s.sciprj" % ends)
                open(copy, "wb").write(text.replace(b"\n", end))
                M.app.setActiveFolder(root)
                new = new_windows(lambda: drive(lambda: M.app.appendProject(copy.replace("\\", "/"))))
                seen[ends] = sorted((w.metaObject().className(), [[w.text(c, r) for r in range(1, w.numRows() + 1)] for c in range(1, w.numCols() + 1)] if w.metaObject().className() == "Table" else []) for w in new), list(boxes)
            check(name + ": the same with the line ends of Windows", seen["Unix"] == seen["Windows"] and not boxes, str(seen)[:600])


start(tests, lang="en")
