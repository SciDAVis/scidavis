"""Every built-in fit against scipy.optimize.curve_fit: parameters, their errors, chi^2, R^2; with all sources
of Y errors and all algorithms; the generated curve, the tables of parameters and covariances."""
import os, sys, math
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from dialog_fields import *


def tests():
    import numpy as np
    from scipy.optimize import curve_fit
    rng = np.random.default_rng(5)
    exp, pi = np.exp, math.pi

    def gauss(x, A, xc, w): return A * math.sqrt(2 / pi) / w * exp(-2 * ((x - xc) / w) ** 2)
    def lorentz(x, A, xc, w): return 2 * A / pi * w / (4 * (x - xc) ** 2 + w ** 2)

    def multi(kind, n):
        def make(l, c):
            f = M.MultiPeakFit(M.app, l, kind, n)
            f.setDataFromCurve(c)
            return f
        return make

    def custom(l, c):
        f = M.NonLinearFit(l, c); f.setParameters("a", "b", "c"); f.setFormula("a*x^b+c")
        return f

    G, L = M.MultiPeakFit.PeakProfile.Gauss, M.MultiPeakFit.PeakProfile.Lorentz
    # name: model of the results, true values, class, start values as the program wants them, start for scipy
    models = {
        "linear": (lambda x, b, a: a * x + b, [2, 0.7], lambda l, c: M.LinearFit(l, c), None),
        "poly4": (lambda x, *a: sum(v * x ** k for k, v in enumerate(a)), [1, -2, .5, .1, -.01], lambda l, c: M.PolynomialFit(l, c, 4), None),
        "decay": (lambda x, A, t, y0: A * exp(-x / t) + y0, [5, 2.5, 1], lambda l, c: M.ExponentialFit(l, c), [4, .5, .8]),
        "growth": (lambda x, A, t, y0: A * exp(x / t) + y0, [2, 6, 1], lambda l, c: M.ExponentialFit(l, c, True), [2, -.15, 1]),
        "decay2": (lambda x, A, t, B, u, y0: A * exp(-x / t) + B * exp(-x / u) + y0, [30, .6, 20, 4, 1], lambda l, c: M.TwoExpFit(l, c), [28, 1.5, 21, .26, 1.1]),
        "boltzmann": (lambda x, A, B, x0, dx: (A - B) / (1 + exp((x - x0) / dx)) + B, [1, 9, 4, .8], lambda l, c: M.SigmoidalFit(l, c), [1.2, 8.5, 4.2, .9]),
        "gauss": (lambda x, A, xc, w, y0: gauss(x, A, xc, w) + y0, [12, 4, 1.5, 1], lambda l, c: M.GaussFit(l, c), [11, 3.9, 1.4, 1.1]),
        "gaussamp": (lambda x, y0, A, xc, w: y0 + A * exp(-(x - xc) ** 2 / (2 * w * w)), [1, 7, 4, .9], lambda l, c: M.GaussAmpFit(l, c), [1.1, 6.5, 4.1, .8]),
        "lorentz": (lambda x, A, xc, w, y0: lorentz(x, A, xc, w) + y0, [12, 4, 1.5, 1], lambda l, c: M.LorentzFit(l, c), [11 * 2 / pi, 3.9, 1.4, 1.1]),
        "gauss2": (lambda x, *p: gauss(x, *p[:3]) + gauss(x, *p[3:6]) + p[6], [12, 2.5, 1.2, 8, 6, 1.6, 1], multi(G, 2), [11, 2.6, 1.1, 9, 5.9, 1.5, 1.1]),
        "lorentz2": (lambda x, *p: lorentz(x, *p[:3]) + lorentz(x, *p[3:6]) + p[6], [12, 2.5, 1.2, 8, 6, 1.6, 1], multi(L, 2), [11 * 2 / pi, 2.6, 1.1, 9 * 2 / pi, 5.9, 1.5, 1.1]),
        "formula": (lambda x, a, b, c: a * x ** b + c, [1.5, 1.4, 2], custom, [1.4, 1.5, 1.8]),
    }
    xs = np.linspace(.05, 8, 90)

    def data(name, model, true):
        """x, y and the errors of y; the plot has error bars from the column of errors."""
        y0 = model(xs, *true)
        s = 0.02 * (1 + np.abs(y0)) * (1 + 0.5 * np.sin(xs * 3))
        y = np.abs(y0 + s * rng.normal(size=len(xs))) + .05
        t = M.newTable(name, 3, len(xs))
        t.setColName(2, "y"); t.setColName(3, "s")
        for i in range(len(xs)):
            for k, v in enumerate((xs[i], y[i], s[i])):
                t.setCell(k + 1, i + 1, float(v))
        g = M.plot(t, "y", 1)
        return t, g.activeLayer(), y, s

    def compare(what, f, model, start, y, sigma, absolute, tol=1e-4):
        """Parameters within tol of an error, errors within tol."""
        weights = np.ones(len(y)) if sigma is None else sigma
        want, cov = curve_fit(model, xs, y, p0=start, sigma=weights, absolute_sigma=absolute, xtol=1e-13, ftol=1e-13, gtol=1e-13, maxfev=100000)
        err = np.sqrt(np.diag(cov))
        got, e = np.array(f.results()), np.array(f.errors())
        d = float(np.abs((got - want) / err).max())
        check(what + ": parameters", d < tol * 10, (d, list(got), list(want)))
        d = float(np.abs(e / err - 1).max())
        check(what + ": errors", d < tol * 10, (d, list(e), list(err)))
        r = (y - model(xs, *want)) / weights
        chi2 = float((r ** 2).sum())
        near(what + ": chi^2", f.chiSquare() / chi2, 1, 1e-6)
        mean = (y / weights ** 2).sum() / (1 / weights ** 2).sum()
        near(what + ": R^2", f.rSquare(), 1 - chi2 / float((((y - mean) / weights) ** 2).sum()), 1e-6)
        return want, cov, chi2

    def prepare(f, start):
        if start:
            f.setInitialValues(*[float(v) for v in start])
        f.setTolerance(1e-9); f.setMaximumIterations(5000)

    def one(name):
        model, true, make, start = models[name]
        t, l, y, s = data(name, model, true)
        c = t.name() + "_y"
        poisson = np.sqrt(y)
        for what, source, column, sigma in (("no errors", 0, "", None), ("Poisson", 2, "", poisson), ("a column of errors", 3, t.name() + "_s", s)):
            f = make(l, c)
            check("%s, %s: the source is set" % (name, what), f.setYErrorSource(source, column) is True)
            prepare(f, start); f.fit()
            compare("%s, %s" % (name, what), f, model, true, y, sigma, sigma is not None)
        l.addErrorBars(c, t, "s")
        f = make(l, c)                                          # the error bars of the curve are taken by themselves
        prepare(f, start); f.fit()
        compare(name + ", error bars", f, model, true, y, s, True)
        f.setYErrorSource(1); f.scaleErrors(True); f.fit()
        compare(name + ", scaled errors", f, model, true, y, s, False)
        return t, l, y, s, c

    for name in models:
        fn = lambda name=name: one(name)
        fn.__name__ = name
        case(fn)

    @case
    def algorithms():
        for name in ("decay", "boltzmann", "gauss", "formula", "lorentz2"):
            model, true, make, start = models[name]
            t, l, y, s = data("alg_" + name, model, true)
            for number, tol in ((0, 1e-4), (1, 1e-4), (2, 1e-3)):
                f = make(l, t.name() + "_y")
                f.setYErrorSource(3, t.name() + "_s"); f.setAlgorithm(number)
                prepare(f, start); f.fit()
                compare("%s, algorithm %d" % (name, number), f, model, true, y, s, True, tol)

    @case
    def scaling_without_errors():
        """Without errors of Y the errors of the parameters have the scatter of the data already."""
        for name in ("linear", "decay"):
            model, true, make, start = models[name]
            t, l, y, s = data("sc_" + name, model, true)
            f = make(l, t.name() + "_y"); f.setYErrorSource(0); f.scaleErrors(True)
            prepare(f, start); f.fit()
            compare(name + ", scaling, no errors", f, model, true, y, None, False)

    @case
    def tables():
        model, true, make, start = models["decay"]
        t, l, y, s = data("tab", model, true)
        for scaled in (False, True):
            f = make(l, "tab_y"); f.setYErrorSource(3, "tab_s"); f.scaleErrors(scaled); f.setOutputPrecision(14)
            prepare(f, start); f.fit()
            want, cov = curve_fit(model, xs, y, p0=true, sigma=s, absolute_sigma=not scaled, xtol=1e-13, ftol=1e-13)
            p = f.parametersTable("par%d" % scaled)
            check("names of the parameters", [p.text(1, r) for r in (1, 2, 3)] == ["A", "t", "y0"], [p.text(1, r) for r in (1, 2, 3)])
            near_list("their values", column(p, 2), list(f.results()), 1e-12)
            near_list("their errors", column(p, 3), list(f.errors()), 1e-12)
            m = f.covarianceMatrix("cov%d" % scaled)
            got = np.array([[m.cell(i + 1, j + 1) for j in range(3)] for i in range(3)])
            d = float(np.abs(got / cov - 1).max())
            check("the matrix of covariances, scaled: %s" % scaled, d < 1e-3, (d, got.tolist(), cov.tolist()))

    @case
    def curve_of_the_fit():
        for name in ("poly4", "decay", "growth", "boltzmann", "gauss", "gaussamp", "lorentz", "gauss2", "lorentz2", "formula"):
            model, true, make, start = models[name]
            t, l, y, s = data("cur_" + name, model, true)
            for generated in (True, False):
                n = l.numCurves()
                f = make(l, t.name() + "_y"); prepare(f, start); f.generateFunction(generated, 50); f.fit()
                check("%s: new curves" % name, l.numCurves() == n + (3 if name.endswith("2") and name != "decay2" else 1), l.numCurves() - n)
                q = l.curve(n)
                x = np.array([q.x(i) for i in range(q.dataSize())]); v = np.array([q.y(i) for i in range(q.dataSize())])
                check("%s: points" % name, len(x) == (50 if generated else len(xs)) and abs(x[0] - xs[0]) + abs(x[-1] - xs[-1]) < 1e-9, (len(x), x[:1], x[-1:]))
                d = float(np.abs(v - model(x, *f.results())).max())
                check("%s: the curve is the fit, function: %s" % (name, generated), d < 1e-3, d)

    @case
    def empty_rows():
        """Rows without a value are left out: the errors belong to the other rows."""
        model, true, make, start = models["decay"]
        t, l, y, s = data("gaps", model, true)
        out = [0, 10, 11, 50]
        for i in out:
            t.setText(2, i + 1, "")
        keep = [i for i in range(len(xs)) if i not in out]
        g = M.plot(t, "y", 1); l = g.activeLayer()
        f = make(l, "gaps_y"); f.setYErrorSource(3, "gaps_s"); prepare(f, start); f.fit()
        want, cov = curve_fit(model, xs[keep], y[keep], p0=true, sigma=s[keep], absolute_sigma=True)
        near_list("empty cells", [(a - b) / math.sqrt(c) for a, b, c in zip(f.results(), want, np.diag(cov))], [0] * 3, 1e-3)

        l.addErrorBars("gaps_y", t, "gaps_s")
        f = make(l, "gaps_y"); prepare(f, start); f.fit()
        near_list("empty cells, error bars", [(a - b) / math.sqrt(c) for a, b, c in zip(f.results(), want, np.diag(cov))], [0] * 3, 1e-3)

    @case
    def missing_error():
        """A point without an error, or with a zero, cannot have a weight."""
        model, true, make, start = models["linear"]
        t, l, y, s = data("miss", model, true)
        f = make(l, "miss_y")
        t.setCell(3, 21, 0.0)
        found = []

        def close():
            b = W.QApplication.activeModalWidget()
            if b:
                found.append(1); b.close()
        timer = QtCore.QTimer(); timer.timeout.connect(close); timer.start(20)
        ok = f.setYErrorSource(3, "miss_s")
        timer.stop()
        check("a zero error is refused", ok is False, (ok, found))
        f.fit()
        compare("after the refusal the errors are unknown, as before", f, model, true, y, None, False)

    @case
    def exact_start():
        """The start values are the answer already: this is a fit too, with a curve."""
        t = M.newTable("exact", 2, 20); t.setColName(2, "y")
        for i in range(20):
            t.setCell(1, i + 1, i); t.setCell(2, i + 1, 2 * math.exp(-i / 5) + 1)
        l = M.plot(t, "y", 1).activeLayer()
        f = M.ExponentialFit(l, "exact_y"); f.setInitialValues(2., .2, 1.); f.fit()
        near_list("exact start values", f.results(), [2, 5, 1], 1e-9)
        check("the curve is drawn", l.numCurves() == 2, l.numCurves())

    @case
    def wide_x():
        """x in thousands and the default start values: exp() overflows."""
        x = np.linspace(0, 5000, 200)
        y = (1 - 9) / (1 + exp((x - 2600) / 300)) + 9
        t = M.newTable("wide", 2, 200); t.setColName(2, "y")
        for i in range(200):
            t.setCell(1, i + 1, float(x[i])); t.setCell(2, i + 1, float(y[i]))
        l = M.plot(t, "y", 1).activeLayer()
        f = M.SigmoidalFit(l, "wide_y"); f.guessInitialValues(); f.setMaximumIterations(1000); f.fit()
        r = list(f.results())
        check("sigmoid over 5000", abs(r[2] - 2600) < 1 and abs(abs(r[3]) - 300) < 1, r)


start(tests)
