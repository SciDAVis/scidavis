"""Data tools opened from the Analysis menu (written in Python with numpy / scipy / PyQt6):

  stats()      - statistical tests (t-tests, Mann-Whitney, Wilcoxon, ANOVA, Kruskal-Wallis, chi-square, Shapiro-Wilk)
  lowess()     - LOWESS smoothing (robust local linear regression) of a column
  baseline()   - baseline correction (asymmetric least squares, iterative polynomial, straight line)
  digitizer()  - read the data points of a graph from a picture

The numeric functions (lowess_fit, baseline_als, ...) can also be used from scripts and the IPython console:
    import scidavisTools as st;  y2 = st.lowess_fit(x, y, frac=0.3)
The texts follow Language= in scidavis.ini; the translations are in lang/*.json.
"""
import os
import __main__
import numpy as np
from PyQt6 import QtCore, QtGui, QtWidgets
import scidavisPlugins as sp

T = sp.translator(__file__)

# --------------------------------------------------------------------------------------------
# texts
# --------------------------------------------------------------------------------------------
TEXTS = {  # translations: lang/*.json
	"table": "Table",
	"x": "X column",
	"y": "Y column",
	"apply": "Apply",
	"close": "Close",
	"notab": "The project has no tables. Create a table with data first.",
	"nodata": "Not enough numbers in the chosen columns.",
	"preview": "Preview",
	"data": "data",
	# LOWESS
	"lowess_t": "LOWESS smoothing",
	"span": "Span (share of points)",
	"robust": "Robust iterations",
	"smoothed": "smoothed",
	"lowess_hint": "Local linear regression. A smaller span follows the data more closely; "
	                "robust iterations reduce the influence of outliers.",
	"added": "Columns added to the table: ",
	# baseline
	"base_t": "Baseline correction",
	"method": "Method",
	"m_als": "Asymmetric least squares",
	"m_poly": "Iterative polynomial",
	"m_line": "Straight line through the ends",
	"lam": "Smoothness 10^n, n =",
	"asym": "Asymmetry p",
	"iters": "Iterations",
	"deg": "Polynomial degree",
	"baseline": "baseline",
	"corrected": "corrected",
	"base_hint": "The baseline is fitted under the peaks. The program adds two columns: the baseline "
	              "and the data minus the baseline.",
	# statistics
	"stat_t": "Statistical tests",
	"test": "Test",
	"cols": "Columns (select with Ctrl / Shift)",
	"mu0": "Test value (mean)",
	"alt": "Alternative",
	"two": "two-sided",
	"less": "A is less than B",
	"greater": "A is greater than B",
	"alpha": "Significance level",
	"welch": "Unequal variances (Welch)",
	"run": "Run test",
	"tonote": "Save to a note",
	"t_t1": "One-sample t-test",
	"t_t2": "Two-sample t-test",
	"t_tp": "Paired t-test",
	"t_mw": "Mann-Whitney U test",
	"t_wx": "Wilcoxon signed-rank test (paired)",
	"t_an": "One-way ANOVA",
	"t_kw": "Kruskal-Wallis test",
	"t_sw": "Shapiro-Wilk normality test",
	"t_ci": "Chi-square test of independence",
	"t_cg": "Chi-square goodness of fit",
	"h_1": "Select one column.",
	"h_2": "Select two columns: the left one is A, the right one is B.",
	"h_n": "Select two or more columns; each column is one group.",
	"h_ci": "Select two or more columns of counts: rows are the categories, columns are the groups.",
	"h_cg": "Select the column of observed counts, and optionally the column of expected counts "
	         "(without it all categories are expected to be equally frequent).",
	"need": "Wrong number of columns selected.",
	"signif": "significant: p < %s, the null hypothesis is rejected",
	"nosignif": "not significant: p >= %s, no reason to reject the null hypothesis",
	"result": "Result",
	"stat": "statistic",
	"means": "mean",
	"sd": "std. dev.",
	"noscipy": "scipy is not installed.",
	# digitizer
	"dig_t": "Digitizer: data from a picture",
	"open": "Open image...",
	"paste": "Paste from clipboard",
	"images": "Images",
	"step1": "1. Mark two points on the X axis and two on the Y axis and type their values:",
	"setx1": "X1 point",
	"setx2": "X2 point",
	"sety1": "Y1 point",
	"sety2": "Y2 point",
	"logx": "log X",
	"logy": "log Y",
	"step2": "2. Mark the data points with the mouse, or trace a curve by its colour:",
	"m_cal": "set the chosen calibration point",
	"m_pt": "add data points",
	"m_col": "pick the curve colour",
	"tol": "Colour tolerance",
	"stepx": "Step, pixels",
	"trace": "Trace the curve",
	"undo": "Remove last",
	"clear": "Clear points",
	"send": "Send to a table",
	"plotit": "and plot",
	"needcal": "Set all four calibration points and their values first.",
	"nocolor": "Pick the curve colour first (mode: pick the curve colour, then click on the curve).",
	"noimg": "Open an image first.",
	"nopoints": "No points yet.",
	"found": "points found: ",
	"zoomhint": "Wheel: zoom. Middle button: move the image.",
}


def _is_alive(obj):
	if obj is None:
		return False
	try:
		from PyQt6 import sip
		return not sip.isdeleted(obj)
	except Exception:
		return True


def _t(key):
	return T(TEXTS[key])


