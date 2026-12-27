"""Plugins of SciDAVis: folders <app>/plugins/<id>/ with a plugin.json and Python code.

The program reads the plugin.json files itself (menu entries, names, translations) and calls
run(id, call) when a menu entry of a plugin is chosen. A plugin is imported only then, so an
unused plugin costs nothing at start-up.

plugin.json (see plugins/README.md in the sources):
    {"id": "peaks", "name": {"en": "...", "uk": "..."}, "version": "1.0.0", "scidavis": "3.5",
     "module": "peaks", "actions": [{"id": "open", "menu": "analysis", "call": "open_dialog",
     "text": {"en": "Find &peaks...", "uk": "..."}, "tooltip": {...}}]}

The plugin folder is put on sys.path, so "module" is a package or a .py file inside it, and
"call" is a function of that module ("dialog.open_dialog" = function open_dialog of the
submodule dialog). Helpers for plugin code: lang(), tr(), main_window(), tables(), table(),
column_values(), add_column(), message().
"""
import importlib
import json
import os
import sys

__all__ = ["window", "data_dir", "plugins_dir", "plugin_dir", "info", "run", "lang", "tr", "main_window", "tables", "table",
           "column_values", "add_column", "message"]


def app_dir():
    """Folder of the program; this file is in its subfolder pylib."""
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def plugins_dir():
    return os.path.join(app_dir(), "plugins")


def plugin_dir(pid):
    return os.path.join(plugins_dir(), pid)


def data_dir(pid):
    """Folder for what a plugin writes: <program>/userdata/<id>, in AppDataLocation if the program's folder is
    read-only. Not in the folder of the plugin: that one is deleted when the plugin is updated or removed."""
    base = app_dir()
    if not os.access(base, os.W_OK):
        from PyQt6 import QtCore
        base = QtCore.QStandardPaths.writableLocation(QtCore.QStandardPaths.StandardLocation.AppDataLocation) or base
    d = os.path.join(base, "userdata", pid)
    os.makedirs(d, exist_ok=True)
    return d


def share_modules():
    """Scripts can import the modules of the plugins ("import scidavisTools"). Their folders go to the end
    of sys.path: a plugin cannot hide a module of Python or of the program."""
    d = plugins_dir()
    for pid in sorted(os.listdir(d)) if os.path.isdir(d) else ():
        if os.path.isfile(os.path.join(d, pid, "plugin.json")) and os.path.join(d, pid) not in sys.path:
            sys.path.append(os.path.join(d, pid))
            try:
                _module(pid)
            except (OSError, ValueError, AttributeError):
                pass                 # the list of plugins shows what is wrong with it



def info(pid):
    with open(os.path.join(plugin_dir(pid), "plugin.json"), encoding="utf-8") as f:
        return json.load(f)


_modules = {}        # plugin -> its module; the hook "unload" comes when the files may be gone


def _module(pid):
    if pid not in _modules:
        _modules[pid] = info(pid).get("module") or pid
    return _modules[pid]


def _resolve(module, call):
    """module "symreg", call "dialog.open_dialog" -> symreg.dialog.open_dialog"""
    obj = importlib.import_module(module)
    path = module
    for part in call.split("."):
        if hasattr(obj, part):
            obj = getattr(obj, part)
        else:
            path += "." + part
            obj = importlib.import_module(path)
    return obj


_callers = []        # windows of the program that call a plugin now


def window():
    """The window of the program where the menu entry was chosen or the event happened (there may be several)."""
    from PyQt6 import sip
    return _callers[-1] if _callers and not sip.isdeleted(_callers[-1]) else main_window()


def _window_with(owner):
    from PyQt6 import QtWidgets
    for w in QtWidgets.QApplication.topLevelWidgets():
        if w.property("windowId") == owner:
            return w


def hook(pid, call, *args, owner=""):
    """An event of the program ("hooks" in plugin.json) for a plugin that is in use: it is not loaded for this."""
    if _module(pid) not in sys.modules:
        return None
    try:
        return _call(_module(pid), call, args, owner)
    except Exception:
        _show_error(*sys.exc_info())


def run(pid, call, *args, owner=""):
    d = plugin_dir(pid)
    if not os.path.isfile(os.path.join(d, "plugin.json")):
        raise RuntimeError("plugin '%s' is not installed (%s)" % (pid, d))
    if d not in sys.path:
        sys.path.insert(0, d)
    return _call(_module(pid), call, args, owner)


