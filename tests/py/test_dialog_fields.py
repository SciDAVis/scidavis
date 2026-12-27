"""Settings dialogs: each field is changed, Apply is pressed, the dialog is opened again: the new value is there."""
import os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *
from dialog_fields import *

INT = lambda v: QtCore.Q_ARG(int, v)


def data():
    t = M.newTable("Data", 5, 20)
    for i in range(20):
        for c, v in enumerate((i + 1, 5 * 2.718 ** (-(i + 1) / 8) + .1 * (i % 3), (i + 1) ** .5, 1 + i % 4, 2)):
            t.setCell(c + 1, i + 1, v)
    return t


def graph(t, cols, style):
    g = M.plot(t, cols, style)
    g.show()
    g.setFocus()
    QtTest.QTest.qWait(60)
    return g


def all_kept(name, opener, least, **more):
    bad, n = round_trip(opener, **more)
    check("%s: at least %d fields are tried" % (name, least), n >= least, n)
    check("%s: all %d fields are kept" % (name, n), not bad, bad)


def tests():
    t = data()

    @case
    def graph_dialogs():
        graph(t, ("2", "3"), 2)
        all_kept("Plot details", lambda: call("showGeneralPlotDialog"), 30, skip=("Apply to all", "Keep aspect"))
        all_kept("Layer geometry", lambda: call("showPlotGeometryDialog"), 4, skip=("Keep aspect",))
        # Step without a value, the number of ticks (Qwt rounds it), an empty formula: axes_by_hand()
        all_kept("Axes and Grid", lambda: call("showAxisDialog"), 20, skip=("'Step'", "QSpinBox 7", "'Type'", "'Formula'", "Apply to all"))

    @case
    def axes_by_hand():
        g = graph(t, "2", 1)

        def named(d, text):
            return [w for n, w in fields(d) if text in n][0]

        def step(d):
            show_page(named(d, "'Step'"))
            named(d, "'Step'").click()
            [w for n, w in fields(d) if n.startswith("QLineEdit") and w.isVisible()][-1].setText("0.5")
            button(d, "Apply").click()
        messages.clear()
        with_dialog(lambda: call("showAxisDialog"), step)
        check("Axes: the step is kept", with_dialog(lambda: call("showAxisDialog"), lambda d: named(d, "'Step'").isChecked()), messages)

        def bad_step(d):
            show_page(named(d, "'Step'"))
            [w for n, w in fields(d) if n.startswith("QLineEdit") and w.isVisible()][-1].setText("-1")
            button(d, "Apply").click()
        messages.clear()
        with_dialog(lambda: call("showAxisDialog"), bad_step)
        check("Axes: a negative step is refused with a message", len(messages) == 1, messages)
        g.activeLayer().setScale(0, 1, 100)
        g.activeLayer().setScale(2, 1, 100)

        def log(d):
            w = [w for n, w in fields(d) if "'Type'" in n][0]
            show_page(w)
            w.setCurrentIndex(1)
            w.activated.emit(1)
            button(d, "Apply").click()
        with_dialog(lambda: call("showAxisDialog"), log)
        kept = with_dialog(lambda: call("showAxisDialog"), lambda d: [value(w) for n, w in fields(d) if "'Type'" in n][0])
        check("Axes: the logarithmic scale is kept", kept == 1, kept)

        def formula(d):
            w = named(d, "'Formula'")
            show_page(w)
            w.click()
            box = [e for e in d.findChildren(W.QTextEdit) if e.isVisible() and not e.toPlainText()][-1]
            box.setPlainText("2*y")
            button(d, "Apply").click()
        messages.clear()
        with_dialog(lambda: call("showAxisDialog"), formula)
        kept = with_dialog(lambda: call("showAxisDialog"), lambda d: (named(d, "'Formula'").isChecked(), [e.toPlainText() for e in d.findChildren(W.QTextEdit)]))
        check("Axes: the formula of the numbers is kept", kept[0] and "2*y" in kept[1], (kept, messages))

    @case
    def curves():
        # styles of M.plot; the pages of the dialog are different for each
        for name, cols, style, least in (("line", "2", 0, 5), ("symbols", "2", 1, 6), ("line and symbols", "2", 2, 8), ("bars", "2", 3, 6),
                                         ("area", "2", 4, 6), ("pie", "2", 5, 3), ("drop lines", "2", 6, 6), ("spline", "2", 7, 6),
                                         ("steps", "2", 8, 6), ("histogram", "2", 9, 6), ("horizontal bars", "2", 10, 6),
                                         ("box", "2", 13, 5)):
            try:
                graph(t, cols, style)
                all_kept("Curve, " + name, lambda: call("showPlotDialog", INT(1)), least, skip=("Apply to all", "Keep aspect"))
            except Exception as x:
                check("Curve, " + name, False, repr(x))

    @case
    def vectors():
        v = M.newTable("Vec", 4, 6)
        for i in range(6):
            for c in range(4):
                v.setCell(c + 1, i + 1, i + c)
        v.column(2).setPlotDesignation("X")
        v.setFocus()
        select_columns(v, [1, 2, 3, 4])
        messages.clear()
        call("plotVectXYXY")
        QtTest.QTest.qWait(60)
        g = [w for w in M.app.windows() if w.metaObject().className() == "MultiLayer" and "Vec_2" in w.activeLayer().curveNames()]
        check("vectors: the graph is made", len(g) == 1, messages)
        g[0].setFocus()
        all_kept("Curve, vectors", lambda: call("showPlotDialog", INT(1)), 5, skip=("Apply to all",))

    @case
    def preferences():
        all_kept("Preferences", lambda: call("showPreferencesDialog"), 60, skip=("Language",))


start(tests, "muParser")
