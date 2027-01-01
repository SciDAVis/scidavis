"""Figure styles: the ready ones, the user's own (JSON files) and how a style is put on a graph.

A style is a dict, see FIELDS. None = "leave it as it is in the graph". The user's styles are in
<program>/graph-styles/*.json, outside the plugin, so that an update of the plugin or the program keeps them.
"""
import json
import os
import re

from PyQt6 import QtCore, QtGui

import scidavisPlugins as sp

N = sp.mark

Pen = QtCore.Qt.PenStyle
LINES = {"solid": Pen.SolidLine, "dash": Pen.DashLine, "dot": Pen.DotLine, "dashdot": Pen.DashDotLine}
GRIDS = ("none", "major", "both")
# readable for colour-blind people (Okabe and Ito)
OKABE = ["#0072b2", "#d55e00", "#009e73", "#cc79a7", "#e69f00", "#56b4e9", "#000000"]
BRIGHT = ["#4fc3f7", "#ffb74d", "#81c784", "#f06292", "#fff176", "#ba68c8", "#ffffff"]
MUTED = ["#4c72b0", "#c44e52", "#55a868", "#8172b2", "#ccb974", "#64b5cd"]

# field: (default, smallest, largest) for numbers, (default, None, None) for the rest
FIELDS = {
    "font": ("Arial", None, None),
    "title_size": (10, 4, 72),          # points: axis titles
    "number_size": (9, 4, 72),          # points: numbers of the axes, legend
    "heading_size": (None, 4, 72),      # points: title of the graph; None = title_size
    "line": (1.5, 0, 20),               # width of the curves
    "symbol": (7, 1, 50),
    "colors": (OKABE, None, None),      # used one after another by the curves
    "lines": (["solid"], None, None),   # the same for the line styles; [] = leave
    "axis_width": (None, 1, 10),
    "frame": (None, 0, 10),             # width of the frame of the graph, 0 = no frame
    "grid": (None, None, None),         # none, major, both
    "grid_color": (None, None, None),
    "minor_color": (None, None, None),  # of the minor grid; None = grid_color
    "text": ("#000000", None, None),    # axes, numbers, titles, legend
    "canvas": ("#ffffff", None, None),  # inside the axes
    "background": ("#ffffff", None, None),
}
_COLORS = ("grid_color", "minor_color", "text", "canvas", "background")


def _s(**kw):
    return clean(kw)


def _color(v):
    c = QtGui.QColor(v) if isinstance(v, str) else QtGui.QColor()
    return c.name() if c.isValid() else None


def clean(d):
    """A complete style from any dict: unknown fields are dropped, wrong values replaced by the default."""
    out = {}
    for k, (default, lo, hi) in FIELDS.items():
        v = d.get(k, default)
        if lo is not None:
            ok = isinstance(v, (int, float)) and not isinstance(v, bool) and v == v
            v = min(max(v, lo), hi) if ok else (None if v is None and default is None else default)
        elif k == "colors":
            v = [c for c in map(_color, v) if c] if isinstance(v, list) else []
            v = v or list(default)
        elif k == "lines":
            v = [x for x in v if isinstance(x, str) and x in LINES] if isinstance(v, list) else list(default)
        elif k == "grid":
            v = v if v in GRIDS else None
        elif k in _COLORS:
            v = None if v is None else _color(v) or default
        elif k == "font":
            v = v if isinstance(v, str) and v.strip() else default
        out[k] = v
    return out