# --------------------------------------------------------------------------------------------
# numeric functions (no GUI): can be used from scripts
# --------------------------------------------------------------------------------------------
def lowess_fit(x, y, frac=0.3, iters=2, max_anchors=1500):
	"""LOWESS: local linear regression with tricube weights and `iters` robust (bisquare) passes.

	frac is the share of the points in each local window. With more than max_anchors points the
	curve is computed at max_anchors evenly spread points and interpolated, which keeps long
	data sets fast. NaN values are skipped (the result is NaN there)."""
	x = np.asarray(x, dtype=float)
	y = np.asarray(y, dtype=float)
	out = np.full(len(x), np.nan)
	ok = np.isfinite(x) & np.isfinite(y)
	idx = np.nonzero(ok)[0]
	n = len(idx)
	if n < 3:
		return out
	order = np.argsort(x[idx], kind="stable")
	xs = x[idx][order]
	ys = y[idx][order]
	r = int(min(n, max(3, np.ceil(frac * n))))
	if n > max_anchors:
		anchors = np.unique(np.linspace(0, n - 1, max_anchors).round().astype(int))
	else:
		anchors = np.arange(n)
	robust = np.ones(n)
	fit_all = ys.copy()
	for k in range(int(iters) + 1):
		fa = np.empty(len(anchors))
		lo = 0
		for j, i in enumerate(anchors):
			xi = xs[i]
			while lo + r < n and xi - xs[lo] > xs[lo + r] - xi:
				lo += 1
			xw = xs[lo:lo + r]
			yw = ys[lo:lo + r]
			d = np.abs(xw - xi)
			h = d.max()
			w = np.ones(r) if h <= 0 else (1.0 - (d / h) ** 3) ** 3
			w = w * robust[lo:lo + r]
			sw = w.sum()
			if sw <= 0:
				fa[j] = ys[i]
				continue
			xm = (w * xw).sum() / sw
			ym = (w * yw).sum() / sw
			sxx = (w * (xw - xm) ** 2).sum()
			if sxx <= 1e-12 * max(1.0, abs(xm)) ** 2:
				fa[j] = ym
			else:
				fa[j] = ym + (w * (xw - xm) * (yw - ym)).sum() / sxx * (xi - xm)
		fit_all = fa if len(anchors) == n else np.interp(xs, xs[anchors], fa)
		if k < iters:
			e = ys - fit_all
			s = np.median(np.abs(e))
			if s <= 0:
				break
			u = e / (6.0 * s)
			robust = np.where(np.abs(u) < 1.0, (1.0 - u * u) ** 2, 0.0)
	res = np.empty(n)
	res[order] = fit_all
	out[idx] = res
	return out


def baseline_als(y, lam=1e5, p=0.01, niter=10):
	"""Baseline by asymmetric least squares: a smooth curve (stiffness lam) that stays below the
	peaks (points above it weigh p, points below it 1 - p). Assumes evenly spaced points."""
	from scipy import sparse
	from scipy.sparse.linalg import spsolve
	y = np.asarray(y, dtype=float)
	n = len(y)
	d = sparse.diags([1.0, -2.0, 1.0], [0, -1, -2], shape=(n, n - 2))
	dd = lam * d.dot(d.T)
	w = np.ones(n)
	z = y
	for _ in range(int(niter)):
		z = spsolve((sparse.spdiags(w, 0, n, n) + dd).tocsc(), w * y)
		w = p * (y > z) + (1.0 - p) * (y < z)
	return z


def baseline_poly(x, y, deg=3, niter=50):
	"""Baseline by an iterative polynomial: fit, clip the data to the fit from above, repeat."""
	x = np.asarray(x, dtype=float)
	y = np.asarray(y, dtype=float)
	xn = (x - x.mean()) / (x.std() or 1.0)
	z = y.copy()
	b = z
	for _ in range(int(niter)):
		b = np.polyval(np.polyfit(xn, z, int(deg)), xn)
		z = np.minimum(z, b)
	return b


def baseline_line(x, y):
	"""Straight line through the first and the last point."""
	x = np.asarray(x, dtype=float)
	y = np.asarray(y, dtype=float)
	if x[-1] == x[0]:
		return np.full(len(x), y[0])
	return y[0] + (y[-1] - y[0]) * (x - x[0]) / (x[-1] - x[0])


# --------------------------------------------------------------------------------------------
# helpers for the project
# --------------------------------------------------------------------------------------------
_open = {}   # open dialogs by name (so a second click raises the first one)


def _main_window():
	best = None
	for w in QtWidgets.QApplication.topLevelWidgets():
		if isinstance(w, QtWidgets.QMainWindow) and w.metaObject().className() == "ApplicationWindow" and w.isVisible():
			area = w.findChild(QtWidgets.QMdiArea)
			if area is not None and area.subWindowList():
				return w
			best = best or w
	return best


def _tables():
	try:
		return [w for w in __main__.app.windows() if type(w).__name__ == "Table"]
	except Exception:
		return []


def _col(table, j):
	"""Column j (0-based) of the table as a float array."""
	return table.col(j + 1)


def _add_column(table, name, values):
	"""Append a column with a name that is not used yet; returns the name."""
	names = table.names()
	base, k, final = name, 1, name
	while final in names:
		k += 1
		final = "%s_%d" % (base, k)
	n = table.numCols()
	table.setNumCols(n + 1)
	table.column(n).setName(final)
	table.setCol(n + 1, [float(v) for v in values])
	return final


def _message(parent, text):
	QtWidgets.QMessageBox.information(parent, "SciDAVis", text)


def _raise(name, make):
	"""Show the dialog `name`; create it with make() if it is not open."""
	d = _open.get(name)
	if d is not None:
		try:
			d.show()
			d.raise_()
			d.activateWindow()
			return d
		except RuntimeError:
			pass
	d = make()
	if d is None:
		return None
	_open[name] = d
	d.finished.connect(lambda *_: _open.pop(name, None))
	d.setAttribute(QtCore.Qt.WidgetAttribute.WA_DeleteOnClose)
	d.show()
	return d


def _plot_pixmap(series, size):
	"""Small picture for the previews: series = [(x, y, label, style)], style 'o' or '-'."""
	from scidavisPluginUi import PlotView
	view = PlotView()
	view.set_series([{"x": x, "y": y, "label": label, "kind": style} for x, y, label, style in series])
	return view.pixmap(size)


