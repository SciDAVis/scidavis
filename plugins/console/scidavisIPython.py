"""IPython console for SciDAVis (qtconsole).

The built-in kernel runs inside the program; use_python() gives the console a kernel in another Python
instead (a venv, uv, conda, a system Python: scidavisKernels.py), where the names below are stand-ins
that work with the project over scidavisRemote.py. The window of the console stays the same.

The kernel runs inside SciDAVis, so the console sees the live objects of the
project: table("Table1"), newTable(...), plot(...), graph(...), np, scidavis.app ...
scidavisConsole.py puts the widget into a window, a tab or a dock.
"""
import __main__
from PyQt6 import QtWidgets
import scidavisConsole          # its place in the window of the program, the session note

_window = None
_box = None        # what the program places: the console with the helper panel


# ---- keeping what was typed -------------------------------------------------------------------
# Every command of the console goes (1) to a history file next to the program, so that it survives
# a restart and fills the Up/Down arrows, and (2) to a list of commands that are not yet in the
# project; scidavisConsole.py puts them into the note SESSION_NOTE (take_addition()), which is saved with
# the project and shows up in the explorer. Both formats are plain "# %%" cells: the note can be run
# as it is. Each pending command knows the project window it was typed for (its "owner"), so with
# two projects open the commands end up in the right one.
SESSION_NOTE = "IPython_session"
_MARK = "# %%"
_ESC_MARK = "#\u200b %%"   # a line of a command that looks like a marker gets an invisible mark
_HEADER = "# IPython console: the commands typed in the console, one cell each (Ctrl+Alt+Enter sends a cell back)"
_pending = []          # (owner, command): typed in this session, not in a note yet
_session_started = False


def data_path(name=""):
	"""<program>/userdata/console/<name>. Files of older versions are moved there: ipython-<name> next to the
	program (up to 3.6) and the folder ipython."""
	import os
	import scidavisPlugins
	new = scidavisPlugins.data_dir("console")
	base = os.path.dirname(os.path.dirname(new))
	folder = os.path.join(base, "ipython")
	old = [(os.path.join(folder, f), f) for f in (os.listdir(folder) if os.path.isdir(folder) else ())]
	old += [(os.path.join(base, "ipython-" + f), f) for f in ("history.py", "kernel.json", "errors.log")]
	for path, f in old:
		if os.path.exists(path) and not os.path.exists(os.path.join(new, f)):
			try:
				os.replace(path, os.path.join(new, f))
			except OSError:          # in use: the next time
				pass
	try:
		os.rmdir(folder)             # only if nothing is left in it
	except OSError:
		pass
	return os.path.join(new, name) if name else new


def history_file():
	"""Path of the history file (SCIDAVIS_IPYTHON_HISTORY overrides it; used by the tests)."""
	import os
	p = os.environ.get("SCIDAVIS_IPYTHON_HISTORY")
	return p or data_path("history.py")


def _stamp():
	import time
	return time.strftime("%Y-%m-%d %H:%M")


def _owner():
	"""The project window the commands are for: the one the console works with (as a string)."""
	try:
		import __main__ as M
		return str(M.app.property("windowId"))
	except Exception:
		return ""


def _is_marker(line):
	t = line.lstrip("\ufeff").rstrip()
	return t == _MARK or t.startswith(_MARK + " ")


def _protect(code):
	"""Lines of a command that would be read as cell markers (inside a long string, say) are marked."""
	return "\n".join(_ESC_MARK + l.strip()[len(_MARK):] if _is_marker(l) else l for l in code.split("\n"))


def _unprotect(code):
	return code.replace(_ESC_MARK, _MARK)


def parse_cells(text):
	"""The non-empty cells of a text made of '# %%' markers (a marker with a title and no code is skipped)."""
	cells, cur, seen = [], [], False
	for line in text.splitlines():
		if _is_marker(line):
			if seen and "".join(cur).strip():
				cells.append("\n".join(cur).strip("\n"))
			cur, seen = [], True
		elif seen:
			cur.append(line)
	if seen and "".join(cur).strip():
		cells.append("\n".join(cur).strip("\n"))
	return cells


def load_history(limit=1000):
	"""Commands of earlier sessions (oldest first), at most `limit`. A damaged file (another encoding,
	a cut character, a BOM) never stops the console: what cannot be read is skipped."""
	try:
		with open(history_file(), "r", encoding="utf-8-sig", errors="replace") as f:
			cells = parse_cells(f.read())
	except (OSError, ValueError):
		return []
	return [_unprotect(c) for c in cells[-limit:]]


