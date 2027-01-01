"""The same fit for many text files; one row of the result table for each file."""
import os

import numpy as np
from PyQt6 import QtCore, QtWidgets

import scidavisPluginMath as pm
import scidavisPluginUi as ui
import scidavisPlugins as sp

Qt = QtCore.Qt
T = sp.translator(__file__)


def run_batch(files, formula, start, xcol=1, ycol=2, ecol=0, keep_start=False, progress=None):
    """[(file, FitResult or None, error text)]; columns are 1-based, ecol 0 = no errors. The result of
    a file is the start for the next one unless keep_start."""
    out, now = [], dict(start)
    for i, f in enumerate(files):
        if progress and not progress(i):
            break
        try:
            a = pm.read_columns(f)
            need = max(xcol, ycol, ecol)
            if a.shape[1] < need:
                raise ValueError(T("the file has only %d column(s)") % a.shape[1])
            r = pm.fit_models(formula, [(a[:, xcol - 1], a[:, ycol - 1], a[:, ecol - 1] if ecol else None)],
                              [{"name": n, "value": v} for n, v in now.items()])
            good = r.converged and not r.singular
            out.append((f, r, "" if good else T("not reliable")))
            if good and not keep_start:
                now = dict(zip(r.names, r.values))
        except (ValueError, OSError, np.linalg.LinAlgError) as e:
            out.append((f, None, str(e)))
    return out


