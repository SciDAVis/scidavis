"""Look of a journal figure for the active graph window, labels (a), (b), (c) of its panels."""
from PyQt6 import QtCore, QtGui, QtWidgets

import figstyles as fs
import scidavisPluginMath as pm
import scidavisPluginUi as ui
import scidavisPlugins as sp

T = sp.translator(__file__)
_labels = {}      # graph name -> its panel labels, so that a second run replaces them


def active_graph():
    w = sp.main_window()
    area = w.findChild(QtWidgets.QMdiArea) if w is not None else None
    sub = area.currentSubWindow() if area is not None else None
    return sub if type(sub).__name__ == "Graph" else None


def label_panels(graph, fmt="(%s)", family="Arial", size=12, upper=False, color=None):
    for m in _labels.pop(graph.name(), []):
        try:
            m.setText("")
        except RuntimeError:
            pass
    marks = []
    layers = graph.layers()
    for i, layer in enumerate(layers):
        m = layer.newLegend(fmt % chr((65 if upper else 97) + i % 26))
        m.setFrameStyle(0)
        m.setFont(QtGui.QFont(family, size, QtGui.QFont.Weight.Bold))
        m.setBackgroundColor(QtGui.QColor(0, 0, 0, 0))
        if color:
            m.setTextColor(QtGui.QColor(color))
        m.setOrigin(QtCore.QPoint(5, 5))
        if layer.legend() is not None:       # below the label, not under it
            h = QtGui.QFontMetrics(QtGui.QFont(family, size, QtGui.QFont.Weight.Bold)).height()
            layer.legend().setOrigin(QtCore.QPoint(10, 10 + 2 * h))
        layer.replot()
        marks.append(m)
    _labels[graph.name()] = marks
    return len(layers)


def axis_titles(graph):
    """Axis titles "column, unit" from the data; the unit is [in brackets] in the column comment.

    An axis with curves of different columns gets all their names, the unit only if it is the same for all."""
    done = 0
    for layer in graph.layers():
        xs, ys = {}, {}
        for curve in layer.curveNames():
            for t in sp.tables():
                col = next((c for c in t.names() if t.name() + "_" + c == curve), None)
                if col is None:
                    continue
                y = t.column(col)
                ys[col] = pm.unit_from_comment(y.comment())
                x = y.x()
                if x is not None:
                    xs[x.name()] = pm.unit_from_comment(x.comment())
                break
        for cols, put in ((xs, layer.setXTitle), (ys, layer.setYTitle)):
            if cols:
                units = set(cols.values())
                unit = units.pop() if len(units) == 1 else None
                put(", ".join(cols) + (", " + unit if unit else ""))
                done += 1
        layer.replot()
    return done


class ColorButton(QtWidgets.QPushButton):
    """A colour; an empty one means "leave as it is"."""
    changed = QtCore.pyqtSignal()

    def __init__(self, color=None, optional=True):
        super().__init__()
        self.optional = optional
        self.setAutoDefault(False)
        self.setFixedWidth(34 if not optional else 90)
        self.set(color)
        self.clicked.connect(self.choose)

    def set(self, color):
        self.color = color
        self.setText("" if color else T("as is"))
        icon = QtGui.QPixmap(18, 18)
        icon.fill(QtGui.QColor(color) if color else QtCore.Qt.GlobalColor.transparent)
        self.setIcon(QtGui.QIcon(icon))

    def choose(self):
        c = QtWidgets.QColorDialog.getColor(QtGui.QColor(self.color or "#ffffff"), self)
        if c.isValid():
            self.set(c.name())
            self.changed.emit()

    def contextMenuEvent(self, ev):
        if self.optional:
            self.set(None)
            self.changed.emit()