class _XYDialog(QtWidgets.QDialog):
	"""Base for the two curve tools: choose a table, X and Y; preview picture; apply."""

	title_key = ""
	hint_key = ""

	def __init__(self, parent):
		super().__init__(parent)
		self.setWindowTitle(_t(self.title_key))
		self.resize(760, 520)
		self.tables = _tables()
		self.timer = QtCore.QTimer(self)      # recompute a moment after the last change
		self.timer.setSingleShot(True)
		self.timer.setInterval(250)
		self.timer.timeout.connect(self.update_preview)
		lay = QtWidgets.QHBoxLayout(self)
		left = QtWidgets.QVBoxLayout()
		lay.addLayout(left, 0)
		form = QtWidgets.QFormLayout()
		left.addLayout(form)
		self.cb_table = QtWidgets.QComboBox()
		self.cb_table.addItems([t.name() for t in self.tables])
		self.cb_x = QtWidgets.QComboBox()
		self.cb_y = QtWidgets.QComboBox()
		form.addRow(_t("table"), self.cb_table)
		form.addRow(_t("x"), self.cb_x)
		form.addRow(_t("y"), self.cb_y)
		self.add_params(form)
		hint = QtWidgets.QLabel(_t(self.hint_key))
		hint.setWordWrap(True)
		hint.setMaximumWidth(280)
		left.addWidget(hint)
		left.addStretch(1)
		self.msg = QtWidgets.QLabel("")
		self.msg.setWordWrap(True)
		self.msg.setMaximumWidth(280)
		left.addWidget(self.msg)
		row = QtWidgets.QHBoxLayout()
		self.btn_apply = QtWidgets.QPushButton(_t("apply"))
		self.btn_close = QtWidgets.QPushButton(_t("close"))
		row.addWidget(self.btn_apply)
		row.addWidget(self.btn_close)
		left.addLayout(row)
		self.view = QtWidgets.QLabel()
		self.view.setMinimumSize(380, 300)
		self.view.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
		self.view.setFrameShape(QtWidgets.QFrame.Shape.StyledPanel)
		self.view.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Expanding)
		lay.addWidget(self.view, 1)
		self.cb_table.currentIndexChanged.connect(self.fill_columns)
		self.cb_x.currentIndexChanged.connect(self.schedule)
		self.cb_y.currentIndexChanged.connect(self.schedule)
		self.btn_close.clicked.connect(self.close)
		self.btn_apply.clicked.connect(self.apply)
		self.fill_columns()

	def add_params(self, form):
		pass

	def schedule(self, *_):
		self.timer.start()

	def table(self):
		i = self.cb_table.currentIndex()
		t = self.tables[i] if 0 <= i < len(self.tables) else None
		if t is not None and not _is_alive(t):
			self.tables = _tables()
			self.cb_table.blockSignals(True)
			self.cb_table.clear()
			self.cb_table.addItems([tb.name() for tb in self.tables])
			self.cb_table.blockSignals(False)
			return self.tables[0] if self.tables else None
		return t

	def fill_columns(self, *_):
		t = self.table()
		names = t.names() if t is not None else []
		for cb, default in ((self.cb_x, 0), (self.cb_y, 1)):
			cb.blockSignals(True)
			cb.clear()
			cb.addItems(names)
			cb.setCurrentIndex(min(default, max(0, len(names) - 1)))
			cb.blockSignals(False)
		self.schedule()

	def data(self):
		"""(x, y, mask of finite pairs, sorted by x) of the chosen columns, or None."""
		t = self.table()
		if t is None or self.cb_x.currentIndex() < 0 or self.cb_y.currentIndex() < 0:
			return None
		x = _col(t, self.cb_x.currentIndex())
		y = _col(t, self.cb_y.currentIndex())
		m = np.isfinite(x) & np.isfinite(y)
		if m.sum() < 5:
			return None
		return x, y, m

	def update_preview(self):
		self.msg.setText("")
		d = self.data()
		if d is None:
			self.view.setText(_t("nodata"))
			return
		try:
			series = self.make_series(*d)
			self.view.setPixmap(_plot_pixmap(series, self.view.size()))
		except Exception as e:
			self.view.setText(str(e))

	def resizeEvent(self, ev):
		super().resizeEvent(ev)
		self.schedule()

	def showEvent(self, ev):
		super().showEvent(ev)
		self.schedule()


class _LowessDialog(_XYDialog):
	title_key = "lowess_t"
	hint_key = "lowess_hint"

	def add_params(self, form):
		self.sp_span = QtWidgets.QDoubleSpinBox()
		self.sp_span.setRange(0.02, 1.0)
		self.sp_span.setSingleStep(0.05)
		self.sp_span.setDecimals(2)
		self.sp_span.setValue(0.3)
		self.sp_it = QtWidgets.QSpinBox()
		self.sp_it.setRange(0, 6)
		self.sp_it.setValue(2)
		form.addRow(_t("span"), self.sp_span)
		form.addRow(_t("robust"), self.sp_it)
		self.sp_span.valueChanged.connect(self.schedule)
		self.sp_it.valueChanged.connect(self.schedule)

	def compute(self, x, y):
		return lowess_fit(x, y, self.sp_span.value(), self.sp_it.value())

	def make_series(self, x, y, m):
		xs = x[m]
		o = np.argsort(xs)
		ys = self.compute(x, y)[m]
		return [(xs[o], y[m][o], _t("data"), "o"), (xs[o], ys[o], _t("smoothed"), "-")]

	def apply(self):
		d = self.data()
		if d is None:
			self.msg.setText(_t("nodata"))
			return
		x, y, m = d
		t = self.table()
		name = t.column(self.cb_y.currentIndex()).name() + "_lowess"
		new = _add_column(t, name, self.compute(x, y))
		self.msg.setText(_t("added") + new)


