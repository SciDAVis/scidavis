"""Colours, the colour map, dots, crosses, cones and bars of 3D plots; what is set is in the project and the same after opening."""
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
    def colors_page():
        g = of_matrix(m0, "plot3DWireSurface")
        want = {}

        def work(d):
            p = page(d, "Colors")
            for i, (title, pos) in enumerate((("Line", 0), ("Axes", 1), ("Numbers", 2), ("Labels", 3), ("Background", 4), ("Grid", 5), ("Max", 6), ("Min", 7))):
                b = button(p, title)
                if not b.isEnabled():
                    continue
                want[pos] = "#%02x%02x%02x" % (20 * i + 5, 200 - 20 * i, 90)
                drive(b.click, color_dialog(want[pos]))
            button(d, "Apply").click()
        dialog(g, work)
        got = of(g, "colors")
        check("each button sets its colour", len(want) >= 7 and all(got[k] == "#ff" + v[1:] for k, v in want.items()), (want, got))
        same({"colours": g})
        before = picture(g)

        def pale(d):
            [s for s in page(d, "Colors").findChildren(W.QSpinBox)][0].setValue(30)
            button(d, "Apply").click()
        dialog(g, pale)
        check("opacity", of(g, "colors")[8] == "0.3" and differ(before, picture(g)) > .02, of(g, "colors"))
        same({"opacity": g})
        close(g)
        g = of_matrix(m0)                                       # with the colours of a new plot
        dialog(g, pale)
        same({"opacity with the first colours": g})
        close(g)

    @case
    def color_map():
        f = tmpfile("3d.map")
        open(f, "w").write("".join("%d %d %d\n" % (0, i, 255 - i) for i in range(256)))
        g = of_matrix(m0)
        before = picture(g)

        def work(d):
            drive(button(page(d, "Colors"), "Color Map").click, choose_files(f))
        dialog(g, work)
        check("the map is used", os.path.basename(of(g, "colors")[9]) == os.path.basename(f) and differ(before, picture(g)) > .05, of(g, "colors"))
        same({"a colour map": g})

        def pale(d):
            [s for s in page(d, "Colors").findChildren(W.QSpinBox)][0].setValue(30)
            button(d, "Apply").click()
        dialog(g, pale)
        check("the opacity keeps the map", of(g, "colors")[9] != "", of(g, "colors"))
        same({"a colour map with opacity": g})

        def two(d):
            p = page(d, "Colors")
            drive(button(p, "Max").click, color_dialog("#00ff00"))
            button(d, "Apply").click()
        dialog(g, two)
        check("a chosen colour replaces the map", of(g, "colors")[9:] == [""], of(g, "colors"))
        same({"colours after a map": g})
        close(g)

    @case
    def points_pages():
        t = xyz("Po", [(k, k * k % 7, k % 4 + 1) for k in range(1, 9)])
        g = of_table(t)

        def dots(d):
            p = page(d, "Points")
            field(p, "Width").setText("9"); [b for b in p.findChildren(W.QCheckBox) if b.isVisible()][0].setChecked(True)
            button(d, "Apply").click()

        def cross(d):
            p = page(d, "Points")
            c = field(p, "Style"); c.setCurrentIndex(1); c.activated.emit(1)
            e = [w for w in p.findChildren(W.QLineEdit) if w.isVisible()]
            e.sort(key=lambda w: w.y())
            e[0].setText("0.07"); e[1].setText("3")
            for b in p.findChildren(W.QCheckBox):
                if b.isVisible():
                    b.setChecked(not b.isChecked())
            button(d, "Apply").click()

        def cone(d):
            p = page(d, "Points")
            c = field(p, "Style"); c.setCurrentIndex(2); c.activated.emit(2)
            [w for w in p.findChildren(W.QLineEdit) if w.isVisible()][0].setText("0.3")
            [w for w in p.findChildren(W.QSpinBox) if w.isVisible()][0].setValue(12)
            button(d, "Apply").click()
        for name, work, want in (("dots", dots, ["points", "9", "1"]), ("crosses", cross, ["cross", "0.07", "3", "0", "1"]), ("cones", cone, ["cones", "0.3", "12"])):
            dialog(g, work)
            check(name + ": their options", of(g, "Style")[2:] == want, of(g, "Style"))
            same({name + " with options": g})
        activate(g)
        tool("Bars").trigger()

        def bars(d):
            page(d, "Bars").findChildren(W.QLineEdit)[0].setText("0.05")
            button(d, "Apply").click()
        dialog(g, bars)
        check("bars: their width", of(g, "Style")[2:] == ["bars", "0.05"], of(g, "Style"))
        same({"wide bars": g})
        close(g, t)


start(tests, lang="en")
