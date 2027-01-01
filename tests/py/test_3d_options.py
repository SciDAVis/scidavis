"""Settings of 3D plots: scales, axes, title and the general page; what is set is in the project and the same after opening."""
import os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from plot3d_case import *

Q = QtTest.QTest


def tests():
    if not opengl():                                            # GitHub, or without a screen
        check("no OpenGL here: nothing to test", True)
        return

    def tool(tip):
        return [a for b in M.app.findChildren(W.QToolBar) if b.windowTitle() == "3D Surface" for a in b.actions() if a.toolTip().split(" (")[0].lower() == tip.lower()][0]

    def of(g, key):
        return blocks()[g.name()][key]

    def dialog(g, work):
        activate(g)
        return with_dialog(lambda: call("showPlot3dDialog"), work)

    def page(d, title):
        tabs = d.findChildren(W.QTabWidget)[0]
        i = [tabs.tabText(k).replace("&", "") for k in range(tabs.count())].index(title)
        tabs.setCurrentIndex(i)
        return tabs.widget(i)

    def field(p, text):
        return [w for n, w in fields(p) if "'%s'" % text in n][0]

    def color_dialog(c):
        def work(d):
            d.setCurrentColor(QtGui.QColor(c)); d.accept()
        return work

    m0 = matrix("M0", lambda x, y: x * y - 9)

    @case
    def scale_page():
        m = matrix("Ms", lambda x, y: x + y, xy=(123456.789, 123457.125, 0, 8))
        g = of_matrix(m)
        lim = [float(v) for v in of(g, "SurfaceFunction")[1:3]]
        near_list("limits are saved with all digits", lim, [123456.789, 123457.125], 1e-12)

        def look(d):
            p = page(d, "Scale")
            button(d, "Apply").click()
            return field(p, "From").text(), field(p, "To").text()
        shown = dialog(g, look)
        near_list("the dialog shows them", [float(v.replace(",", ".")) for v in shown], [123456.789, 123457.125], 1e-12)
        check("Apply changes nothing", [float(v) for v in of(g, "SurfaceFunction")[1:3]] == lim, of(g, "SurfaceFunction"))
        same({"large numbers": g})

        def set_z(d):
            p = page(d, "Scale")
            p.findChildren(W.QListWidget)[0].setCurrentRow(2)
            field(p, "From").setText("2*2"); field(p, "To").setText("sqrt(100)")
            field(p, "Major Ticks").setValue(3); field(p, "Minor Ticks").setValue(2)
            button(d, "Apply").click()
            axes = p.findChildren(W.QListWidget)[0]
            axes.setCurrentRow(0); axes.setCurrentRow(2)
            return field(p, "From").text(), field(p, "To").text(), field(p, "Major Ticks").value()
        got = dialog(g, set_z)
        check("limits may be formulas, and are kept in the dialog", got == ("4", "10", 3), got)
        check("the limits of z", of(g, "SurfaceFunction")[-2:] == ["4", "10"] and of(g, "tics")[-2:] == ["3", "2"], (of(g, "SurfaceFunction"), of(g, "tics")))
        same({"limits of z": g})
        for what, a, b in (("from is after to", "5", "1"), ("a wrong start", "a+", "1"), ("a wrong end", "0", "1+")):
            def wrong(d):
                p = page(d, "Scale")
                field(p, "From").setText(a); field(p, "To").setText(b)
                messages.clear()
                button(d, "Apply").click()
                Q.qWait(200)
                return list(messages)
            check(what + ": a message", len(dialog(g, wrong)) == 1, messages)
        close(g)

    @case
    def edge_points():
        """The limits are those of the data: the outer points must be there after opening."""
        t = xyz("Ed", [(1.23456149, 5, 1), (2, 6.000004, 2), (3.00000449, 7.1234567, 3.0000049)])
        g = of_table(t)
        same({"points with many digits": g}, .001)

        def look(d):
            for k in range(3):
                page(d, "Scale").findChildren(W.QListWidget)[0].setCurrentRow(k)
                button(d, "Apply").click()
        before = picture(g)
        dialog(g, look)
        check("Apply of the limits keeps the points", differ(before, picture(g)) < .001, differ(before, picture(g)))
        close(g, t)

    @case
    def logarithmic():
        g = of_matrix(matrix("Lo", lambda x, y: 10 ** (x / 2)))
        before = picture(g)

        def work(d):
            p = page(d, "Scale")
            p.findChildren(W.QListWidget)[0].setCurrentRow(2)
            field(p, "Type").setCurrentIndex(1)
            button(d, "Apply").click()
        dialog(g, work)
        check("a logarithmic axis", differ(before, picture(g)) > 0)
        kept = dialog(g, lambda d: (page(d, "Scale").findChildren(W.QListWidget)[0].setCurrentRow(2), field(page(d, "Scale"), "Type").currentIndex())[1])
        check("the dialog remembers it", kept == 1, kept)
        h, new = reopened(g)
        kept = dialog(h, lambda d: (page(d, "Scale").findChildren(W.QListWidget)[0].setCurrentRow(2), field(page(d, "Scale"), "Type").currentIndex())[1])
        check("and the project too", kept == 1, kept)
        close(g, *new)

    @case
    def axis_page():
        g = of_matrix(m0)

        def work(d):
            p = page(d, "Axis")
            axes = p.findChildren(W.QListWidget)[0]
            for k, text in enumerate(("length, cm", "Ширина α", "")):
                axes.setCurrentRow(k)
                field(p, "Title").setText(text)
                field(p, "Major Ticks Length").setText(str(k + 1) + ".5")
                field(p, "Minor Ticks Length").setText(str(k) + ".25")
                button(d, "Apply").click()
        dialog(g, work)
        check("titles of the axes", of(g, "axesLabels") == ["length, cm", "Ширина α", ""], of(g, "axesLabels"))
        check("lengths of the ticks", [float(v) for v in of(g, "tickLengths")] == [1.5, .25, 2.5, 1.25, 3.5, 2.25], of(g, "tickLengths"))
        same({"an axis without a title": g})

        def all_empty(d):
            p = page(d, "Axis")
            for k in range(3):
                p.findChildren(W.QListWidget)[0].setCurrentRow(k)
                field(p, "Title").setText("")
                button(d, "Apply").click()
        dialog(g, all_empty)
        same({"no titles at all": g})
        close(g)

    @case
    def title_page():
        g = of_matrix(m0)

        def work(d):
            p = page(d, "Title")
            p.findChildren(W.QLineEdit)[0].setText("Energy")
            drive(button(p, "Color").click, color_dialog("#112233"))
            button(d, "Apply").click()
        dialog(g, work)
        check("the title and its colour", of(g, "title")[:2] == ["Energy", "#ff112233"], of(g, "title"))
        same({"a title": g})
        close(g)

    @case
    def general_page():
        g = of_matrix(m0, "plot3DWireSurface")

        def work(d):
            p = page(d, "General")
            field(p, "Show Legend").setChecked(not field(p, "Show Legend").isChecked())
            field(p, "Orthogonal").setChecked(True)
            field(p, "Line Width").setValue(4)
            field(p, "Resolution").setValue(2)
            field(p, "Distance labels - axis").setValue(15)
            field(p, "Zoom (%)").setValue(80); field(p, "X Zoom (%)").setValue(20); field(p, "Z Zoom (%)").setValue(1.5)
            button(d, "OK").click()
        legend = of(g, "options")[0]
        dialog(g, work)
        b = blocks()[g.name()]
        check("the general page", b["options"] == [str(1 - int(legend)), "2", "15"] and b["LineWidth"] == ["4"] and b["Orthogonal"] == ["1"] and b["zoom"] == ["0.8"] and float(b["scaling"][0]) == .2 and float(b["scaling"][2]) == .015, b)
        same({"the general page": g})
        close(g)

    @case
    def worksheet_button():
        t = xyz("Wo", [(1, 2, 3), (2, 3, 5), (3, 1, 4)])
        g = of_table(t)
        dialog(g, lambda d: button(d, "Worksheet").click())
        check("the button shows the table", M.app.findChild(W.QMdiArea).activeSubWindow() is t or t.isMaximized())
        t.showNormal()
        close(g, t)


start(tests, lang="en")
