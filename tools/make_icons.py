"""Draws the SVG icon set of SciDAVis (scidavis/icons/svg/*.svg).

One style for all: 24x24 grid, 1.6 px round strokes, the ink is `currentColor` (the program puts the
colour of the theme there, so the icons are right on the light and on the dark theme), accents in
four colours that read on both. Run:  python tools/make_icons.py
Then (Windows) the contact sheet:        python tools/icon_sheet.py
"""
import os

OUT = os.path.join(os.path.dirname(__file__), "..", "scidavis", "icons", "svg")
B, R, G, Y, P = "#3d7fd9", "#e0592f", "#2fa36b", "#e6a817", "#8e5bd1"
INK = "currentColor"
ICONS = {}


def ic(names, body):
    for n in names.split():
        ICONS[n] = body


def path(d, c=INK, fill="none", extra="", w=None):
    w = ' stroke-width="%s"' % w if w else ""
    return '<path d="%s" stroke="%s" fill="%s"%s %s/>' % (d, c, fill, w, extra)


def rect(x, y, w, h, r=1.5, c=INK, fill="none", extra=""):
    return '<rect x="%s" y="%s" width="%s" height="%s" rx="%s" stroke="%s" fill="%s" %s/>' % (x, y, w, h, r, c, fill, extra)


def circ(x, y, r, c=INK, fill="none", extra=""):
    return '<circle cx="%s" cy="%s" r="%s" stroke="%s" fill="%s" %s/>' % (x, y, r, c, fill, extra)


def dot(x, y, c=B, r=1.7):
    return '<circle cx="%s" cy="%s" r="%s" fill="%s" stroke="none"/>' % (x, y, r, c)


def soft(c, a=0.18):
    return 'fill-opacity="%s"' % a


AX = path("M4 3.5V20h16.5")                      # axes of a graph
DOC = path("M6.5 3h7.5l4.5 4.5V21h-12z") + path("M14 3v4.5h4.5")


def badge(sym, c=B):  # small mark at the lower right: + or - or x
    s = {"+": "M17.5 14v7M14 17.5h7", "-": "M14 17.5h7", "x": "M15 15l5 5M20 15l-5 5"}[sym]
    return path(s, c, w=2)


# ---- file ----------------------------------------------------------------------------------
ic("new", DOC + badge("+"))
# two pages, one behind the other (the "new window" menu button)
ic("new_aspect", path("M8.5 3.5h7l4 4V16") + path("M15.5 3.5v4h4")
   + path("M4.5 8.5h7l4 4V20.5h-11z") + path("M11.5 8.5v4h4", B))
# note toolbar: run (line), run all, to IPython
ic("run_play", path("M7 4.5l12 7.5-12 7.5z", G, fill=G, extra='fill-opacity="0.35" stroke-linejoin="round"'))
ic("run_all", path("M3.5 5l8 7-8 7z", G, fill=G, extra='fill-opacity="0.35" stroke-linejoin="round"')
   + path("M12.5 5l8 7-8 7z", G, fill=G, extra='fill-opacity="0.35" stroke-linejoin="round"'))
ic("run_ipython", path("M4 6.5h9") + path("M4 11h6") + path("M4 15.5h9")
   + path("M14 12h6.5M17.5 8.5l3.5 3.5-3.5 3.5", B, w=2))
ic("fileopen", path("M3 18.5V6.5a1 1 0 0 1 1-1h5l2 2.5h7a1 1 0 0 1 1 1V10")
   + path("M3 18.5l2.6-7.4a1 1 0 0 1 .95-.65H21l-2.7 7.9a1 1 0 0 1-.95.65H3z", fill=Y, extra='fill-opacity="0.25"'))
ic("filesave", path("M5 3h11l3 3v13a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1z") + path("M8 3v5h7V3")
   + path("M7.5 20.5v-6.5h9v6.5"))