READY = {
    "default": (N("Default, as in a new graph"), _s()),        # see ready()
    "column": (N("One column of a journal"),
               _s(font="Arial", title_size=9, number_size=8, line=1.5, symbol=6)),
    "wide": (N("Two columns of a journal"),
             _s(font="Arial", title_size=11, number_size=10, line=2, symbol=8)),
    "bw": (N("Black and white print"),
           _s(font="Times New Roman", title_size=10, number_size=9, line=1.5, symbol=7, colors=["#000000"],
              lines=["solid", "dash", "dot", "dashdot"])),
    "book": (N("Textbook"),
             _s(font="Times New Roman", title_size=12, number_size=11, line=2, symbol=8)),
    "minimal": (N("Minimal"),
                _s(font="Arial", title_size=11, number_size=10, line=2, symbol=6, colors=MUTED, grid="none",
                   frame=0, text="#404040")),
    "paper": (N("Graph paper"),
              _s(font="Arial", title_size=11, number_size=10, line=2, symbol=7, grid="both", grid_color="#f0b090")),
    "slides": (N("Slides"),
               _s(font="Arial", title_size=18, number_size=16, line=3, symbol=11)),
    "dark": (N("Slides, dark background"),
             _s(font="Arial", title_size=18, number_size=16, line=3, symbol=11, colors=BRIGHT, grid_color="#505868",
                text="#f0f0f0", canvas="#1e222a", background="#1e222a")),
}


def ready(key):
    """A ready style; the default one follows Preferences > 2D Plots."""
    if key == "default":
        import __main__
        if hasattr(__main__.app, "defaultGraphStyle"):          # not in SciDAVis 3.6.0 and older
            return clean(json.loads(__main__.app.defaultGraphStyle()))
    return dict(READY[key][1])


# ---- the user's styles -------------------------------------------------------------------------
def folder():
    return os.path.join(sp.app_dir(), "graph-styles")


def read_file(path):
    """(name, style); ValueError if the file is not a style."""
    try:
        with open(path, encoding="utf-8-sig") as f:
            d = json.load(f)
    except (ValueError, RecursionError) as e:
        raise ValueError("%s: %s" % (os.path.basename(path), e)) from None
    if not isinstance(d, dict) or not isinstance(d.get("style"), dict):
        raise ValueError("%s: not a figure style" % os.path.basename(path))
    name = d.get("name")
    name = " ".join(name.split()) if isinstance(name, str) else ""
    return name or os.path.splitext(os.path.basename(path))[0], clean(d["style"])


def write_file(path, name, style):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"scidavis_style": 1, "name": name, "style": clean(style)}, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def own_styles():
    """({name: (path, style)}, [messages about files that cannot be read])"""
    out, bad = {}, []
    try:
        files = sorted(f for f in os.listdir(folder()) if f.lower().endswith(".json"))
    except FileNotFoundError:
        files = []
    for f in files:
        path = os.path.join(folder(), f)
        try:
            name, style = read_file(path)
            out[name] = (path, style)
        except (ValueError, OSError) as e:
            bad.append(str(e))
    return out, bad


def save_own(name, style):
    """Save the style under the name; a style with this name is replaced. Returns the path."""
    name = " ".join(name.split())
    if not name:
        raise ValueError("a style needs a name")
    have = own_styles()[0]
    if name in have:
        path = have[name][0]
    else:
        os.makedirs(folder(), exist_ok=True)
        # "style-" keeps clear of the names that Windows reserves (con, nul ...)
        base = "style-" + (re.sub(r"[^\w-]+", "_", name).strip("_")[:60] or "1")
        path, k = os.path.join(folder(), base + ".json"), 1
        while os.path.exists(path):
            k += 1
            path = os.path.join(folder(), "%s_%d.json" % (base, k))
    write_file(path, name, style)
    return path


def delete_own(name):
    os.remove(own_styles()[0][name][0])