def _append_file(chunk):
	try:
		with open(history_file(), "a", encoding="utf-8", newline="\n") as f:
			f.write(chunk)
	except (OSError, ValueError):
		pass      # a read-only folder must not break the console


def record(code, from_note=False, owner=None):
	"""Remember one executed command. Code that came from a note is only kept in the history file:
	it already is in a note."""
	global _session_started
	code = (code or "").strip("\n")
	if not code.strip():
		return False
	prot = _protect(code)
	chunk = ""
	if not _session_started:
		_session_started = True
		chunk += "\n" + _MARK + " session " + _stamp() + "\n"
	chunk += _MARK + "\n" + prot + "\n\n"
	_append_file(chunk)
	if not from_note:
		_pending.append((_owner() if owner is None else owner, prot))
	return True


def pending_count(owner=None):
	"""How many commands wait for a note (only those of one project window if `owner` is given)."""
	return sum(1 for o, _ in _pending if owner is None or o == owner)


def _note_code(code):
	# Magics and shell escapes are not Python: comment them out, so that the note can still be run.
	# Code that compiles as it is has none (a '%x' line at the start is a syntax error), so lines
	# inside long strings are left alone.
	try:
		compile(code, "<cmd>", "exec")
		return code
	except (SyntaxError, ValueError):
		pass
	out = []
	for line in code.split("\n"):
		t = line.lstrip()
		out.append("# " + line if t[:1] in ("%", "!") else line)
	return "\n".join(out)


def note_text(old, commands):
	"""The text of the session note after adding `commands` to the text it has now."""
	old = (old or "").rstrip()
	new = _MARK + " session " + _stamp() + "\n\n" + "\n\n".join(_MARK + "\n" + _note_code(c) for c in commands)
	if not old:
		return _HEADER + "\n\n" + new + "\n"
	return old + "\n\n" + new + "\n"


def take_addition(owner, fresh):
	"""Text to add to the session note of project window `owner` (the whole text if the note is new
	or empty: `fresh`), and those commands are no longer pending. "" if there is nothing."""
	mine = [c for o, c in _pending if o == owner]
	if not mine:
		return ""
	_pending[:] = [(o, c) for o, c in _pending if o != owner]
	text = note_text("" if fresh else "x", mine)
	return text if fresh else text[len("x"):].lstrip("\n")


def sync_note():
	"""For scripts: the same as the program does on saving, for the project the console works with.
	Returns how many commands were added."""
	import __main__ as M
	return scidavisConsole.of(M.app).sync_note()


def _is_dark():
	return QtWidgets.QApplication.palette().window().color().lightness() < 128


def _namespace():
	ns = {}
	for name, val in vars(__main__).items():
		if not name.startswith("_"):
			ns[name] = val
	try:
		import numpy
		ns["np"] = numpy
	except ImportError:
		pass
	return ns


_given = {}        # what the console got from the program


def _give_names(ns):
	"""table(), app ... of the open project. Another project is another window with new ones; what the user
	has assigned to such a name stays."""
	for name, val in _namespace().items():
		if name not in ns or ns[name] is _given.get(name, ns):
			ns[name] = val
		_given[name] = val


def _excepthook(tp, val, tb):
	# PyQt6 aborts the whole program on an unhandled exception inside a Qt callback; log instead
	import traceback
	try:
		with open(data_path("errors.log"), "a", encoding="utf-8") as f:
			traceback.print_exception(tp, val, tb, file=f)
	except Exception:
		pass
	# an error of a script or a plugin (nothing of the console in it) is shown as usual
	try:
		names = [f.filename.replace("\\", "/") for f in traceback.extract_tb(tb)]
		if not any(k in n for n in names for k in ("/IPython/", "/ipykernel/", "/qtconsole/", "scidavisIPython.py", "scidavisPanel.py")):
			import scidavisPlugins
			scidavisPlugins._show_error(tp, val, tb)
	except Exception:
		pass


def _is_alive(obj):
	if obj is None:
		return False
	try:
		from PyQt6 import sip
		return not sip.isdeleted(obj)
	except Exception:
		return True