def _call(module, call, args, owner):
    fn = _resolve(module, call)
    if not callable(fn):
        return fn
    w = _window_with(owner) if owner else None
    if w is None:
        return fn(*args)
    _callers.append(w)
    try:
        return fn(*args)
    finally:
        _callers.pop()


# ---- helpers for plugin code -----------------------------------------------------------------
def lang():
    """Language of the program: "en", "uk", "ru", ... (Language= in scidavis.ini)."""
    try:
        from PyQt6 import QtCore
        app = QtCore.QCoreApplication.instance()
        now = str(app.property("scidavisLanguage") or "") if app is not None else ""
        if now:                      # the ini gets a language chosen in the settings only later
            return now.lower().split("_")[0]
        ini = os.path.join(app_dir(), "scidavis.ini")
        if os.path.exists(ini):
            with open(ini, encoding="utf-8", errors="replace") as f:
                for line in f:
                    if line.startswith("Language="):
                        return line.split("=", 1)[1].strip().lower().split("_")[0] or "en"
        v = str(QtCore.QSettings("SciDAVis", "SciDAVis").value("General/Language", "")).strip().lower()
        return v.split("_")[0] or "en"
    except Exception:
        return "en"


def tr(texts, *args):
    """tr({"en": "Table %s", "de": "Tabelle %s"}, name) - text in the language of the program; see also translator()."""
    if isinstance(texts, str):
        s = texts
    else:
        s = texts.get(lang()) or texts.get("en") or next(iter(texts.values()))
    return s % args if args else s


_texts = {}        # (folder, language) -> {English: translation}


def _read_texts(folder, code):
    """<folder>/<code>.json; for "pt-br" also pt.json. Without the file the texts stay English."""
    import json
    if (folder, code) not in _texts:
        d = {}
        for c in (code.split("-")[0], code):
            try:
                with open(os.path.join(folder, c + ".json"), encoding="utf-8-sig") as f:
                    d.update(json.load(f))
            except FileNotFoundError:
                pass
            except (OSError, ValueError, TypeError) as e:
                print("%s/%s.json: %s" % (folder, c, e))
        _texts[folder, code] = d
    return _texts[folder, code]


def translator(where=None):
    """T = translator(__file__); T("Table %s", name) - English text of the code in the language of the program.
    The translations are in lang/uk.json, lang/ru.json ... of the plugin: {"Table %s": "..."}.
    Without an argument: texts of the program itself, pylib/lang/*.json."""
    d = os.path.dirname(os.path.abspath(where or __file__))
    folder = os.path.join(d if os.path.isdir(os.path.join(d, "lang")) else os.path.dirname(d), "lang")

    def translate(text, *args):
        s = _read_texts(folder, lang()).get(text) or text
        return s % args if args else s
    return translate


def mark(text):
    """N = mark; N("Line") marks a text that is translated later, with T(variable)."""
    return text


T = translator()
_error_box = None


def _show_error(tp, val, tb):
    """sys.excepthook: an error in a button or a timer of a script is shown; the program goes on."""
    import sys
    import traceback
    global _error_box
    text = "".join(traceback.format_exception(tp, val, tb))
    try:
        sys.stderr.write(text)
    except Exception:
        pass
    try:
        from PyQt6 import QtCore, QtWidgets, sip
        app = QtWidgets.QApplication.instance()
        if app is None or QtCore.QThread.currentThread() != app.thread():
            return
        if _error_box is not None and not sip.isdeleted(_error_box) and _error_box.isVisible():
            return      # a timer can fail many times in a second: one box is enough
        box = QtWidgets.QMessageBox(QtWidgets.QMessageBox.Icon.Critical, "Python", T("An error in a script or a plugin. The program goes on and the project stays open.")
            + "\n\n" + "".join(traceback.format_exception_only(tp, val)).strip(),
            QtWidgets.QMessageBox.StandardButton.Ok, QtWidgets.QApplication.activeModalWidget() or main_window())
        box.setObjectName("scriptError")
        box.setDetailedText(text)
        box.setAttribute(QtCore.Qt.WidgetAttribute.WA_DeleteOnClose)
        _error_box = box
        box.open()
    except Exception:
        pass


def install_error_hook():
    import sys
    sys.excepthook = _show_error