# ---- graph <-> style ---------------------------------------------------------------------------
def apply_style(graph, style, colors=True):
    """style: a dict or the key of a ready one. colors=False leaves the colours and lines of the curves."""
    s = clean(style) if isinstance(style, dict) else ready(style)
    title, numbers = QtGui.QFont(s["font"]), QtGui.QFont(s["font"])
    title.setPointSizeF(s["title_size"])
    numbers.setPointSizeF(s["number_size"])
    bold = QtGui.QFont(title)
    bold.setBold(True)
    bold.setPointSizeF(s["heading_size"] or s["title_size"])
    for layer in graph.layers():
        layer.setAutoscaleFonts(False)
        for axis in range(4):
            layer.setAxisTitleFont(axis, title)
            layer.setAxisFont(axis, numbers)
        layer.setTitleFont(bold)
        if s["text"] and hasattr(layer, "setAxesColor"):      # not in SciDAVis 3.6.0 and older
            layer.setAxesColor(QtGui.QColor(s["text"]))
        if s["axis_width"] and hasattr(layer, "setAxesLinewidth"):
            layer.setAxesLinewidth(int(s["axis_width"]))
        if s["canvas"]:
            layer.setCanvasColor(QtGui.QColor(s["canvas"]))
        if s["background"]:
            layer.setBackgroundColor(QtGui.QColor(s["background"]))
        if s["frame"] is not None:
            layer.setFrame(int(s["frame"]), QtGui.QColor(s["text"] or "#000000"))
        legend = layer.legend()
        if legend is not None:
            legend.setFont(numbers)
            if s["text"]:
                legend.setTextColor(QtGui.QColor(s["text"]))
            if s["canvas"]:
                legend.setBackgroundColor(QtGui.QColor(s["canvas"]))
        grid = layer.grid()
        if s["grid"]:
            grid.setMajor(s["grid"] != "none")
            grid.setMinor(s["grid"] == "both")
        if s["grid_color"]:
            minor = s["minor_color"] or s["grid_color"]
            for get, put, color in ((grid.xMajorPen, grid.setXMajorPen, s["grid_color"]), (grid.yMajorPen, grid.setYMajorPen, s["grid_color"]),
                                    (grid.xMinorPen, grid.setXMinorPen, minor), (grid.yMinorPen, grid.setYMinorPen, minor)):
                pen = QtGui.QPen(get())
                pen.setColor(QtGui.QColor(color))
                put(pen)
        curves = layer.curves()
        # error bars take the colour of their curve and are not counted
        master = [layer.masterCurve(i) if hasattr(layer, "masterCurve") else -1 for i in range(len(curves))]
        number = {i: k for k, i in enumerate(i for i, m in enumerate(master) if m < 0)}
        for i, c in enumerate(curves):
            bars = master[i] >= 0
            i = number[master[i] if bars else i]
            pen = QtGui.QPen(c.pen())
            pen.setWidthF(s["line"])
            col = QtGui.QColor()
            if colors:
                col = QtGui.QColor(s["colors"][i % len(s["colors"])])
                pen.setColor(col)
                # a curve without a line (only symbols) stays so
                if s["lines"] and not bars and pen.style() != Pen.NoPen:
                    pen.setStyle(LINES[s["lines"][i % len(s["lines"])]])
            c.setPen(pen)
            c.setSymbolLook(round(s["symbol"]), col)
        layer.replot()


def style_of(graph):
    """The style of the first layer of a graph (needs the getters of SciDAVis newer than 3.6.0)."""
    layer = graph.layers()[0]
    s = {}
    title, numbers = layer.axisTitleFont(2), layer.axisFont(2)
    s["font"] = title.family()
    points = lambda f: f.pointSizeF() if f.pointSizeF() > 0 else QtGui.QFontInfo(f).pointSizeF()
    s["title_size"], s["number_size"] = round(points(title), 1), round(points(numbers), 1)
    curves = [c for i, c in enumerate(layer.curves()) if not hasattr(layer, "masterCurve") or layer.masterCurve(i) < 0]
    names = {v: k for k, v in LINES.items()}
    if curves:
        s["line"] = curves[0].pen().widthF()
        s["symbol"] = curves[0].symbol().size().width()
        s["colors"] = list(dict.fromkeys(c.pen().color().name() for c in curves))
        s["lines"] = [names.get(c.pen().style(), "solid") for c in curves]
        if len(set(s["lines"])) == 1:
            s["lines"] = s["lines"][:1]
    s["axis_width"], s["frame"] = layer.axesLinewidth(), layer.frameWidth()
    grid = layer.grid()
    major, minor = grid.xMajor() or grid.yMajor(), grid.xMinor() or grid.yMinor()
    s["grid"] = "both" if minor else "major" if major else "none"
    s["grid_color"] = grid.xMajorPen().color().name()
    minor = grid.xMinorPen().color().name()
    s["minor_color"] = minor if minor != s["grid_color"] else None
    s["text"] = layer.axisColor(2).name()
    s["canvas"], s["background"] = layer.canvasColor().name(), layer.backgroundColor().name()
    return clean(s)
