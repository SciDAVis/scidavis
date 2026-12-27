"""The fit dialog, used as a user does: own functions, functions in functions, limits, constants, wrong input."""
import math, os, re, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from table_case import *
from PyQt6 import QtGui

Q = QtTest.QTest


def tests():
    N = 41
    t = M.newTable("F", 3, N)
    for r in range(N):
        x = r / 4
        t.setCell(1, r + 1, x)
        t.setCell(2, r + 1, 3 * math.exp(-x / 2) + 1)
        t.setCell(3, r + 1, 2.5 * x - 4)
    w = M.plot(t, ("2", "3"), 1)
    w.show(); Q.qWait(30)

    class Fit:
        """The dialog and its parts, found by their titles."""

        def __init__(self, d):
            self.d = d
            pages = d.findChildren(W.QStackedWidget)[0]
            text = lambda b: b.text().replace("&", "")
            has = lambda p, t: any(text(b) == t for b in p.findChildren(W.QPushButton))
            ps = [pages.widget(i) for i in range(pages.count())]
            self.fit = [p for p in ps if has(p, "<< Edit function")][0]
            self.edit = [p for p in ps if has(p, "Fit >>")][0]
            self.category, self.functions = sorted(self.edit.findChildren(W.QListWidget), key=lambda l: l.item(0).text() != "User defined" if l.count() else True)
            self.use = self.edit.findChildren(W.QCheckBox)[0]
            self.name, self.params = [e for e in self.edit.findChildren(W.QLineEdit) if not isinstance(e.parent(), W.QSpinBox)]
            self.formula = [e for e in self.edit.findChildren(W.QTextEdit) if not e.isReadOnly()][-1]
            self.table = self.fit.findChildren(W.QTableWidget)[0]
            self.curve = [c for c in self.fit.findChildren(W.QComboBox) if c.count() and c.itemText(0) == w.activeLayer().curveNames()[0]][0]
            self.method = [c for c in self.fit.findChildren(W.QComboBox) if "Nelder" in c.itemText(c.count() - 1)][0]
            free = [e for e in self.fit.findChildren(W.QLineEdit) if not isinstance(e.parent(), W.QSpinBox)]
            self.start, self.end, self.tolerance = free

        def press(self, page, title):
            button(page, title).click()

        def own(self, name, params, formula, save=False):
            self.category.setCurrentRow(0)
            self.use.setChecked(False)
            self.name.setText(name); self.params.setText(params); self.formula.setPlainText(formula)
            if save:
                self.press(self.edit, "Save")

        def start_values(self, *values):
            self.press(self.edit, "Fit >>")
            for i, v in enumerate(values):
                self.table.item(i, 1).setText(str(v))

        def result(self):
            """The parameters after the fit."""
            self.press(self.fit, "Fit")
            return [float(self.table.item(i, 1).text()) for i in range(self.table.rowCount())]

        def back(self):
            self.press(self.fit, "<< Edit function")

        def user(self):
            self.category.setCurrentRow(0)
            return [self.functions.item(i).text() for i in range(self.functions.count())]

    def dialog(work):
        """work(Fit); it runs outside of the timer that found the dialog: its own messages must be seen."""
        activate(w)
        got = []

        def later(d):
            QtCore.QTimer.singleShot(0, lambda: run(d))

        def run(d):
            try:
                work(Fit(d))
            except Exception as e:
                got.append(e)
            d.close()
        messages.clear()
        clean = QtCore.QTimer()

        def janitor():
            m = W.QApplication.activeModalWidget()
            if isinstance(m, W.QMessageBox):
                messages.append(m.text())
                m.close()
        clean.timeout.connect(janitor); clean.start(20)
        once = QtCore.QTimer()

        def look():                                             # a busy computer opens it later
            ds = [d for d in W.QApplication.topLevelWidgets() if d.metaObject().className() == "FitDialog" and d.isVisible()]
            if ds:
                once.stop()
                later(ds[-1])
        once.timeout.connect(look); once.start(40)
        call("showFitDialog")
        for _ in range(300):
            if got or not any(d.metaObject().className() == "FitDialog" and d.isVisible() for d in W.QApplication.topLevelWidgets()):
                break
            Q.qWait(10)
        clean.stop()
        if got:
            raise got[0]

    @case
    def own_formula():
        def work(f):
            f.curve.setCurrentText("F_3")
            f.own("line", "a, b", "a*x+b")
            f.start_values(1, 1)
            near_list("a straight line", f.result(), [2.5, -4], 1e-6)
            f.table.item(0, 1).setText("1/2"); f.table.item(1, 1).setText("-2*pi")
            f.table.cellWidget(1, 2).setChecked(True)               # b is fixed
            f.press(f.fit, "Fit")
            X = [r / 4 for r in range(N)]
            want = sum(x * (2.5 * x - 4 + 2 * math.pi) for x in X) / sum(x * x for x in X)
            near("a constant may be an expression", float(f.table.item(0, 1).text()), want, 1e-6)
            f.table.cellWidget(1, 2).setChecked(False)
            f.start.setText("2"); f.end.setText("sqrt(25)")
            near_list("limits may be expressions", (f.table.item(1, 1).setText("0"), f.result())[1], [2.5, -4], 1e-6)
        dialog(work)
        check("no message", not messages, messages)

    @case
    def explanations():
        def work(f):
            page = [i for i in range(f.category.count()) if f.category.item(i).text() == "Basic"][0]
            f.category.setCurrentRow(page)
            shown = [e for e in f.edit.findChildren(W.QTextEdit) if e.isReadOnly()][0]
            wrong = []
            for i in range(f.functions.count()):
                f.functions.setCurrentRow(i)
                name, told = f.functions.item(i).text().split("(")[0], shown.toPlainText()
                if not told.startswith(name + "(") or name == "log" and "natural" not in told:
                    wrong.append((name, told))
            check("each function has its own explanation", f.functions.count() > 30 and not wrong, wrong)
            f.own("step", "a", "(x==1)?a:a", save=True)
            f.functions.setCurrentRow(f.user().index("step"))
            f.use.setChecked(True)
            check("a formula with == is not cut", f.formula.toPlainText() == "(x==1)?a:a", f.formula.toPlainText())
            f.functions.setCurrentRow(f.user().index("step"))
            f.press(f.edit, "Remove")
        dialog(work)
        check("no message", not messages, messages)

    @case
    def functions_in_functions():
        def work(f):
            check("no functions at first", f.user() == [], f.user())
            f.own("decay", "A, t", "A*exp(-x/t)", save=True)
            f.own("shifted", "A, t", "decay+0", save=True)
            f.own("third", "p", "p*x", save=True)
            check("the list of own functions", f.user() == ["decay", "shifted", "third"], f.user())
            f.curve.setCurrentText("F_2")
            f.own("sum", "A, t, y0", "shifted+y0")
            f.start_values(1, 1, 0)
            near_list("a function that uses a function that uses a function", f.result(), [3, 2, 1], 1e-3)
            f.back()
            f.category.setCurrentRow(0)
            f.functions.setCurrentRow(0)
            f.press(f.edit, "Remove")
            check("one is removed", f.user() == ["shifted", "third"], f.user())
            f.functions.setCurrentRow(1)
            f.use.setChecked(True)
            check("the others keep their parameters", (f.name.text(), f.params.text(), f.formula.toPlainText()) == ("third", "p", "p*x"),
                  (f.name.text(), f.params.text(), f.formula.toPlainText()))
            f.functions.setCurrentRow(0)
            check("these too", (f.name.text(), f.params.text()) == ("shifted", "A, t"), (f.name.text(), f.params.text()))
        dialog(work)
        check("no message", not messages, messages)
        dialog(lambda f: check("the list is kept for the next time", f.user() == ["shifted", "third"], f.user()))

    @case
    def what_is_refused():
        def work(f):
            for name, args in (("no formula", ("n", "a", "")), ("no name", ("", "a", "a*x")), ("no parameters", ("n", " , ", "x")), ("a built-in name", ("Boltzmann", "a", "a*x")),
                               ("uses itself", ("me", "a", "a*me"))):
                messages.clear()
                f.own(*args, save=True)
                check(name + ": a message, not saved", len(messages) == 1 and len(f.user()) == 2, (messages, f.user()))
            messages.clear()
            f.own("e", "a", "a*exp(x)", save=True)
            check("the name e is not in exp(x)", not messages and f.user()[-1] == "e", (messages, f.user()))
            f.curve.setCurrentText("F_3")
            f.own("line", "a, b", "a*x+b")
            f.start_values("", 1)
            for name, change, back in (("no first guess", lambda: None, lambda: f.table.item(0, 1).setText("abc+")),
                                       ("a wrong first guess", lambda: None, lambda: f.table.item(0, 1).setText("1")),
                                       ("from is after to", lambda: (f.start.setText("5"), f.end.setText("1")), lambda: (f.start.setText("0"), f.end.setText("10"))),
                                       ("a wrong limit", lambda: f.start.setText("two"), lambda: f.start.setText("0")),
                                       ("a wrong limit at the end", lambda: f.end.setText("5+"), lambda: f.end.setText("10")),
                                       ("tolerance above 1", lambda: f.tolerance.setText("2"), lambda: f.tolerance.setText("1e-4")),
                                       ("too few points", lambda: f.end.setText("0.1"), lambda: f.end.setText("10"))):
                messages.clear()
                change()
                before = w.activeLayer().numCurves()
                f.press(f.fit, "Fit")
                check(name + ": a message, no fit", len(messages) == 1 and w.activeLayer().numCurves() == before, messages)
                back()
            messages.clear()
            near_list("and the dialog still works", f.result(), [2.5, -4], 1e-6)
        dialog(work)

    @case
    def built_in():
        def work(f):
            f.category.setCurrentRow(1)
            names = [f.functions.item(i).text() for i in range(f.functions.count())]
            f.functions.setCurrentRow(names.index("ExpDecay1"))
            f.use.setChecked(True)
            f.curve.setCurrentText("F_2")
            f.start_values(1, 1, 0)
            got = dict(zip([p.strip() for p in f.params.text().split(",")], f.result()))
            check("ExpDecay1", abs(got["A"] - 3) < 1e-3 and abs(got["y0"] - 1) < 1e-3 and abs(got["t"] - 2) < 1e-3, got)
            f.back()
            f.own("mix", "A, t, y0, k", "ExpDecay1+k*0")
            f.start_values(1, 1, 0, 1)
            f.table.cellWidget(3, 2).setChecked(True)
            near_list("a built-in function in an own one", f.result()[:3], [3, 2, 1], 1e-3)
            f.back()
            f.press(f.edit, "Clear user list")
            check("the list is cleared", f.user() == [], f.user())
        dialog(work)

    ALGORITHMS = ("Scaled Levenberg-Marquardt", "Unscaled Levenberg-Marquardt", "Nelder-Mead Simplex")

    def category(f, name):
        f.category.setCurrentRow([f.category.item(i).text() for i in range(f.category.count())].index(name))
        return [f.functions.item(i).text() for i in range(f.functions.count())]

    def on(name, y):
        """The graph of a function; the dialog works with it."""
        nonlocal w, N
        x = [i / 8 for i in range(81)]
        c = M.newTable(name, 2, len(x))
        for i, v in enumerate(x):
            c.setCell(1, i + 1, v)
            if y(v) is not None:
                c.setCell(2, i + 1, y(v))
        w = M.plot(c, "2", 1)
        w.show(); Q.qWait(20)
        return c

    def written(f, k):
        return f.table.item(k, 1).text()

    first, SQ = w, math.sqrt(2 / math.pi)
    exp = math.exp
    KINDS = {"Boltzmann": (1, lambda x: (1 - 5) / (1 + exp((x - 4) / .7)) + 5, (1, 5, 4, .7)),
             "ExpGrowth": (1, lambda x: .5 + 2 * exp(x / 4), (2, 4, .5)),
             "ExpDecay1": (1, lambda x: 1 + 3 * exp(-x / 2), (3, 2, 1)),
             "ExpDecay2": (1, lambda x: 1 + 3 * exp(-x / 4) + 5 * exp(-x / .5), (3, 4, 5, .5, 1)),
             "ExpDecay3": (1, lambda x: 1 + 3 * exp(-x / 8) + 5 * exp(-x / 1) + 7 * exp(-x / .1), (3, 8, 5, 1, 7, .1, 1)),
             "GaussAmp": (1, lambda x: 2 + 3 * exp(-(x - 4) ** 2 / (2 * 1.5 ** 2)), (2, 3, 4, 1.5)),
             "Gauss": (2, lambda x: 1 + SQ * 4 / 1 * exp(-2 * (x - 3) ** 2) + SQ * 6 / 2 * exp(-2 * ((x - 7) / 2) ** 2), (4, 3, 1, 6, 7, 2, 1)),
             "Lorentz": (2, lambda x: 1 + 2 * 4 / math.pi * 1 / (4 * (x - 3) ** 2 + 1) + 2 * 6 / math.pi * 2 / (4 * (x - 7) ** 2 + 4), (4, 3, 1, 6, 7, 2, 1)),
             "Polynomial": (3, lambda x: 1 - 2 * x + .5 * x ** 2 + .1 * x ** 3, (1, -2, .5, .1))}

    @case
    def all_built_in():
        """Each function with each algorithm finds the parameters that the points were made with."""
        for name, (order, y, want) in KINDS.items():
            on("K" + name, y)

            def work(f):
                f.functions.setCurrentRow(category(f, "Built-in").index(name))
                f.use.setChecked(True)
                spin = [b for b in f.edit.findChildren(W.QSpinBox)][0]
                if order > 1:
                    check(name + ": the number of peaks or the order is asked for", spin.isVisible())
                    spin.setValue(order)
                check(name + ": its parameters", len(f.params.text().split(",")) == len(want) and not f.formula.isEnabled(), f.params.text())
                for method in ALGORITHMS:
                    f.press(f.edit, "Fit >>") if f.edit.isVisible() else None
                    f.method.setCurrentText(method)
                    f.tolerance.setText("1e-10" if "Simplex" in method else "1e-12")
                    f.fit.findChildren(W.QSpinBox)[0].setValue(10000)
                    for i, v in enumerate(want):
                        f.table.item(i, 1).setText(repr(v * (1.05 if i % 2 else .95)))
                    got = f.result()
                    if name == "Polynomial":
                        got = got[:len(want)]
                    if name == "Rational1":                     # only t^2 is in the formula: -t is as good
                        got[1] = abs(got[1])
                    bad = [(a, b) for a, b in zip(got, want) if abs(a - b) > (.05 if "Simplex" in method else 1e-3) * abs(b)]
                    check("%s, %s" % (name, method), not bad and not messages, (got, want, messages))
            dialog(work)

    @case
    def plugins():
        """The functions of the folder fitPlugins."""
        formulas = {"ExponentialSaturation": (lambda x: 3 * (1 - exp(-.7 * x)), (3, .7)), "Exp/Lin": (lambda x: exp(-.2 * x) / (1 + .3 * x), (.2, 1, .3)),
                    "PlanckWavelength": (lambda x: 900 / (x ** 5 * (exp(6 / x) - 1)) if x else None, (900, 6)),
                    "Rational0": (lambda x: (2 + 3 * x) / (1 + .5 * x), (.5, 2, 3)),
                    "Rational1": (lambda x: 4 * .3 ** 2 * x / (1 + 4 * math.pi ** 2 * .3 ** 2 * x ** 2), (4, .3))}
        names = []
        dialog(lambda f: names.extend(category(f, "Plugins")))
        check("the plugins are found", sorted(names) == sorted(formulas), names)
        for name, (y, want) in formulas.items():
            if name not in names:
                continue
            on("P" + re.sub(r"\W", "", name), y)

            def work(f):
                f.functions.setCurrentRow(category(f, "Plugins").index(name))
                f.use.setChecked(True)
                check(name + ": the formula and the parameters are shown", "x" in f.formula.toPlainText() and len(f.params.text().split(",")) == len(want), (f.formula.toPlainText(), f.params.text()))
                f.press(f.edit, "Fit >>")
                for method in ALGORITHMS:
                    f.method.setCurrentText(method)
                    f.tolerance.setText("1e-10")
                    for i, v in enumerate(want):
                        f.table.item(i, 1).setText(repr(v * 1.1))
                    got = f.result()
                    if name == "Rational1":                     # only t^2 is in the formula: -t is as good
                        got[1] = abs(got[1])
                    bad = [(a, b) for a, b in zip(got, want) if abs(a - b) > (.05 if "Simplex" in method else 1e-3) * abs(b)]
                    check("%s, %s" % (name, method), not bad and not messages, (got, want, messages))
                n = w.activeLayer().numCurves()
                check(name + ": the curves of the fits are on the graph", n == 4, n)
            dialog(work)

    @case
    def range_of_the_graph():
        """The range selectors of the graph give the limits; they may move while the dialog is open."""
        for language in ("en_US", "de_DE"):                     # 1.125 is a thousand in German
            on("Ra" + language[:2], lambda x: 2 * x + 1)
            usual = QtCore.QLocale()
            QtCore.QLocale.setDefault(QtCore.QLocale(language))
            try:
                activate(w)
                call("showRangeSelectors")
                canvas = [c for c in w.findChildren(W.QFrame) if c.metaObject().className() == "QwtPlotCanvas"][0]
                number = lambda e: QtCore.QLocale().toDouble(e.text())[0]

                def work(f):
                    a, b = number(f.start), number(f.end)
                    check(language + ": the limits are the whole curve", (a, b) == (0, 10), (f.start.text(), f.end.text()))
                    for _ in range(9):
                        Q.keyClick(canvas, QtCore.Qt.Key.Key_Left, QtCore.Qt.KeyboardModifier.ControlModifier)
                        Q.keyClick(canvas, QtCore.Qt.Key.Key_Right, QtCore.Qt.KeyboardModifier.ControlModifier)
                        Q.keyClick(canvas, QtCore.Qt.Key.Key_Right, QtCore.Qt.KeyboardModifier.ControlModifier)
                    a, b = number(f.start), number(f.end)
                    check(language + ": the limits follow the selectors", sorted((abs(a - 0), abs(b - 10)))[0] == 0 and (a, b) != (0, 10) and 0 <= a < b <= 10, (f.start.text(), f.end.text()))
                    f.own("line", "m, k", "m*x+k")
                    f.start_values(1, 1)
                    got = f.result()
                    check(language + ": a fit with them", abs(got[0] - 2) < 1e-6 and abs(got[1] - 1) < 1e-6 and not messages, (got, messages))
                dialog(work)
                call("pickPointerCursor")
            finally:
                QtCore.QLocale.setDefault(usual)

    @case
    def lost_curve():
        """The curve is removed (by a script) while the dialog is open."""
        c = on("Lo", lambda x: 2 * x + 1)
        d = on("Lq", lambda x: 3 * x)
        g = w.activeLayer()
        g.insertCurve(c, "Lo_2", 1)

        def work(f):
            names = [f.curve.itemText(i) for i in range(f.curve.count())]
            f.own("line", "m, k", "m*x+k")
            f.start_values(1, 1)
            f.curve.setCurrentText("Lq_2")
            g.removeCurve(g.curveNames().index("Lq_2") if hasattr(g, "curveNames") else 0)
            f.press(f.fit, "Fit")
            check("the curve is lost: a message", len(messages) == 1 and "Lq_2" in messages[0], (names, messages))
            left = [f.curve.itemText(i) for i in range(f.curve.count())]
            check("the others are offered", left == ["Lo_2"], left)
            messages.clear()
            got = f.result()
            check("and may be fitted", abs(got[0] - 2) < 1e-6 and abs(got[1] - 1) < 1e-6 and not messages, (got, messages))
        dialog(work)

    @case
    def folder_of_plugins():
        folder = os.path.join(os.environ["TEMP"], "no fit plugins")
        os.makedirs(folder, exist_ok=True)
        open(os.path.join(folder, "libnothing.dll"), "w").write("not a library")
        source = os.path.join(QtCore.QCoreApplication.applicationDirPath(), "fitPlugins")

        def work(f):
            names = category(f, "Plugins")
            drive(button(f.edit, "Choose plugins folder...").click, choose_files(folder))
            check("a folder without plugins: an empty list", f.functions.count() == 0 and not f.use.isEnabled(), f.functions.count())
            drive(button(f.edit, "Choose plugins folder...").click, choose_files(source))
            check("the folder with plugins again", [f.functions.item(i).text() for i in range(f.functions.count())] == names and f.use.isEnabled(), f.functions.count())
        dialog(work)

    @case
    def errors_of_points():
        """Weights: of the error bars, of the values, of another column."""
        nonlocal w
        x = list(range(1, 9)); y = [2, 4.5, 5.5, 8.5, 10, 11, 15, 15.5]; e = [.1, 1, .2, .5, .3, 1, .4, .2]
        c = M.newTable("Er", 4, 8)
        for i in range(8):
            for k, col in enumerate((x, y, e)):
                c.setCell(k + 1, i + 1, col[i])
            if i != 3:
                c.setCell(4, i + 1, 1)

        def line(weights):
            s = [sum(q * a * b for q, a, b in zip(weights, u, v)) for u, v in ((x, x), (x, [1] * 8), ([1] * 8, [1] * 8), (x, y), ([1] * 8, y))]
            d = s[0] * s[2] - s[1] ** 2
            return [(s[3] * s[2] - s[1] * s[4]) / d, (s[0] * s[4] - s[1] * s[3]) / d]
        w = M.plot(c, "2", 1); w.show(); Q.qWait(20)

        def work(f):
            source, tab, col = sorted([b for b in f.fit.findChildren(W.QComboBox) if b not in (f.curve, f.method)], key=lambda b: b.x())
            f.own("line", "a, b", "a*x+b")
            f.start_values(1, 1)
            f.tolerance.setText("1e-12")

            def pick(b, text):
                b.setCurrentText(text); b.activated.emit(b.currentIndex())
            check("no table is asked for at first", not tab.isEnabled() and not col.isEnabled())
            near_list("errors unknown", f.result(), line([1] * 8), 1e-6)
            pick(source, "Associated")
            n = w.activeLayer().numCurves()
            f.press(f.fit, "Fit")
            check("no error bars: a message, no fit", len(messages) == 1 and w.activeLayer().numCurves() == n, messages)
            messages.clear()
            w.activeLayer().addErrorBars("Er_2", c, "3")
            near_list("the errors of the error bars", f.result(), line([1 / v ** 2 for v in e]), 1e-6)
            pick(source, "Statistical (Poisson)")
            near_list("statistical errors", f.result(), line([1 / v for v in y]), 1e-6)
            pick(source, "Arbitrary Dataset")
            check("the table is asked for", tab.isEnabled() and col.isEnabled())
            pick(tab, "Er"); pick(col, "3")
            near_list("the errors of a column", f.result(), line([1 / v ** 2 for v in e]), 1e-6)
            check("no message", not messages, messages)
            pick(col, "4")
            f.press(f.fit, "Fit")
            check("an empty cell among the errors: a message", len(messages) == 1, messages)
            messages.clear()
            pick(source, "Errors Unknown")
            check("the table is not asked for again", not tab.isEnabled())
        dialog(work)

    @case
    def output():
        """The page with the output: tables of the results, the log, the text on the graph, points of the curve."""
        on("Out", lambda x: 2 * x + 1 + .1 * math.sin(9 * x))
        log = lambda: "\n".join(e.toPlainText() for e in M.app.findChildren(W.QTextEdit) if e.isReadOnly() and "fit of dataset" in e.toPlainText())

        def page(f):
            pages = f.d.findChildren(W.QStackedWidget)[0]
            out = [pages.widget(i) for i in range(pages.count()) if any(b.text().replace("&", "") == "Parameters Table" for b in pages.widget(i).findChildren(W.QPushButton))][0]
            of = lambda text: [b for b in out.findChildren(W.QAbstractButton) if b.text().replace("&", "").startswith(text)][0]
            return (out, of) + tuple(sorted(out.findChildren(W.QSpinBox), key=lambda b: -b.maximum()))
        before = []

        def work(f):
            out, of, points, digits = page(f)
            field = lambda text: [e for e in out.findChildren(W.QLineEdit) if e.text() == text][0]
            before[:] = [of(t).isChecked() for t in ("Uniform", "Scale", "Write", "Paste")] + [points.value(), digits.value()]
            f.own("line", "a, b", "a*x+b")
            f.start_values(1, 1)
            f.press(f.fit, "Custom Output >>")
            for title in ("Parameters Table", "Covariance Matrix"):
                messages.clear()
                f.press(out, title)
                check(title + " before a fit: a message", len(messages) == 1, messages)
            messages.clear()
            of("Same").click()
            check("the number of points is for the uniform curve only", not points.isVisible())
            of("Write").setChecked(True); of("Paste").setChecked(True); of("Scale").setChecked(True)
            digits.setValue(12)
            check("Apply is there after a change", of("Apply").isEnabled())
            f.press(out, "<< Fit")
            a, b = f.result()
            curve = w.activeLayer().curve(w.activeLayer().numCurves() - 1)
            check("the curve has the x of the data", curve.dataSize() == 81 and curve.x(1) == .125, curve.dataSize())
            check("the results are in the log", re.search(r"^a .*= %s" % re.escape(str(a)[:6]), log(), re.M), log()[-300:])
            f.press(f.fit, "Custom Output >>")
            made = new_windows(lambda: f.press(out, "Parameters Table"), "Table")
            check("the table of the parameters", len(made) == 1 and [made[0].text(1, i) for i in (1, 2)] == ["a", "b"] and abs(made[0].cell(2, 1) - a) < 1e-9 and abs(made[0].cell(2, 2) - b) < 1e-9 and 0 < made[0].cell(3, 1) < .1, [cells(t) for t in made])
            m = new_windows(lambda: f.press(out, "Covariance Matrix"), "Matrix")
            check("the covariance matrix", len(m) == 1 and m[0].numRows() == 2 and abs(m[0].cell(1, 2) - m[0].cell(2, 1)) < 1e-12 and abs(m[0].cell(1, 1) - made[0].cell(3, 1) ** 2) < 1e-9, [values(x) for x in m])
            again = new_windows(lambda: f.press(out, "Parameters Table"), "Table")
            check("one more table has another name", len(again) == 1 and again[0].name() != made[0].name(), [x.name() for x in again])
            for title, name in (("Parameters Table", "Parameters"), ("Covariance Matrix", "CovMatrix")):
                field(name).clear()
                messages.clear()
                check(title + " without a name: a message", not new_windows(lambda: f.press(out, title)) and len(messages) == 1, messages)
            messages.clear()
            of("Uniform").click(); points.setValue(33)
            f.press(out, "Apply")
            f.press(out, "<< Fit")
            f.result()
            curve = w.activeLayer().curve(w.activeLayer().numCurves() - 1)
            check("a uniform curve with this number of points", curve.dataSize() == 33, curve.dataSize())
            n = w.activeLayer().numCurves()
            f.press(f.fit, "Delete Fit Curves")
            check("the curves of the fits are deleted", n > 1 and w.activeLayer().numCurves() == 1, w.activeLayer().curveNames())

        def as_before(f):
            """The settings are kept for the next time: here they are what they were."""
            out, of, points, digits = page(f)
            f.press(f.fit, "Custom Output >>")
            check("the settings of the output are kept", of("Uniform").isChecked() and of("Paste").isChecked() and (points.value(), digits.value()) == (33, 12), (points.value(), digits.value()))
            (of("Uniform") if before[0] else of("Same")).click()
            for title, v in zip(("Scale", "Write", "Paste"), before[1:4]):
                of(title).setChecked(v)
            points.setValue(before[4]); digits.setValue(before[5])
            f.press(out, "<< Fit")

        def source():
            path = tmpfile("fit_output.sciprj")
            M.rootFolder().save(path)
            return open(path, encoding="utf-8").read()
        texts = source().count("<text>")
        dialog(work)
        check("the results are on the graph after the dialog is closed", source().count("<text>") == texts + 1 and "a*x+b" in source().split("<text>")[-1], source()[-600:])
        dialog(as_before)

    @case
    def writing_a_formula():
        def work(f):
            names = category(f, "Basic")
            row = [i for i, n in enumerate(names) if n.startswith("sqrt")][0]
            f.functions.setCurrentRow(row)
            f.name.setText("n"); f.params.setText("a"); f.formula.setPlainText("a*x")
            f.formula.selectAll()
            f.press(f.edit, "Add expression")
            check("a function around the selected text", f.formula.toPlainText() == "sqrt(a*x)", f.formula.toPlainText())
            f.formula.moveCursor(QtGui.QTextCursor.MoveOperation.End)
            f.press(f.edit, "Add expression")
            check("a function at the cursor", f.formula.toPlainText() == "sqrt(a*x)sqrt()", f.formula.toPlainText())
            f.functions.setCurrentRow(category(f, "Built-in").index("ExpDecay1"))
            f.use.setChecked(False)
            f.press(f.edit, "Reset")
            check("Reset empties the fields", not (f.name.text() or f.params.text() or f.formula.toPlainText()))
            f.press(f.edit, "Add name")
            f.formula.insertPlainText("+")
            f.press(f.edit, "Add expression")
            check("the name and the formula of a built-in function", f.formula.toPlainText() == "ExpDecay1+y0+A*exp(-x/t)", f.formula.toPlainText())
        dialog(work)


messages = []
start(tests, lang="en")
