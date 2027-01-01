"""Figure styles: the ready ones, the user's own files, what a style changes in a graph."""
import json, os, shutil, sys, tempfile
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *
from PyQt6 import QtCore, QtGui, QtTest, QtWidgets
import scidavisPlugins as sp

W = QtWidgets
SHOTS = os.environ.get("SCIDAVIS_SHOTS")
wait = QtTest.QTest.qWait


def graph(name):
    t = M.newTable(name, 3, 6)
    t.setNames(["x", "a", "b"])
    for c, v in enumerate((range(6), [1, 3, 2, 5, 4, 6], [2, 2, 4, 4, 6, 7])):
        t.setCol(c + 1, list(v))
    g = M.plot(t, ("a", "b"), 2)
    g.activeLayer().setXTitle("time, s")
    wait(50)
    return g


def tests():
    d = sp.run("figstyle", "show")
    import figstyles as fs
    tmp = tempfile.mkdtemp(prefix="scidavis-styles-")
    fs.folder = lambda: os.path.join(tmp, "graph-styles")     # never the styles of the user
    d.fill_styles()
    btn = lambda n: d.findChild(W.QPushButton, n)

    @case
    def ready_styles():
        for key in fs.READY:
            s = fs.ready(key)
            g = graph("R" + key)
            fs.apply_style(g, key)
            l = g.activeLayer()
            c = l.curves()
            check(key + ": colours", [k.pen().color().name() for k in c] == [s["colors"][i % len(s["colors"])] for i in range(2)])
            check(key + ": fonts", l.axisFont(2).pointSizeF() == s["number_size"] and l.axisTitleFont(0).pointSizeF() == s["title_size"]
                  and l.axisFont(0).family() == s["font"], (l.axisFont(2).toString(), l.axisTitleFont(0).toString()))
            check(key + ": background and text", (l.canvasColor().name(), l.backgroundColor().name(), l.axisColor(0).name())
                  == (s["canvas"], s["background"], s["text"]))
            check(key + ": symbols", c[0].symbol().size().width() == s["symbol"], c[0].symbol().size())
            if s["grid"]:
                check(key + ": grid", (l.grid().xMajor(), l.grid().yMinor()) == (s["grid"] != "none", s["grid"] == "both"))
            f = tmpfile("style-%s.png" % key)
            g.export(f)
            img = QtGui.QImage(f)
            check(key + ": exported with its background", img.pixelColor(2, 2).name() == s["background"], img.pixelColor(2, 2).name())
            if SHOTS:
                shutil.copy(f, SHOTS)

    @case
    def default_brings_back_the_look_of_a_new_graph():
        new = fs.style_of(graph("Fresh"))
        want = fs.ready("default")
        for k in fs.FIELDS:
            if k not in ("colors", "heading_size"):             # two curves have two colours; the title size is not read
                check("a new graph has the default style: " + k, new[k] == want[k], (new[k], want[k]))
        check("a new graph has the default colours", new["colors"] == want["colors"][:2], (new["colors"], want["colors"]))
        g = graph("Back")
        fs.apply_style(g, "dark")
        check("another style is on", fs.style_of(g) != new)
        fs.apply_style(g, "default")
        check("the default style is back", fs.style_of(g) == new, (fs.style_of(g), new))
        d.fill_styles("default")
        check("the dialog gives the default style unchanged", d.style() == want, (d.style(), want))

    @case
    def error_bars_look_like_their_curve():
        g = graph("Bars")
        l = g.activeLayer()
        t = M.app.table("Bars")
        names = l.curveNames()
        l.addErrorBars(names[1], t, "a", 1, 1, 8, QtGui.QColor("#123456"), False)
        l.addErrorBars(names[0], t, "b")
        n = l.numCurves()
        check("curves and their error bars", n == 4 and [l.masterCurve(i) for i in range(n)] == [-1, -1, 1, 0], [l.masterCurve(i) for i in range(n)])
        color = lambda i: l.curves()[i].pen().color().name()
        fs.apply_style(g, "bw", colors=False)
        check("the colours stay if they are not asked for", color(2) == "#123456", color(2))
        for key in ("column", "dark", "default"):
            fs.apply_style(g, key)
            check(key + ": bars have the colour of their curve", [color(i) for i in range(4)] == [fs.ready(key)["colors"][i] for i in (0, 1, 1, 0)], [color(i) for i in range(4)])
        check("the style of the graph has no colours of the bars", len(fs.style_of(g)["colors"]) == 2, fs.style_of(g)["colors"])

    @case
    def as_is_changes_nothing():
        g = graph("Keep")
        l = g.activeLayer()
        l.setCanvasColor(QtGui.QColor("#123456"))
        l.setFrame(3, QtGui.QColor("#ff0000"))
        pen = l.curves()[0].pen().color().name()
        minor = l.grid().xMinor()
        fs.apply_style(g, {"canvas": None, "background": None, "text": None, "frame": None, "grid": None}, colors=False)
        check("canvas, frame, grid, curve colour stay", (l.canvasColor().name(), l.frameWidth(), l.grid().xMinor(),
              l.curves()[0].pen().color().name()) == ("#123456", 3, minor, pen))

    @case
    def style_from_a_graph():
        for key in ("minimal", "dark", "paper", "bw"):
            g = graph("From" + key)
            fs.apply_style(g, key)
            got, want = fs.style_of(g), fs.READY[key][1]
            for k in ("font", "title_size", "number_size", "line", "symbol", "text", "canvas", "background"):
                check("%s read back: %s" % (key, k), got[k] == want[k], (got[k], want[k]))
            g2 = graph("Copy" + key)
            fs.apply_style(g2, got)
            check(key + ": the copy has the same style", fs.style_of(g2) == got, (fs.style_of(g2), got))
        empty = M.newGraph("Empty")
        check("a graph without curves", fs.style_of(empty)["font"] != "")

    @case
    def own_styles():
        g = graph("Own")
        d.style_box.setCurrentIndex(d.style_box.findData("dark"))
        check("a ready style cannot be deleted", not btn("deleteStyle").isEnabled())
        d.e["line"].setValue(4.5)
        d.e["font"].setCurrentFont(QtGui.QFont("Courier New"))
        d.e["colors"].set(["#112233", "#445566"])
        want = d.style()
        d.store("  Моя  доповідь: 1/2 ", want)
        check("chosen after saving", d.own_name() == "Моя доповідь: 1/2" and btn("deleteStyle").isEnabled(), d.msg.text())
        d.fill_styles(("own", "Моя доповідь: 1/2"))
        check("read back from the file", d.style() == want and want["line"] == 4.5 and want["text"] == "#f0f0f0", (d.style(), want))
        M.app.activateWindow()
        d.do(lambda _: None)
        fs.apply_style(g, d.style())
        check("applied", g.activeLayer().curves()[1].pen().color().name() == "#445566" and g.activeLayer().curves()[0].pen().widthF() == 4.5)
        d.store("Моя доповідь: 1/2", {**want, "line": 2.0})
        check("the same name is one file", len(os.listdir(fs.folder())) == 1 and fs.own_styles()[0]["Моя доповідь: 1/2"][1]["line"] == 2)
        d.store("Моя доповідь_ 1_2", want)
        d.store("con", want)
        check("similar and reserved names", len(fs.own_styles()[0]) == 3, os.listdir(fs.folder()))
        f = os.path.join(tmp, "out.json")
        fs.write_file(f, "Exported", want)
        d.import_path(f)
        check("import", d.own_name() == "Exported" and d.style() == want, d.msg.text())
        fs.delete_own("Exported")
        d.fill_styles()
        check("deleted", "Exported" not in d.own)

    @case
    def untouched_values_survive():
        s = fs.clean({"font": "No Such Font 123", "lines": ["dot", "solid"], "line": 1.25})
        d.set_fields(s)
        check("a font that is not here and an own order of lines", d.style() == s, d.style())

    @case
    def bad_files():
        n = len(fs.own_styles()[0])
        for i, text in enumerate(("", "[]", "{}", '{"style": 5}', "\x00\x01", '{"name": 5, "style": {}}',
                                  '{"name": "odd", "style": {"line": "x", "colors": [1, "zz"], "lines": [["a"], 3], "grid": [], "symbol": 1e9, "text": 7, "canvas": {}, "font": 3, "title_size": NaN, "frame": true}}')):
            with open(os.path.join(fs.folder(), "bad%d.json" % i), "w") as f:
                f.write(text)
        good, bad = fs.own_styles()
        check("five are reported, two are repaired", len(bad) == 5 and len(good) == n + 2, (bad, list(good)))
        odd = good["odd"][1]
        check("wrong values are replaced", odd["line"] == 1.5 and odd["colors"] == fs.OKABE and odd["lines"] == [] and odd["symbol"] == 50
              and odd["title_size"] == 10 and odd["frame"] is None and odd["canvas"] == "#ffffff", odd)
        d.fill_styles()
        check("the dialog tells about them", "bad0.json" in d.msg.text(), d.msg.text())
        fs.apply_style(graph("Odd"), odd)
        d.import_path(os.path.join(fs.folder(), "bad1.json"))
        check("import of a wrong file", "not a figure style" in d.msg.text(), d.msg.text())

    @case
    def project_keeps_the_style():
        g = graph("Saved")
        fs.apply_style(g, "dark")
        want = fs.style_of(g)
        text = tmpfile("style.sciprj")
        M.app.rootFolder().save(text)
        check("the project has the colours", "#1e222a" in open(text, encoding="utf-8", errors="replace").read())
        check("the style is still there", fs.style_of(g) == want)

    if SHOTS:
        d.style_box.setCurrentIndex(7)
        wait(200)
        d.grab().save(os.path.join(SHOTS, "figstyle-dialog.png"))
    d.close()
    shutil.rmtree(tmp, ignore_errors=True)


start(tests, lang="Python")