ic("fileprint", path("M7 8V3.5h10V8") + rect(3.5, 8, 17, 8.5, 2) + rect(7, 13.5, 10, 7, 1) + dot(17.5, 11.2, R, 1))
ic("pdf export", DOC + rect(5, 13, 14, 6.5, 1.5, R, R, 'fill-opacity="0.9"') + path("M8 16.2h2.2M12 16.2h4", "#fff", w=1.4))
ic("quit", path("M12 3.5v8") + path("M7 6.6a7.5 7.5 0 1 0 10 0", R))
ic("import", DOC + path("M2.5 14h8M7.5 11l3 3-3 3", B))
ic("export-table", DOC + path("M11 14h9M17 11l3 3-3 3", B))
ic("open_template", path("M6.5 3h7.5l4.5 4.5V21h-12z", extra='stroke-dasharray="2.4 2"') + path("M12 17.5v-6M9.2 14l2.8-2.8 2.8 2.8", B))
ic("save_template", path("M6.5 3h7.5l4.5 4.5V21h-12z", extra='stroke-dasharray="2.4 2"') + path("M12 11v6.5M9.2 14.7l2.8 2.8 2.8-2.8", B))
ic("new_note", rect(4.5, 3.5, 13, 17, 2) + path("M8 8h6M8 11.5h6M8 15h3") + badge("+"))
ic("note", rect(4.5, 3.5, 15, 17, 2, INK, Y, 'fill-opacity="0.28"') + path("M8 8.5h8M8 12h8M8 15.5h5"))
ic("new_matrix", path("M8 4H5v16h3M16 4h3v16h-3") + path("M9.5 9h1.2M13.3 9h1.2M9.5 12h1.2M13.3 12h1.2M9.5 15h1.2M13.3 15h1.2", G, w=2) + "")
ic("matrix", path("M8 4H5v16h3M16 4h3v16h-3") + path("M9.5 9h1.2M13.3 9h1.2M9.5 12h1.2M13.3 12h1.2M9.5 15h1.2M13.3 15h1.2", G, w=2))
ic("table worksheet", rect(3.5, 4.5, 17, 15, 2) + path("M3.5 9.5h17", w=1.6) + rect(3.5, 4.5, 17, 5, 2, B, B, 'fill-opacity="0.35"') + path("M9.2 4.5v15M14.8 4.5v15M3.5 14.5h17"))
ic("new_graph graph", AX + path("M7 16.5l3.5-5 3 3L19 7", B))
ic("newF", AX + path("M5 15c2-9 4-9 6 0s4 9 6 0 2-6 3-6", R))
ic("newFxy", path("M3 14l6-4 6 4 6-4", G) + path("M3 14l6 4 6-4 6 4", G) + path("M3 10l6-4 6 4 6-4", G, w=1) + path("M9 10v8M15 14v-4M21 10v8", G, w=1) + "")
ic("newLayer", rect(3.5, 8, 12, 10, 1.5) + path("M7.5 8V5.5a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v8a1 1 0 0 1-1 1H17") + badge("+", G))
ic("newfolder", path("M3 18.5V6.5a1 1 0 0 1 1-1h5l2 2.5h8a1 1 0 0 1 1 1v9.5a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1z") + path("M12 11.2v5M9.5 13.7h5", B))
ic("folder folder_closed", path("M3 18.5V6.5a1 1 0 0 1 1-1h5l2 2.5h8a1 1 0 0 1 1 1v9.5a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1z", fill=Y, extra='fill-opacity="0.3"'))
ic("folder_open", path("M3 18.5V6.5a1 1 0 0 1 1-1h5l2 2.5h7a1 1 0 0 1 1 1V10")
   + path("M3 18.5l2.6-7.4a1 1 0 0 1 .95-.65H21l-2.7 7.9a1 1 0 0 1-.95.65H3z", fill=Y, extra='fill-opacity="0.3"'))
