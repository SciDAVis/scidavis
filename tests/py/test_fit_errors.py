"""Errors of converted fit parameters (exponential, Lorentz), table names with underscores, data ranges."""
import os, sys, math
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *


def make(name, xs, ys, xname="t_s", yname="V_V"):
    t = M.newTable(name, 2, len(xs))
    t.setColName(1, xname); t.setColName(2, yname)
    for i, (x, y) in enumerate(zip(xs, ys)):
        t.setCell(1, i + 1, x); t.setCell(2, i + 1, y)
    g = M.plot(t, yname, 1)
    g.confirmClose(False); t.confirmClose(False)
    return t, g, g.activeLayer(), t.name() + "_" + yname


def reference(model, xs, ys, p):
    """Standard errors at p from a numerical Jacobian (independent of the program's derivatives)."""
    import numpy as np
    x, y, p = np.array(xs), np.array(ys), np.array(p, float)
    cols = []
    for k in range(len(p)):
        h = 1e-6 * max(1.0, abs(p[k])); a = p.copy(); b = p.copy(); a[k] += h; b[k] -= h
        cols.append((model(x, a) - model(x, b)) / (2 * h))
    J = np.array(cols).T
    s2 = ((y - model(x, p)) ** 2).sum() / (len(x) - len(p))
    return list(np.sqrt(np.diag(np.linalg.inv(J.T @ J) * s2)))


def tests():
    import numpy as np
    n = 150
    xs = [0.1 * i for i in range(n)]
    noise = [0.01 * math.sin(7.3 * i) for i in range(n)]

    def run(name, model, true, fitter, start, tol=1e-3):
        ys = [float(v) + e for v, e in zip(model(np.array(xs), true), noise)]
        t, g, l, c = make(name, xs, ys)
        f = fitter(l, c); f.setInitialValues(*start); f.fit()
        r = list(f.results())
        near_list(name + " results", r, true, 0.05)
        want = reference(model, xs, ys, r)
        near_list(name + " errors", [a / b for a, b in zip(f.errors(), want)], [1.0] * len(r), tol)
        f.fit()
        near_list(name + " errors after a second fit()", [a / b for a, b in zip(f.errors(), want)], [1.0] * len(r), tol)

    @case
    def exp1():
        run("decay", lambda x, p: p[0] * np.exp(-x / p[1]) + p[2], [5, 2.5, 1], M.ExponentialFit, (4., .5, 1.))

    @case
    def growth():
        run("growth", lambda x, p: p[0] * np.exp(x / p[1]) + p[2], [2, 9.0, 1],
            lambda l, c: M.ExponentialFit(l, c, True), (2., -.1, 1.))

    @case
    def exp2():
        run("decay2", lambda x, p: p[0] * np.exp(-x / p[1]) + p[2] * np.exp(-x / p[3]) + p[4],
            [3, .5, 2, 4, 1], M.TwoExpFit, (3., 2., 2., .25, 1.))

    @case
    def exp3():
        run("decay3", lambda x, p: p[0] * np.exp(-x / p[1]) + p[2] * np.exp(-x / p[3]) + p[4] * np.exp(-x / p[5]) + p[6],
            [40, .2, 30, 1.2, 20, 6, 1], M.ThreeExpFit, (40., 5., 30., 1 / 1.2, 20., 1 / 6., 1.), 0.01)

    @case
    def lorentz():
        run("lorentz", lambda x, p: 2 * p[0] / math.pi * p[2] / (4 * (x - p[1]) ** 2 + p[2] ** 2) + p[3],
            [5, 7, 1.5, 1], M.LorentzFit, (3.2, 6.9, 1.4, 1.))

    @case
    def gauss():
        run("gauss", lambda x, p: math.sqrt(2 / math.pi) * p[0] / p[2] * np.exp(-2 * ((x - p[1]) / p[2]) ** 2) + p[3],
            [5, 7, 1.5, 1], M.GaussFit, (4.8, 6.9, 1.4, 1.))

    @case
    def underscores():
        ys = [1 + 4 * math.exp(-x / 5) for x in xs]
        other = make("rc", xs, [2 * v for v in ys])
        t, g, l, c = make("rc_discharge", xs, ys)
        check("curve is plotted", l.numCurves() == 1, l.numCurves())
        f = M.ExponentialFit(l, "rc_discharge_V_V"); f.setInitialValues(4., .2, 1.); f.fit()
        near_list("fit of rc_discharge", f.results(), [4, 5, 1], 1e-5)
        f = M.ExponentialFit(other[2], "rc_V_V"); f.setInitialValues(8., .2, 2.); f.fit()
        near_list("fit of rc", f.results(), [8, 5, 2], 1e-5)

    @case
    def plain_numbers():
        t, g, l, c = make("num", xs, [1 + 4 * math.exp(-x / 5) for x in xs])
        for source, algorithm in ((0, 0), (M.Fit.ErrorSource.UnknownErrors, M.Fit.Algorithm.ScaledLevenbergMarquardt), (2, 1)):
            f = M.ExponentialFit(l, c); f.setInitialValues(4., .2, 1.)
            check("setYErrorSource(%s)" % source, f.setYErrorSource(source) is True)
            f.setAlgorithm(algorithm); f.fit()
            near_list("fit with %s, %s" % (source, algorithm), f.results(), [4, 5, 1], 1e-5)
        for call in (f.setYErrorSource, f.setAlgorithm):
            try:
                call(9); check("9 is refused", False)
            except ValueError:
                check("9 is refused", True)

    @case
    def dialog_range():
        from PyQt6 import QtCore, QtWidgets
        px = [1.23456789 + x for x in xs]
        t, g, l, c = make("range", px, [1 + 4 * math.exp(-x / 5) for x in xs])
        QtCore.QMetaObject.invokeMethod(M.app, "showExpDecayDialog", QtCore.Qt.ConnectionType.DirectConnection,
                                        QtCore.Q_ARG(int, 1))
        for w in QtWidgets.QApplication.topLevelWidgets():
            if w.isVisible() and w.metaObject().className() == "ExpDecayDialog":
                v = [float(e.text()) for e in w.findChildren(QtWidgets.QLineEdit)]
                near("initial time = first data point", v[3], px[0], 1e-15)
                near("offset = smallest y", v[2], 1 + 4 * math.exp(-xs[-1] / 5), 1e-9)
                w.close()
                return
        check("dialog opened", False)


start(tests)
