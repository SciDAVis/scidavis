"""3D plots for the tests: made of functions, matrices and tables, and what the saved project says about them."""
from file_dialogs import *
from PyQt6 import QtGui

PROJ = tmpfile("3d.sciprj")


def saved():
    M.rootFolder().save(PROJ)
    text = "".join(l for l in open(PROJ, encoding="utf-8") if not l.startswith(("<folder", "</folder")))
    open(PROJ, "w", encoding="utf-8", newline="").write(text)   # each opening would add the folders of all earlier ones
    return text


def blocks():
    """The 3D plots of the saved project: {name: {key: values}}."""
    out, now, first = {}, None, False
    for l in saved().splitlines():
        if l == "<SurfacePlot>":
            first = True
        elif l == "</SurfacePlot>":
            now = None
        elif first:
            now, first = out.setdefault(l.split("\t")[0], {}), False
        elif now is not None:
            now[l.split("\t")[0]] = l.split("\t")[1:]
    return out


def picture(g):
    activate(g)
    QtTest.QTest.qWait(80)
    f = tmpfile("3d.png")
    if os.path.exists(f):
        os.remove(f)
    drive(lambda: call("exportGraph"), choose_files(f, filter="*.png"))
    return QtGui.QImage(f).convertToFormat(QtGui.QImage.Format.Format_RGB32)


def differ(a, b):
    """Part of the pixels that are not alike."""
    if a.size() != b.size() or a.isNull():
        return 1.0
    n = bad = 0
    step = max(1, a.width() // 200)
    for y in range(0, a.height(), step):
        for x in range(0, a.width(), step):
            p, q = a.pixelColor(x, y), b.pixelColor(x, y)
            n += 1
            bad += abs(p.red() - q.red()) + abs(p.green() - q.green()) + abs(p.blue() - q.blue()) > 60
    return bad / n


def surface(formula, *limits):
    def work(d):
        d.findChildren(W.QComboBox)[0].setEditText(formula)
        for e, v in zip([e for e in d.findChildren(W.QLineEdit) if not isinstance(e.parent(), W.QComboBox)], limits):
            e.setText(str(v))
        button(d, "OK").click()
        if d.isVisible():
            d.reject()
    return new_windows(lambda: drive(lambda: call("newSurfacePlot"), work), "Graph3D")


def matrix(name, f, rows=9, cols=9, xy=(0, 8, 0, 8)):
    m = M.newMatrix(name, rows, cols)
    x0, x1, y0, y1 = xy
    for r in range(rows):
        for c in range(cols):
            m.setCell(r + 1, c + 1, float(f(x0 + (x1 - x0) * c / (cols - 1), y0 + (y1 - y0) * r / (rows - 1))))
    m.setCoordinates(*xy)
    return m


def of_matrix(m, command="plot3DPolygons"):
    activate(m)
    return new_windows(lambda: call(command), "Graph3D")[0]


def xyz(name, rows):
    """A table with the columns X, Y, Z."""
    t = M.newTable(name, 3, len(rows))
    for i, row in enumerate(rows):
        for k, v in enumerate(row):
            t.setCell(k + 1, i + 1, v)
    t.column("3").setPlotDesignation("Z")
    return t


def of_table(t, command="plot3DScatter", col=3):
    activate(t)
    select_columns(t, (col,))
    return new_windows(lambda: drive(lambda: call(command)), "Graph3D")[0]


def reopened(*plots):
    """The same plots, read again from the project, and all the new windows. One plot: itself, not a list."""
    names = [w.name() for w in windows()]
    saved()
    order = blocks_order()
    M.app.appendProject(PROJ)
    QtTest.QTest.qWait(60)
    new = [w for w in windows() if w.name() not in names]
    got = [w for w in new if w.metaObject().className() == "Graph3D"]
    got = [got[order.index(g.name())] if len(got) == len(order) else None for g in plots]
    return got[0] if len(plots) == 1 else got, new


def same(plots, pixels=.02):
    """{name: plot}: the plots, their numbers and their pictures, after opening of the project."""
    before = blocks()
    images = {n: picture(g) for n, g in plots.items()}
    got, new = reopened(*plots.values())
    after = blocks()
    for (n, g), h in zip(plots.items(), got if len(plots) > 1 else [got]):
        if h is None:
            check(n + ": opened again", False, new)
            continue
        a, b = after[h.name()], before[g.name()]
        bad = {k: (v, a.get(k)) for k, v in b.items() if k != "geometry" and v != a.get(k) and not (k == "SurfaceFunction" and v[1:] == a[k][1:])}
        check(n + ": all settings are the same after opening", not bad, bad)
        d = differ(images[n], picture(h))
        check(n + ": the picture too", d < pixels, d)
    close(*new)


def blocks_order():
    text = open(PROJ, encoding="utf-8").read().splitlines()
    return [text[i + 1].split("\t")[0] for i, l in enumerate(text) if l == "<SurfacePlot>"]


def close(*ws):
    for w in ws:
        w.confirmClose(False)
        w.close()
    call("savedProject")                                        # deleted tables and matrices do not wait for Undo any more
    QtTest.QTest.qWait(10)