def create():
	"""Create the console widget (once; recreates if C++ parent destroyed it)."""
	global _window, _box
	if _is_alive(_window):
		_follow_project(_window)
	else:
		import sys
		sys.excepthook = _excepthook
		_end_remote()                       # the console of a project that was closed
		_window = _create()
		_window.destroyed.connect(_end_remote)
		QtWidgets.QApplication.instance().aboutToQuit.connect(_quit)
		_box = _window
		try:
			import scidavisPanel
			_box = scidavisPanel.embed(_window)       # the console and the panel beside it
		except Exception:
			_excepthook(*__import__("sys").exc_info())
		_start_chosen()
	return _window


def apply_theme():
	"""Refresh console colours/font after a live Light/Dark theme or font change."""
	if not _is_alive(_window):
		return
	try:
		_window.set_default_style(colors="linux" if _is_dark() else "lightbg")
		pal = QtWidgets.QApplication.palette()
		_window.style_sheet = (
			_window.style_sheet + "\nQPlainTextEdit, QTextEdit { background-color: %s; color: %s; "
			"selection-background-color: %s; }"
			% (pal.base().color().name(), pal.text().color().name(), pal.highlight().color().name())
		)
	except Exception:
		_excepthook(*__import__("sys").exc_info())


_builtin_km = None      # the manager of the built-in kernel


def _builtin_manager():
	"""One built-in kernel for the whole program: IPython keeps every kernel until the end, so a kernel for
	each opened project cost 10 MB and two threads that never came back."""
	global _builtin_km
	if _builtin_km is not None:
		del _builtin_km.kernel.frontends[:]       # the console of the project that was closed
		return _builtin_km
	from qtconsole.inprocess import QtInProcessKernelManager
	try:
		# the in-process kernel has no separate IO thread to answer flush(); do not wait 10 s for it
		import ipykernel.iostream
		ipykernel.iostream.OutStream.flush_timeout = 0.05
	except Exception:
		pass

	km = QtInProcessKernelManager()
	try:
		# The stock in-process kernel sends the output of print() from a background IO thread to the
		# GUI, and part of it gets lost. Without that thread (never started) every message is sent
		# at once in the calling thread, so the output always arrives, in order.
		from ipykernel.inprocess.ipkernel import InProcessKernel
		from ipykernel.iostream import IOPubThread
		from traitlets import default

		class _SyncKernel(InProcessKernel):
			@default("iopub_thread")
			def _default_iopub_thread(self):
				return IOPubThread(self._underlying_iopub_socket)

		km.kernel = _SyncKernel(parent=km, session=km.session)
	except Exception:
		km.start_kernel(show_banner=False)
	kernel = km.kernel
	# IPython puts a module of its own in the place of __main__. The program has one: with two, a part of the
	# code goes on working with the window of a project that was closed.
	# At once: a module imported before this would keep the wrong one.
	__import__("sys").modules["__main__"] = __main__
	kernel.gui = "qt"
	kernel.shell.events.register("pre_run_cell", lambda *_: _give_names(kernel.shell.user_ns))
	kernel.shell.events.register("post_run_cell", _after_run)
	kernel.shell.events.register("pre_run_cell", _watch_close)
	kernel.shell.events.register("post_run_cell", _end_watch)
	_builtin_km = km
	return km


def _create():
	import os
	os.environ.setdefault("QT_API", "pyqt6")  # qtconsole / qtpy: use PyQt6
	from qtconsole.rich_jupyter_widget import RichJupyterWidget
	km = _builtin_manager()
	kernel = km.kernel
	kc = km.client()
	kc.start_channels()

	w = _console_class(RichJupyterWidget)()
	w.builtin = (km, kc)
	w.chosen = ""                      # the other Python the user wants for this project
	_attach(w)
	w.kernel_manager = km
	w.kernel_client = kc
	w.set_default_style(colors="linux" if _is_dark() else "lightbg")
	_look(w)
	w.banner = ("IPython console of SciDAVis. The project is live: "
	            "t = table('Table1'); t.col(2); newTable(...); plot(...)\n"
	            "What you type is kept in userdata/console/history.py and in the note IPython_session "
	            "(right click: save to the note).\n")
	_give_names(kernel.shell.user_ns)      # those of the closed window are replaced: _given knows them
	w.executed.connect(lambda msg: _executed(w, msg))
	w.executing.connect(lambda code: _executing(w, code))
	_restore_history(w)
	return w