class _BaselineDialog(_XYDialog):
	title_key = "base_t"
	hint_key = "base_hint"

	def add_params(self, form):
		self.cb_method = QtWidgets.QComboBox()
		self.cb_method.addItems([_t("m_als"), _t("m_poly"), _t("m_line")])
		self.sp_lam = QtWidgets.QDoubleSpinBox()
		self.sp_lam.setRange(1, 12)
		self.sp_lam.setDecimals(1)
		self.sp_lam.setSingleStep(0.5)
		self.sp_lam.setValue(7)
		self.sp_p = QtWidgets.QDoubleSpinBox()
		self.sp_p.setRange(0.0001, 0.5)
		self.sp_p.setDecimals(4)
		self.sp_p.setSingleStep(0.005)
		self.sp_p.setValue(0.01)
		self.sp_it = QtWidgets.QSpinBox()
		self.sp_it.setRange(1, 100)
		self.sp_it.setValue(10)
		self.sp_deg = QtWidgets.QSpinBox()
		self.sp_deg.setRange(1, 10)
		self.sp_deg.setValue(3)
		self.rows = {}
		form.addRow(_t("method"), self.cb_method)
		for key, w in (("lam", self.sp_lam), ("asym", self.sp_p), ("iters", self.sp_it), ("deg", self.sp_deg)):
			lab = QtWidgets.QLabel(_t(key))
			form.addRow(lab, w)
			self.rows[key] = (lab, w)
			if isinstance(w, QtWidgets.QSpinBox):
				w.valueChanged.connect(self.schedule)
			else:
				w.valueChanged.connect(self.schedule)
		self.cb_method.currentIndexChanged.connect(self.method_changed)
		self.method_changed()

	def method_changed(self, *_):
		m = self.cb_method.currentIndex()
		show = {"lam": m == 0, "asym": m == 0, "iters": m in (0, 1), "deg": m == 1}
		for k, (lab, w) in self.rows.items():
			lab.setVisible(show[k])
			w.setVisible(show[k])
		self.schedule()

	def compute(self, x, y, m):
		"""Baseline at the finite points (sorted by x); returns (x sorted, y sorted, baseline, order)."""
		o = np.argsort(x[m], kind="stable")
		xs, ys = x[m][o], y[m][o]
		k = self.cb_method.currentIndex()
		if k == 0:
			b = baseline_als(ys, 10 ** self.sp_lam.value(), self.sp_p.value(), self.sp_it.value())
		elif k == 1:
			b = baseline_poly(xs, ys, self.sp_deg.value(), max(10, self.sp_it.value() * 5))
		else:
			b = baseline_line(xs, ys)
		return xs, ys, b, o

	def make_series(self, x, y, m):
		xs, ys, b, _ = self.compute(x, y, m)
		return [(xs, ys, _t("data"), "o"), (xs, b, _t("baseline"), "-"), (xs, ys - b, _t("corrected"), "-")]

	def apply(self):
		d = self.data()
		if d is None:
			self.msg.setText(_t("nodata"))
			return
		x, y, m = d
		xs, ys, b, o = self.compute(x, y, m)
		full_b = np.full(len(x), np.nan)
		idx = np.nonzero(m)[0][o]
		full_b[idx] = b
		t = self.table()
		base = t.column(self.cb_y.currentIndex()).name()
		n1 = _add_column(t, base + "_base", full_b)
		n2 = _add_column(t, base + "_corr", y - full_b)
		self.msg.setText(_t("added") + n1 + ", " + n2)


# --------------------------------------------------------------------------------------------
# statistical tests
# --------------------------------------------------------------------------------------------
_TESTS = ["t_t1", "t_t2", "t_tp", "t_mw", "t_wx", "t_an", "t_kw", "t_sw", "t_ci", "t_cg"]
# (min columns, max columns, hint key)
_NEED = {"t_t1": (1, 1, "h_1"), "t_t2": (2, 2, "h_2"), "t_tp": (2, 2, "h_2"), "t_mw": (2, 2, "h_2"),
         "t_wx": (2, 2, "h_2"), "t_an": (2, 99, "h_n"), "t_kw": (2, 99, "h_n"), "t_sw": (1, 1, "h_1"),
         "t_ci": (2, 99, "h_ci"), "t_cg": (1, 2, "h_cg")}


def _g(v):
	return "%.6g" % v


def _desc(name, a):
	return "%s: n = %d, %s = %s, %s = %s" % (name, len(a), _t("means"), _g(a.mean()), _t("sd"),
	                                         _g(a.std(ddof=1)) if len(a) > 1 else "-")