def main_window():
    """The main window of SciDAVis (parent for dialogs)."""
    from PyQt6 import QtWidgets
    best = None
    for w in QtWidgets.QApplication.topLevelWidgets():
        if isinstance(w, QtWidgets.QMainWindow) and w.metaObject().className() == "ApplicationWindow" and w.isVisible():
            area = w.findChild(QtWidgets.QMdiArea)
            if area is not None and area.subWindowList():
                return w
            best = best or w
    return best


def tables():
    """Tables of the project (objects of the scripting API)."""
    import __main__
    try:
        return [w for w in __main__.app.windows() if type(w).__name__ == "Table"]
    except Exception:
        return []


def table(name):
    for t in tables():
        if t.name() == name:
            return t
    return None


def column_values(t, col):
    """numpy array of a column (1-based number or name); empty cells are NaN."""
    return t.col(col)


def add_column(t, name, values):
    """Append a column with a name that is not used yet; NaN = empty cell. Returns the name."""
    names = t.names()
    base, k, final = name, 1, name
    while final in names:
        k += 1
        final = "%s_%d" % (base, k)
    n = t.numCols()
    t.setNumCols(n + 1)
    t.column(n).setName(final)
    t.setCol(n + 1, [float(v) for v in values])
    return final


def message(text, title="SciDAVis", parent=None):
    from PyQt6 import QtWidgets
    QtWidgets.QMessageBox.information(parent or main_window(), title, text)


# ---- steps of the journal (Scripting > Record steps to a journal) --------------------------------
def _invoke(obj, method, *args):
    from PyQt6 import QtCore
    # PyQt6 raises RuntimeError itself if there is no such slot
    QtCore.QMetaObject.invokeMethod(obj, method, QtCore.Qt.ConnectionType.DirectConnection,
                                    *[QtCore.Q_ARG(type(a), a) for a in args])


def import_table(name, source):
    """New table from a text file; source is the JSON text with the file and its format."""
    import __main__
    path = json.loads(source).get("file", "")
    if not os.path.isfile(path):
        raise FileNotFoundError(path)
    _invoke(__main__.app, "importLinked", name, source)
    return table(name)


def _table(name):
    t = table(name)
    if t is None:
        raise ValueError("there is no table %s" % name)
    return t


def set_formula(name, column, formula, language="muParser"):
    """Put a formula into a column and calculate it in the given language ("muParser", "Python")."""
    import __main__
    t = _table(name)
    if column not in t.names():
        t.setNumCols(t.numCols() + 1)
        t.column(t.numCols() - 1).setName(column)
    _invoke(__main__.app, "applyColumnFormula", name, column, formula, language)


def rename(old, new):
    """Rename a table or a graph; a graph that was not made again is skipped."""
    import __main__
    for w in __main__.app.windows():
        if w.name() == old and old != new:
            w.setName(new)


def rename_column(name, old, new):
    """Rename a column; a missing one is added (columns added by hand are not a step of their own)."""
    t = _table(name)
    if old in t.names():
        t.column(old).setName(new)
    elif new not in t.names():
        t.setNumCols(t.numCols() + 1)
        t.column(t.numCols() - 1).setName(new)


def reload_table(name):
    """Read the source file of an imported table again."""
    import __main__
    _table(name)
    _invoke(__main__.app, "reloadTableByName", name)


def fit(graph, curve, formula, parameters, start, x_from, x_to):
    """Nonlinear fit of a curve of a graph window; returns (values, errors). Without the graph the
    curve (its name is "table_column") is plotted first."""
    import __main__ as M
    g = M.app.graph(graph)
    if g is None:
        t, column = next(((t, c) for t in tables() for c in t.names() if t.name() + "_" + c == curve), (None, None))
        if t is None:
            raise ValueError("there is no graph %s and no data for the curve %s" % (graph, curve))
        g = M.app.plot(t, column, 1)
        if g.name() != graph:
            g.setName(graph)
    layer = next((la for la in g.layers() if la.curve(curve) is not None), None)
    if layer is None:
        raise ValueError("there is no curve %s in graph %s" % (curve, graph))
    f = M.NonLinearFit(layer, curve, x_from, x_to)
    f.setParameters(*parameters)
    f.setFormula(formula)
    f.setInitialValues(*start)
    f.fit()
    return f.results(), f.errors()


share_modules()