# A command of the built-in Python runs inside the program, which does not react meanwhile. If the close button of
# a window is pressed, the command is interrupted, and then the program closes as always (with its questions).
_watched = None        # the event that ends the watch over the command that runs now


def _close_pressed():
	"""Is there a click on a close button, Alt+F4 or a request to close among the messages that wait? They stay there."""
	import ctypes
	from ctypes import wintypes
	msg, peek = wintypes.MSG(), ctypes.windll.user32.PeekMessageW
	for kind, value in ((0x00A1, 20), (0x0010, None), (0x0112, 0xF060), (0x0104, 0x73)):
		# WM_NCLBUTTONDOWN HTCLOSE, WM_CLOSE, WM_SYSCOMMAND SC_CLOSE, WM_SYSKEYDOWN F4
		if peek(ctypes.byref(msg), None, kind, kind, 0) and (value is None or msg.wParam == value):
			return True
	return False


def _watch_close(*_):
	global _watched
	import os
	if os.name != "nt" or _watched is not None:
		return
	import ctypes
	import threading
	_watched = over = threading.Event()
	pressed = threading.Event()
	main, api = threading.get_ident(), ctypes.pythonapi

	@ctypes.PYFUNCTYPE(ctypes.c_int, ctypes.c_void_p)
	def look(_):           # in the main thread, between two steps of the command
		if not over.is_set() and _close_pressed():
			pressed.set()
		return 0
	_look_calls.append(look)       # a call may still wait after the command has ended
	del _look_calls[:-50]

	def watch():
		wait = 1.0
		while not over.wait(wait):
			if pressed.is_set():       # from here: raised in look() it would not reach the command
				api.PyThreadState_SetAsyncExc(ctypes.c_ulong(main), ctypes.py_object(KeyboardInterrupt))
				return
			api.Py_AddPendingCall(look, None)
			wait = 0.3
	threading.Thread(target=watch, daemon=True).start()


def _end_watch(*_):
	global _watched
	if _watched is not None:
		_watched.set()
		_watched = None


_look_calls = []


def _look(w):
	"""The colours and the font of the program (the stock dark style is pure black with a green prompt)
	and a menu entry that puts the commands into the note."""
	from PyQt6 import QtGui, QtCore
	pal = QtWidgets.QApplication.palette()
	try:
		w.style_sheet = (w.style_sheet + "\nQPlainTextEdit, QTextEdit { background-color: %s; color: %s; "
		                 "selection-background-color: %s; }"
		                 % (pal.base().color().name(), pal.text().color().name(), pal.highlight().color().name()))
		f = QtGui.QFontDatabase.systemFont(QtGui.QFontDatabase.SystemFont.FixedFont)
		f.setPointSize(10)
		w.font = f
	except Exception:
		_excepthook(*__import__("sys").exc_info())
	orig = w._context_menu_make

	def menu(pos):
		m = orig(pos)
		m.addSeparator()
		a = m.addAction(_t("save_note", SESSION_NOTE))
		a.triggered.connect(save_to_note)
		_python_menu(m)
		return m
	w._context_menu_make = menu


def save_to_note():
	"""Ask the program to put the commands typed so far into the project note (done from its event loop)."""
	import __main__ as M
	from PyQt6 import QtCore
	QtCore.QTimer.singleShot(0, scidavisConsole.of(M.app).save_note)


def _after_run(result):
	if not result.info.store_history:       # code of a note, see run_note()
		return
	try:
		record(result.info.raw_cell, from_note=_keep_focus)
	except Exception:
		_excepthook(*__import__("sys").exc_info())


def _restore_history(w):
	"""Up/Down also reach the commands of earlier sessions. The kernel sends its own (short) history
	after the start and the console replaces its list with it; ours is used instead."""
	old = load_history()
	if not old:
		return
	orig = w._set_history

	def merged(items):      # the kernel's list is only sent once, at the start, before anything is typed
		orig(load_history())
	w._set_history = merged
	orig(old)


