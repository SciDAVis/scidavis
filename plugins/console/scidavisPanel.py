"""Panel at the right side of the IPython console: Project, Variables and Cheat sheet.

Double click inserts the code into the console input line (it is not run, so you can edit it):
  Project      - tables, matrices, graphs and notes of the project with their columns
  Variables    - what the console has defined (name, type, size)
  Cheat sheet  - the commands for tables, graphs, fits and export, grouped by topic
It is a part of the console and goes with it; the narrow button beside it folds it.
"""
import os
import __main__
from PyQt6 import QtCore, QtWidgets
import scidavisPlugins as sp

T, N = sp.translator(__file__), sp.mark

_side = None       # the part of the console window with the panel
_console = None
_initial = {}      # id() of every name the console had at the start: only new ones are shown

TEXTS = {
	"project": "Project", "vars": "Variables", "sheet": "Cheat sheet",
	"name": "Name", "type": "Type", "value": "Value", "filter": "Filter...",
	"hint": "Double click inserts the code into the console.",
	"Table": "Table", "Matrix": "Matrix", "MultiLayer": "Graph", "Note": "Note",
}

# (topic, [(code, comment in en, ru, uk)])
_SHEET = [
	(N("Tables"), [
		('t = table("Table1")', N("get a table of the project")),
		('t = newTable("data", 3, 100)', N("new table: name, columns, rows")),
		('t.setNames(["x", "y", "err"])', N("column names")),
		('x = t.col(1)', N("column as numpy array (number or name)")),
		('t.setCol(2, np.sin(x))', N("write a column")),
		('a = t.array()', N("whole table as 2-D array")),
		('t.setArray(a)', N("fill the table from an array")),
		('t.setNumRows(500)', N("number of rows")),
		('t.column(0).setPlotDesignation("X")', N("column role X / Y / yErr")),
		('t.exportASCII("data.csv", ";")', N("save as text / CSV")),
	]),
	(N("Graphs"), [
		('g = plot(t, "y", 0)', N("plot column y (0 line, 1 symbols, 2 both)")),
		('quick(x, y)', N("plot two arrays at once")),
		('g = graph("Graph1")', N("get a graph of the project")),
		('l = g.activeLayer()', N("the layer (axes) of a graph")),
		('l.setTitle("Title")', N("title")),
		('l.setXTitle("x, s")', N("X axis title (also setYTitle/setTopTitle/setRightTitle)")),
		('l.setScale(2, 0, 10)', N("axis range: axis, from, to")),
		('l.setYTitle(r"$\\sin\\,x$")', N("LaTeX in labels")),
		('l.replot()', N("redraw")),
	]),
	(N("Fits"), [
		('f = scidavis.LinearFit(l, "t_y")', N("linear fit of a curve")),
		('f.fit()', N("run the fit")),
		('import scipy.optimize as so', N("or fit with scipy")),
		('p, cov = so.curve_fit(lambda x, a, b: a*np.exp(-b*x), x, y)', N("scipy curve_fit")),
	]),
	(N("Matrices"), [
		('m = newMatrix("m", 50, 50)', N("new matrix")),
		('m.setCoordinates(0, 10, 0, 10)', N("x from/to, y from/to")),
		('m.setFormula("sin(x)*cos(y)")', N("formula")),
		('m.recalculate()', N("recompute")),
		('g = plotColorMap(m)', N("color map plot (also plotContour / plotGrayScale)")),
	]),
	(N("Export"), [
		('g.exportImage("fig.png")', N("save a graph as an image")),
		('g.exportVector("fig.pdf")', N("PDF / SVG / EPS")),
		('g.exportFigure("fig.pdf", 86)', N("journal width in mm")),
		('rootFolder().save("project.sciprj")', N("save the project")),
	]),
	(N("Notes"), [
		('# %%', N("cell separator in a note: Shift+Enter runs a cell")),
		('%matplotlib qt', N("matplotlib figures in own windows")),
		('?t.col', N("help for any object: ? or ??")),
	]),
]


def _is_alive(obj):
	if obj is None:
		return False
	try:
		from PyQt6 import sip
		return not sip.isdeleted(obj)
	except Exception:
		return True