def run_test(key, samples, names, mu0=0.0, alternative="two-sided", welch=False, alpha=0.05):
	"""Run a test; samples is a list of 1-D float arrays (NaN already removed). Returns the report text."""
	from scipy import stats
	lines = [_t(key)]
	alt = alternative
	p = None
	if key == "t_t1":
		a = samples[0]
		r = stats.ttest_1samp(a, mu0, alternative=alt)
		lines += [_desc(names[0], a), "H0: %s = %s" % (_t("means"), _g(mu0)),
		          "t = %s, df = %d, p = %s" % (_g(r.statistic), len(a) - 1, _g(r.pvalue))]
		p = r.pvalue
	elif key in ("t_t2", "t_tp"):
		a, b = samples[0], samples[1]
		if key == "t_tp":
			n = min(len(a), len(b))
			r = stats.ttest_rel(a[:n], b[:n], alternative=alt)
			lines += [_desc("A (" + names[0] + ")", a), _desc("B (" + names[1] + ")", b)]
			df = n - 1
		else:
			r = stats.ttest_ind(a, b, equal_var=not welch, alternative=alt)
			lines += [_desc("A (" + names[0] + ")", a), _desc("B (" + names[1] + ")", b)]
			df = getattr(r, "df", None)
		d = "df = " + _g(df) + ", " if df is not None else ""
		lines.append("t = %s, %sp = %s" % (_g(r.statistic), d, _g(r.pvalue)))
		p = r.pvalue
	elif key == "t_mw":
		a, b = samples[0], samples[1]
		r = stats.mannwhitneyu(a, b, alternative=alt)
		lines += [_desc("A (" + names[0] + ")", a), _desc("B (" + names[1] + ")", b),
		          "U = %s, p = %s" % (_g(r.statistic), _g(r.pvalue))]
		p = r.pvalue
	elif key == "t_wx":
		a, b = samples[0], samples[1]
		n = min(len(a), len(b))
		r = stats.wilcoxon(a[:n], b[:n], alternative=alt)
		lines += [_desc("A (" + names[0] + ")", a), _desc("B (" + names[1] + ")", b),
		          "W = %s, p = %s" % (_g(r.statistic), _g(r.pvalue))]
		p = r.pvalue
	elif key in ("t_an", "t_kw"):
		lines += [_desc(nm, s) for nm, s in zip(names, samples)]
		if key == "t_an":
			r = stats.f_oneway(*samples)
			n = sum(len(s) for s in samples)
			lines.append("F = %s, df = (%d, %d), p = %s" % (_g(r.statistic), len(samples) - 1, n - len(samples), _g(r.pvalue)))
		else:
			r = stats.kruskal(*samples)
			lines.append("H = %s, df = %d, p = %s" % (_g(r.statistic), len(samples) - 1, _g(r.pvalue)))
		p = r.pvalue
	elif key == "t_sw":
		a = samples[0]
		r = stats.shapiro(a)
		lines += [_desc(names[0], a), "W = %s, p = %s" % (_g(r.statistic), _g(r.pvalue)),
		          "H0: normal distribution"]
		p = r.pvalue
	elif key == "t_ci":
		tab = np.column_stack(samples)
		chi2, p, dof, _ = stats.chi2_contingency(tab)
		lines.append("chi2 = %s, df = %d, p = %s" % (_g(chi2), dof, _g(p)))
	elif key == "t_cg":
		obs = samples[0]
		exp = samples[1] if len(samples) > 1 else np.full(len(obs), obs.sum() / len(obs))
		exp = exp * (obs.sum() / exp.sum())
		chi2, p = stats.chisquare(obs, exp)
		lines.append("chi2 = %s, df = %d, p = %s" % (_g(chi2), len(obs) - 1, _g(p)))
	if p is not None:
		lines.append("")
		a_txt = _g(alpha)
		lines.append(_t("signif" if p < alpha else "nosignif") % a_txt)
	return "\n".join(lines)


class _StatsDialog(QtWidgets.QDialog):
	def __init__(self, parent):
		super().__init__(parent)
		self.setWindowTitle(_t("stat_t"))
		self.resize(760, 560)
		self.tables = _tables()
		lay = QtWidgets.QHBoxLayout(self)
		left = QtWidgets.QVBoxLayout()
		lay.addLayout(left, 0)
		form = QtWidgets.QFormLayout()
		left.addLayout(form)
		self.cb_table = QtWidgets.QComboBox()
		self.cb_table.addItems([t.name() for t in self.tables])
		self.cb_test = QtWidgets.QComboBox()
		self.cb_test.addItems([_t(k) for k in _TESTS])
		form.addRow(_t("table"), self.cb_table)
		form.addRow(_t("test"), self.cb_test)
		self.lst = QtWidgets.QListWidget()
		self.lst.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.ExtendedSelection)
		left.addWidget(QtWidgets.QLabel(_t("cols")))
		left.addWidget(self.lst, 1)
		self.hint = QtWidgets.QLabel("")
		self.hint.setWordWrap(True)
		self.hint.setMaximumWidth(300)
		left.addWidget(self.hint)
		form2 = QtWidgets.QFormLayout()
		left.addLayout(form2)
		self.sp_mu = QtWidgets.QDoubleSpinBox()
		self.sp_mu.setRange(-1e12, 1e12)
		self.sp_mu.setDecimals(6)
		self.cb_alt = QtWidgets.QComboBox()
		self.cb_alt.addItems([_t("two"), _t("less"), _t("greater")])
		self.sp_alpha = QtWidgets.QDoubleSpinBox()
		self.sp_alpha.setRange(0.0001, 0.5)
		self.sp_alpha.setDecimals(4)
		self.sp_alpha.setSingleStep(0.01)
		self.sp_alpha.setValue(0.05)
		self.ck_welch = QtWidgets.QCheckBox(_t("welch"))
		self.lab_mu = QtWidgets.QLabel(_t("mu0"))
		self.lab_alt = QtWidgets.QLabel(_t("alt"))
		form2.addRow(self.lab_mu, self.sp_mu)
		form2.addRow(self.lab_alt, self.cb_alt)
		form2.addRow(_t("alpha"), self.sp_alpha)
		form2.addRow(self.ck_welch)
		row = QtWidgets.QHBoxLayout()
		self.btn_run = QtWidgets.QPushButton(_t("run"))
		self.btn_close = QtWidgets.QPushButton(_t("close"))
		row.addWidget(self.btn_run)
		row.addWidget(self.btn_close)
		left.addLayout(row)
		right = QtWidgets.QVBoxLayout()
		lay.addLayout(right, 1)
		right.addWidget(QtWidgets.QLabel(_t("result")))
		self.out = QtWidgets.QPlainTextEdit()
		self.out.setReadOnly(True)
		f = QtGui.QFontDatabase.systemFont(QtGui.QFontDatabase.SystemFont.FixedFont)
		self.out.setFont(f)
		right.addWidget(self.out, 1)
		self.btn_note = QtWidgets.QPushButton(_t("tonote"))
		right.addWidget(self.btn_note)
		self.cb_table.currentIndexChanged.connect(self.fill_columns)
		self.cb_test.currentIndexChanged.connect(self.test_changed)
		self.btn_run.clicked.connect(self.run)
		self.btn_close.clicked.connect(self.close)
		self.btn_note.clicked.connect(self.to_note)
		self.fill_columns()
		self.test_changed()

	def table(self):
		i = self.cb_table.currentIndex()
		t = self.tables[i] if 0 <= i < len(self.tables) else None
		if t is not None and not _is_alive(t):
			self.tables = _tables()
			self.cb_table.blockSignals(True)
			self.cb_table.clear()
			self.cb_table.addItems([tb.name() for tb in self.tables])
			self.cb_table.blockSignals(False)
			return self.tables[0] if self.tables else None
		return t

	def key(self):
		return _TESTS[max(0, self.cb_test.currentIndex())]

	def fill_columns(self, *_):
		t = self.table()
		self.lst.clear()
		if t is not None:
			self.lst.addItems(["%d  %s" % (i + 1, n) for i, n in enumerate(t.names())])

	def test_changed(self, *_):
		k = self.key()
		self.hint.setText(_t(_NEED[k][2]))
		self.sp_mu.setEnabled(k == "t_t1")
		self.lab_mu.setEnabled(k == "t_t1")
		has_alt = k in ("t_t1", "t_t2", "t_tp", "t_mw", "t_wx")
		self.cb_alt.setEnabled(has_alt)
		self.lab_alt.setEnabled(has_alt)
		self.ck_welch.setEnabled(k == "t_t2")

	def run(self):
		t = self.table()
		if t is None:
			return
		k = self.key()
		lo, hi, _ = _NEED[k]
		rows = sorted(self.lst.row(i) for i in self.lst.selectedItems())
		if not (lo <= len(rows) <= hi):
			self.out.setPlainText(_t("need") + "\n" + _t(_NEED[k][2]))
			return
		names = [t.names()[j] for j in rows]
		if k in ("t_ci", "t_cg", "t_tp", "t_wx"):
			# paired tests and contingency counts keep row alignment: drop rows with any NaN
			cols = np.column_stack([_col(t, j) for j in rows])
			cols = cols[np.all(np.isfinite(cols), axis=1)]
			samples = [cols[:, i] for i in range(cols.shape[1])]
		else:
			samples = []
			for j in rows:
				a = _col(t, j)
				samples.append(a[np.isfinite(a)])
		if any(len(s) < 2 for s in samples):
			self.out.setPlainText(_t("nodata"))
			return
		alt = ("two-sided", "less", "greater")[self.cb_alt.currentIndex()]
		try:
			text = run_test(k, samples, names, self.sp_mu.value(), alt, self.ck_welch.isChecked(),
			                self.sp_alpha.value())
		except ImportError:
			text = _t("noscipy")
		except Exception as e:
			text = "%s: %s" % (type(e).__name__, e)
		self.out.setPlainText(text)

	def to_note(self):
		text = self.out.toPlainText()
		if not text:
			return
		n = __main__.newNote("Test")
		n.setText(text)


