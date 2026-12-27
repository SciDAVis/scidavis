"""Peak fitting: click on the plot to add a peak, right click to remove the nearest one."""
import numpy as np
from PyQt6 import QtCore, QtWidgets

import scidavisPluginMath as pm
import scidavisPluginUi as ui
import scidavisPlugins as sp

T = sp.translator(__file__)


class PeakDialog(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(T("Peak fitting"))
        self.resize(960, 600)
        self.peaks, self.result = [], None
        lay = QtWidgets.QHBoxLayout(self)
        left = QtWidgets.QVBoxLayout()
        lay.addLayout(left)
        form = QtWidgets.QFormLayout()
        left.addLayout(form)
        self.pick = ui.ColumnPicker(form, [("x", "X", 0), ("y", "Y", 1), ("err", T("Errors of Y"), None)], self)
        self.kind = QtWidgets.QComboBox()
        self.kind.setObjectName("kind")
        for k, n in (("gauss", T("Gauss")), ("lorentz", T("Lorentz")),
                     ("voigt", T("Pseudo-Voigt"))):
            self.kind.addItem(n, k)
        form.addRow(T("Shape"), self.kind)
        self.base = QtWidgets.QComboBox()
        self.base.setObjectName("baseline")
        for v, n in ((-1, T("none")), (0, T("constant")),
                     (1, T("line")), (2, T("parabola"))):
            self.base.addItem(n, v)
        self.base.setCurrentIndex(2)
        form.addRow(T("Baseline"), self.base)
        self.sens = QtWidgets.QSlider(QtCore.Qt.Orientation.Horizontal)
        self.sens.setRange(1, 60)
        self.sens.setValue(10)
        form.addRow(T("Smallest peak, % of range"), self.sens)
        hint = QtWidgets.QLabel(T("Click on the plot to add a peak, right click to remove one."))
        hint.setWordWrap(True)
        left.addWidget(hint)
        row = QtWidgets.QHBoxLayout()
        left.addLayout(row)
        self.b_find = QtWidgets.QPushButton(T("&Find peaks"))
        self.b_find.setObjectName("find")
        self.b_fit = QtWidgets.QPushButton(T("Fi&t"))
        self.b_fit.setObjectName("fit")
        row.addWidget(self.b_find)
        row.addWidget(self.b_fit)
        self.table = QtWidgets.QTableWidget(0, 4)
        self.table.setObjectName("peaks")
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setHorizontalHeaderLabels([T("Center"), T("Height"),
                                              "FWHM", T("Area")])
        self.table.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.ResizeMode.Stretch)
        left.addWidget(self.table, 1)
        self.msg = QtWidgets.QLabel()
        self.msg.setWordWrap(True)
        left.addWidget(self.msg)
        row = QtWidgets.QHBoxLayout()
        left.addLayout(row)
        self.b_out = QtWidgets.QPushButton(T("Results to tables and graph"))
        self.b_out.setObjectName("output")
        b_close = QtWidgets.QPushButton(T("Close"))
        row.addWidget(self.b_out)
        row.addWidget(b_close)
        self.view = ui.PlotView()
        lay.addWidget(self.view, 2)
        self.pick.changed.connect(self.reset)
        self.kind.currentIndexChanged.connect(self.stale)
        self.base.currentIndexChanged.connect(self.stale)
        self.b_find.clicked.connect(self.find)
        self.b_fit.clicked.connect(self.fit)
        self.b_out.clicked.connect(self.output)
        b_close.clicked.connect(self.close)
        self.view.clicked.connect(self.clicked)
        self.reset()

    def data(self):
        x, y, e = (self.pick.values(k) for k in ("x", "y", "err"))
        if x is None or y is None:
            return None
        m = np.isfinite(x) & np.isfinite(y)
        if e is not None:
            m &= np.isfinite(e) & (e > 0)
        if m.sum() < 5:
            return None
        o = np.argsort(x[m], kind="stable")
        return x[m][o], y[m][o], e[m][o] if e is not None else None

    def reset(self, *_):
        self.peaks, self.result = [], None
        self.msg.setText("")
        self.draw()

    def stale(self, *_):
        self.result = None
        self.draw()

    def find(self):
        d = self.data()
        if d is None:
            return
        self.peaks = pm.find_peaks(d[0], d[1], self.sens.value() / 100)
        self.msg.setText(T("Peaks found: %d") % len(self.peaks))
        self.stale()

    def clicked(self, x, y, button):
        d = self.data()
        if d is None:
            return
        if button == 1:
            self.peaks.append(pm.guess_peak(d[0], d[1], x))
        elif self.peaks:
            self.peaks.pop(int(np.argmin([abs(c - x) for _, c, _ in self.peaks])))
        self.peaks.sort(key=lambda p: p[1])
        self.stale()

    def fit(self):
        d = self.data()
        if d is None:
            return
        if not self.peaks:
            self.find()
        try:
            r = pm.fit_peaks(d[0], d[1], self.peaks, self.kind.currentData(), self.base.currentData(), d[2])
        except ValueError as e:
            self.msg.setText(str(e))
            return
        self.result = r
        self.peaks = [tuple(r.values[i * r.step:i * r.step + 3]) for i in range(r.n_peaks)]
        self.msg.setText("χ²/dof = %.4g   R² = %.5f" % (r.chi2 / r.dof if r.dof else float("nan"), r.r2) + (
            "" if r.converged and not r.singular else T("\nThe fit is not reliable: remove needless peaks.")))
        self.draw()

    def draw(self):
        d = self.data()
        r = self.result
        self.b_out.setEnabled(r is not None)
        self.b_fit.setEnabled(d is not None)
        self.b_find.setEnabled(d is not None)
        if d is None:
            self.view.set_panels([], T("Choose columns with at least 5 points."))
            self.table.setRowCount(0)
            return
        x, y, e = d
        s = [{"x": x, "y": y, "kind": "o", "err": e}]
        panels = [{"series": s, "weight": 3}]
        if r is None:
            if self.peaks:
                s.append({"x": np.array([p[1] for p in self.peaks]), "y": [], "kind": "v", "color": "#d62728"})
        else:
            xx = np.linspace(x[0], x[-1], 1500)
            b = r.baseline(xx)
            for i in range(r.n_peaks):
                s.append({"x": xx, "y": r.component(i, xx) + b, "kind": "-"})
            s.append({"x": xx, "y": r.predict(0, xx), "kind": "-", "color": "#d62728", "label": T("sum")})
            panels.append({"series": [{"x": x, "y": r.residuals[0], "kind": "o", "err": e}], "weight": 1,
                           "label": T("residuals")})
        self.view.set_panels(panels)
        self.table.setRowCount(len(self.peaks))
        for i, (h, c, w) in enumerate(self.peaks):
            if r is None:
                cells = ["%.5g" % c, "%.4g" % h, "%.4g" % w, ""]
            else:
                j = i * r.step
                pm1 = lambda v, er: " ± ".join(t for t in pm.format_error(v, er) if t)
                cells = [pm1(r.values[j + k], r.errors[j + k]) for k in (1, 0, 2)] + [pm1(*r.area(i))]
            for k, text in enumerate(cells):
                self.table.setItem(i, k, QtWidgets.QTableWidgetItem(text))

    def output(self):
        import __main__ as M
        r, (x, y, e) = self.result, self.data()
        n = r.n_peaks
        t = M.newTable("Peaks", 9, n)
        t.setNames(["peak", "center", "dcenter", "height", "dheight", "fwhm", "dfwhm", "area", "darea"])
        rows = []
        for i in range(n):
            j = i * r.step
            rows.append([i + 1] + [f(v) for k in (1, 0, 2) for f, v in ((lambda q: r.values[q], j + k), (lambda q: r.errors[q], j + k))]
                        + list(r.area(i)))
        t.setArray(np.array(rows, float))
        c = M.newTable("PeakCurves", n + 4, len(x))
        c.setNames(["x", "data", "fit", "baseline"] + ["peak%d" % (i + 1) for i in range(n)])
        b = r.baseline(x)
        c.setArray(np.column_stack([x, y, r.predict(0, x), b] + [r.component(i, x) + b for i in range(n)]))
        g = M.plot(c, tuple(c.names()[2:]), 0)
        layer = g.activeLayer()
        layer.insertCurve(c, c.names()[1], 2)
        layer.setXTitle(self.pick.name("x"))
        layer.setYTitle(self.pick.name("y"))
        self.msg.setText(T("Tables %s and %s and a graph are created.") % (t.name(), c.name()))


def show():
    return ui.show_once("peaks", lambda: PeakDialog(sp.main_window()))
