"""Error propagation: a new column from a formula, and its error."""
import numpy as np
from PyQt6 import QtCore, QtWidgets

import scidavisPluginMath as pm
import scidavisPluginUi as ui
import scidavisPlugins as sp

T = sp.translator(__file__)


class ErrorDialog(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(T("Error propagation"))
        self.resize(720, 480)
        lay = QtWidgets.QVBoxLayout(self)
        form = QtWidgets.QFormLayout()
        lay.addLayout(form)
        self.pick = ui.ColumnPicker(form, [], self)
        self.formula = QtWidgets.QLineEdit()
        self.formula.setObjectName("formula")
        self.formula.setPlaceholderText("U/I")
        form.addRow(T("Formula"), self.formula)
        hint = QtWidgets.QLabel(T("Use any names for the variables: U/I, m*g*sin(alpha), 4*pi^2*L/T^2. ln and log are natural, log10 is decimal."))
        hint.setWordWrap(True)
        lay.addWidget(hint)
        self.vars = QtWidgets.QTableWidget(0, 5)
        self.vars.setObjectName("variables")
        self.vars.setHorizontalHeaderLabels([
            T("Variable"), T("Value: column"),
            T("or a number"), T("Error: column"),
            T("or a number / %")])
        self.vars.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.ResizeMode.Stretch)
        self.vars.verticalHeader().hide()
        lay.addWidget(self.vars, 1)
        row = QtWidgets.QHBoxLayout()
        self.method = QtWidgets.QComboBox()
        self.method.setObjectName("method")
        self.method.addItem(T("Derivatives (small errors)"), "linear")
        self.method.addItem(T("Monte Carlo (large errors)"), "mc")
        self.name = QtWidgets.QLineEdit("f")
        self.name.setObjectName("result")
        row.addWidget(QtWidgets.QLabel(T("Method")))
        row.addWidget(self.method)
        row.addWidget(QtWidgets.QLabel(T("Name of the new column")))
        row.addWidget(self.name)
        lay.addLayout(row)
        self.info = QtWidgets.QLabel()
        self.info.setWordWrap(True)
        self.info.setTextInteractionFlags(QtCore.Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(self.info)
        box = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Close)
        self.go = box.addButton(T("Add columns"),
                                QtWidgets.QDialogButtonBox.ButtonRole.ActionRole)
        self.go.setObjectName("apply")
        lay.addWidget(box)
        box.rejected.connect(self.close)
        self.go.clicked.connect(self.apply)
        self.formula.textChanged.connect(self.fill)
        self.pick.changed.connect(self.fill)
        self.method.currentIndexChanged.connect(self.preview)
        self.fill()

    def fill(self, *_):
        """One row for each variable; the choices of the variables that stay are kept."""
        old = {self.vars.item(r, 0).text(): self.row(r) for r in range(self.vars.rowCount())}
        t = self.pick.table()
        cols = t.names() if t is not None else []
        try:
            names = pm.Expression(self.formula.text()).names()
        except ValueError as e:
            self.info.setText(str(e) if self.formula.text().strip() else "")
            self.go.setEnabled(False)
            return
        self.vars.setRowCount(0)
        self.vars.setRowCount(len(names))
        for r, n in enumerate(names):
            it = QtWidgets.QTableWidgetItem(n)
            it.setFlags(QtCore.Qt.ItemFlag.ItemIsEnabled)
            self.vars.setItem(r, 0, it)
            low = [c.lower() for c in cols]
            guess = n if n in cols else ""
            err = next((cols[low.index(e)] for e in ("d" + n.lower(), "err" + n.lower(), n.lower() + "err", n.lower() + "_err",
                                                     "sigma_" + n.lower(), "δ" + n.lower()) if e in low), "")
            was = old.get(n, (guess, "", err, ""))
            for c, choice, text in ((1, was[0], was[1]), (3, was[2], was[3])):
                cb = QtWidgets.QComboBox()
                cb.addItem("—", "")
                for name in cols:
                    cb.addItem(name, name)
                cb.setCurrentIndex(max(0, cb.findData(choice)))
                cb.currentIndexChanged.connect(self.preview)
                self.vars.setCellWidget(r, c, cb)
                ed = QtWidgets.QLineEdit(text)
                ed.textChanged.connect(self.preview)
                self.vars.setCellWidget(r, c + 1, ed)
        self.preview()

    def row(self, r):
        return (self.vars.cellWidget(r, 1).currentData(), self.vars.cellWidget(r, 2).text(),
                self.vars.cellWidget(r, 3).currentData(), self.vars.cellWidget(r, 4).text())

    def compute(self, limit=None):
        t = self.pick.table()
        if t is None:
            raise ValueError(T("There is no table."))
        ex = pm.Expression(self.formula.text())
        num = lambda s: float(s.strip().replace(",", "."))
        values, errors, units, any_col = {}, {}, {}, False
        for r in range(self.vars.rowCount()):
            n = self.vars.item(r, 0).text()
            col, val, ecol, eval_ = self.row(r)
            if col:
                values[n] = sp.column_values(t, col)[:limit]
                any_col = True
                u = pm.unit_from_comment(t.column(col).comment())
                if u is not None:
                    units[n] = pm.Unit.parse(u)
            elif val.strip():
                values[n] = num(val)
            else:
                raise ValueError(T("Choose a column or a number for %s.") % n)
            if ecol:
                errors[n] = sp.column_values(t, ecol)[:limit]
            elif eval_.strip():
                s = eval_.strip()
                errors[n] = np.abs(values[n]) * num(s[:-1]) / 100 if s.endswith("%") else num(s)
        if not any_col:
            values = {n: np.atleast_1d(v) for n, v in values.items()}
        f, s = pm.propagate(ex, values, errors, self.method.currentData())
        unit = None
        if units:     # a variable without a unit counts as a plain number
            unit = pm.formula_unit(ex, units)
        return np.atleast_1d(f), np.atleast_1d(s), unit

    def preview(self, *_):
        self.go.setEnabled(False)
        try:
            f, s, unit = self.compute(limit=3)
        except ValueError as e:
            self.info.setText(str(e))
            return
        ok = [i for i in range(len(f)) if np.isfinite(f[i])]
        txt = "; ".join(("%s ± %s" % pm.format_error(f[i], s[i])).replace(" ± ", " ± " if s[i] > 0 else "") for i in ok)
        self.info.setText((T("First rows: ") + txt if ok else
                           T("No complete rows.")) +
                          ("   [%s]" % unit if unit is not None else ""))
        self.go.setEnabled(True)

    def apply(self):
        QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.CursorShape.WaitCursor)
        try:
            f, s, unit = self.compute()
            t = self.pick.table()
            base = self.name.text().strip() or "f"
            a = sp.add_column(t, base, f)
            b = sp.add_column(t, "d" + a, s)
            t.column(b).setPlotDesignation("yErr")
            note = self.formula.text() + (" [%s]" % unit if unit is not None else "")
            t.column(a).setComment(note)
        except ValueError as e:
            self.info.setText(str(e))
            return
        finally:
            QtWidgets.QApplication.restoreOverrideCursor()
        self.info.setText(T("Columns %s and %s are added.") % (a, b))


def show():
    return ui.show_once("errprop", lambda: ErrorDialog(sp.main_window()))