# --------------------------------------------------------------------------------------------
# digitizer
# --------------------------------------------------------------------------------------------
class _ImageView(QtWidgets.QGraphicsView):
	clicked = QtCore.pyqtSignal(float, float)

	def __init__(self):
		super().__init__()
		self.setScene(QtWidgets.QGraphicsScene(self))
		self.setTransformationAnchor(QtWidgets.QGraphicsView.ViewportAnchor.AnchorUnderMouse)
		self.setBackgroundBrush(QtGui.QColor(60, 60, 60))
		self._pan = None
		self.pix = None

	def set_image(self, img):
		self.scene().clear()
		self.pix = self.scene().addPixmap(QtGui.QPixmap.fromImage(img))
		self.scene().setSceneRect(self.pix.boundingRect())
		self.resetTransform()
		self.fitInView(self.pix, QtCore.Qt.AspectRatioMode.KeepAspectRatio)

	def wheelEvent(self, ev):
		f = 1.25 if ev.angleDelta().y() > 0 else 0.8
		self.scale(f, f)

	def mousePressEvent(self, ev):
		if ev.button() == QtCore.Qt.MouseButton.MiddleButton:
			self._pan = ev.pos()
			self.setCursor(QtCore.Qt.CursorShape.ClosedHandCursor)
		elif ev.button() == QtCore.Qt.MouseButton.LeftButton and self.pix is not None:
			p = self.mapToScene(ev.pos())
			self.clicked.emit(p.x(), p.y())
		else:
			super().mousePressEvent(ev)

	def mouseMoveEvent(self, ev):
		if self._pan is not None:
			d = ev.pos() - self._pan
			self._pan = ev.pos()
			self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - d.x())
			self.verticalScrollBar().setValue(self.verticalScrollBar().value() - d.y())
		else:
			super().mouseMoveEvent(ev)

	def mouseReleaseEvent(self, ev):
		if ev.button() == QtCore.Qt.MouseButton.MiddleButton:
			self._pan = None
			self.unsetCursor()
		else:
			super().mouseReleaseEvent(ev)