def run_b64(data):
	"""Run code sent from a note (base64 of UTF-8 text): it is shown and executed as if typed.
	The focus stays where it is, so the note can be edited on."""
	import base64
	from PyQt6 import QtCore
	global _first_run
	code = base64.b64decode(data).decode("utf-8")

	def go():
		global _keep_focus
		if not _is_alive(_window):
			return
		if _window.remote is not None:
			_window._waiting.append(code)       # the program does not stand still while another Python works
			if len(_window._waiting) == 1:
				_next_cell(_window)
			return
		_keep_focus = True
		try:
			_window.execute(code, interactive=True)
		except Exception:
			_keep_focus = False
			_excepthook(*__import__("sys").exc_info())

	# Not from inside this call: while a script runs, sys.stdout belongs to the script and the
	# console would lose the output of the code. The first time, the console is still starting.
	QtCore.QTimer.singleShot(1200 if _first_run else 0, go)
	_first_run = False


_keep_focus = False
_first_run = True


def _refocus(w):
	"""A command may open a table or a graph, which takes the focus; give it back to the console."""
	from PyQt6 import QtCore, QtWidgets
	global _keep_focus
	if _keep_focus:      # code sent from a note: leave the focus in the note
		_keep_focus = False
		return

	def back():
		if not _is_alive(w) or not w.isVisible():
			return
		p = QtWidgets.QWidget.parentWidget(w)
		while p is not None and not isinstance(p, QtWidgets.QMdiSubWindow):
			p = p.parentWidget()
		if p is not None and p.mdiArea() is not None:      # console shown as a tab
			p.mdiArea().setActiveSubWindow(p)
		w._control.setFocus()
	QtCore.QTimer.singleShot(0, back)
	QtCore.QTimer.singleShot(200, back)    # once more, after a new window has finished appearing


# ---- a kernel in another Python ------------------------------------------------------------------
TEXTS = {
	"save_note": "Save the commands to the note %s",
	"builtin": "Built-in Python",
	"python": "Python of the console",
	"choose": "Choose...",
	"restart": "Restart the kernel",
	"interrupt": "Interrupt",
	"now": "Python of the console: %s",
	"names": "table(), newTable(), plot() ... work with the open project.",
	"failed": "This Python does not work as the kernel of the console:",
	"missing": "There is no Python there any more: %s",
	"need": "ipykernel is not installed there. In a terminal:",
	"back": "The console uses the built-in Python.",
	"ended": "The Python of the console was stopped or changed.",
	"aborted": "Not run: the code before it ended with an error.",
	"picture": "(the picture is in the IPython console)",
	"dropped": "%d cell(s) of the note were not run after the error.",
}


def _t(key, *args):
	import scidavisPlugins
	return scidavisPlugins.translator(__file__)(TEXTS[key], *args)


def _retranslate(w):
	"""The language of the program was changed: the lines the console has written itself follow it."""
	import scidavisPlugins as sp
	from PyQt6 import QtGui
	old, new = w.language, sp.lang()
	if old == new:
		return
	w.language = new
	import os
	folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lang")
	a, b = ({k: sp._read_texts(folder, code).get(s) or s for k, s in TEXTS.items()} for code in (old, new))
	pairs = [(a["now"] % a["builtin"], b["now"] % b["builtin"])]
	# up to the path in the line
	pairs += [(a[k].split("%")[0], b[k].split("%")[0]) for k in ("now", "names", "failed", "missing", "need", "back")]
	block = w._control.document().begin()
	while block.isValid():
		for x, y in pairs:
			if x != y and block.text().startswith(x):
				c = QtGui.QTextCursor(block)
				c.setPosition(block.position() + len(x), QtGui.QTextCursor.MoveMode.KeepAnchor)
				c.insertText(y)
				break
		block = block.next()