class Palette(QtWidgets.QWidget):
    """The colours of the curves: a click changes one, + and - change their number."""
    changed = QtCore.pyqtSignal()

    def __init__(self):
        super().__init__()
        self.lay = QtWidgets.QHBoxLayout(self)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setSpacing(2)
        self.buttons = []
        self.lay.addStretch()
        for text, fn in (("−", self.less), ("+", self.more)):
            b = QtWidgets.QToolButton()
            b.setText(text)
            b.clicked.connect(fn)
            self.lay.addWidget(b)

    def colors(self):
        return [b.color for b in self.buttons]

    def set(self, colors):
        for b in self.buttons:
            self.lay.removeWidget(b)
            b.hide()
            b.deleteLater()
        self.buttons = []
        for c in colors:
            self._add(c)

    def _add(self, c):
        b = ColorButton(c, optional=False)
        b.changed.connect(self.changed)
        self.lay.insertWidget(len(self.buttons), b)
        self.buttons.append(b)

    def more(self):
        if len(self.buttons) < 12:
            self._add(next((c for c in fs.OKABE + fs.MUTED if c not in self.colors()), "#808080"))
            self.changed.emit()

    def less(self):
        if len(self.buttons) > 1:
            self.set(self.colors()[:-1])
            self.changed.emit()