# ---- edit ----------------------------------------------------------------------------------
ic("close", path("M6 6l12 12M18 6L6 18", R))
ic("resize", path("M14 4h6v6M20 4l-7 7M10 20H4v-6M4 20l7-7"))
ic("erase gomme", path("M4.5 15.5l9-9 6 6-6.5 6.5H8z") + path("M10.8 9.2l6 6") + path("M12 19h8"))
ic("duplicate copy", rect(8.5, 8.5, 11.5, 11.5, 2) + path("M15.5 8.5V5a1.5 1.5 0 0 0-1.5-1.5H5A1.5 1.5 0 0 0 3.5 5v9A1.5 1.5 0 0 0 5 15.5h3.5"))
ic("cut", circ(6.5, 17.5, 2.6) + circ(17.5, 17.5, 2.6) + path("M8 15.3L16.5 3.5M16 15.3L7.5 3.5"))
ic("paste", rect(5, 5, 14, 16, 2) + rect(8.5, 3, 7, 4, 1.2, INK, "none") + path("M8.5 12h7M8.5 15.5h5"))
ic("mask", path("M2.5 12s3.5-6.5 9.5-6.5S21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z") + circ(12, 12, 3) + path("M4 20L20 4", R))
ic("unmask", path("M2.5 12s3.5-6.5 9.5-6.5S21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z") + circ(12, 12, 3, B, B))
ic("lock", rect(5, 11, 14, 9.5, 2.2) + path("M8 11V8a4 4 0 0 1 8 0v3") + dot(12, 15.7, INK, 1.4))
ic("unlock", rect(5, 11, 14, 9.5, 2.2) + path("M8 11V8a4 4 0 0 1 7.6-1.7") + dot(12, 15.7, INK, 1.4))
ic("text", path("M5 7V5h14v2M12 5v14.5M9 19.5h6"))
ic("hand", path("M8 13V6.8a1.3 1.3 0 0 1 2.6 0V11M10.6 5.2V4.3a1.3 1.3 0 0 1 2.6 0V11M13.2 5.6a1.3 1.3 0 0 1 2.6 0V12M15.8 8a1.3 1.3 0 0 1 2.6 0v6.5c0 3.7-2.2 6.3-5.9 6.3-3 0-4.6-1.6-6-4.2l-2-3.7a1.3 1.3 0 0 1 2.2-1.3L8 14.2"))
ic("zoom", circ(10.5, 10.5, 6.5) + path("M15.3 15.3L21 21") + path("M10.5 7.5v6M7.5 10.5h6", B))
ic("zoomOut", circ(10.5, 10.5, 6.5) + path("M15.3 15.3L21 21") + path("M7.5 10.5h6", B))
ic("unzoom", path("M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5") + rect(8.5, 8.5, 7, 7, 1.2, B))
ic("pointer arrow", path("M6 3.5l12.5 9-5.4 1.2 3 6-2.4 1.2-3-6L6 18.5z", INK, INK, 'fill-opacity="0.2"'))
ic("select", rect(3.5, 3.5, 12, 12, 1, INK, "none", 'stroke-dasharray="2.4 2"') + path("M11 11l9 6.5-4 .9 2.2 4.1-1.9 1-2.2-4.1L11 21.5z", INK, INK, 'fill-opacity="0.2" transform="translate(0 -3)"'))
ic("cursor cursors cursor_16", circ(12, 12, 6.5) + path("M12 2.5v6M12 15.5v6M2.5 12h6M15.5 12h6", R))
ic("lens", circ(10.5, 10.5, 6.5) + path("M15.3 15.3L21 21") + dot(10.5, 10.5, R, 1.6))
ic("legend", rect(3.5, 5, 17, 14, 2) + path("M6.5 9.5h4.5M13 9.5h4.5", B) + path("M6.5 14.5h4.5", R) + path("M13 14.5h4.5", INK) + dot(8.7, 9.5, B, 1.5) + dot(8.7, 14.5, R, 1.5))
ic("clock", circ(12, 12, 8.5) + path("M12 7v5.5l3.5 2"))
ic("curves", AX + path("M7 16c2-7 4-7 6 0s3 3 5-4", B) + path("M17.5 3.5v5M15 6h5", G))
ic("fx", path("M13 4.5c-2.4 0-3.2 1.2-3.5 3.5L8.8 20M6 10h7") + path("M14.5 13.5l5 6M19.5 13.5l-5 6", B))
ic("config_curves", AX + path("M7 16c2-7 4-7 6 0s3 3 5-4", B) + path("M15 4h5M15 7.5h5") + dot(17, 4, R) + dot(19, 7.5, R))
ic("configTable", rect(3.5, 4.5, 17, 15, 2) + path("M3.5 9.5h17M9.2 9.5v10M14.8 9.5v10") + dot(14.8, 4.5, "none", 0))
ic("general", circ(12, 12, 3.2) + path("M12 2.8v3M12 18.2v3M2.8 12h3M18.2 12h3M5.5 5.5l2.1 2.1M16.4 16.4l2.1 2.1M18.5 5.5l-2.1 2.1M7.6 16.4l-2.1 2.1"))
ic("wizard", path("M4 20l10-10") + path("M17 3l1 2.6 2.6 1-2.6 1-1 2.6-1-2.6-2.6-1 2.6-1z", Y, Y, 'fill-opacity="0.6"') + path("M7 6v3M5.5 7.5h3", B))
ic("fit", AX + dot(7, 15.5) + dot(10.5, 11) + dot(14, 10) + dot(18, 6.5) + path("M5.5 17c4-1 8-5 13-11", R))
ic("fit_frame", rect(3.5, 3.5, 17, 17, 2, INK, "none", 'stroke-dasharray="3 2"') + path("M6.5 16c3-.5 6-4 11-8", R))
ic("exp", AX + path("M5 18c6 0 9-2.5 11-7s2.5-6.5 4-7.5", R))
ic("equals", path("M5 9h14M5 15h14", B))
ic("palette", path("M12 3.5c-5 0-8.5 3.5-8.5 8 0 4.3 3.4 8 8 8 1.7 0 2-1.1 1.3-2.2-.8-1.2-.1-2.8 1.4-2.8H18c1.5 0 2.5-1 2.5-2.6C20.5 7 16.8 3.5 12 3.5z") + dot(7.5, 11.5, B) + dot(10.5, 7.5, R) + dot(15, 8, G) + dot(8.5, 15.5, Y))
ic("movie", rect(3.5, 5, 17, 14, 2) + path("M10 9.5v5l4.5-2.5z", INK, INK))
ic("monalisa image2 image3", rect(3.5, 4.5, 17, 15, 2) + circ(9, 10, 1.7, Y, Y) + path("M3.8 17.5l5-4.5 3.5 3 3-2.5 5 4.5", G))
ic("index rowNumbers", path("M9 6.5h11M9 12h11M9 17.5h11") + path("M4 5.5l1.3-1v4M4 11l1.2-.8c.9.4 1 1.2.1 1.9L4 13.5h2M4 17.5h2l-.8 1c.9 0 1.1 1 .3 1.7-.5.4-1.1.3-1.5 0"))
ic("datetype", rect(3.5, 5, 17, 15, 2) + path("M3.5 10h17M8 3.5v3M16 3.5v3") + dot(8, 14, B) + dot(12, 14, B) + dot(16, 14, B) + dot(8, 17.2, B))
ic("numerictype", path("M9 4L7.5 20M16.5 4L15 20M4.5 9h16M3.5 15h16", B))
ic("texttype", path("M5.5 19L12 4.5 18.5 19M7.9 14h8.2", B))
# statistics: the sum sign next to a column of cells / above a row of cells (as the old icons)
SIGMA_C = path("M12 5H4.5l5 7-5 7H12", INK, w=2)
CELLS_V = rect(14.5, 3.5, 6, 17, 1.5) + path("M14.5 9.2h6M14.5 14.8h6", w=1.1)
ic("col_stat", SIGMA_C + CELLS_V + rect(14.5, 3.5, 6, 5.7, 1.5, B, B, 'fill-opacity="0.35" stroke-width="0"'))
ic("stat_rows", path("M16 3.5H8.5l4 5.2-4 5.3H16", INK, w=2) + rect(3.5, 16.5, 17, 4.5, 1.5)
   + path("M9.2 16.5v4.5M14.8 16.5v4.5", w=1.1) + rect(3.5, 16.5, 5.7, 4.5, 1.5, B, B, 'fill-opacity="0.35" stroke-width="0"'))