def _console_class(base):
	from scidavisRemote import MARK

	class SciDAVisJupyterWidget(base):
		"""The console; remote is the Kernel of another Python or None for the built-in kernel."""
		remote = None
		server = None
		builtin = None
		keep_text = False
		var_rows = None
		language = ""            # of the lines written so far

		def __init__(self, *a, **kw):
			self._waiting = []
			self._notes = {}         # id of the request -> run of a note, see run_note()
			self._note_now = None    # the run that is being sent: the built-in kernel answers before the id is known
			self._note_replied = {}  # run -> did it end well; it is over when its output has come too
			super().__init__(*a, **kw)
			import scidavisPlugins
			self.language = scidavisPlugins.lang()

		def changeEvent(self, event):
			super().changeEvent(event)
			if event.type() == event.Type.LanguageChange and self.language:
				_retranslate(self)

		def _handle_input_request(self, msg):
			prompt = msg["content"]["prompt"]
			if self.remote is None or not prompt.startswith(MARK):
				return super()._handle_input_request(msg)
			client, had = self.kernel_client, self._control.hasFocus()
			answer = self.server.answer(prompt[len(MARK):])
			if client is self.kernel_client:       # not changed while the call ran
				client.input(answer)
				if had and not self._control.hasFocus():
					_focus_back(self)              # the call opened a window

		def _dispatch(self, msg):
			parent = msg["parent_header"].get("msg_id")
			run = self._notes.get(parent)
			if run is None and self._note_now is not None and parent not in self._request_info["execute"]:
				run = self._note_now
			if run is None or msg["msg_type"] == "input_request" and msg["content"]["prompt"].startswith(MARK):
				return super()._dispatch(msg)
			picture = _note_message(self, run, msg)
			if picture:                                    # the note is text: pictures go to the console
				super()._dispatch(msg)

		def end_notes(self, text):
			"""The kernel is gone: its runs will not answer."""
			runs = set(self._notes.values())
			self._notes.clear()
			self._note_replied.clear()
			for run in runs:
				_note_call("noteRunOutput", run, text)
				_note_call("noteRunFinished", run, False)

		def reset(self, clear=False):
			# a change or a restart of the kernel does not wipe the text of the console
			super().reset(clear=clear and not self.keep_text)

		def _handle_kernel_restarted(self, died=True):
			self._waiting.clear()
			self.end_notes(_t("ended"))
			self.server = _new_server()
			self.var_rows = None
			self._prompt_requested = False
			super()._handle_kernel_restarted(died)
	return SciDAVisJupyterWidget


def _new_server():
	import scidavisRemote
	return scidavisRemote.Server()


def _executing(w, code):
	if w.remote is not None:            # the built-in kernel tells it itself, see _after_run
		global _keep_focus
		try:
			record(code, from_note=_keep_focus)
		except Exception:
			_excepthook(*__import__("sys").exc_info())
		_keep_focus = False


def _executed(w, msg):
	if w.remote is None:
		_refocus(w)
		return
	refresh_variables()
	if w._waiting and msg["content"].get("status") != "ok":
		n = len(w._waiting)
		w._waiting.clear()
		w._append_plain_text(_t("dropped", n) + "\n", before_prompt=True)


def _next_cell(w):
	global _keep_focus
	if not _is_alive(w) or not w._waiting:
		return
	from PyQt6 import QtCore
	if w.remote is None:
		w._waiting.clear()
		return
	if w._executing or w._reading or getattr(w, "_starting", False) or not w.remote.is_ready or not w._previous_prompt_obj:
		QtCore.QTimer.singleShot(50, lambda: _next_cell(w))
		return
	_keep_focus = True
	w.execute(w._waiting.pop(0))
	if w._waiting:
		QtCore.QTimer.singleShot(50, lambda: _next_cell(w))


def _focus_back(w):
	global _keep_focus
	keep, _keep_focus = _keep_focus, False
	_refocus(w)
	_keep_focus = keep


def refresh_variables():
	"""Ask the kernel of another Python for its variables (for the side panel)."""
	w = _window
	if not _is_alive(w) or w.remote is None or not w.remote.is_ready or w._executing:
		return

	def got(r):
		import ast
		import json
		try:
			w.var_rows = [tuple(x) for x in json.loads(ast.literal_eval(r["data"]["text/plain"]))]
		except Exception:
			w.var_rows = []
	w._silent_exec_callback("__import__('scidavis_kernel').variables()", got)


# ---- notes that run in the kernel of the console --------------------------------------------------
def run_note(run, data):
	"""Run code of a note (base64 of UTF-8 text) in the kernel of the console. The console does not show it;
	the output goes back to the note, to the run with this number. The console may be closed."""
	import base64
	from PyQt6 import QtCore
	code = base64.b64decode(data).decode("utf-8")

	def go():
		try:
			w = create()
			w._note_now = run
			w._note_replied.pop(run, None)
			try:
				mid = w.kernel_client.execute(code, silent=False, store_history=False, allow_stdin=True)
			finally:
				w._note_now = None
			if w._note_replied.get(run) != "over":
				w._notes[mid] = run
			else:
				del w._note_replied[run]
		except Exception as e:
			_note_call("noteRunOutput", run, "%s: %s" % (type(e).__name__, e))
			_note_call("noteRunFinished", run, False)
	QtCore.QTimer.singleShot(0, go)       # not from inside a script, see run_b64()


