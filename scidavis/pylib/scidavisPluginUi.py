"""Widgets shared by the data tools and the plugins of SciDAVis (PyQt6 only, no matplotlib).

PlotView     a small plot: points with error bars, lines, bands, vertical marks, several panels
ColumnPicker table + column combo boxes that follow the project
"""
import math

import numpy as np
from PyQt6 import QtCore, QtGui, QtWidgets

import scidavisPlugins as sp

T, N = sp.translator(), sp.mark

Qt = QtCore.Qt
COLORS = ["#1f77b4", "#d62728", "#2ca02c", "#ff7f0e", "#9467bd", "#17becf", "#8c564b", "#e377c2"]


def nice_ticks(lo, hi, n=6):
    """Round tick values that cover lo..hi."""
    if not (math.isfinite(lo) and math.isfinite(hi)) or hi <= lo:
        return []
    raw = (hi - lo) / max(1, n)
    p = 10.0 ** math.floor(math.log10(raw))
    step = min((m * p for m in (1, 2, 2.5, 5, 10)), key=lambda s: abs(s - raw))
    k = math.ceil(lo / step - 1e-9)
    out = []
    while k * step <= hi + 1e-9 * step:
        out.append(k * step)
        k += 1
    return out


class PlotView(QtWidgets.QWidget):
    """A plot for dialogs. panels = [{"series": [...], "weight": 3, "label": "y"}, ...] share the x axis.
    A series is a dict: x, y, kind "o" (points), "-" (line), "band" (y, y2) or "v" (vertical marks at x);
    optional color, label, err. Signals: clicked(x, y, button) in data coordinates."""

    clicked = QtCore.pyqtSignal(float, float, int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(320, 220)
        self.panels = []
        self.text = ""
        self._map = None
        self.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Expanding)

    def set_panels(self, panels, text=""):
        self.panels = panels
        self.text = text
        self.update()

    def set_series(self, series, text=""):
        self.set_panels([{"series": series}] if series else [], text)

    @staticmethod
    def _range(values):
        v = np.concatenate([np.asarray(a, float).ravel() for a in values]) if values else np.array([])
        v = v[np.isfinite(v)]
        if not v.size:
            return 0.0, 1.0
        lo, hi = float(v.min()), float(v.max())
        if hi <= lo:
            d = abs(lo) * 0.05 or 0.5
            return lo - d, hi + d
        d = 0.05 * (hi - lo)
        return lo - d, hi + d

    def paintEvent(self, ev):
        p = QtGui.QPainter(self)
        self.render_to(p, self.width(), self.height())
        p.end()

    def render_to(self, p, w, h):
        pal = self.palette()
        bg, fg = pal.base().color(), pal.text().color()
        p.fillRect(0, 0, w, h, bg)
        p.setPen(fg)
        if not self.panels:
            p.drawText(QtCore.QRectF(8, 8, w - 16, h - 16),
                       int(Qt.AlignmentFlag.AlignCenter) | int(Qt.TextFlag.TextWordWrap), self.text)
            return
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        fm = p.fontMetrics()
        xs = [s["x"] for pn in self.panels for s in pn["series"] if len(s["x"])]
        x0, x1 = self._range(xs)
        left, right, top, bottom = 8 + fm.horizontalAdvance("-0.0000e+00"), 10, 8, fm.height() + 8
        total = sum(pn.get("weight", 1) for pn in self.panels)
        gap = 8
        avail = h - top - bottom - gap * (len(self.panels) - 1)
        y = top
        self._map = []
        for i, pn in enumerate(self.panels):
            ph = avail * pn.get("weight", 1) / total
            r = QtCore.QRectF(left, y, max(10, w - left - right), max(10, ph))
            self._panel(p, pn, r, x0, x1, fg, bg, i == len(self.panels) - 1)
            y += ph + gap

    def _panel(self, p, pn, r, x0, x1, fg, bg, last):
        ys = []
        for s in pn["series"]:
            if s["kind"] == "v" or not len(s["x"]):
                continue
            yv = np.asarray(s["y"], float)
            ys.append(yv)
            if s.get("y2") is not None:
                ys.append(s["y2"])
            if s.get("err") is not None:
                e = np.nan_to_num(np.asarray(s["err"], float))
                ys += [yv - e, yv + e]
        y0, y1 = self._range(ys)
        self._map.append((r, x0, x1, y0, y1))
        fx = lambda v: r.left() + (np.asarray(v, float) - x0) / (x1 - x0) * r.width()
        fy = lambda v: r.bottom() - (np.asarray(v, float) - y0) / (y1 - y0) * r.height()
        faint = QtGui.QColor(fg)
        faint.setAlpha(40)
        fm = p.fontMetrics()
        for t in nice_ticks(x0, x1):
            X = float(fx(t))
            p.setPen(faint)
            p.drawLine(QtCore.QPointF(X, r.top()), QtCore.QPointF(X, r.bottom()))
            if last:
                p.setPen(fg)
                s = "%.5g" % t
                p.drawText(QtCore.QPointF(X - fm.horizontalAdvance(s) / 2, r.bottom() + fm.ascent() + 3), s)
        for t in nice_ticks(y0, y1, max(2, int(r.height() / 45))):
            Y = float(fy(t))
            p.setPen(faint)
            p.drawLine(QtCore.QPointF(r.left(), Y), QtCore.QPointF(r.right(), Y))
            p.setPen(fg)
            s = "%.4g" % t
            p.drawText(QtCore.QPointF(r.left() - fm.horizontalAdvance(s) - 5, Y + fm.ascent() / 2 - 1), s)
        p.save()
        p.setClipRect(r)
        n_color = 0
        legend = []
        for s in pn["series"]:
            if s.get("color"):
                c = QtGui.QColor(s["color"])
            elif s["kind"] == "o":
                c = QtGui.QColor(fg)
                c.setAlpha(150)
            else:
                c = QtGui.QColor(COLORS[n_color % len(COLORS)])
                n_color += 1
            X = fx(s["x"])
            if s["kind"] == "v":
                p.setPen(QtGui.QPen(c, 1, Qt.PenStyle.DashLine))
                for a in X:
                    p.drawLine(QtCore.QPointF(float(a), r.top()), QtCore.QPointF(float(a), r.bottom()))
                continue
            Y = fy(s["y"])
            if s["kind"] == "band":
                Y2 = fy(s["y2"])
                ok = np.isfinite(X) & np.isfinite(Y) & np.isfinite(Y2)
                pts = [QtCore.QPointF(a, b) for a, b in zip(X[ok], Y[ok])]
                pts += [QtCore.QPointF(a, b) for a, b in zip(X[ok][::-1], Y2[ok][::-1])]
                c.setAlpha(50)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(c)
                p.drawPolygon(QtGui.QPolygonF(pts))
                p.setBrush(Qt.BrushStyle.NoBrush)
            elif s["kind"] == "o":
                step = max(1, len(X) // 20000)   # a screen has no more pixels than that
                p.setPen(QtGui.QPen(c, 1))
                if s.get("err") is not None:
                    e = np.asarray(s["err"], float)
                    lo, hi = fy(np.asarray(s["y"], float) - e), fy(np.asarray(s["y"], float) + e)
                    for a, b, d in zip(X[::step], lo[::step], hi[::step]):
                        if math.isfinite(a) and math.isfinite(b) and math.isfinite(d):
                            p.drawLine(QtCore.QPointF(a, b), QtCore.QPointF(a, d))
                p.setBrush(c)
                for a, b in zip(X[::step], Y[::step]):
                    if math.isfinite(a) and math.isfinite(b):
                        p.drawEllipse(QtCore.QPointF(a, b), 2.2, 2.2)
                p.setBrush(Qt.BrushStyle.NoBrush)
            else:
                p.setPen(QtGui.QPen(c, 1.6))
                path, pen_up = QtGui.QPainterPath(), True
                for a, b in zip(X, np.clip(Y, -1e6, 1e6)):
                    if not (math.isfinite(a) and math.isfinite(b)):
                        pen_up = True
                    elif pen_up:
                        path.moveTo(a, b)
                        pen_up = False
                    else:
                        path.lineTo(a, b)
                p.drawPath(path)
            if s.get("label"):
                legend.append((s["label"], c))
        p.restore()
        p.setPen(fg)
        p.drawRect(r)
        yy = r.top() + 4
        for label, c in legend[:10]:
            c = QtGui.QColor(c)
            c.setAlpha(255)
            tw = fm.horizontalAdvance(label)
            box = QtGui.QColor(bg)
            box.setAlpha(190)
            p.fillRect(QtCore.QRectF(r.right() - tw - 24, yy, tw + 22, fm.height()), box)
            p.setPen(QtGui.QPen(c, 3))
            p.drawLine(QtCore.QPointF(r.right() - tw - 20, yy + fm.height() / 2),
                       QtCore.QPointF(r.right() - tw - 8, yy + fm.height() / 2))
            p.setPen(fg)
            p.drawText(QtCore.QPointF(r.right() - tw - 4, yy + fm.ascent()), label)
            yy += fm.height()
        if pn.get("label"):
            p.drawText(QtCore.QPointF(r.left() + 5, r.top() + fm.ascent() + 2), pn["label"])

    def mousePressEvent(self, ev):
        pos = ev.position()
        for r, x0, x1, y0, y1 in self._map or []:
            if r.contains(pos):
                self.clicked.emit(x0 + (pos.x() - r.left()) / r.width() * (x1 - x0),
                                  y0 + (r.bottom() - pos.y()) / r.height() * (y1 - y0),
                                  2 if ev.button() == Qt.MouseButton.RightButton else 1)
                return

    def pixmap(self, size):
        """The plot as a picture (for a QLabel)."""
        dpr = self.devicePixelRatioF()
        pm = QtGui.QPixmap(max(1, int(size.width() * dpr)), max(1, int(size.height() * dpr)))
        pm.setDevicePixelRatio(dpr)
        p = QtGui.QPainter(pm)
        self.render_to(p, size.width(), size.height())
        p.end()
        return pm


NONE = N("(none)")


class ColumnPicker(QtCore.QObject):
    """Rows "Table" and one row for each role in a QFormLayout. roles = [(key, label, default 0-based
    column or None for an optional column)]. changed() is emitted after each choice."""

    changed = QtCore.pyqtSignal()

    def __init__(self, form, roles, parent=None):
        super().__init__(parent)
        self.roles = roles
        self.cb_table = QtWidgets.QComboBox()
        self.cb_table.setObjectName("table")
        form.addRow(T("Table"), self.cb_table)
        self.cb = {}
        for key, label, _ in roles:
            self.cb[key] = QtWidgets.QComboBox()
            self.cb[key].setObjectName(key)
            form.addRow(label, self.cb[key])
            self.cb[key].currentIndexChanged.connect(lambda *_: self.changed.emit())
        self.cb_table.currentIndexChanged.connect(self.fill)
        self.reload()

    def reload(self):
        cur = self.cb_table.currentText()
        self.cb_table.blockSignals(True)
        self.cb_table.clear()
        self.cb_table.addItems([t.name() for t in sp.tables()])
        i = self.cb_table.findText(cur or self._active())
        self.cb_table.setCurrentIndex(i if i >= 0 else (0 if self.cb_table.count() else -1))
        self.cb_table.blockSignals(False)
        self.fill()

    @staticmethod
    def _active():
        w = sp.main_window()
        area = w.findChild(QtWidgets.QMdiArea) if w is not None else None
        sub = area.currentSubWindow() if area is not None else None
        for t in sp.tables():
            if t is sub:
                return t.name()
        return ""

    def table(self):
        return sp.table(self.cb_table.currentText())

    def fill(self, *_):
        t = self.table()
        names = t.names() if t is not None else []
        for key, _, default in self.roles:
            cb = self.cb[key]
            cur = cb.currentText()
            cb.blockSignals(True)
            cb.clear()
            if default is None:
                cb.addItem(T(NONE), None)
            for n in names:
                cb.addItem(n, n)
            i = cb.findText(cur) if cur in names else (0 if default is None else min(default, len(names) - 1))
            cb.setCurrentIndex(i)
            cb.blockSignals(False)
        self.changed.emit()

    def name(self, key):
        return self.cb[key].currentData()

    def values(self, key):
        """The chosen column as a float array, None if nothing is chosen."""
        t, n = self.table(), self.name(key)
        return sp.column_values(t, n) if t is not None and n else None


_open = {}


def show_once(key, make):
    """Show the dialog 'key'; it is created with make() unless it is already open."""
    from PyQt6 import sip
    d = _open.get(key)
    if d is None or sip.isdeleted(d) or not d.isVisible():
        d = _open[key] = make()
    d.show()
    d.raise_()
    d.activateWindow()
    return d