class BatchDialog(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(T("Batch fit of files"))
        self.resize(900, 560)
        self.files, self.results = [], []
        lay = QtWidgets.QHBoxLayout(self)
        left = QtWidgets.QVBoxLayout()
        lay.addLayout(left, 1)
        row = QtWidgets.QHBoxLayout()
        b_add = QtWidgets.QPushButton(T("&Add files..."))
        b_clear = QtWidgets.QPushButton(T("Clear"))
        row.addWidget(b_add)
        row.addWidget(b_clear)
        left.addLayout(row)
        form = QtWidgets.QFormLayout()
        left.addLayout(form)
        self.cols = []
        for label, v, lo in ((T("Column X"), 1, 1), (T("Column Y"), 2, 1),
                             (T("Column of errors (0 = none)"), 0, 0)):
            s = QtWidgets.QSpinBox()
            s.setRange(lo, 999)
            s.setValue(v)
            s.valueChanged.connect(self.draw)
            form.addRow(label, s)
            self.cols.append(s)
        self.formula = QtWidgets.QLineEdit("a + b*x")
        self.formula.setObjectName("formula")
        form.addRow("y(x) =", self.formula)
        self.params = QtWidgets.QTableWidget(0, 2)
        self.params.setObjectName("params")
        self.params.setHorizontalHeaderLabels([T("Parameter"), T("Start value")])
        self.params.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.ResizeMode.Stretch)
        left.addWidget(self.params, 1)
        self.keep = QtWidgets.QCheckBox(T("Start each file from these values"))
        self.keep.setToolTip(T("Off: the result of a file is the start for the next one"))
        left.addWidget(self.keep)
        self.b_run = QtWidgets.QPushButton(T("&Fit all files"))
        self.b_run.setObjectName("run")
        left.addWidget(self.b_run)

        right = QtWidgets.QVBoxLayout()
        lay.addLayout(right, 2)
        self.list = QtWidgets.QTableWidget(0, 3)
        self.list.setObjectName("files")
        self.list.setHorizontalHeaderLabels([T("File"), "R²", T("Result")])
        self.list.horizontalHeader().setSectionResizeMode(2, QtWidgets.QHeaderView.ResizeMode.Stretch)
        self.list.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.list.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        right.addWidget(self.list, 1)
        self.view = ui.PlotView()
        right.addWidget(self.view, 1)
        row = QtWidgets.QHBoxLayout()
        right.addLayout(row)
        self.msg = QtWidgets.QLabel()
        self.msg.setWordWrap(True)
        row.addWidget(self.msg, 1)
        self.b_out = QtWidgets.QPushButton(T("Parameters to a table"))
        self.b_out.setObjectName("output")
        self.b_out.setEnabled(False)
        b_close = QtWidgets.QPushButton(T("Close"))
        row.addWidget(self.b_out)
        row.addWidget(b_close)
        b_add.clicked.connect(self.add)
        b_clear.clicked.connect(lambda: self.set_files([]))
        b_close.clicked.connect(self.close)
        self.formula.textChanged.connect(self.fill)
        self.b_run.clicked.connect(self.run)
        self.b_out.clicked.connect(self.output)
        self.list.itemSelectionChanged.connect(self.draw)
        self.fill()
        self.set_files([])

    def add(self):
        files, _ = QtWidgets.QFileDialog.getOpenFileNames(self, self.windowTitle(), "", "*.txt *.dat *.csv *.tsv;;*")
        self.set_files(self.files + [f for f in files if f not in self.files])

    def set_files(self, files):
        self.files, self.results = list(files), []
        self.b_out.setEnabled(False)
        self.list.setRowCount(len(self.files))
        for i, f in enumerate(self.files):
            for c, s in enumerate((os.path.basename(f), "", "")):
                self.list.setItem(i, c, QtWidgets.QTableWidgetItem(s))
        if self.files:
            self.list.selectRow(0)
        self.b_run.setEnabled(bool(self.files))
        self.draw()

    def fill(self, *_):
        old = {self.params.item(r, 0).text(): self.params.item(r, 1).text() for r in range(self.params.rowCount())}
        try:
            names = [n for n in pm.Expression(self.formula.text()).names() if n != "x"]
        except ValueError as e:
            self.msg.setText(str(e))
            return
        self.msg.setText("")
        self.params.setRowCount(len(names))
        for r, n in enumerate(names):
            it = QtWidgets.QTableWidgetItem(n)
            it.setFlags(Qt.ItemFlag.ItemIsEnabled)
            self.params.setItem(r, 0, it)
            self.params.setItem(r, 1, QtWidgets.QTableWidgetItem(old.get(n, "1")))

    def run(self):
        try:
            start = {self.params.item(r, 0).text(): float(self.params.item(r, 1).text().replace(",", "."))
                     for r in range(self.params.rowCount())}
            pm.Expression(self.formula.text())
        except ValueError as e:
            self.msg.setText(str(e))
            return
        dlg = QtWidgets.QProgressDialog(self.windowTitle(), T("Stop"), 0, len(self.files), self)
        dlg.setWindowModality(Qt.WindowModality.WindowModal)
        dlg.setMinimumDuration(500)

        def progress(i):
            dlg.setValue(i)
            return not dlg.wasCanceled()
        self.results = run_batch(self.files, self.formula.text(), start, *[c.value() for c in self.cols],
                                 keep_start=self.keep.isChecked(), progress=progress)
        dlg.setValue(len(self.files))
        bad = 0
        for i, (_, r, err) in enumerate(self.results):
            text = err
            if r is not None:
                text = ", ".join("%s = %s" % (n, " ± ".join(t for t in pm.format_error(v, e) if t))
                                 for n, v, e in zip(r.names, r.values, r.errors)) + (" (%s)" % err if err else "")
            bad += bool(err)
            self.list.item(i, 1).setText("%.5f" % r.r2 if r is not None else "")
            self.list.item(i, 2).setText(text)
        self.msg.setText(T("Files: %d, with problems: %d") % (len(self.results), bad))
        self.b_out.setEnabled(any(r is not None for _, r, _ in self.results))
        self.draw()

    def draw(self, *_):
        i = self.list.currentRow()
        if not 0 <= i < len(self.files):
            self.view.set_panels([], T("Add text files with columns of numbers."))
            return
        try:
            a = pm.read_columns(self.files[i])
            x, y = a[:, self.cols[0].value() - 1], a[:, self.cols[1].value() - 1]
        except (ValueError, OSError, IndexError) as e:
            self.view.set_panels([], str(e))
            return
        s = [{"x": x, "y": y, "kind": "o"}]
        r = self.results[i][1] if i < len(self.results) else None
        if r is not None:
            xx = np.linspace(np.nanmin(x), np.nanmax(x), 500)
            s.append({"x": xx, "y": r.predict(0, xx), "kind": "-", "color": "#d62728"})
        self.view.set_series(s)

    def output(self):
        import __main__ as M
        names = next(r.names for _, r, _ in self.results if r is not None)
        t = M.newTable("BatchFit", 4 + 2 * len(names), len(self.results))
        t.setNames(["file", "n"] + [q for n in names for q in (n, "d" + n)] + ["chi2dof", "R2"])
        t.column(0).setColumnMode("Text")
        for i, (f, r, _) in enumerate(self.results):
            t.column(0).setTextAt(i, os.path.basename(f))
            t.column(1).setValueAt(i, i + 1)
            if r is None:
                continue
            row = [q for v, e in zip(r.values, r.errors) for q in (v, e)] + [r.chi2 / r.dof if r.dof else np.nan, r.r2]
            for c, v in enumerate(row):
                if np.isfinite(v):
                    t.column(c + 2).setValueAt(i, float(v))
        for k in range(len(names)):
            t.column(3 + 2 * k).setPlotDesignation("yErr")
        t.column(0).setPlotDesignation("noDesignation")
        t.column(1).setPlotDesignation("X")
        self.msg.setText(T("The table %s is created.") % t.name())


def show():
    return ui.show_once("batchfit", lambda: BatchDialog(sp.main_window()))
