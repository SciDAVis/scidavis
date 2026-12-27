"""Data of 3D plots: other columns and matrices, empty plots, templates, copies, limits between the points, many rows."""
import os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from plot3d_case import *
import time


def tests():
    if not opengl():                                            # GitHub, or without a screen
        check("no OpenGL here: nothing to test", True)
        return

    def formula(g):
        return blocks()[g.name()]["SurfaceFunction"][0]

    def choose(name):
        """The dialog "Choose data set"."""
        def work(d):
            c = d.findChildren(W.QComboBox)[0]
            i = c.findText(name)
            check("%s is offered" % name, i >= 0, [c.itemText(k) for k in range(c.count())])
            c.setCurrentIndex(i)
            button(d, "OK").click()
        return work

    def set_limits(g, axis, a, b):
        def work(d):
            tabs = d.findChildren(W.QTabWidget)[0]
            p = tabs.widget([tabs.tabText(k).replace("&", "") for k in range(tabs.count())].index("Scale"))
            p.findChildren(W.QListWidget)[0].setCurrentRow(axis)
            [w for n, w in fields(p) if "'From'" in n][0].setText(str(a))
            [w for n, w in fields(p) if "'To'" in n][0].setText(str(b))
            button(d, "OK").click()
        activate(g)
        with_dialog(lambda: call("showPlot3dDialog"), work)

    @case
    def limits_between_the_points():
        g = of_matrix(matrix("Li", lambda x, y: 2 * x + y))
        set_limits(g, 0, 0.5, 6.25)
        set_limits(g, 1, 1.5, 7.75)
        set_limits(g, 2, 0, 24)
        f = surface("2*x+y", 0.5, 6.25, 1.5, 7.75, 0, 24)[0]
        def look(w):
            activate(w)
            [a for b in M.app.findChildren(W.QToolBar) if b.windowTitle() == "3D Surface" for a in b.actions() if a.toolTip().lower().startswith("polygon only")][0].trigger()
            return picture(w)
        d = differ(look(g), look(f))
        check("a plane is the same plane, however the limits are", d < .03, d)
        close(g, f)

    @case
    def similar_names():
        """A change in the table T is none for the plot of the table AT."""
        rows = [(1, 2, 3), (2, 3, 5), (3, 1, 4)]
        a, b = xyz("AT", rows), xyz("T", rows)
        g = of_table(a)
        before = picture(g)
        b.setCell(3, 1, 40.0); b.setCell(1, 2, 20.0)
        QtTest.QTest.qWait(30)
        check("the plot of another table with a similar name stays", differ(before, picture(g)) < .001, differ(before, picture(g)))
        a.setCell(3, 1, 4.5)
        QtTest.QTest.qWait(30)
        check("its own table changes it", differ(before, picture(g)) > 0)
        close(g, a, b)

    @case
    def other_columns():
        a = xyz("Oa", [(1, 2, 3), (2, 3, 5), (3, 1, 4)])
        b = xyz("Ob", [(10, 20, 30), (20, 30, 50), (30, 10, 40), (40, 15, 35)])
        g, want = of_table(a), of_table(b)
        activate(g)
        drive(lambda: call("change3DData"), choose("Ob_3"))
        check("the other columns", formula(g) == "Ob_1(X),Ob_2(Y),Ob_3(Z)", formula(g))
        d = differ(picture(g), picture(want))
        check("the plot shows them", d < .03, d)
        set_limits(g, 0, 0, 50)
        check("limits after that: of the new table", blocks()[g.name()]["SurfaceFunction"][1:3] == ["0", "50"], blocks()[g.name()]["SurfaceFunction"])
        close(a)
        check("closing of the first table is nothing to it", formula(g) == "Ob_1(X),Ob_2(Y),Ob_3(Z)", formula(g))
        close(g, want, b)

    @case
    def other_matrix():
        a, b = matrix("Pa", lambda x, y: x), matrix("Pb", lambda x, y: y * y, rows=6, cols=5, xy=(0, 2, 0, 3))
        g, want = of_matrix(a), of_matrix(b)
        activate(g)
        drive(lambda: call("change3DMatrix"), choose("Pb"))
        check("the other matrix", formula(g) == "matrix<Pb>", formula(g))
        d = differ(picture(g), picture(want))
        check("the plot shows it", d < .03, d)
        close(g, want, a, b)

    @case
    def cleared_and_filled_again():
        m = matrix("Cl", lambda x, y: x + y)
        t = xyz("Ct", [(1, 2, 3), (2, 3, 5), (3, 1, 4)])
        g = of_matrix(m)
        QtCore.QMetaObject.invokeMethod(g, "clearData")
        check("cleared", formula(g) == "", formula(g))
        activate(g)
        boxes.clear()
        drive(lambda: call("showPlot3dDialog"))
        drive(lambda: call("clone"))
        check("settings and copy of an empty plot: a message", len(boxes) >= 1, boxes)
        h, new = reopened(g)
        check("an empty plot is opened again, as an empty one", h is not None and formula(h) == "", new)
        close(*[w for w in new if w.metaObject().className() != "Table"])
        activate(g)
        drive(lambda: call("add3DData"), choose("Ct_3"))
        check("a column in the empty plot", formula(g) == "Ct_1(X),Ct_2(Y),Ct_3(Z)", formula(g))
        QtCore.QMetaObject.invokeMethod(g, "clearData")
        activate(g)

        def function(d):
            d.findChildren(W.QComboBox)[0].setEditText("x*y")
            button(d, "OK").click()
        drive(lambda: call("editSurfacePlot"), function)
        check("a function in the empty plot", formula(g) == "x*y", formula(g))

        def look(d):
            seen.append(d.findChildren(W.QComboBox)[0].currentText())
            d.reject()
        seen = []
        drive(lambda: call("editSurfacePlot"), look)
        check("the dialog shows the function of the plot", seen == ["x*y"], seen)
        QtCore.QMetaObject.invokeMethod(g, "clearData")
        activate(g)
        drive(lambda: call("add3DMatrixPlot"), choose("Cl"))
        check("a matrix in the empty plot", formula(g) == "matrix<Cl>", formula(g))
        close(g, t, *[w for w in windows() if w.name() in ("Cl", "Cl 1", "Ct 1")])

    @case
    def template():
        g = of_matrix(matrix("Te", lambda x, y: x + y), "plot3DWireframe")
        activate(g)
        f = tmpfile("3d.qst")
        drive(lambda: call("saveAsTemplate"), choose_files(f))
        new = new_windows(lambda: drive(lambda: call("openTemplate"), choose_files(f)), "Graph3D")
        check("a template gives an empty plot", len(new) == 1 and formula(new[0]) == "", new)
        a, b = blocks()[g.name()], blocks()[new[0].name()]
        bad = [k for k in a if k not in ("SurfaceFunction", "geometry", "tics", "zoom", "scaling", "shift") and a[k] != b[k]]
        check("with the settings of the first one", not bad, [(k, a[k], b[k]) for k in bad])
        close(g, *new)

    @case
    def copies():
        m, t = matrix("Co", lambda x, y: 1 + x * y), xyz("Cx", [(1, 2, 3), (2, 3, 5), (3, 1, 4), (4, 4, 1)])
        for name, g in (("a matrix", of_matrix(m)), ("a table", of_table(t)), ("a function", surface("x*y", 0, 1, 0, 1, 0, 1)[0])):
            activate(g)
            c = new_windows(lambda: call("clone"), "Graph3D")[0]
            a = (activate(g), blocks()[g.name()])[1]            # both maximized: fonts follow the size of the window
            b = (activate(c), blocks()[c.name()])[1]
            bad = [k for k in a if k != "geometry" and a[k] != b[k]]
            check("copy of a plot of %s: the same settings" % name, not bad, [(k, a[k], b[k]) for k in bad])
            d = differ(picture(g), picture(c))
            check("copy of a plot of %s: the same picture" % name, d < .03, d)
            close(g, c)
        close(t)

    @case
    def deleted_column():
        t = xyz("De", [(1, 2, 3), (2, 3, 5), (3, 1, 4)])
        g = of_table(t)
        t.removeCol(["De_3"])
        QtTest.QTest.qWait(50)
        check("the program lives without the column", formula(g) == "" or "De_3" in formula(g), formula(g))
        t.setCell(1, 1, 7.0)
        picture(g)
        check("and after a change of the others", True)
        close(g, t)

    @case
    def flat():
        g = of_matrix(matrix("Fl", lambda x, y: 5.0))
        s = blocks()[g.name()]
        check("a flat surface: usual numbers in the project", "nan" not in str(s) and "inf" not in str(s), s)
        picture(g)
        close(g)

    @case
    def many_rows():
        t = M.newTable("Ma", 3, 3000)
        for k, f in enumerate((lambda i: i * .01, lambda i: (i * 37) % 101, lambda i: (i * i) % 53)):
            t.column(str(k + 1)).replaceValues(0, [float(f(i)) for i in range(3000)]) if hasattr(t.column(str(k + 1)), "replaceValues") else [t.setCell(k + 1, i + 1, float(f(i))) for i in range(3000)]
        t.column("3").setPlotDesignation("Z")
        began = time.time()
        g = of_table(t, "plot3DTrajectory")
        picture(g)
        check("3000 points: some seconds, not gigabytes", time.time() - began < 8, time.time() - began)
        close(g, t)


start(tests, lang="en")
