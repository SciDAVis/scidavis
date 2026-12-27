"""The toolbar of the 3D plots; what is set is in the project and the same after opening."""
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
    def styles():
        plots = {}
        for tip, style in (("Wireframe", "wireframe"), ("Hidden line", "hiddenline"), ("Polygon only", "filled"), ("Mesh & filled Polygons", "filledmesh"),
                           ("Dots", "points"), ("Bars", "bars"), ("Cones", "cones"), ("Crosshairs", "cross")):
            plots[tip] = g = of_matrix(m0)
            activate(g)
            tool(tip).trigger()
            check("%s: the style" % tip, of(g, "Style")[2] == style and tool(tip).isChecked(), of(g, "Style"))
        same(plots)
        close(*plots.values())

    @case
    def axes_and_floor():
        plots = {}
        for tip, n, value in (("Frame", 0, "frame"), ("No axes", 0, "nocoord"), ("Box", 0, "box"), ("Floor data projection", 1, "floordata"), ("Floor isolines", 1, "flooriso"), ("Empty floor", 1, "nofloor")):
            plots[tip] = g = of_matrix(m0)
            activate(g)
            tool(tip).trigger()
            check(tip + ": is set", of(g, "Style")[n] == value, of(g, "Style"))
        same(plots)
        close(*plots.values())

    @case
    def grids_and_rotation():
        plots = {}
        for name in ("grids", "without perspective", "turned"):
            plots[name] = of_matrix(m0)
        g = plots["grids"]
        for tip in ("Front grid", "Back grid", "Left grid", "Right grid", "Ceiling grid", "Floor grid"):
            activate(g)
            before = int(of(g, "grids")[0])
            tool(tip).trigger()
            one = int(of(g, "grids")[0])
            check(tip + ": one more side", bin(before ^ one).count("1") == 1 and one > before, (before, one))
        g = plots["without perspective"]
        activate(g)
        tool("Enable perspective").trigger()
        check("without perspective", of(g, "Orthogonal") == ["1"], of(g, "Orthogonal"))
        g = plots["turned"]
        activate(g)
        r = of(g, "rotation")
        tool("Animation").trigger(); Q.qWait(300); tool("Animation").trigger()
        check("the animation turns the plot", of(g, "rotation") != r)
        same(plots)
        activate(g)
        tool("Reset rotation").trigger()
        check("the first position again", of(g, "rotation") == ["30", "0", "15"], of(g, "rotation"))
        close(*plots.values())


start(tests, lang="en")