def _tr(key):
	return T(TEXTS[key])


def _insert(text):
	"""Put code into the console input line."""
	if _console is None:
		return
	c = _console._control
	c.insertPlainText(text)
	c.setFocus()


class _Panel(QtWidgets.QTabWidget):
	def __init__(self):
		super().__init__()
		self._sig = None
		self.proj = QtWidgets.QTreeWidget()
		self.proj.setHeaderHidden(True)
		self.proj.setUniformRowHeights(True)
		self.proj.itemDoubleClicked.connect(self._proj_click)
		self.vars = QtWidgets.QTreeWidget()
		self.vars.setRootIsDecorated(False)
		self.vars.itemDoubleClicked.connect(lambda it, c: _insert(it.text(0)))
		self.sheet = QtWidgets.QTreeWidget()
		self.sheet.setHeaderHidden(True)
		self.sheet.itemDoubleClicked.connect(self._sheet_click)
		self.sheet.setWordWrap(True)
		self.sheet.setTextElideMode(QtCore.Qt.TextElideMode.ElideNone)
		self.filter = QtWidgets.QLineEdit()
		self.filter.setClearButtonEnabled(True)
		self.filter.textChanged.connect(self._apply_filter)
		sheet_page = QtWidgets.QWidget()
		lay = QtWidgets.QVBoxLayout(sheet_page)
		lay.setContentsMargins(0, 0, 0, 0)
		lay.addWidget(self.filter)
		lay.addWidget(self.sheet)
		self.note = QtWidgets.QLabel()
		self.note.setWordWrap(True)
		self.note.hide()   # shown only while an item is selected: an empty label took a third of a low panel
		self.note.setAlignment(QtCore.Qt.AlignmentFlag.AlignTop | QtCore.Qt.AlignmentFlag.AlignLeft)
		lay.addWidget(self.note)
		def _show_note(cur, prev):
			text = (cur.data(0, QtCore.Qt.ItemDataRole.UserRole + 1) or "") if cur else ""
			self.note.setText(text)
			self.note.setVisible(bool(text))
		self.sheet.currentItemChanged.connect(_show_note)
		self.addTab(self.proj, "")
		self.addTab(self.vars, "")
		self.addTab(sheet_page, "")
		self.retranslate()
		self.timer = QtCore.QTimer(self)
		self.timer.timeout.connect(self.refresh)
		self.timer.setInterval(1000)

	def showEvent(self, event):
		super().showEvent(event)
		self.refresh()
		self.timer.start()

	def hideEvent(self, event):
		super().hideEvent(event)
		self.timer.stop()

	def changeEvent(self, event):
		super().changeEvent(event)
		if event.type() == QtCore.QEvent.Type.LanguageChange and hasattr(self, "timer"):
			self.retranslate()

	def retranslate(self):
		self.setTabText(0, _tr("project"))
		self.setTabText(1, _tr("vars"))
		self.setTabText(2, _tr("sheet"))
		self.vars.setHeaderLabels([_tr("name"), _tr("type"), _tr("value")])
		self.filter.setPlaceholderText(_tr("filter"))
		self.proj.setToolTip(_tr("hint"))
		self.vars.setToolTip(_tr("hint"))
		self.sheet.setToolTip(_tr("hint"))
		self._fill_sheet()
		self._sig = None
		self.refresh()

	# ---- Project ----
	def _windows(self):
		try:
			return list(__main__.app.windows())
		except Exception:
			return []

	def _proj_click(self, item, col):
		code = item.data(0, QtCore.Qt.ItemDataRole.UserRole)
		if code:
			_insert(code)

	def refresh(self):
		if not self.isVisible():
			return
		try:
			self._refresh_project()
			self._refresh_vars()
		except Exception:
			pass

	def _refresh_project(self):
		wins = self._windows()
		rows = []
		for w in wins:
			kind = type(w).__name__
			cols = []
			if kind == "Table":
				try:
					cols = w.names()
				except Exception:
					cols = []
			rows.append((kind, w.name(), tuple(cols)))
		sig = tuple(rows)
		if sig == self._sig:
			return
		self._sig = sig
		expanded = {self.proj.topLevelItem(i).text(0) for i in range(self.proj.topLevelItemCount())
		            if self.proj.topLevelItem(i).isExpanded()}
		self.proj.clear()
		fn = {"Table": "table", "Matrix": "matrix", "MultiLayer": "graph", "Note": "note"}
		var = {"Table": "t", "Matrix": "m", "MultiLayer": "g", "Note": "n"}
		for kind, name, cols in rows:
			if kind not in fn:
				continue
			it = QtWidgets.QTreeWidgetItem([name + "   (" + _tr(kind) + ")"])
			it.setData(0, QtCore.Qt.ItemDataRole.UserRole, '%s = %s("%s")' % (var[kind], fn[kind], name))
			self.proj.addTopLevelItem(it)
			for i, c in enumerate(cols):
				ch = QtWidgets.QTreeWidgetItem(["%d  %s" % (i + 1, c)])
				ch.setData(0, QtCore.Qt.ItemDataRole.UserRole, 't.col("%s")' % c)
				it.addChild(ch)
			if it.text(0) in expanded:
				it.setExpanded(True)

	# ---- Variables ----
	def _refresh_vars(self):
		if getattr(_console, "remote", None) is not None:       # a kernel in another Python: it sends the list
			if _console.var_rows is None:
				_console.var_rows = []
				__import__("scidavisIPython").refresh_variables()
			self._show_vars(_console.var_rows)
			return
		try:
			ns = _console.kernel_manager.kernel.shell.user_ns
		except Exception:
			return
		skip = {"In", "Out", "get_ipython", "exit", "quit", "scidavis", "app"}
		import types
		rows = []
		for k, v in list(ns.items()):
			if k.startswith("_") or k in skip or _initial.get(k) == id(v) or isinstance(v, (types.ModuleType, types.FunctionType, types.BuiltinFunctionType, type)):
				continue
			if type(v).__name__ in ("method", "builtin_function_or_method", "sip.wrappertype", "wrappertype"):
				continue
			tn = type(v).__name__
			if hasattr(v, "shape"):
				val = "%s %s" % (getattr(v, "dtype", ""), tuple(v.shape))
			elif isinstance(v, (list, tuple, dict, set, str)):
				val = "len %d" % len(v)
			else:
				try:
					val = repr(v)
				except Exception:
					val = "<unprintable>"
			rows.append((k, tn, val[:80]))
		rows.sort()
		self._show_vars(rows)

	def _show_vars(self, rows):
		if rows == getattr(self, "_vrows", None):
			return
		self._vrows = rows
		self.vars.clear()
		for r in rows:
			self.vars.addTopLevelItem(QtWidgets.QTreeWidgetItem(list(r)))
		self.vars.resizeColumnToContents(0)
		self.vars.resizeColumnToContents(1)

	# ---- Cheat sheet ----
	def _fill_sheet(self):
		self.sheet.clear()
		for topic, items in _SHEET:
			top = QtWidgets.QTreeWidgetItem([T(topic)])
			f = top.font(0)
			f.setBold(True)
			top.setFont(0, f)
			self.sheet.addTopLevelItem(top)
			for it in items:
				ch = QtWidgets.QTreeWidgetItem([it[0]])
				tip = T(it[1])
				ch.setToolTip(0, tip)
				ch.setData(0, QtCore.Qt.ItemDataRole.UserRole, it[0])
				ch.setData(0, QtCore.Qt.ItemDataRole.UserRole + 1, tip)
				top.addChild(ch)
			top.setExpanded(True)

	def _sheet_click(self, item, col):
		code = item.data(0, QtCore.Qt.ItemDataRole.UserRole)
		if code:
			_insert(code)

	def _apply_filter(self, text):
		text = text.lower()
		for i in range(self.sheet.topLevelItemCount()):
			top = self.sheet.topLevelItem(i)
			any_vis = False
			for j in range(top.childCount()):
				ch = top.child(j)
				vis = (not text) or text in ch.text(0).lower() or text in (ch.data(0, QtCore.Qt.ItemDataRole.UserRole + 1) or "").lower()
				ch.setHidden(not vis)
				any_vis = any_vis or vis
			top.setHidden(not any_vis)