class StyleDialog(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(T("Figure style and panel labels"))
        self.filling = False
        lay = QtWidgets.QVBoxLayout(self)
        self.target = QtWidgets.QLabel()
        lay.addWidget(self.target)
        box = QtWidgets.QGroupBox(T("Style"))
        lay.addWidget(box)
        v = QtWidgets.QVBoxLayout(box)
        self.style_box = QtWidgets.QComboBox()
        self.style_box.setObjectName("style")
        self.style_box.currentIndexChanged.connect(self.show_style)
        v.addWidget(self.style_box)
        row = QtWidgets.QHBoxLayout()
        v.addLayout(row)
        for name, text, tip, fn in (
                ("saveStyle", T("&Save as..."),
                 T("Save the values below as your own style"), self.save_as),
                ("fromGraph", T("&From the graph"),
                 T("Take the values from the active graph"), lambda: self.do(self.from_graph)),
                ("deleteStyle", T("&Delete"), "", self.delete),
                ("importStyle", T("&Import..."), "", self.import_file),
                ("exportStyle", T("&Export..."), "", self.export_file)):
            b = QtWidgets.QPushButton(text)
            b.setObjectName(name)
            b.setToolTip(tip)
            b.setAutoDefault(False)
            b.clicked.connect(lambda *_, f=fn: f())
            row.addWidget(b)
            if name == "deleteStyle":
                self.b_delete = b

        grid = QtWidgets.QGridLayout()
        v.addLayout(grid)
        self.e = {}
        self.e["font"] = QtWidgets.QFontComboBox()
        self.e["font"].currentFontChanged.connect(self.edited)
        keep = T("as is")
        for k in ("title_size", "number_size", "line", "symbol", "axis_width", "frame"):
            default, lo, hi = fs.FIELDS[k]
            whole = k in ("symbol", "axis_width", "frame")
            w = QtWidgets.QSpinBox() if whole else QtWidgets.QDoubleSpinBox()
            if not whole:
                w.setDecimals(1)
                w.setSingleStep(.5)
            w.setRange(lo - 1 if default is None else lo, hi)
            if default is None:
                w.setSpecialValueText(keep)
            w.valueChanged.connect(self.edited)
            self.e[k] = w
        self.e["grid"] = QtWidgets.QComboBox()
        for text, val in ((keep, None), (T("none"), "none"), (T("major"), "major"),
                          (T("major and minor"), "both")):
            self.e["grid"].addItem(text, val)
        self.e["grid"].currentIndexChanged.connect(self.edited)
        self.e["lines"] = QtWidgets.QComboBox()
        for text, val in ((T("solid"), ["solid"]),
                          (T("different"), list(fs.LINES)), (keep, [])):
            self.e["lines"].addItem(text, val)
        self.e["lines"].currentIndexChanged.connect(self.edited)
        for k in ("text", "canvas", "background", "grid_color"):
            self.e[k] = ColorButton()
            self.e[k].setToolTip(T("Right click: leave as it is in the graph"))
            self.e[k].changed.connect(self.edited)
        self.e["colors"] = Palette()
        self.e["colors"].changed.connect(self.edited)
        labels = (("font", T("Font")), ("title_size", T("Titles, pt")),
                  ("number_size", T("Numbers, pt")),
                  ("line", T("Curve width")),
                  ("symbol", T("Symbol size")),
                  ("lines", T("Curve lines")),
                  ("axis_width", T("Axis width")), ("frame", T("Frame")),
                  ("grid", T("Grid")), ("grid_color", T("Grid colour")),
                  ("text", T("Axes and text")),
                  ("canvas", T("Inside the axes")),
                  ("background", T("Background")))
        for i, (k, text) in enumerate(labels):
            r, c = divmod(i, 2)
            grid.addWidget(QtWidgets.QLabel(text), r, 2 * c)
            grid.addWidget(self.e[k], r, 2 * c + 1)
            self.e[k].setObjectName("style_" + k)
        r = (len(labels) + 1) // 2
        grid.addWidget(QtWidgets.QLabel(T("Curve colours")), r, 0)
        grid.addWidget(self.e["colors"], r, 1, 1, 3)

        self.colors = QtWidgets.QCheckBox(T("Also change the colours and lines of the curves"))
        self.colors.setChecked(True)
        v.addWidget(self.colors)
        b = QtWidgets.QPushButton(T("&Apply the style"))
        b.setObjectName("applyStyle")
        b.clicked.connect(lambda: self.do(lambda g: fs.apply_style(g, self.style(), self.colors.isChecked())))
        v.addWidget(b)
        b = QtWidgets.QPushButton(T("Axis &titles with units"))
        b.setObjectName("axisTitles")
        b.setToolTip(T("Name of the column and its unit, written in brackets in the column comment: voltage [mV]"))
        b.clicked.connect(lambda: self.do(axis_titles))
        v.addWidget(b)
        self.msg = QtWidgets.QLabel()
        self.msg.setObjectName("message")
        self.msg.setWordWrap(True)
        v.addWidget(self.msg)
        box = QtWidgets.QGroupBox(T("Panels"))
        lay.addWidget(box)
        f = QtWidgets.QFormLayout(box)
        self.label = QtWidgets.QComboBox()
        for text, val in (("(a), (b), (c)", ("(%s)", False)), ("a), b), c)", ("%s)", False)), ("a, b, c", ("%s", False)), ("A, B, C", ("%s", True))):
            self.label.addItem(text, val)
        f.addRow(T("Labels"), self.label)
        self.ncols = QtWidgets.QSpinBox()
        self.ncols.setRange(1, 8)
        self.ncols.setValue(2)
        f.addRow(T("Panels in a row"), self.ncols)
        row = QtWidgets.QHBoxLayout()
        b = QtWidgets.QPushButton(T("A&rrange"))
        b.setObjectName("arrange")
        b.clicked.connect(lambda: self.do(self.arrange))
        row.addWidget(b)
        b = QtWidgets.QPushButton(T("Add &labels"))
        b.setObjectName("labels")
        b.clicked.connect(lambda: self.do(self.add_labels))
        row.addWidget(b)
        f.addRow(row)
        close = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Close)
        close.rejected.connect(self.close)
        lay.addWidget(close)
        self.timer = QtCore.QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(500)
        self.refresh()
        self.fill_styles()

    def refresh(self):
        g = active_graph()
        self.target.setText(T("Graph: %s") % g.name() if g is not None else
                            T("Open the graph that you want to change."))
        return g

    def do(self, fn):
        g = self.refresh()
        if g is not None:
            fn(g)

    # ---- the style in the fields
    def fill_styles(self, select=None):
        """The ready styles, then the user's own; select: key of a ready one or ("own", name)."""
        self.own, bad = fs.own_styles()
        self.style_box.blockSignals(True)
        self.style_box.clear()
        for k, (names, _) in fs.READY.items():
            self.style_box.addItem(T(names), k)
        if self.own:
            self.style_box.insertSeparator(self.style_box.count())
        for name in sorted(self.own, key=str.lower):
            self.style_box.addItem("★ " + name, ("own", name))
        i = next((i for i in range(self.style_box.count()) if select is not None and self.style_box.itemData(i) == select), 0)
        self.style_box.setCurrentIndex(i)
        self.style_box.blockSignals(False)
        self.show_style()
        if bad:
            self.msg.setText(T("Not read: ") + "; ".join(bad))

    def own_name(self):
        d = self.style_box.currentData()
        return d[1] if isinstance(d, tuple) else None

    def show_style(self, *_):
        name = self.own_name()
        self.b_delete.setEnabled(name is not None)
        self.set_fields(self.own[name][1] if name is not None else fs.ready(self.style_box.currentData()))
        self.msg.setText("")

    def set_fields(self, s):
        self.filling = True
        self.base = s
        for k, w in self.e.items():
            v = s[k]
            if k == "font":
                w.setCurrentFont(QtGui.QFont(v))
            elif k in ("grid", "lines"):
                i = next((i for i in range(w.count()) if w.itemData(i) == v), -1)
                w.setCurrentIndex(i if i >= 0 else 1)       # own order of lines: "different"
            elif isinstance(w, QtWidgets.QAbstractSpinBox):
                v = w.minimum() if v is None else v
                w.setValue(round(v) if isinstance(w, QtWidgets.QSpinBox) else v)
            else:
                w.set(v)
        self.shown = self.read_fields()
        self.filling = False

    def read_fields(self):
        s = {}
        for k, w in self.e.items():
            if k == "font":
                s[k] = w.currentFont().family()
            elif k in ("grid", "lines"):
                s[k] = w.currentData()
            elif isinstance(w, QtWidgets.QAbstractSpinBox):
                s[k] = None if w.specialValueText() and w.value() == w.minimum() else w.value()
            elif k == "colors":
                s[k] = w.colors()
            else:
                s[k] = w.color
        return s

    def style(self):
        """The style of the fields; a field that was not touched keeps the exact value of the file
        (a font that is not installed here, an own order of the line styles)."""
        now = self.read_fields()
        changed = {k: v for k, v in now.items() if v != self.shown[k]}
        # these two have no field of their own and follow the ones that have
        if "title_size" in changed:
            changed["heading_size"] = None
        if "grid_color" in changed:
            changed["minor_color"] = None
        return fs.clean({**self.base, **changed})

    def edited(self, *_):
        if not self.filling:
            self.msg.setText(T("Changed. \"Save as\" keeps it as your own style."))

    def from_graph(self, g):
        if not hasattr(g.layers()[0] if g.numLayers() else None, "axisFont"):
            self.msg.setText(T("This needs a graph with a layer and a newer SciDAVis."))
            return
        self.set_fields(fs.style_of(g))
        self.edited()

    def guard(self, fn, *args):
        """fn(*args); an error of a file is shown in the dialog. Returns True if it worked."""
        try:
            fn(*args)
            return True
        except (OSError, ValueError) as e:
            self.msg.setText(T("Failed: ") + str(e))
            return False

    def store(self, name, style):
        name = " ".join(name.split())
        if self.guard(fs.save_own, name, style):
            self.fill_styles(("own", name))
            self.msg.setText(T("The style \"%s\" is saved.") % name)

    def may_replace(self, name):
        if " ".join(name.split()) not in self.own:
            return True
        return QtWidgets.QMessageBox.question(self, self.windowTitle(), T("Replace your style \"%s\"?") % name) == QtWidgets.QMessageBox.StandardButton.Yes

    def save_as(self):
        name, ok = QtWidgets.QInputDialog.getText(self, self.windowTitle(), T("Name of the style"),
                                                  text=self.own_name() or "")
        if ok and name.strip() and self.may_replace(name):
            self.store(name, self.style())

    def delete(self):
        name = self.own_name()
        if name is None or QtWidgets.QMessageBox.question(self, self.windowTitle(), T("Delete your style \"%s\"?") % name) != QtWidgets.QMessageBox.StandardButton.Yes:
            return
        if self.guard(fs.delete_own, name):
            self.fill_styles()

    FILTER = "SciDAVis style (*.json)"

    def import_file(self):
        path, _ = QtWidgets.QFileDialog.getOpenFileName(self, self.windowTitle(), "", self.FILTER)
        if path:
            self.import_path(path)

    def import_path(self, path):
        def go():
            name, style = fs.read_file(path)
            if self.may_replace(name):
                self.store(name, style)
        self.guard(go)

    def export_file(self):
        name = self.own_name() or self.style_box.currentText()
        path, _ = QtWidgets.QFileDialog.getSaveFileName(self, self.windowTitle(), name + ".json", self.FILTER)
        if path:
            self.guard(fs.write_file, path, name, self.style())

    def arrange(self, g):
        n = g.numLayers()
        c = min(self.ncols.value(), n)
        g.setCols(c)
        g.setRows((n + c - 1) // c)
        g.arrangeLayers(True)

    def add_labels(self, g):
        fmt, upper = self.label.currentData()
        s = self.style()
        label_panels(g, fmt, s["font"], round(s["title_size"]) + 2, upper, s["text"])


def show():
    return ui.show_once("figstyle", lambda: StyleDialog(sp.main_window()))