def stop_notes():
	if _is_alive(_window) and _window.remote is not None:
		_window.interrupt_kernel()


def _note_call(name, run, value):
	from PyQt6 import QtCore
	for a in QtWidgets.QApplication.topLevelWidgets():
		if a.metaObject().className() == "ApplicationWindow":       # any of them, it finds the note by the number
			QtCore.QMetaObject.invokeMethod(a, name, QtCore.Qt.ConnectionType.DirectConnection, QtCore.Q_ARG(int, run),
			                                QtCore.Q_ARG(type(value), value))
			return


def _plain(text):
	"""Without colours, and only the last state of a progress bar."""
	import re
	text = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", text).replace("\r\n", "\n")
	return re.sub(r"[^\n]*\r", "", text)


def _note_message(w, run, msg):
	"""An answer of the kernel to the run of a note. Returns True if the console should show it (a picture)."""
	kind, c = msg["msg_type"], msg["content"]
	out = lambda text: _note_call("noteRunOutput", run, _plain(text))
	if kind == "stream":
		out(c["text"])
	elif kind == "execute_result":
		out(c["data"].get("text/plain", "") + "\n")
	elif kind == "display_data":
		picture = any(k.startswith("image/") for k in c["data"])
		out(c["data"].get("text/plain", "") + (" " + _t("picture") if picture else "") + "\n")
		return picture
	elif kind == "error":
		out("\n".join(c["traceback"]) + "\n")
	elif kind == "input_request":
		mode = QtWidgets.QLineEdit.EchoMode.Password if c.get("password") else QtWidgets.QLineEdit.EchoMode.Normal
		client = w.kernel_client
		text, _ = QtWidgets.QInputDialog.getText(QtWidgets.QApplication.activeWindow(), "Python", c["prompt"], mode)
		if client is w.kernel_client:
			client.input(text)
	elif kind == "execute_reply":
		for p in c.get("payload") or ():
			if p.get("source") == "page":                # help: t.col?
				out(p["data"].get("text/plain", "") + "\n")
		if c["status"] == "aborted":
			out(_t("aborted") + "\n")
		_note_part(w, run, msg, c["status"] == "ok")
	elif kind == "status" and c["execution_state"] == "idle":
		_note_part(w, run, msg, None)
	return False


def _note_part(w, run, msg, ok):
	"""The reply and the end of the output come by two ways, in any order; the built-in kernel sends only the reply."""
	seen = w._note_replied.get(run)
	if ok is None and seen is None and w.remote is not None:
		w._note_replied[run] = "output"
		return
	if ok is not None and seen != "output" and w.remote is not None:
		w._note_replied[run] = ok
		return
	if ok is None:
		if not isinstance(seen, bool):
			return
		ok = seen
	w._note_replied[run] = "over"
	for k in [k for k, r in w._notes.items() if r == run]:
		del w._notes[k]
		w._note_replied.pop(run, None)
	_note_call("noteRunFinished", run, ok)
	refresh_variables()


def _project_file(app=None):
	"""The file of the open project, "" if it was not saved yet."""
	import os
	try:
		p = str((app or __main__.app).property("projectFile") or "")
	except Exception:
		return ""
	return p if os.path.isabs(p) and os.path.isfile(p) else ""


def _project_dir():
	import os
	from PyQt6 import QtCore
	p = _project_file()
	if p:
		return os.path.dirname(p)
	return QtCore.QStandardPaths.writableLocation(QtCore.QStandardPaths.StandardLocation.DocumentsLocation)


def current_python():
	"""The interpreter of the kernel, "" for the built-in one."""
	return _window.remote.python if _is_alive(_window) and _window.remote is not None else ""