ic("randomNumbers", rect(4, 4, 16, 16, 3.5) + dot(8.7, 8.7, B, 1.5) + dot(15.3, 8.7, B, 1.5) + dot(12, 12, B, 1.5) + dot(8.7, 15.3, B, 1.5) + dot(15.3, 15.3, B, 1.5))
ic("prev", path("M14.5 5.5L8 12l6.5 6.5"))
ic("next", path("M9.5 5.5L16 12l-6.5 6.5"))
ic("layer_enabled", rect(3.5, 3.5, 17, 17, 2) + path("M8 12.3l2.8 2.8L16.5 9", G))
ic("layer_disabled graph_disabled", rect(3.5, 3.5, 17, 17, 2, INK, "none", 'stroke-dasharray="2.6 2.2" opacity="0.6"') + path("M8.5 8.5l7 7M15.5 8.5l-7 7", R))
ic("vizor", rect(3.5, 5.5, 17, 13, 2) + circ(12, 12, 3.5, B))
# ---- 2D plots ------------------------------------------------------------------------------
ic("lPlot", AX + path("M6.5 16.5l4-6 3.5 3L19.5 6", B))
ic("pPlot scatter", AX + dot(7.5, 15.5) + dot(10.5, 10.5) + dot(14, 13.5) + dot(17.5, 7.5) + dot(12, 7))
ic("lpPlot lineSymbol", AX + path("M7 16l3.6-5.5 3.4 3L18.5 7", B) + dot(7, 16) + dot(10.6, 10.5) + dot(14, 13.5) + dot(18.5, 7))
ic("spline", AX + path("M5.5 17c3 0 4-9 7-9s3 8 7 8", B))
ic("vert_steps", AX + path("M6 17v-5h4V8h4V12h4V6", B))
ic("hor_steps", AX + path("M6 16h4V11h4v4h4V7", B))
ic("dropLines", AX + path("M8 20v-6M12 20V9M16 20v-8M20 20V6.5", B, w=1.2) + dot(8, 14) + dot(12, 9) + dot(16, 12) + dot(20, 6.5))
ic("area", AX + path("M5 17l4-6 3.5 3 5-7 3 3V20H5z", B, B, 'fill-opacity="0.3"'))
ic("bars vertBars plot_bars", AX + rect(6.5, 12, 3, 8, 0.5, B, B, 'fill-opacity="0.5"') + rect(11, 7, 3, 13, 0.5, B, B, 'fill-opacity="0.5"') + rect(15.5, 14, 3, 6, 0.5, B, B, 'fill-opacity="0.5"'))
ic("hBars", AX + rect(4.5, 6, 8, 3, 0.5, B, B, 'fill-opacity="0.5"') + rect(4.5, 10.8, 13, 3, 0.5, B, B, 'fill-opacity="0.5"') + rect(4.5, 15.6, 5.5, 3, 0.5, B, B, 'fill-opacity="0.5"'))
ic("histogram", AX + rect(5.5, 14, 3.5, 6, 0, B, B, 'fill-opacity="0.5"') + rect(9, 8, 3.5, 12, 0, B, B, 'fill-opacity="0.5"') + rect(12.5, 5, 3.5, 15, 0, B, B, 'fill-opacity="0.5"') + rect(16, 12, 3.5, 8, 0, B, B, 'fill-opacity="0.5"'))
ic("stacked_hist", AX + rect(6.5, 8, 4.5, 12, 0, B, B, 'fill-opacity="0.45"') + rect(6.5, 14, 4.5, 6, 0, R, R, 'fill-opacity="0.45"') + rect(12, 5, 4.5, 15, 0, B, B, 'fill-opacity="0.45"') + rect(12, 12, 4.5, 8, 0, R, R, 'fill-opacity="0.45"'))
ic("boxPlot box", AX + rect(9, 8, 6.5, 7, 0.8, B, B, 'fill-opacity="0.3"') + path("M12.2 4.5V8M12.2 15v4M9.8 11.5h4.8M10.5 4.5h3.4M10.5 19h3.4"))
ic("pie", circ(12, 12, 8.5) + path("M12 12V3.5M12 12l7.3 4.2", INK) + path("M12 12V3.5a8.5 8.5 0 0 1 7.3 12.7z", R, R, 'fill-opacity="0.4"'))
ic("vectXYXY", AX + path("M7 17l5-7M11.5 18l3.5-8M15 17l4-4", B) + path("M12 10l-.5 2M12 10l-2 .2", B) + path("M15 10l-.2 2M15 10l-2 .6", B) + path("M19 13l-1.8.2M19 13l-.6 1.8", B))
ic("vectXYAM", AX + path("M7 17l4-6M12 18l3-5M16 17l3.5-3", B) + path("M11 11l-.3 1.8M11 11l-1.8.5", B) + path("M15 13l-.2 1.7M15 13l-1.7.6", B))
ic("trajectory", AX + path("M6 17c1-6 4-3 6-6s2-5 7-6", B) + path("M19 5l-2.7.2M19 5l-.8 2.5", B))
ic("ribbon", AX + path("M5 15c3-6 6-1 9-5s3-3 6-5v4c-3 2-3 1-6 5s-6-1-9 5z", B, B, 'fill-opacity="0.3"'))
ic("stacked", rect(3.5, 3.5, 17, 6.5, 1.5) + rect(3.5, 14, 17, 6.5, 1.5) + path("M6 7.2l3-1.5 3 1.2 4-1.8", B) + path("M6 17.2l3 1 3-2 4 1.6", R))
ic("yerror", AX + dot(9, 12) + dot(15, 9) + path("M9 8.5v7M7.5 8.5h3M7.5 15.5h3M15 5v8M13.5 5h3M13.5 13h3", R, w=1.3))
ic("pixelProfile", rect(3.5, 3.5, 17, 11, 1.5) + path("M3.5 9l17 0", R, w=1.2) + path("M4 20c2 0 2-3.5 4-3.5s2 3.5 4 3.5 2-3.5 4-3.5 2 3.5 4 3.5", B))
ic("arrangeLayers", rect(3.5, 3.5, 7.5, 7.5, 1.2) + rect(13, 3.5, 7.5, 7.5, 1.2) + rect(3.5, 13, 7.5, 7.5, 1.2) + rect(13, 13, 7.5, 7.5, 1.2))
ic("auto_layout", rect(3.5, 3.5, 17, 17, 2) + path("M12 3.5v17M3.5 12h17", B))
ic("panel_4", rect(3.5, 3.5, 17, 17, 2) + path("M12 3.5v17M3.5 12h17", B) + path("M6 9l2-2 2 1.5", R, w=1.2) + path("M14.5 9l2-2 2 1.5", R, w=1.2) + path("M6 17.5l2-2 2 1.5", R, w=1.2) + path("M14.5 17.5l2-2 2 1.5", R, w=1.2))
ic("panel_h2", rect(3.5, 3.5, 17, 17, 2) + path("M3.5 12h17", B) + path("M6 9.5l3-3 3 2 4-3", R, w=1.2) + path("M6 18l3-3 3 2 4-3", R, w=1.2))
ic("panel_v2", rect(3.5, 3.5, 17, 17, 2) + path("M12 3.5v17", B) + path("M5.5 16l2-4 2 2", R, w=1.2) + path("M14.5 16l2-4 2 2", R, w=1.2))
# ---- 3D ------------------------------------------------------------------------------------
CUBE = path("M12 3l8 4.2v9.6L12 21l-8-4.2V7.2z") + path("M4 7.2l8 4.2 8-4.2M12 11.4V21", w=1.2)


