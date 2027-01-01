"""Fixes of ours in the submodule qwtplot3d: without them a copy of the upstream library would pass unnoticed."""
import os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from plot3d_case import *


def colored(image):
    """Part of the pixels with a clear colour: the surface and not the axes, the labels and the background."""
    step = max(1, image.width() // 300)
    all_ = [image.pixelColor(x, y).hsvSaturation() > 80
            for y in range(0, image.height(), step) for x in range(0, image.width(), step)]
    return sum(all_) / len(all_)


def tests():
    if not opengl():                                            # GitHub, or without a screen
        check("no OpenGL here: nothing to test", True)
        return

    def resolution(g, value):
        def work(d):
            tabs = d.findChildren(W.QTabWidget)[0]
            i = [tabs.tabText(k).replace("&", "") for k in range(tabs.count())].index("General")
            tabs.setCurrentIndex(i)
            [w for n, w in fields(tabs.widget(i)) if "'Resolution'" in n][0].setValue(value)
            button(d, "OK").click()
        activate(g)
        with_dialog(lambda: call("showPlot3dDialog"), work)

    @case
    def a_ribbon_with_a_coarser_resolution():
        t = xyz("Rb", [(i, i, i) for i in range(1, 22)])
        g = of_table(t, "plot3DRibbon")
        fine = colored(picture(g))
        resolution(g, 3)
        coarse = colored(picture(g))
        check("a ribbon is there", fine > .005, fine)
        check("and stays with resolution 3", coarse > .6 * fine, (fine, coarse))
        close(g, t)

    @case
    def export_of_a_plot_never_shown():
        m = matrix("Nv", lambda x, y: x * y)
        g = of_matrix(m, "plot3DPolygons")
        g.hide()
        saved()
        names = [w.name() for w in windows()]
        M.app.appendProject(PROJ)
        QtTest.QTest.qWait(80)
        new = [w for w in windows() if w.name() not in names]
        plots = [w for w in new if w.metaObject().className() == "Graph3D"]
        check("the hidden plot is opened hidden", len(plots) == 1 and not plots[0].isVisible(), [(w.name(), w.isVisible()) for w in plots])
        folder = tmpfile("3d-never")
        os.makedirs(folder, exist_ok=True)
        for x in os.listdir(folder):
            os.remove(os.path.join(folder, x))
        drive(lambda: call("exportAllGraphs"), choose_files(folder, filter="*.eps"))
        sizes = {f: os.path.getsize(os.path.join(folder, f)) for f in os.listdir(folder)}
        name = plots[0].name() + ".eps" if plots else ""
        check("its file has the surface", sizes.get(name, 0) > 3000, sizes)
        close(*new)
        close(g, m)


start(tests, lang="en")