class _DigitizerDialog(QtWidgets.QDialog):
	CAL = ("setx1", "setx2", "sety1", "sety2")

	def __init__(self, parent):
		super().__init__(parent)
		self.setWindowTitle(_t("dig_t"))
		self.resize(1100, 720)
		self.img = None          # QImage
		self.arr = None          # numpy RGB array
		self.cal = {}            # name -> (px, py)
		self.points = []         # pixel coordinates of the data points
		self.color = None
		self.marks = []
		lay = QtWidgets.QHBoxLayout(self)
		self.view = _ImageView()
		self.view.setMinimumWidth(500)
		lay.addWidget(self.view, 1)
		side = QtWidgets.QVBoxLayout()
		lay.addLayout(side, 0)
		row = QtWidgets.QHBoxLayout()
		b1 = QtWidgets.QPushButton(_t("open"))
		b2 = QtWidgets.QPushButton(_t("paste"))
		row.addWidget(b1)
		row.addWidget(b2)
		side.addLayout(row)
		lab = QtWidgets.QLabel(_t("zoomhint"))
		lab.setWordWrap(True)
		side.addWidget(lab)
		l1 = QtWidgets.QLabel(_t("step1"))
		l1.setWordWrap(True)
		side.addWidget(l1)
		grid = QtWidgets.QGridLayout()
		side.addLayout(grid)
		self.rb_cal = {}
		self.ed_cal = {}
		for r, k in enumerate(self.CAL):
			rb = QtWidgets.QRadioButton(_t(k))
			ed = QtWidgets.QLineEdit()
			ed.setMaximumWidth(110)
			grid.addWidget(rb, r, 0)
			grid.addWidget(ed, r, 1)
			self.rb_cal[k] = rb
			self.ed_cal[k] = ed
		self.ck_logx = QtWidgets.QCheckBox(_t("logx"))
		self.ck_logy = QtWidgets.QCheckBox(_t("logy"))
		grid.addWidget(self.ck_logx, 4, 0)
		grid.addWidget(self.ck_logy, 4, 1)
		l2 = QtWidgets.QLabel(_t("step2"))
		l2.setWordWrap(True)
		side.addWidget(l2)
		self.rb_mode = [QtWidgets.QRadioButton(_t("m_cal")), QtWidgets.QRadioButton(_t("m_pt")),
		                QtWidgets.QRadioButton(_t("m_col"))]
		for rb in self.rb_mode:
			side.addWidget(rb)
		# two separate groups of radio buttons (otherwise all of them exclude each other)
		self.grp_cal = QtWidgets.QButtonGroup(self)
		for rb in self.rb_cal.values():
			self.grp_cal.addButton(rb)
		self.grp_mode = QtWidgets.QButtonGroup(self)
		for rb in self.rb_mode:
			self.grp_mode.addButton(rb)
		self.rb_mode[0].setChecked(True)
		self.rb_cal["setx1"].setChecked(True)
		f = QtWidgets.QFormLayout()
		side.addLayout(f)
		self.sp_tol = QtWidgets.QSpinBox()
		self.sp_tol.setRange(1, 200)
		self.sp_tol.setValue(60)
		self.sp_step = QtWidgets.QSpinBox()
		self.sp_step.setRange(1, 200)
		self.sp_step.setValue(5)
		self.lab_color = QtWidgets.QLabel("      ")
		self.lab_color.setAutoFillBackground(True)
		f.addRow(_t("tol"), self.sp_tol)
		f.addRow(_t("stepx"), self.sp_step)
		f.addRow("", self.lab_color)
		b3 = QtWidgets.QPushButton(_t("trace"))
		side.addWidget(b3)
		row = QtWidgets.QHBoxLayout()
		b4 = QtWidgets.QPushButton(_t("undo"))
		b5 = QtWidgets.QPushButton(_t("clear"))
		row.addWidget(b4)
		row.addWidget(b5)
		side.addLayout(row)
		self.lst = QtWidgets.QTableWidget(0, 2)
		self.lst.setHorizontalHeaderLabels(["X", "Y"])
		self.lst.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.ResizeMode.Stretch)
		self.lst.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
		side.addWidget(self.lst, 1)
		row = QtWidgets.QHBoxLayout()
		self.ck_plot = QtWidgets.QCheckBox(_t("plotit"))
		self.ck_plot.setChecked(True)
		b6 = QtWidgets.QPushButton(_t("send"))
		row.addWidget(b6)
		row.addWidget(self.ck_plot)
		side.addLayout(row)
		self.msg = QtWidgets.QLabel("")
		self.msg.setWordWrap(True)
		self.msg.setMaximumWidth(330)
		side.addWidget(self.msg)
		b1.clicked.connect(self.open_file)
		b2.clicked.connect(self.paste)
		b3.clicked.connect(self.trace)
		b4.clicked.connect(self.undo)
		b5.clicked.connect(self.clear_points)
		b6.clicked.connect(self.send)
		self.view.clicked.connect(self.on_click)
		for ed in self.ed_cal.values():
			ed.textChanged.connect(self.refresh_values)
		self.ck_logx.toggled.connect(self.refresh_values)
		self.ck_logy.toggled.connect(self.refresh_values)

	# ---- image ----
	def set_image(self, img):
		if img.isNull():
			return
		self.img = img.convertToFormat(QtGui.QImage.Format.Format_RGB888)
		w, h, bpl = self.img.width(), self.img.height(), self.img.bytesPerLine()
		ptr = self.img.constBits()
		ptr.setsize(h * bpl)
		self.arr = np.frombuffer(ptr, dtype=np.uint8).reshape(h, bpl)[:, :w * 3].reshape(h, w, 3).copy()
		self.view.set_image(self.img)
		self.cal.clear()
		self.points.clear()
		self.marks.clear()
		self.color = None
		self.refresh_values()

	def open_file(self):
		filt = _t("images") + " (*.png *.jpg *.jpeg *.bmp *.gif *.tif *.tiff *.webp);;*"
		fn, _ = QtWidgets.QFileDialog.getOpenFileName(self, _t("open"), "", filt)
		if fn:
			self.set_image(QtGui.QImage(fn))

	def paste(self):
		self.set_image(QtWidgets.QApplication.clipboard().image())

	# ---- calibration ----
	def axis(self, a, b, va, vb, log):
		"""Function pixel -> value from two pixels with known values, or None."""
		if va is None or vb is None or a == b:
			return None
		if log:
			if va <= 0 or vb <= 0:
				return None
			la, lb = np.log10(va), np.log10(vb)
			return lambda p: 10 ** (la + (p - a) * (lb - la) / (b - a))
		return lambda p: va + (p - a) * (vb - va) / (b - a)

	def value(self, key):
		try:
			return float(self.ed_cal[key].text().replace(",", "."))
		except ValueError:
			return None

	def mapping(self):
		if not all(k in self.cal for k in self.CAL):
			return None
		fx = self.axis(self.cal["setx1"][0], self.cal["setx2"][0], self.value("setx1"), self.value("setx2"),
		               self.ck_logx.isChecked())
		fy = self.axis(self.cal["sety1"][1], self.cal["sety2"][1], self.value("sety1"), self.value("sety2"),
		               self.ck_logy.isChecked())
		return (fx, fy) if fx and fy else None

	def on_click(self, px, py):
		if self.img is None:
			return
		px = min(max(px, 0), self.img.width() - 1)
		py = min(max(py, 0), self.img.height() - 1)
		if self.rb_mode[0].isChecked():
			for k in self.CAL:
				if self.rb_cal[k].isChecked():
					self.cal[k] = (px, py)
					i = self.CAL.index(k)
					if i < 3:                      # go to the next calibration point
						self.rb_cal[self.CAL[i + 1]].setChecked(True)
					else:
						self.rb_mode[1].setChecked(True)
					break
		elif self.rb_mode[1].isChecked():
			self.points.append((px, py))
		else:
			c = self.arr[int(py), int(px)]
			self.color = tuple(int(v) for v in c)
			pal = self.lab_color.palette()
			pal.setColor(QtGui.QPalette.ColorRole.Window, QtGui.QColor(*self.color))
			self.lab_color.setPalette(pal)
			self.rb_mode[1].setChecked(True)
		self.refresh_values()

	def undo(self):
		if self.points:
			self.points.pop()
			self.refresh_values()

	def clear_points(self):
		self.points.clear()
		self.refresh_values()

	def result_points(self):
		m = self.mapping()
		if m is None:
			return None
		fx, fy = m
		return [(fx(px), fy(py)) for px, py in self.points]

	def refresh_values(self, *_):
		sc = self.view.scene()
		for it in self.marks:
			sc.removeItem(it)
		self.marks = []
		if self.img is not None:
			size = max(4.0, self.img.width() / 120.0)
			pen_c = QtGui.QPen(QtGui.QColor(30, 120, 255), max(1.0, size / 4))
			for k, (px, py) in self.cal.items():
				self.marks.append(sc.addLine(px - size, py, px + size, py, pen_c))
				self.marks.append(sc.addLine(px, py - size, px, py + size, pen_c))
				t = sc.addSimpleText(k[3:].upper())
				t.setPos(px + size, py - size * 2)
				t.setBrush(QtGui.QColor(30, 120, 255))
				self.marks.append(t)
			pen_p = QtGui.QPen(QtGui.QColor(230, 30, 30), max(1.0, size / 5))
			for px, py in self.points:
				self.marks.append(sc.addEllipse(px - size / 3, py - size / 3, size * 2 / 3, size * 2 / 3, pen_p))
		vals = self.result_points()
		self.lst.setRowCount(0)
		if vals:
			self.lst.setRowCount(len(vals))
			for i, (x, y) in enumerate(vals):
				self.lst.setItem(i, 0, QtWidgets.QTableWidgetItem("%.6g" % x))
				self.lst.setItem(i, 1, QtWidgets.QTableWidgetItem("%.6g" % y))
			self.lst.scrollToBottom()

	# ---- tracing a curve by its colour ----
	def trace(self):
		if self.arr is None:
			self.msg.setText(_t("noimg"))
			return
		if self.mapping() is None:
			self.msg.setText(_t("needcal"))
			return
		if self.color is None:
			self.msg.setText(_t("nocolor"))
			return
		h, w = self.arr.shape[:2]
		xs = [self.cal["setx1"][0], self.cal["setx2"][0]]
		ys = [self.cal["sety1"][1], self.cal["sety2"][1]]
		x0, x1 = int(max(0, min(xs))), int(min(w - 1, max(xs)))
		y0, y1 = int(max(0, min(ys))), int(min(h - 1, max(ys)))
		sub = self.arr[y0:y1 + 1, x0:x1 + 1].astype(np.int32)
		dist = np.sqrt(((sub - np.array(self.color)) ** 2).sum(axis=2))
		mask = dist <= self.sp_tol.value()
		step = self.sp_step.value()
		found = 0
		for cx in range(0, mask.shape[1], step):
			rows = np.nonzero(mask[:, cx])[0]
			if len(rows):
				self.points.append((x0 + cx, y0 + float(np.median(rows))))
				found += 1
		self.msg.setText(_t("found") + str(found))
		self.refresh_values()

	def send(self):
		vals = self.result_points()
		if vals is None:
			self.msg.setText(_t("needcal"))
			return
		if not vals:
			self.msg.setText(_t("nopoints"))
			return
		vals.sort(key=lambda p: p[0])
		t = __main__.newTable("Digitized", 2, len(vals))
		t.setNames(["x", "y"])
		t.setCol(1, [v[0] for v in vals])
		t.setCol(2, [v[1] for v in vals])
		if self.ck_plot.isChecked():
			try:
				__main__.plot(t, t.name() + "_y", 1)
			except Exception as e:
				self.msg.setText(str(e))


# --------------------------------------------------------------------------------------------
# entry points (called from the Analysis menu)
# --------------------------------------------------------------------------------------------
def _need_tables():
	if not _tables():
		_message(_main_window(), _t("notab"))
		return False
	return True


def stats():
	if _need_tables():
		return _raise("stats", lambda: _StatsDialog(_main_window()))


def lowess():
	if _need_tables():
		return _raise("lowess", lambda: _LowessDialog(_main_window()))


def baseline():
	if _need_tables():
		return _raise("baseline", lambda: _BaselineDialog(_main_window()))


def digitizer():
	return _raise("digitizer", lambda: _DigitizerDialog(_main_window()))
