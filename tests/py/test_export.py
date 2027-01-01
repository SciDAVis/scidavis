import os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *


def make_graph():
    t = M.newTable("Ex", 2, 8)
    for i in range(8):
        t.setCell(1, i + 1, i)
        t.setCell(2, i + 1, i * i)
    return M.plot(t, "2", 1)


def head(path, n=8):
    with open(path, "rb") as f:
        return f.read(n)


def tests():
    @case
    def graph_export_formats():
        g = make_graph()
        for ext, magic in (("png", b"\x89PNG"), ("jpg", b"\xff\xd8"), ("bmp", b"BM"),
                           ("pdf", b"%PDF"), ("svg", b"<?xml")):  # no PostScript in Qt: eps gives a PDF
            f = tmpfile("graph." + ext)
            if os.path.exists(f):
                os.remove(f)
            try:
                g.export(f)
            except Exception as e:
                check("export to %s" % ext, False, e)
                continue
            ok = os.path.exists(f) and os.path.getsize(f) > 200
            check("export to %s is written" % ext, ok)
            if ok:
                check("export to %s has the right signature" % ext, head(f).startswith(magic) or magic in head(f, 64),
                      head(f, 16))

    @case
    def layer_export_image_and_vector():
        g = make_graph()
        f = tmpfile("layer.png")
        g.activeLayer().exportImage(f)
        check("layer image written", os.path.exists(f) and os.path.getsize(f) > 200)
        f = tmpfile("layer.pdf")
        g.activeLayer().exportVector(f)
        check("layer vector written", os.path.exists(f) and head(f).startswith(b"%PDF"))

    @case
    def png_is_not_blank():
        from PyQt6 import QtGui
        g = make_graph()
        f = tmpfile("blank.png")
        g.export(f)
        img = QtGui.QImage(f)
        check("png opens", not img.isNull(), f)
        colours = set()
        for y in range(0, img.height(), 3):
            for x in range(0, img.width(), 3):
                colours.add(img.pixel(x, y))
        check("the exported plot has content (many colours)", len(colours) > 8, len(colours))

    @case
    def figure_and_pgfplots():
        g = make_graph()
        f = tmpfile("fig.pdf")
        g.exportFigure(f, 80.0)
        check("figure export written", os.path.exists(f) and os.path.getsize(f) > 100)
        f = tmpfile("plot.tex")
        g.exportPgfplots(f)
        check("pgfplots written", os.path.exists(f) and b"axis" in open(f, "rb").read())
        txt = open(f, encoding="utf-8").read()
        axis_opts = txt.split("\\begin{axis}[", 1)[1].split("]", 1)[0]
        check("standalone figure: no fixed width/height in the axis", "\nwidth=" not in "\n" + axis_opts.replace("  ", "")
              and "height=" not in axis_opts.replace("line width", ""), axis_opts[:120])

start(tests)