class _Side(QtWidgets.QWidget):
	"""The right part of the console: a narrow button that folds the panel, as at the side of a table."""
	WIDTH = 280

	def __init__(self):
		super().__init__()
		self.button = QtWidgets.QToolButton()
		self.button.setObjectName("helperButton")
		self.button.setSizePolicy(QtWidgets.QSizePolicy.Policy.Fixed, QtWidgets.QSizePolicy.Policy.Expanding)
		self.button.clicked.connect(lambda *_: self.fold(self.is_open))
		self.panel = _Panel()
		lay = QtWidgets.QHBoxLayout(self)
		lay.setContentsMargins(0, 0, 0, 0)
		lay.setSpacing(0)
		lay.addWidget(self.button)
		lay.addWidget(self.panel, 1)
		s = _settings()
		try:
			self.width_open = max(150, int(s.value("/General/HelperWidth", self.WIDTH)))
		except (TypeError, ValueError):
			self.width_open = self.WIDTH
		self.fold(str(s.value("/General/HelperPanel", "false")).lower() != "true", save=False)
		self.retranslate()

	def sizeHint(self):
		return QtCore.QSize(self.width_open if self.is_open else self.button.sizeHint().width(), 200)

	def fold(self, folded, save=True):
		self.is_open = not folded
		self.panel.setVisible(self.is_open)
		self.button.setArrowType(QtCore.Qt.ArrowType.RightArrow if self.is_open else QtCore.Qt.ArrowType.LeftArrow)
		if self.is_open:
			self.setMinimumWidth(150)
			self.setMaximumWidth(16777215)
		else:
			self.setFixedWidth(self.button.sizeHint().width())
		split = self.parentWidget()
		if isinstance(split, QtWidgets.QSplitter):
			width = self.sizeHint().width()
			if self.is_open and self.width_open == self.WIDTH:  # not chosen by the user: the console keeps the larger part
				width = max(150, min(width, split.width() // 2 - 10))
			split.setSizes([max(split.width() - split.handleWidth() - width, 1), width])
		if save:
			_settings().setValue("/General/HelperPanel", self.is_open)

	def moved(self, *_):
		if self.is_open:
			self.width_open = self.width()
			_settings().setValue("/General/HelperWidth", self.width_open)

	def changeEvent(self, event):
		super().changeEvent(event)
		if event.type() == QtCore.QEvent.Type.LanguageChange:
			self.retranslate()

	def retranslate(self):
		self.button.setToolTip(T("Show or hide the project, the variables and the cheat sheet"))


def _settings():
	"""scidavis.ini of the program (see ApplicationWindow::getSettings)."""
	folder = sp.app_dir()
	if os.name == "nt" and os.access(folder, os.W_OK):
		return QtCore.QSettings(os.path.join(folder, "scidavis.ini").replace("\\", "/"), QtCore.QSettings.Format.IniFormat)
	return QtCore.QSettings("SciDAVis", "SciDAVis")


def embed(console):
	"""The widget with the console and the panel at its right: they are one window, tab or dock."""
	global _side, _console, _initial
	_console = console
	try:
		_initial = {k: id(v) for k, v in console.kernel_manager.kernel.shell.user_ns.items()}
	except Exception:
		_initial = {}
	box = QtWidgets.QSplitter(QtCore.Qt.Orientation.Horizontal)
	box.setObjectName("ipythonBox")
	box.setChildrenCollapsible(False)
	_side = _Side()
	box.addWidget(console)
	box.addWidget(_side)
	box.setStretchFactor(0, 1)
	box.setStretchFactor(1, 0)
	box.splitterMoved.connect(_side.moved)
	box.setFocusProxy(console)
	return box


def toggle():
	"""Show or hide the panel."""
	if not _is_alive(_side):
		return False
	_side.fold(_side.is_open)
	return _side.is_open


def visible():
	return bool(_is_alive(_side) and _side.is_open and _side.isVisible())
