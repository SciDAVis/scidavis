"""Fit workbench: a Python function as the model."""
import os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *
import numpy as np
from PyQt6 import QtCore, QtTest, QtWidgets
import scidavisPlugins as sp

W = QtWidgets
SHOTS = os.environ.get("SCIDAVIS_SHOTS")
wait = QtTest.QTest.qWait


def tests():
    import scidavisPluginMath as pm
    rng = np.random.default_rng(3)
    x = np.linspace(0, 10, 60)
    P = lambda **v: [{"name": k, "value": a} for k, a in v.items()]

    def refused(name, text, part):
        try:
            pm.PythonModel(text)
            check(name, False, "accepted")
        except ValueError as e:
            check(name, part in str(e), e)

    @case
    def same_as_the_formula():
        y = 5 * np.exp(-x / 3) + 1 + rng.normal(0, .05, 60)
        e = np.full(60, .05)
        a = pm.fit_models("c + A*exp(-x/t)", [(x, y, e)], P(c=.5, A=3, t=2))
        b = pm.fit_models(pm.PythonModel("def f(x, c, A, t):\n    return c + A*np.exp(-x/t)"), [(x, y, e)], P(c=.5, A=3, t=2))
        check("values", np.allclose(a.values, b.values, rtol=1e-6), (a.values, b.values))
        check("errors", np.allclose(a.errors, b.errors, rtol=1e-4), (a.errors, b.errors))
        (_, s1), (_, s2) = a.band(0, x), b.band(0, x)
        check("band", np.allclose(s1, s2, rtol=1e-3))
        near("chi2", b.chi2, a.chi2, 1e-8)

    @case
    def scalar_functions():
        y = np.where(x < 4, 2.0, 2 + .5 * (x - 4))
        m = pm.PythonModel("def f(x, a, b):\n    if x < 4:\n        return a\n    return a + b*(x - 4)")
        r = pm.fit_models(m, [(x, y + rng.normal(0, .01, 60), None)], P(a=1, b=1))
        check("if x < 4", np.allclose(r.values, [2, .5], atol=.02), r.values)
        m = pm.PythonModel("from scipy.integrate import quad\ndef f(x, k):\n    return quad(lambda t: math.exp(-k*t*t), 0, x)[0]")
        from scipy.special import erf
        r = pm.fit_models(m, [(x, np.sqrt(np.pi / 2.8) * erf(np.sqrt(.7) * x) , None)], P(k=1.5))
        near("integral", r.values[0], .7, 1e-5)
        near_list("min and max are those of Python", pm.PythonModel("def f(x, a):\n    return x*max([a, 1])")(x=np.array([1., 2.]), a=3), [3, 6])

    @case
    def differential_equation():
        from scipy.integrate import solve_ivp
        code = ("from scipy.integrate import solve_ivp\n"
                "def f(x, w=1.2, g=0.3):\n"
                "    s = solve_ivp(lambda t, y: [y[1], -w*w*y[0] - g*y[1]], (0, 10.0), [1, 0], t_eval=x, rtol=1e-8, atol=1e-10)\n"
                "    return s.y[0]\n")
        true = lambda t, w, g: np.exp(-g * t / 2) * (np.cos(np.sqrt(w * w - g * g / 4) * t)
                                                      + g / 2 / np.sqrt(w * w - g * g / 4) * np.sin(np.sqrt(w * w - g * g / 4) * t))
        y = true(x, 1.3, .25) + rng.normal(0, .01, 60)
        m = pm.PythonModel(code)
        r = pm.fit_models(m, [(x, y, None)], P(**m.defaults))
        from scipy.optimize import curve_fit
        p, c = curve_fit(true, x, y, p0=[1.2, .3])
        check("values as from the exact solution", np.allclose(r.values, p, rtol=1e-4), (r.values, p))
        check("errors as from the exact solution", np.allclose(r.errors, np.sqrt(np.diag(c)), rtol=.01), (r.errors, np.sqrt(np.diag(c))))

    @case
    def wrong_code():
        refused("syntax", "def f(x, a)\n    return a", "line 1")
        refused("no function", "a = 1", "no function")
        refused("first argument", "def f(t, a):\n    return a", "first argument")
        refused("*args", "def f(x, *a):\n    return x", "only plain")
        refused("text as a start value", "def f(x, a='q'):\n    return x", "start value")
        refused("error outside the function", "import no_such_module\ndef f(x, a):\n    return x", "line 1: ModuleNotFoundError")
        for name, body, part in (("wrong number of values", "return np.ones(3)", "(3,)"), ("error inside", "return a/0 + q", "line 2"),
                                 ("nothing returned", "pass", "")):
            try:
                pm.fit_models(pm.PythonModel("def f(x, a):\n    " + body), [(x, x, None)], P(a=1))
                check(name, False, "accepted")
            except ValueError as e:
                check(name, part in str(e), e)

    @case
    def in_the_dialog():
        t = M.newTable("Py", 3, 60)
        t.setNames(["x", "y1", "y2"])
        t.setCol(1, x)
        t.setCol(2, 5 * np.exp(-x / 3) + rng.normal(0, .02, 60))
        t.setCol(3, 2 * np.exp(-x / 3) + rng.normal(0, .02, 60))
        d = sp.run("fitlab", "show")
        d.pick.reload()
        d.pick.cb_table.setCurrentText("Py")
        d.model.setCurrentIndex(d.model.findData("python"))
        check("the code box replaces the formula", d.code.isVisible() and not d.formula.isVisible())
        d.b_apply.click()
        names = lambda: [d.params.item(r, 0).text() for r in range(d.params.rowCount())]
        check("the template works", names() == ["a", "t"] and d.params.item(1, 1).text() == "2", (names(), d.msg.text()))
        d.b_fit.click()
        check("fit", d.result is not None and abs(d.result.values[1] - 3) < .1, d.msg.text())
        wait(200)
        if SHOTS:
            d.grab().save(os.path.join(SHOTS, "fit-python.png"))
        d.b_tex.click()
        check("LaTeX caption", "y = f(x, a, t)" in W.QApplication.clipboard().text(), W.QApplication.clipboard().text())
        before = {w.name() for w in M.app.windows()}
        d.b_out.click()
        check("tables and a graph", len({w.name() for w in M.app.windows()} - before) == 4)

        global ran
        ran = 0
        import builtins
        builtins._ran = []
        d.code.setPlainText("_ran.append(1)\ndef f(x, A, tau):\n    return A*exp(-x/tau)")
        check("typed code is not run", builtins._ran == [] and d.result is None and not d.b_out.isEnabled())
        d.b_fit.click()
        check("Fit applies the function", len(builtins._ran) == 1 and names() == ["A", "tau"] and d.result is not None, d.msg.text())
        d.add_set()
        d.pick.cb["y"].setCurrentText("y2")
        d.add_set()
        d.params.item(1, 5).setCheckState(QtCore.Qt.CheckState.Checked)
        d.b_fit.click()
        check("two data sets, shared tau", d.result is not None and d.result.names == ["A_1", "A_2", "tau"]
              and abs(d.result.values[2] - 3) < .1, d.msg.text())
        d.clear_sets()
        d.code.setPlainText("def f(x, A):\n    return A*nothing")
        d.b_fit.click()
        check("the error is shown with its line", "line 2: NameError" in d.msg.text() and d.result is None, d.msg.text())

        d.code.setPlainText("import time\ndef f(x, A, B):\n    time.sleep(0.02)\n    return A*np.sin(B*x*x) + rng.normal(size=len(x))\nrng = np.random.default_rng(1)")
        d.b_apply.click()
        import fitlab_plugin as fl
        seen = []

        def stop():
            for w in W.QApplication.topLevelWidgets():
                if isinstance(w, W.QProgressDialog) and w.isVisible():
                    seen.append(1)
                    w.cancel()
        tm = QtCore.QTimer()
        tm.timeout.connect(stop)
        tm.start(50)
        orig = fl.pm.fit_models
        def slow(f, *a):            # as a fit that needs very many steps
            while True:
                f(x=x, A=1, B=1)
        fl.pm.fit_models = slow
        try:
            d.b_fit.click()
        finally:
            fl.pm.fit_models = orig
            tm.stop()
        check("a slow fit can be stopped", seen and d.result is None and d.msg.text() == "Stopped.", (seen, d.msg.text()))
        check("the cursor is back", W.QApplication.overrideCursor() is None)

        d.model.setCurrentIndex(0)
        check("back to the formula", d.formula.isVisible() and not d.code.isVisible() and names() == ["a", "b"], names())
        d.b_fit.click()
        check("formula fits still work", d.result is not None, d.msg.text())
        d.close()


start(tests, lang="Python")
