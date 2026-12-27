"""The bundled plugins: error propagation, fit workbench, peaks, batch fit, figure style; previews of the data tools."""
import os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *
import numpy as np
from PyQt6 import QtCore, QtGui, QtTest, QtWidgets
import scidavisPlugins as sp

W = QtWidgets
SHOTS = os.environ.get("SCIDAVIS_SHOTS")
wait = QtTest.QTest.qWait


def shot(d, name):
    wait(300)
    if SHOTS:
        d.grab().save(os.path.join(SHOTS, name + ".png"))


def table(name, cols):
    t = M.newTable(name, len(cols), len(next(iter(cols.values()))))
    t.setNames(list(cols))
    for i, v in enumerate(cols.values()):
        t.setCol(i + 1, v)
    return t


def names():
    return {w.name() for w in M.app.windows()}


def tests():
    rng = np.random.default_rng(5)

    @case
    def all_plugins_have_entries():
        a = {x.objectName() for x in M.app.findChildren(QtGui.QAction)}
        for p in ("symreg", "errprop", "fitlab", "peaks", "batchfit", "figstyle"):
            check("menu entry of %s" % p, "plugin_%s_open" % p in a)

    @case
    def data_tool_preview():
        import scidavisTools as st
        x = np.linspace(0, 10, 200)
        table("Prev", {"x": x, "y": np.sin(x)})
        st.lowess()
        wait(700)
        d = [w for w in W.QApplication.topLevelWidgets() if type(w).__name__ == "_LowessDialog" and w.isVisible()][0]
        d.update_preview()
        check("LOWESS preview is a picture", not d.view.pixmap().isNull(), d.view.text())
        shot(d, "lowess")
        d.close()

    @case
    def errors_of_a_formula():
        t = table("Ohm", {"U": [10, 20], "dU": [.1, .1], "I": [2, 4], "dI": [.05, .05]})
        t.column(0).setComment("voltage [V]")
        t.column(2).setComment("current [mA]")
        d = sp.run("errprop", "show")
        d.pick.reload()
        d.pick.cb_table.setCurrentText("Ohm")
        d.formula.setText("U/I")
        d.name.setText("R")
        shot(d, "errprop")
        check("errors found by the column names, unit calculated", "[V mA^-1]" in d.info.text(), d.info.text())
        d.findChild(W.QPushButton, "apply").click()
        want = [5 * np.hypot(.01, .025), 5 * np.hypot(.005, .0125)]
        check("value and error columns", t.names()[4:] == ["R", "dR"] and np.allclose(t.col("dR"), want, rtol=1e-6), (t.names(), t.array()))
        check("the error column is a Y error", t.column("dR").plotDesignation() == "yErr", t.column("dR").plotDesignation())
        import scidavisPluginMath as pm
        U = pm.Unit.parse
        check("a prefix is not lost", str(U("V") / U("mA")) == "V mA^-1", U("V") / U("mA"))
        check("equal prefixes cancel", str(U("mV") / U("mA")) == "kg m^2 s^-3 A^-2", U("mV") / U("mA"))
        check("the written unit reads back", U(str(U("V") / U("mA"))) == U("V") / U("mA"))
        check("mV and V are not the same", U("mV") != U("V"))
        for bad, units in (("a+b", {"a": U("V"), "b": U("mV")}), ("sin(a)", {"a": U("deg")}),
                           ("exp(a/b)", {"a": U("ms"), "b": U("s")})):
            try:
                pm.formula_unit(pm.Expression(bad), units)
                refused = False
            except ValueError:
                refused = True
            check("refused: " + bad, refused)
        d.formula.setText("U+I")
        check("different units are refused", not d.go.isEnabled() and "cannot be added" in d.info.text(), d.info.text())
        d.close()

    @case
    def global_fit():
        x = np.linspace(0, 10, 50)
        s = np.full(50, .05)
        table("Dec", {"x": x, "y1": 5 * np.exp(-x / 3) + rng.normal(0, .05, 50), "y2": 2 * np.exp(-x / 3) + rng.normal(0, .05, 50), "s": s})
        d = sp.run("fitlab", "show")
        d.pick.reload()
        d.pick.cb_table.setCurrentText("Dec")
        d.pick.cb["err"].setCurrentText("s")
        d.add_set()
        d.pick.cb["y"].setCurrentText("y2")
        d.add_set()
        d.model.setCurrentIndex(d.model.findData("y0 + A*exp(-x/t)"))
        for r in range(d.params.rowCount()):
            if d.params.item(r, 0).text() == "t":
                d.params.item(r, 5).setCheckState(QtCore.Qt.CheckState.Checked)
        d.b_fit.click()
        r = d.result
        check("shared parameter is one value", r is not None and r.names.count("t") == 1 and len(r.names) == 5, d.msg.text())
        check("t = 3 within 4 errors", abs(r.values[r.names.index("t")] - 3) < 4 * r.errors[r.names.index("t")], r.values)
        shot(d, "fitlab")
        d.b_tex.click()
        tex = W.QApplication.clipboard().text()
        check("LaTeX table", "\\toprule" in tex and "\\num{" in tex and "+-" in tex, tex)
        before = names()
        d.b_out.click()
        new = names() - before
        check("tables and a graph are made", len(new) == 6, new)
        d.close()

    @case
    def ready_functions_find_their_start():
        import fitlab_plugin as fl
        x = np.linspace(.1, 20, 120)
        true = {"a + b*x": (3, -2), "a + b*x + c*x^2": (1, 2, .3), "y0 + A*exp(-x/t)": (1, 5, 4), "A*(1 - exp(-x/t))": (4, 3),
                "A*x^n": (2, 1.5), "y0 + A*exp(-(x - xc)^2/(2*w^2))": (1, -6, 8, 1.2), "y0 + A/(1 + ((x - xc)/w)^2)": (1, 6, 12, 1),
                "y0 + A*exp(-x/t)*sin(2*pi*f*x + phi)": (1, 3, 8, .4, .5), "V*x/(K + x)": (5, 2)}
        for _, f in fl.MODELS:
            ex = fl.pm.Expression(f)
            ns = [n for n in ex.names() if n != "x"]
            y = ex(x=x, **dict(zip(ns, true[f]))) + rng.normal(0, .02, 120)
            g = fl.guess(f, [(x, y, None)])
            r = fl.pm.fit_models(f, [(x, y, None)], [{"name": n, "value": g.get(n, 1)} for n in ns])
            check("fit from the guessed start: " + f, r.r2 > .99 and np.allclose(np.abs(r.values), np.abs(true[f]), rtol=.1), (g, r.values))

    @case
    def peaks():
        x = np.linspace(0, 100, 800)
        y = 10 * np.exp(-(x - 30) ** 2 / 20) + 6 * np.exp(-(x - 45) ** 2 / 30) + .02 * x + rng.normal(0, .1, 800)
        table("Spec", {"x": x, "y": y})
        d = sp.run("peaks", "show")
        d.pick.reload()
        d.pick.cb_table.setCurrentText("Spec")
        d.b_find.click()
        check("two peaks found", len(d.peaks) == 2, d.peaks)
        d.b_fit.click()
        check("centres", d.result is not None and abs(d.result.values[1] - 30) < .1 and abs(d.result.values[4] - 45) < .1, d.msg.text())
        shot(d, "peaks")
        check("the data around the peaks is described too", d.result.r2 > .995, d.result.r2)
        n = len(d.peaks)
        d.view.clicked.emit(70.0, 1.0, 1)
        check("a click adds a peak", len(d.peaks) == n + 1)
        d.view.clicked.emit(71.0, 1.0, 2)
        check("a right click removes it", len(d.peaks) == n and all(p[1] < 60 for p in d.peaks), d.peaks)
        d.b_fit.click()
        before = names()
        d.b_out.click()
        check("two tables and a graph", len(names() - before) == 3, names() - before)
        d.close()

    @case
    def batch():
        files = []
        x = np.linspace(0, 5, 20)
        for k in range(4):
            files.append(tmpfile("batch%d.csv" % k))
            with open(files[-1], "w") as f:
                f.write("x;y\n" + "".join(("%.4f;%.4f\n" % (a, 1 + (k + 1) * a + b)).replace(".", ",") for a, b in zip(x, rng.normal(0, .01, 20))))
        files.append(tmpfile("batch-bad.csv"))
        open(files[-1], "w").write("no numbers\n")
        d = sp.run("batchfit", "show")
        d.set_files(files)
        d.findChild(W.QPushButton, "run").click()
        good = [r for _, r, e in d.results if r is not None]
        check("four files fitted, the bad one is reported", len(good) == 4 and d.results[4][1] is None and d.list.item(4, 2).text(), d.msg.text())
        check("slopes 1 2 3 4", np.allclose([r.values[1] for r in good], [1, 2, 3, 4], atol=.03), [r.values for r in good])
        shot(d, "batchfit")
        before = names()
        d.b_out.click()
        t = sp.table(next(iter(names() - before)))
        check("one row for each file", t.numRows() == 5 and np.allclose(t.col("b")[:4], [1, 2, 3, 4], atol=.03) and np.isnan(t.col("b")[4]), t.names())
        check("file names", t.column(0).textAt(0) == "scidavis-test-batch0.csv", t.column(0).textAt(0))
        d.close()

    @case
    def figure_style():
        t = table("Fig", {"x": range(5), "a": range(5), "b": [2 * i for i in range(5)]})
        g = M.plot(t, ("a", "b"), 2)
        g.addLayer().insertCurve(t, "a", 2)
        wait(100)
        d = sp.run("figstyle", "show")
        d.style_box.setCurrentIndex(d.style_box.findData("bw"))
        shot(d, "figstyle")
        d.findChild(W.QPushButton, "applyStyle").click()
        c = g.layers()[0].curves()
        check("black, different line styles", all(k.pen().color().name() == "#000000" for k in c) and c[0].pen().style() != c[1].pen().style())
        t.column("x").setComment("time [s]")
        t.column("a").setComment("[mV]")
        t.column("b").setComment("no unit")
        d.findChild(W.QPushButton, "axisTitles").click()
        l1, l2 = g.layers()
        got = [l1.axisTitle(2), l1.axisTitle(0), l2.axisTitle(2), l2.axisTitle(0)]
        check("axis titles with units", got == ["x, s", "a, b", "x, s", "a, mV"], got)
        d.findChild(W.QPushButton, "arrange").click()
        d.findChild(W.QPushButton, "labels").click()
        wait(200)
        d.close()
        f = tmpfile("figstyle.png")
        g.export(f)
        check("the figure is exported", os.path.getsize(f) > 1000)
        if SHOTS:
            import shutil
            shutil.copy(f, os.path.join(SHOTS, "figure.png"))


start(tests, lang="Python")