def cube(face=None, c=B):
    f = {"left": "M4 7.2l8 4.2V21l-8-4.2z", "right": "M20 7.2l-8 4.2V21l8-4.2z", "top": "M12 3l8 4.2-8 4.2-8-4.2z",
         "back": "M12 3L4 7.2 12 11.4 20 7.2z", "front": "M4 7.2l8 4.2V21l-8-4.2z"}
    return CUBE + (path(f[face], c, c, 'fill-opacity="0.35" stroke-width="0"') if face else "")


ic("3dplots", cube())
ic("floor floorGrid", cube("top"))
ic("ceilGrid", cube("back", G))
ic("leftGrid", cube("left"))
ic("rightGrid", cube("right"))
ic("backGrid", cube("back"))
ic("frontGrid", cube("front", R))
ic("no_floor", CUBE + path("M4 7.2l8 4.2 8-4.2", R))
ic("no_axes", path("M12 3l8 4.2v9.6L12 21l-8-4.2V7.2z", w=1.2, c=INK, extra='opacity="0.5"') + path("M6 6l12 12", R))
ic("free_axes", path("M5 19V6M5 19h13M5 19l5-4", INK) + path("M5 6l-1.5 2M5 6l1.5 2", INK))
ic("perspective", path("M4 8l9-3.5v15L4 16z") + path("M13 4.5l7 2.5v10l-7 2.5") + path("M4 8l9 2.5 7-3.5M4 16l9-1.5 7 3", w=1.1))
ic("reset_rotation", path("M5 12a7 7 0 1 1 2.3 5.2") + path("M5 6.5V12h5.5", B))
ic("left_scl", path("M5 4v16M5 7h3M5 12h2M5 17h3"))
ic("right_scl", path("M19 4v16M19 7h-3M19 12h-2M19 17h-3"))
ic("top_scl", path("M4 5h16M7 5v3M12 5v2M17 5v3"))
ic("bottom_scl", path("M4 19h16M7 19v-3M12 19v-2M17 19v-3"))
ic("grid_only", path("M3 15l9-4.5 9 4.5-9 4.5z") + path("M7.5 12.8l9 4.5M16.5 12.8l-9 4.5") + path("M12 3.5v7", B))
ic("grid_poly", path("M3 14l4-4 5 3 5-5 4 3v5l-9 4-9-4z", G, G, 'fill-opacity="0.3"') + path("M7 10v7M12 13v8M17 8v10", G, w=1))
ic("lineMesh", path("M3 15l9-4.5 9 4.5-9 4.5z") + path("M3 15v-4l9-4.5 9 4.5v4M12 6.5v4M12 19.5v-9", w=1.3))
ic("no_grid", path("M3 14l4-4 5 3 5-5 4 3v5l-9 4-9-4z", B, B, 'fill-opacity="0.45"'))
ic("pointsMesh", dot(6, 15, B) + dot(12, 11, B) + dot(18, 15, B) + dot(12, 18.5, B) + dot(12, 5.5, B) + dot(6, 9, B) + dot(18, 9, B))
ic("cones", path("M6 19l3-12 3 12z", B, B, 'fill-opacity="0.35"') + path("M13 19l3-8 3 8z", R, R, 'fill-opacity="0.35"') + path("M4 19h16"))
ic("crosses", path("M7 5v6M4 8h6M16 11v6M13 14h6M16 3v3M14.5 4.5h3", B) + path("M7 14v5M4.5 16.5h5", R))
ic("color_map", rect(3.5, 3.5, 17, 17, 2) + path("M3.5 8.8h17M3.5 14.2h17M9.2 3.5v17M14.8 3.5v17", w=1) + rect(3.5, 3.5, 5.7, 5.3, 1.5, B, B, 'fill-opacity="0.6"') + rect(14.8, 3.5, 5.7, 5.3, 1.5, R, R, 'fill-opacity="0.6"') + rect(9.2, 8.8, 5.6, 5.4, 0, G, G, 'fill-opacity="0.6"') + rect(3.5, 14.2, 5.7, 6.3, 1.5, Y, Y, 'fill-opacity="0.6"'))
ic("gray_map", rect(3.5, 3.5, 17, 17, 2) + path("M3.5 8.8h17M3.5 14.2h17M9.2 3.5v17M14.8 3.5v17", w=1) + rect(3.5, 3.5, 5.7, 5.3, 1.5, INK, INK, 'fill-opacity="0.15"') + rect(9.2, 8.8, 5.6, 5.4, 0, INK, INK, 'fill-opacity="0.45"') + rect(14.8, 14.2, 5.7, 6.3, 1.5, INK, INK, 'fill-opacity="0.8"'))
ic("contour_map", rect(3.5, 3.5, 17, 17, 2) + path("M8 12c0-3 2-5 4.5-4.5S17 11 15.5 14 9 16.5 8 12z", B) + circ(12.2, 12, 1.3, B))
ic("isolines", path("M3.5 17c3-2 4-9 8.5-9s5 6 8.5 4", B) + path("M3.5 20c4-2 6-6 9-6s5 3 8 1", R) + path("M3.5 13c2-1 3-6 8-6.5s6 2 9 .5", G))
# ---- table / matrix commands ------------------------------------------------------------
GRID = rect(3.5, 4.5, 17, 15, 2) + path("M3.5 9.5h17M9.2 4.5v15M14.8 4.5v15M3.5 14.5h17", w=1.1)
COLH = rect(9.2, 4.5, 5.6, 15, 0, B, B, 'fill-opacity="0.35" stroke-width="0"')
ROWH = rect(3.5, 9.5, 17, 5, 0, B, B, 'fill-opacity="0.35" stroke-width="0"')
# a red plus beside a strip of cells (blue header cell), as the old icons
PLUS_L = path("M3.5 12h7M7 8.5v7", R, w=2.2)
ic("add_column add_columns", PLUS_L + rect(13.5, 3.5, 7, 17, 1.5) + path("M13.5 9.2h7M13.5 14.8h7", w=1.1)
   + rect(13.5, 3.5, 7, 5.7, 1.5, B, B, 'fill-opacity="0.35" stroke-width="0"'))
