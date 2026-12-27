"""Correlation, autocorrelation, convolution and deconvolution against numpy; messages; the menu commands."""
import os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from dialog_fields import *


def table(name, *columns, rows=0):
    rows = rows or max(len(c) for c in columns)
    t = M.newTable(name, len(columns), rows)
    for k, c in enumerate(columns):
        for i, v in enumerate(c):
            if v is not None:
                t.setCell(k + 1, i + 1, float(v))
    return t


def result(t, before):
    """The two columns that a calculation adds: x and y."""
    if t.numCols() != before + 2:
        return [], []
    return column(t, before + 1), column(t, before + 2)


def largest(got, want):
    import numpy as np
    return float(np.abs(np.array(got) - np.array(want)).max()) if len(got) == len(want) else "%d values, not %d" % (len(got), len(want))


def boxes(command):
    """The messages of a command."""
    found = []

    def close():
        b = W.QApplication.activeModalWidget()
        if isinstance(b, W.QMessageBox):
            found.append(b.text()); b.close()
    timer = QtCore.QTimer(); timer.timeout.connect(close); timer.start(20)
    command()
    timer.stop()
    return found


def choose(t, columns):
    M.app.findChild(W.QMdiArea).setActiveSubWindow(t)
    select_columns(t, columns)


def tests():
    import numpy as np
    rng = np.random.default_rng(3)

    def correlated(a, b):
        """sum of a[i] * b[i + lag]; nothing is outside of the data."""
        n, full = len(a), np.correlate(b, a, "full")
        return [full[n - 1 + lag] for lag in range(-(n // 2), n - n // 2)]

    @case
    def correlation():
        for n in (16, 40, 100, 128, 7):
            a, b = rng.normal(size=n) + 1, rng.normal(size=n) + 2
            t = table("cor%d" % n, a, b)
            M.Correlation(t, t.name() + "_1", t.name() + "_2").run()
            x, y = result(t, 2)
            check("lags of %d rows" % n, x == [i - n // 2 for i in range(n)], x)
            e = largest(y, correlated(a, b))
            check("correlation of %d rows: nothing comes round from the other end" % n, e != str(e) and e < 1e-9, e)
            check("the table has its %d rows" % n, t.numRows() == n, t.numRows())

    @case
    def delay():
        a = np.exp(-((np.arange(60) - 20) / 3.0) ** 2)
        t = table("delay", a, np.roll(a, 8))
        M.Correlation(t, "delay_1", "delay_2").run()
        x, y = result(t, 2)
        check("the second column comes 8 rows later: the maximum is at lag 8", x[int(np.argmax(y))] == 8, x[int(np.argmax(y))])

    @case
    def convolution():
        for n, m in ((32, 5), (100, 31), (128, 3), (20, 1), (64, 31)):
            s, r = rng.normal(size=n), rng.normal(size=m)
            t = table("conv%d_%d" % (n, m), s, r)
            M.Convolution(t, t.name() + "_1", t.name() + "_2").run()
            x, y = result(t, 2)
            check("the table has its %d rows" % n, t.numRows() == n, t.numRows())
            e = largest(y, np.convolve(s, r, "same"))
            check("convolution of %d and %d points" % (n, m), e != str(e) and e < 1e-9, e)
            check("index from 1", x == list(range(1, n + 1)), x)

    @case
    def deconvolution():
        s = np.exp(-((np.arange(90) - 40) / 4.0) ** 2)
        r = np.array([0.1, 0.2, 1.0, 0.3, 0.05])
        t = table("deconv", np.convolve(s, r, "same"), r)
        M.Deconvolution(t, "deconv_1", "deconv_2").run()
        x, y = result(t, 2)
        e = largest(y, s)
        check("deconvolution gives the signal back", e != str(e) and e < 1e-9, e)

    @case
    def empty_cell_in_the_response():
        s, r = rng.normal(size=30), [1.0, None, 0.5]            # three points: an odd number
        t = table("gap", s, r)
        M.Convolution(t, "gap_1", "gap_2").run()
        e = largest(result(t, 2)[1], np.convolve(s, [1.0, 0.0, 0.5], "same"))
        check("an empty cell of the response is a zero", e != str(e) and e < 1e-9, e)

    @case
    def refused():
        t = table("ref", [1] * 20, [1, 2, 3, 4], [1] * 12)
        got = boxes(lambda: M.Convolution(t, "ref_1", "ref_2").run())
        check("an even number of points of the response", len(got) == 1 and "odd" in got[0], got)
        got = boxes(lambda: M.Convolution(t, "ref_1", "ref_3").run())
        check("a long response", len(got) == 1 and "less than half" in got[0], got)
        for kind in (M.Convolution, M.Deconvolution, M.Correlation):
            got = boxes(lambda: kind(t, "ref_1", "ref_9").run())
            check("a column that is not there", len(got) == 1 and "ref_9" in got[0], got)
        check("nothing is added to the table", t.numCols() == 3, t.numCols())

    @case
    def menu():
        s, r = rng.normal(size=40), rng.normal(size=5)
        t = table("menu", s, r)
        want = {"correlate": correlated(s, np.append(r, np.zeros(35))), "convolute": np.convolve(s, r, "same")}
        for k, (command, columns) in enumerate((("correlate", (1, 2)), ("autoCorrelate", (1,)), ("convolute", (1, 2)), ("deconvolute", (1, 2)))):
            choose(t, columns)
            before = t.numCols()
            graphs = len([w for w in M.app.windows() if hasattr(w, "activeLayer")])
            got = boxes(lambda: call(command))
            check(command + ": two new columns, no message", t.numCols() == before + 2 and not got, (t.numCols(), got))
            new = [w for w in M.app.windows() if hasattr(w, "activeLayer")]
            check(command + ": a graph", len(new) == graphs + 1, len(new))
            if t.numCols() != before + 2:
                continue
            y = result(t, before)[1]
            curve = new[-1].activeLayer().curve(0)
            check(command + ": the curve is the new column", curve.dataSize() == 40 and all(abs(curve.y(i) - y[i]) < 1e-12 for i in range(40)), curve.dataSize())
            if command in want:
                e = largest(y, want[command])
                check(command + ": the numbers", e != str(e) and e < 1e-9, e)
            if command == "autoCorrelate":
                near("autocorrelation at 0 is the sum of squares", y[20], float((s ** 2).sum()), 1e-9)
        for command, columns in (("correlate", (1,)), ("autoCorrelate", (1, 2)), ("convolute", (1,)), ("deconvolute", (1,))):
            choose(t, columns)
            before = t.numCols()
            got = boxes(lambda: call(command))
            check(command + " with a wrong number of columns: a message", len(got) == 1 and t.numCols() == before, got)


start(tests, lang="en")
