"""Projects of SciDAVis 2.8 and 2.9 (Qt 5): everything in them is here as it was. A project with all kinds of tables,
curves and texts is written as 2.8 did it (checked against its sources), opened and saved again; the two are compared
line by line. The differences of 2.8: the weights of the fonts (50 normal, 75 bold), rows of functions, notes."""
import difflib, os, re, sys, tempfile
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from context_menu import *
from PyQt6 import QtGui

TMP = tempfile.mkdtemp(prefix="scidavis-28-").replace("\\", "/")
path = lambda *p: "/".join((TMP,) + p)
WEIGHT = [(re.compile(r"^(TitleFont|ScaleFont\d|AxisFont\d|numbers|xAxisLabelFont|yAxisLabelFont|zAxisLabelFont)\t"), 3),
          (re.compile(r"^<(legend|text)>\t"), 5), (re.compile(r"^title\t"), 5)]
OF_28 = {"100": "0", "300": "25", "400": "50", "500": "57", "600": "63", "700": "75", "800": "81", "900": "87"}


def as_28(text, version):
    out = []
    for line in text.split("\n"):
        f = line.split("\t")
        for form, k in WEIGHT:
            if form.match(line) and len(f) > k:
                f[k] = OF_28[f[k]]
        if f[0] == "FunctionCurve" and f[-4:-2] == ["0", "-1"]:  # 2.8 wrote there what was in the memory
            f[-4:-2] = ["1814062440", "573"]
        out.append("\t".join(f))
    out[0] = "SciDAVis %s project file" % version
    return "\n".join(out)


def compared(text):
    """The lines of a project without its version, times and places of the windows."""
    text = re.sub(r'(creation_time)="[^"]*"', "", text)
    text = text.replace("\t</legend>", "</legend>")             # an empty last line of a legend is dropped
    out, shown = [], ["1"] * 4
    for x in text.split("\n"):
        f = x.split("\t")
        if f[0] == "EnabledAxes":
            shown = f[1:5]
        if f[0] == "scale" and shown[int(f[1])] == "0":          # an axis that is not shown follows the other one
            continue
        out.append(x)
    text = "\n".join(out)
    lines = [x for x in text.split("\n")[1:] if not re.match(r"^(geometry|<folder>|<windows>|\d+$|\d\d:|<log>|</log>)", x)]
    return [re.sub(r"\t\d\d?[./].*$", "", x) if re.match(r"^\w+\t\d+\t\d+\t", x) and "scale" not in x and "curve" not in x else x for x in lines]


def save(f, folder=None):
    (folder or M.rootFolder()).save(f)
    return open(f, encoding="utf-8").read()


def close_all():
    for w in list(windows("MultiLayer")) + list(windows("Graph3D")) + windows():
        try:
            w.confirmClose(False); w.close()
        except RuntimeError:
            pass
    Q.qWait(50)