ic("insert_column", GRID + COLH + path("M12 1.8v5M9.5 4.3h5", G, w=1.8))
ic("remove_column", GRID + COLH + path("M9.5 4.3h5", R, w=1.8))
ic("clear_column", GRID + COLH + path("M10.8 10.5l2.4 3M13.2 10.5l-2.4 3", R, w=1.5))
ic("add_row add_rows", path("M12 3.5v7M8.5 7h7", R, w=2.2) + rect(3.5, 13.5, 17, 7, 1.5)
   + path("M9.2 13.5v7M14.8 13.5v7", w=1.1) + rect(3.5, 13.5, 5.7, 7, 1.5, B, B, 'fill-opacity="0.35" stroke-width="0"'))
ic("insert_row", GRID + ROWH + path("M1.8 12h5M4.3 9.5v5", G, w=1.8))
ic("remove_row", GRID + ROWH + path("M1.8 12h5", R, w=1.8))
ic("clear_row", GRID + ROWH + path("M10.8 10.5l2.4 3M13.2 10.5l-2.4 3", R, w=1.5))
ic("clear_table", GRID + path("M8 8l8 8M16 8l-8 8", R, w=1.6))
ic("clear", rect(5, 6, 14, 12, 2, INK, "none", 'stroke-dasharray="2.4 2"') + path("M9.5 10l5 4M14.5 10l-5 4", R, w=1.5))
ic("select_all", GRID + rect(3.5, 4.5, 17, 15, 2, B, B, 'fill-opacity="0.22"'))
ic("go_to_cell", GRID + rect(9.2, 9.5, 5.6, 5, 0, B, B, 'fill-opacity="0.5" stroke-width="0"') + path("M17.5 17.5l3.5 3.5", INK) + circ(16, 16, 3.2, INK, "none"))
ic("sort", path("M7 19V5M3.8 8.2L7 5l3.2 3.2") + path("M17 5v14M13.8 15.8L17 19l3.2-3.2", B))
ic("normalize", AX + path("M6 17c2 0 2-9 4-9s2 9 4 9 2-6 4-6", B) + path("M4 5.5h16", R, w=1.1, extra='stroke-dasharray="2 2"'))
ic("recalculate", path("M20 11a8 8 0 0 0-14.5-4M4 13a8 8 0 0 0 14.5 4") + path("M5 3v4.5h4.5M19 21v-4.5h-4.5", B))
ic("table_options", GRID + circ(17.5, 17.5, 3.2, Y, "#fff", 'fill-opacity="0"'))
ic("table_header", rect(3.5, 4.5, 17, 15, 2) + rect(3.5, 4.5, 17, 5, 2, B, B, 'fill-opacity="0.45"') + path("M3.5 9.5h17M3.5 14.5h17M9.2 9.5v10M14.8 9.5v10", w=1.1))
ic("column_description", GRID + path("M5 7h2.8M10.7 7h2.8M16.3 7h2.4", INK, w=1.3) + path("M10 17.5h4", B))
ic("column_format_type", GRID + path("M4.8 7.2h4M10.5 6.2v2M17 7.2l1 .2M12.5 17l2.6-2.5 2.6 2.5", B, w=1.4))
ic("TeX", path("M3.5 6.5h9M8 6.5V19") + path("M13.5 19l6-8M19.5 19l-6-8", B))
ic("x_error", AX + dot(11, 13) + path("M6.5 13h9M6.5 11.3v3.4M15.5 11.3v3.4", R, w=1.4))
ic("y_error", AX + dot(12, 12) + path("M12 6.5v11M10.3 6.5h3.4M10.3 17.5h3.4", R, w=1.4))


def write_qrc():
    qrc = os.path.join(OUT, "..", "..", "svgicons.qrc")
    names = sorted(ICONS)
    with open(qrc, "w", encoding="utf-8", newline="\n") as f:
        f.write('<!DOCTYPE RCC><RCC version="1.0">\n<qresource prefix="/svg">\n')
        for n in names:
            f.write('\t<file alias="%s.svg">icons/svg/%s.svg</file>\n' % (n, n))
        f.write('</qresource>\n</RCC>\n')


def write():
    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        if f.endswith(".svg"):
            os.remove(os.path.join(OUT, f))
    for name, body in sorted(ICONS.items()):
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24" '
               'fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" '
               'stroke-linejoin="round">%s</svg>\n' % body)
        open(os.path.join(OUT, name + ".svg"), "w", encoding="utf-8").write(svg)
    write_qrc()
    print(len(ICONS), "icons ->", os.path.normpath(OUT))


if __name__ == "__main__":
    write()
