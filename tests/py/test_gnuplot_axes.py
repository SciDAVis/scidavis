"""Export to gnuplot and pgfplots: every kind of curve is what it was, and the labels of axes with dates, months, texts.
The files are read here, and by gnuplot itself when the computer has it."""
import os, re, shutil, subprocess, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from table_case import *

Q = QtTest.QTest
GNUPLOT = shutil.which("gnuplot")
LINE, SCATTER, LINES, VBARS, AREA, DROPS, HSTEPS, HBARS, VSTEPS = 0, 1, 2, 3, 4, 6, 8, 10, 15


def tests():
    t = table("G", [1, 2, 3, 4], [1, 4, 9, 16], [16, 9, 4, 1], [.1, .2, .3, .4])

    def graph(style, *cols, of=None):
        w = M.plot(of or t, cols or ("2",), style)
        w.show(); activate(w); Q.qWait(20)
        return w

    def gnuplot(w, name):
        """The script and the data that were written; gnuplot must draw them without a word."""
        f = tmpfile(name + ".plt")
        for x in os.listdir(os.path.dirname(f)):
            if x.startswith(name + "_") or x.startswith(name + "."):
                os.remove(os.path.join(os.path.dirname(f), x))
        activate(w)
        drive(lambda: call("exportGnuplot"), choose_files(f[:-4]))
        if not os.path.exists(f):
            return None, []
        text = open(f, encoding="utf-8").read()
        data = []
        while os.path.exists(f[:-4] + "_%d.dat" % (len(data) + 1)):
            data.append([[float(x) for x in l.split()] for l in open(f[:-4] + "_%d.dat" % (len(data) + 1), encoding="utf-8") if not l.startswith("#")])
        if GNUPLOT:
            png = name + ".png"
            r = subprocess.run([GNUPLOT, "-e", "set terminal pngcairo size 500,400; set output '%s'" % png, os.path.basename(f)], cwd=os.path.dirname(f), capture_output=True, timeout=30)
            said = r.stderr.decode("utf-8", "replace").strip()
            png = os.path.join(os.path.dirname(f), png)
            check(name + ": gnuplot draws it", r.returncode == 0 and not said and os.path.exists(png) and os.path.getsize(png) > 1000, (r.returncode, said))
        return text, data

    def tex(w, name):
        f = tmpfile(name + ".tex")
        w.exportPgfplots(f)
        return open(f, encoding="utf-8").read()

    plots = lambda text: text.split("\nplot ")[1]

    @case
    def kinds():
        for name, style, words, option in (("line", LINE, "with lines ", "color="), ("points", SCATTER, "with points ", "only marks"), ("both", LINES, "with linespoints ", "mark="),
                                           ("drops", DROPS, "with impulses ", "ycomb"), ("hsteps", HSTEPS, "with fsteps ", "const plot mark right"), ("vsteps", VSTEPS, "with steps ", "const plot,"),
                                           ("area", AREA, "with filledcurves y=0 ", "\\closedcycle"), ("vbars", VBARS, "with boxxyerror ", "ybar"), ("hbars", HBARS, "with boxxyerror ", "xbar")):
            w = graph(style)
            text, data = gnuplot(w, "k_" + name)
            check(name + ": gnuplot", words in plots(text) and "title 'G_2'" in text, plots(text))
            xy = [r[:2] for r in data[0]]
            check(name + ": all points", [sorted(r) for r in xy] == [sorted(r) for r in ([1, 1], [2, 4], [3, 9], [4, 16])], data)
            out = tex(w, "k_" + name)
            check(name + ": pgfplots", option in out.split("\\addplot")[1] and "\\addlegendentry{G\\_2}" in out, out.split("\\addplot")[1])

    @case
    def bars():
        text, data = gnuplot(graph(VBARS), "bars")
        r = data[0][1]
        check("a bar stands on zero around its x", r[0] == 2 and r[5] == 4 and r[4] == 0 and abs((r[2] + r[3]) / 2 - 2) < 1e-9 and 0.3 < r[3] - r[2] <= 1, r)
        activate(t); select(t, (2, 1, 2, 4))
        w = new_windows(lambda: command(t, "Histogram"), "MultiLayer")[0]
        Q.qWait(20)
        text, data = gnuplot(w, "histogram")
        rows = data[0]
        check("histogram: all values are in the bars", sum(r[1] for r in rows) == 4, rows)
        check("the bars touch, the first one begins at the first bin", all(abs(a[3] - b[2]) < 1e-9 for a, b in zip(rows, rows[1:])) and rows[0][2] == 1, rows[:2])

    @case
    def errors():
        w = graph(SCATTER)
        w.activeLayer().addErrorBars("G_2", t, "4")
        text, data = gnuplot(w, "errors")
        check("error bars are not lost, their marks do not cover the points", "with yerrorbars " in text and " pt 0 notitle" in text and len(data) == 2, plots(text))
        near_list("their ends", [v for r in data[-1] for v in r[2:]], [.9, 1.1, 3.8, 4.2, 8.7, 9.3, 15.6, 16.4], 1e-9)
        out = tex(w, "errors")
        check("pgfplots: explicit errors", "y error minus=minus" in out and "error bars/.cd" in out, out)

    @case
    def second_axis():
        w = graph(LINE, "2", "3")
        l = w.activeLayer()
        l.curve(1).setYAxis(1)
        l.setScale(1, 0, 200)
        text, data = gnuplot(w, "second")
        check("the curve of the right axis goes to it", plots(text).count("axes x1y2") == 1 and plots(text).count("axes x1y1") == 1 and "set y2range [0:200]" in text and "set ytics nomirror" in text, text)
        out = tex(w, "second")
        check("pgfplots: a second pair of axes, one legend", out.count("\\begin{axis}") == 2 and "axis y line*=right" in out and "ymax=200" in out and "\\addlegendimage" in out, out)

    @case
    def what_is_left_out():
        activate(t); select(t, (2, 1, 2, 4))
        w = new_windows(lambda: call("plotPie"), "MultiLayer")[0]
        text, data = gnuplot(w, "pie")
        check("a pie: a message, no empty file", text is None and len(boxes) == 1, (text, boxes))
        w = graph(LINE)
        l = w.activeLayer(); l.setTitle("It's 5 % of $x_1$ & more"); l.setXTitle("a_b #1")
        text, data = gnuplot(w, "signs")
        check("gnuplot: quotes", "set title 'It''s 5 % of $x_1$ & more'" in text, text)
        out = tex(w, "signs")
        check("TeX: signs", "title={It's 5 \\% of $x_1$ \\& more}" in out and "xlabel={a\\_b \\#1}" in out, out)
        for name in ("exportGnuplot", "exportPgfplots"):
            activate(t)
            drive(lambda: call(name))
            check(name + " without a graph: a message", len(boxes) == 1, boxes)

    labels = lambda text, axis="x": [(a, float(b)) for a, b in re.findall(r"'([^']*)' ([-\d.e+]+)", (re.findall(r"set %stics \((.*)\)" % axis, text) or [""])[0])]

    @case
    def dates():
        d = M.newTable("Dates", 2, 5)
        d.column(0).setColumnMode("DateTime")
        d.column(0).setColumnFormat("yyyy-MM-dd hh:mm")
        for r in range(5):
            d.column(0).setDateTimeAt(r, QtCore.QDateTime(2026, 3, 27 + r, 0, 0, 0))       # the summer time begins on the 29th
            d.setCell(2, r + 1, r)
        w = graph(LINE, "2", of=d)
        l = w.activeLayer()
        text, data = gnuplot(w, "dates")
        xs = [r[0] for r in data[0]]
        l.setScale(2, xs[0], xs[4], 1.0)
        text, data = gnuplot(w, "dates")
        got = labels(text)
        when = lambda v: QtCore.QDateTime.fromMSecsSinceEpoch(round((v - 2440587.5) * 86400000)).toString("yyyy-MM-dd hh:mm")
        check("points are at their days, also after the change to the summer time", [when(x) for x in xs] == ["2026-03-%d 00:00" % (27 + r) for r in range(5)], xs)
        check("dates on the axis", len(got) >= 4 and all(s == when(v) for s, v in got), got)
        f = tmpfile("dates.sciprj")
        M.rootFolder().save(f)
        new = [x for x in new_windows(lambda: M.app.appendProject(f), "MultiLayer") if x.activeLayer() and "Dates" in str(x.activeLayer().curveNames())]
        Q.qWait(20)
        M.app.setActiveFolder(M.rootFolder())
        check("the same after opening", new and labels(gnuplot(new[-1], "dates2")[0]) == got, got)

    @case
    def texts():
        s = table("Names", ["one", None, "three", "four"], [1, 2, 3, 4])
        w = graph(LINE, "2", of=s)
        w.activeLayer().setScale(2, 0, 5, 0.5)
        text, data = gnuplot(w, "texts")
        got = [x for x in labels(text) if x[0]]
        check("texts stand at their rows only", got == [("one", 1), ("three", 3), ("four", 4)], got)

    @case
    def kinds_of_axes():
        close(*M.app.windows())
        w = graph(LINE, of=table("K", [1, 2, 3], [1, 4, 9]))
        l = w.activeLayer()
        l.setScale(2, -1, 14, 1.0)
        f = tmpfile("axes.sciprj")
        M.rootFolder().save(f)
        source = open(f, encoding="utf-8").read()
        block = [b for b in source.split("<multiLayer>")[1:] if b.lstrip().startswith(w.name() + "\t")][0]
        line = re.search(r"AxisType\t.*", block).group(0)

        def opened(x_axis):
            """The graph with this kind of the axis x, as it comes from a project file."""
            M.app.setActiveFolder(M.rootFolder())
            parts = line.split("\t"); parts[3] = x_axis
            open(f, "w", encoding="utf-8").write(source.replace(block, block.replace(line, "\t".join(parts))))
            new = [x for x in new_windows(lambda: M.app.appendProject(f), "MultiLayer")]
            Q.qWait(10)
            got = dict((round(v, 6), s) for s, v in labels(gnuplot(new[0], "axis")[0]))
            close(*[x for x in M.app.windows() if x not in old])
            return got
        old = list(M.app.windows())
        days = opened("2;0")
        check("days", (days.get(1), days.get(7), days.get(8), days.get(0), days.get(-1)) == ("Mon", "Sun", "Mon", "Sun", "Sat"), days)
        check("days, full names", opened("2;1").get(3) == "Wednesday")
        check("days, the first letter", opened("2;2").get(2) == "T")
        months = opened("3;1")
        check("months", (months.get(1), months.get(12), months.get(13), months.get(0)) == ("January", "December", "January", "December"), months)
        d = opened("5;2026-02-27;yyyy-MM-dd")
        check("dates from a beginning", (d.get(0), d.get(2)) == ("2026-02-27", "2026-03-01"), d)
        c = opened("4;10:00:00;hh:mm:ss.zzz")
        check("times", c.get(5) == "10:00:00.005", c)
        for broken in ("22;;yyyy", "22;", "22;yyyy", "5", "2;"):
            opened(broken)
            check("a file with the axis '%s' is opened" % broken, True)

    @case
    def formula():
        M.app.setActiveFolder(M.rootFolder())
        w = graph(LINE, of=table("Fm", [1, 2, 3], [1, 4, 9]))
        l = w.activeLayer()
        l.setAxisNumericFormat(0, 1, 2, "exp(y*0)*100+y")
        l.setScale(0, 0, 20, 10.0); l.replot()
        f = tmpfile("formula.svg")
        w.export(f)
        text = open(f, encoding="utf-8").read()
        check("a formula of the labels with exp and y", "100" in text and "110" in text and "120" in text, re.findall(r">([^<>\n]+)</text>", text))


def close(*ws):
    for w in ws:
        w.confirmClose(False); w.close()
    Q.qWait(10)


start(tests, lang="en")