def make():
    """The project: tables of all types, a matrix, a note, graphs of all kinds."""
    t = M.newTable("Data", 6, 8)
    for r in range(1, 9):
        for c, v in enumerate((r, r * r / 3, .2 + r / 50, 10 - r, .5, 1), 1):
            t.setCell(c, r, v)
    t.setCell(2, 8, 2.5e-9)
    t.setColName(2, "square")
    t.column("square").setComment("a comment, <b>with</b> signs & ü ї")
    set_formula(t, 4, "10-i")
    w = M.newTable("Words", 5, 4)
    for i, (mode, v) in enumerate((("Text", "a <b> & \"c\" ї"), ("DateTime", QtCore.QDateTime(2026, 2, 3, 4, 5, 6)), ("Month", QtCore.QDateTime(1900, 4, 1, 0, 0, 0)),
                                   ("Day", QtCore.QDateTime(1900, 1, 4, 0, 0, 0)))):
        c = w.column(i); c.setColumnMode(mode)
        (c.setTextAt if mode == "Text" else c.setDateTimeAt)(1, v)
    m = matrix("Mat", [[1, 2, 4], [3, 5, 9], [2, 2, 1.25e-7]])
    m.setCoordinates(1, 5, -2, 8)
    n = M.newNote("Words here"); n.setText("first line\n\n  third ї line")
    n.setWindowLabel("a label")
    graphs = []

    def graph(cols, style, title):
        g = M.plot(t, cols, style); g.show(); graphs.append(g)
        l = g.activeLayer(); l.setTitle(title)
        return g, l
    g, l = graph(("square", "4"), 2, "Bold <i>title</i>")
    bold = QtGui.QFont("Arial", 14); bold.setBold(True)
    plain_ = QtGui.QFont("Arial", 11)
    l.setTitleFont(bold)
    l.setAxisTitle(0, "up"); l.setAxisTitle(2, "along (\u03bcm)")
    l.setAxisTitleFont(0, bold); l.setAxisTitleFont(2, plain_)
    l.setAxisFont(0, plain_); l.setAxisFont(2, bold)
    l.setScale(2, 0.5, 100, 0, 5, 5, 1)
    g2, l2 = graph(("square",), 2, "Functions")
    l2.insertPolarCurve("1+t", "t", 0, 6, "t", 50); l2.insertParametricCurve("cos(t)", "sin(t)", 0, 6, "t", 50)
    q = l.newLegend("a bold text\nsecond line"); q.setFont(bold); q.setTextColor(QtGui.QColor(200, 10, 20)); q.setBackgroundColor(QtGui.QColor(1, 2, 3, 77))
    a = M.ArrowMarker(); a.setStart(2, 3); a.setEnd(5, 9); a.setWidth(3); a.setColor(QtGui.QColor("blue"))
    l.addArrow(a)
    l.insertFunctionCurve("sin(x)*2", 0, 6, 50)
    for s in (0, 1, 3, 4, 5, 6):
        graph(("square",), s, "Style %d" % s)
    return t, m, n, graphs


def tests():
    call("applyTabbedWindows", QtCore.Q_ARG(bool, False))      # with tabs the fonts follow the size of the main window
    made = make()
    for command, answer in (("plotPie", 0), ("plotStackedHistograms", 0), ("plot2VerticalLayers", 0)):
        t = made[0]
        t.show(); activate(t)
        select_columns(t, [2] if command != "plot2VerticalLayers" else [2, 4])
        new_windows(lambda: drive(lambda: call(command)))
    activate(made[1])
    for command in ("plotColorMap", "plotContour"):
        activate(made[1])
        new_windows(lambda: drive(lambda: call(command)))
    if opengl():
        activate(made[1]); drive(lambda: call("plot3DWireSurface"))
    kinds = sorted(w.metaObject().className() for w in windows())
    now = save(path("now.sciprj"))
    check("the project has everything", len(windows("MultiLayer")) >= 13 and now.count("FunctionCurve") >= 1 and "<spectrogram>" in now, (kinds, now.count("FunctionCurve")))

    @case
    def as_saved():
        for version in ("2.8.0", "2.9.2", "3.6.0"):
            f = path("of-%s.sciprj" % version.replace(".", ""))
            old = as_28(now, version) if version < "3" else now
            if version < "3":
                check(version + ": the weights are those of Qt 5", "\t75\t" in old and "\t700\t" not in old)
            open(f, "w", encoding="utf-8", newline="\n").write(old)
            close_all()
            check(version + ": empty before", not windows(), windows())
            drive(lambda: M.app.appendProject(f))
            Q.qWait(100)
            check(version + ": opened without a message", not boxes, boxes)
            check(version + ": all windows", sorted(w.metaObject().className() for w in windows()) == kinds, sorted(w.metaObject().className() for w in windows()))
            got, want = compared(save(path("again.sciprj"), windows()[0].folder())), compared(now)
            bad = [x[:160] for x in difflib.unified_diff(want, got, lineterm="", n=0) if not x.startswith(("---", "+++", "@@"))]
            check(version + ": every line is as it was", not bad, (len(bad), bad[:12]))

    call("applyTabbedWindows", QtCore.Q_ARG(bool, True))


start(tests, lang="en")