def use_python(path="", remember=True):
	"""Give the console a kernel in the Python `path` (an interpreter or a folder of an environment), "" = built-in.
	The variables of the kernel used before are gone (those of the built-in one stay). Returns True if it was started."""
	import html
	import scidavisKernels as K
	import scidavisRemote
	w = create()
	python = K.python_of(path)
	if path and not python:
		_say(w, _t("missing", path))
		return False
	if remember:
		w.chosen = python
		K.remember(_project_file(w.project_window), python)
	old = w.remote
	kernel = None
	if python:
		kernel = K.Kernel(python, _project_dir(), scidavisRemote.boot())
		try:
			kernel.start()
		except OSError as e:
			kernel.shutdown()
			_say(w, _t("failed") + "\n" + python + "\n" + str(e))
			return False
	w.keep_text = True
	w._waiting.clear()
	w.end_notes(_t("ended"))
	w.remote, w.server, w.var_rows = kernel, _new_server() if kernel else None, None
	if kernel:
		w.in_prompt = "[%s] " % html.escape(K.label(python)).replace("%", "%%") + _in_prompt()
		kernel.failed.connect(lambda text: _kernel_failed(w, kernel, text))
		km, kc = kernel, kernel.client()
	else:
		w.in_prompt = _in_prompt()
		km, kc = w.builtin
	w._executing = False
	w._reading = w._prompt_requested = False
	w._request_info["execute"] = {}
	_say(w, _t("now", python or _t("builtin")) + ("\n" + _t("names") if kernel else ""), prompt=False)
	w.kernel_manager = km
	w.kernel_client = kc
	if old is not None:
		old.shutdown()
	global _remote
	_remote = kernel
	return True


def _in_prompt():
	from qtconsole.jupyter_widget import default_in_prompt
	return default_in_prompt


def _say(w, text, prompt=True):
	w._append_plain_text("\n" + text + "\n", before_prompt=False)
	if prompt and not w._executing:
		w._show_interpreter_prompt()


def _kernel_failed(w, kernel, text):
	import scidavisKernels as K
	if not _is_alive(w) or w.remote is not kernel:
		return
	info = K.probe(kernel.python, timeout=20)
	if K.problem(info) == "ipykernel":
		why = _t("need") + "\n" + K.install_command(kernel.python, info)
		if info.get("why"):
			why = info["why"] + "\n" + why
	else:
		why = text
	text = _t("failed") + "\n" + kernel.python + "\n" + why + "\n" + _t("back")
	w.end_notes(text)
	use_python("", remember=False)
	_say(w, text)


def _start_chosen():
	"""The Python chosen for this project; a new project, or a Python that is gone: the built-in one."""
	try:
		import scidavisKernels as K
		path = K.python_for(_project_file(_window.project_window))
		if path:
			_window.chosen = path
			use_python(path, remember=False)
	except Exception:
		_excepthook(*__import__("sys").exc_info())


def _attach(w):
	"""The project window the console works with."""
	w.project_window = app = getattr(__main__, "app", None)
	if app is not None:      # the title changes when the project is saved, also under another name
		app.windowTitleChanged.connect(lambda *_: w.project_window is app and _remember_saved(w))


def _follow_project(w):
	"""A project was opened while the window of the previous one is still there: the console went over to it."""
	app = getattr(__main__, "app", None)
	if app is None or app is w.project_window:
		return
	import scidavisKernels as K
	_attach(w)
	w.chosen = K.python_for(_project_file(app))
	now = current_python()
	if w.chosen != now and not (w.chosen and now and K.same(w.chosen, now)):
		use_python(w.chosen, remember=False)


def _remember_saved(w):
	"""The project got a file, or another one, after its Python was chosen."""
	if _is_alive(w) and w.chosen:
		import scidavisKernels as K
		K.remember(_project_file(w.project_window), w.chosen)


_remote = None     # the kernel in another Python, if it runs; it must not outlive its console


def _end_remote(*_):
	global _remote
	old, _remote = _remote, None
	if old is not None:
		old.shutdown()


def _quit():
	_end_remote()


def choose_python():
	"""The dialog with the list of Pythons."""
	import scidavisKernelDialog
	return scidavisKernelDialog.show()


def _python_menu(menu):
	import scidavisKernels as K
	sub = menu.addMenu(_t("python"))
	now = current_python()
	paths = [""] + [p for p in K.load()["own"] if K.python_of(p)]
	if now and not any(p and K.same(p, now) for p in paths):
		paths.append(now)
	for p in paths:
		a = sub.addAction(K.label(p) + "   " + p if p else _t("builtin"))
		a.setCheckable(True)
		a.setChecked(p == now or bool(p and now) and K.same(p, now))
		a.triggered.connect(lambda _=False, q=p: use_python(q))
	sub.addSeparator()
	sub.addAction(_t("choose")).triggered.connect(lambda *_: choose_python())
	if now:
		sub.addAction(_t("interrupt")).triggered.connect(lambda *_: _window.interrupt_kernel())
		sub.addAction(_t("restart")).triggered.connect(lambda *_: _window.request_restart_kernel())
