"""Regressions: a change of the scripting language in the middle of things, windows made by
a script, messages of (de)convolution, start value of the exponential fit dialog, symbolic regression on a table."""
import os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *
from PyQt6 import QtCore, QtGui, QtWidgets

DIRECT = QtCore.Qt.ConnectionType.DirectConnection


def lang(name):
    return QtCore.QMetaObject.invokeMethod(M.app, "setScriptingLang", DIRECT,
                                           QtCore.Q_RETURN_ARG(bool), QtCore.Q_ARG(str, name))


def events(ms=100):
    loop = QtCore.QEventLoop()
    QtCore.QTimer.singleShot(ms, loop.quit)
    loop.exec()


def run_note(name, code):
    n = M.newNote(name)
    n.setText(code)
    n.executeAll()
    return n


SWITCH = """from PyQt6 import QtCore as C, QtWidgets as W
import __main__ as M
def s(l): C.QMetaObject.invokeMethod(M.app, "setScriptingLang", C.Qt.ConnectionType.DirectConnection, C.Q_ARG(str, l))
"""


def closing(cls, res):
    """Read the text of the message box that is about to open, then close it."""
    def go():
        for w in QtWidgets.QApplication.topLevelWidgets():
            if isinstance(w, cls) and w.isVisible():
                res.append(w)
                res.append(w.text() if hasattr(w, "text") else "")
                w.close()
    QtCore.QTimer.singleShot(300, go)


def tests():
    @case
    def there_and_back():
        for _ in range(3):
            check("to muParser", lang("muParser")); events(); print("x" * 100)
            check("to Python", lang("Python")); events(); print("x" * 100)

    @case
    def output_object_of_a_dead_script():
        run_note("keep.py", "import sys\nimport __main__ as M\nM.kept_out = sys.stdout\n")
        lang("muParser"); events(); lang("Python"); events()
        try:
            for _ in range(100):
                M.kept_out.write("y" * 100)
            err = None
        except RuntimeError as e:
            err = e
        check("writing to it is an exception, not a crash", err is not None)

    @case
    def note_changes_the_language_twice():
        run_note("twice.py", SWITCH + "s('muParser')\nprint('a')\ns('Python')\nprint('b')\nM.twice = 1\n")
        events()
        check("the note ran to its end", getattr(M, "twice", 0) == 1)

    @case
    def note_changes_the_language_with_events():
        ev = "W.QApplication.processEvents()\n"
        run_note("events.py", SWITCH + "s('muParser')\n" + ev * 3 + "s('Python')\n" + ev * 3 + "print('b')\nM.withev = 1\n")
        events()
        check("the note with processEvents ran to its end", getattr(M, "withev", 0) == 1)

    @case
    def console_changes_the_language():
        lang("Python"); events()
        edits = [e for e in M.app.findChildren(QtWidgets.QLineEdit) if "Enter" in e.placeholderText()]
        check("console input found", len(edits) == 1, len(edits))
        M.lang_from_console = lambda: lang("muParser")
        edits[0].setText("__import__('__main__').lang_from_console()")
        edits[0].returnPressed.emit()
        events()
        lang("Python"); events()
        edits[0].setText("__import__('__main__').console_ok = 5")
        edits[0].returnPressed.emit()
        check("the console works after it", getattr(M, "console_ok", 0) == 5)

    @case
    def commands_that_need_python_after_muparser():
        # everything in one go: the change events of the languages are still in the queue
        lang("muParser"); lang("Python"); lang("muParser")
        M.app.findChild(QtGui.QAction, "plugin_console_tab").trigger()
        events(500)
        consoles = lambda: [w for w in QtWidgets.QApplication.allWidgets()
                            if type(w).__name__.endswith("JupyterWidget") or "IPython" in type(w).__name__]
        check("IPython console opened after muParser", len(consoles()) >= 1)
        lang("muParser"); events(); print("x" * 100)
        M.app.findChild(QtGui.QAction, "plugin_console_tab").trigger()
        events(300)
        check("and once more", len(consoles()) >= 1)
        lang("muParser"); events()
        a = [a for a in M.app.findChildren(QtGui.QAction) if a.objectName() == "plugin_errprop_open"]
        shown = []

        def shut():
            for w in QtWidgets.QApplication.topLevelWidgets():
                if isinstance(w, QtWidgets.QDialog) and w.isVisible():
                    shown.append(type(w).__name__); w.close()
        QtCore.QTimer.singleShot(400, shut)
        a[0].trigger(); events(600)
        check("a plugin opens after muParser", shown and "QMessageBox" not in shown, shown)

    @case
    def new_table_is_the_active_window():
        M.newGraph("other"); events()
        t = M.newTable("fresh", 2, 5); events()
        a = M.app.findChildren(QtWidgets.QMdiArea)[0].activeSubWindow()
        check("a table made by a script is shown", t.isVisible())
        check("a table made by a script is active", a is not None and a.windowTitle().startswith("fresh"),
              a and a.windowTitle())

    @case
    def convolution_messages():
        t = M.newTable("conv", 2, 32)
        for r in range(1, 33):
            t.setCell(1, r, r); t.setCell(2, r, 1)
        res = []
        closing(QtWidgets.QMessageBox, res)
        M.Convolution(t, "conv_1", "conv_2")
        check("a long response is refused", len(res) == 2, res)
        check("the message has the sizes", res and res[1].count("32") == 2, res)

    @case
    def deconvolution_hint():
        t = M.newTable("dec", 2, 64)
        for r in range(1, 65):
            t.setCell(1, r, math.exp(-((r - 30) / 5.0) ** 2))
        for r in range(1, 16):
            t.setCell(2, r, math.exp(-((r - 8) / 3.0) ** 2))
        logs = lambda: "".join(e.toPlainText() for e in M.app.findChildren(QtWidgets.QTextEdit))
        before = logs()
        M.Deconvolution(t, "dec_1", "dec_2").run()
        after = logs()
        check("smooth response: hint in the results log", len(after) > len(before) + 80, (len(before), len(after)))
        t2 = M.newTable("dec2", 2, 64)
        for r in range(1, 65):
            t2.setCell(1, r, math.sin(r))
        for r, v in ((1, 0.1), (2, 1.0), (3, 0.1)):
            t2.setCell(2, r, v)
        before = logs()
        M.Deconvolution(t2, "dec2_1", "dec2_2").run()
        check("good response: no hint", len(logs()) == len(before), (len(before), len(logs())))

    @case
    def exponential_dialog_start():
        t = M.newTable("ex", 2, 30)
        for r in range(1, 31):
            t.setCell(1, r, (r - 1) * 0.2); t.setCell(2, r, 5 * math.exp(-(r - 1) * 0.2) + 0.1)
        M.plot(t, "ex_2", 2); events()
        QtCore.QMetaObject.invokeMethod(M.app, "showExpDecayDialog", DIRECT); events()
        d = [w for w in QtWidgets.QApplication.topLevelWidgets() if w.metaObject().className() == "ExpDecayDialog"]
        check("exponential dialog opened", len(d) == 1, len(d))
        texts = [e.text() for e in d[0].findChildren(QtWidgets.QLineEdit)]
        near("start is the first x", float(texts[-1]), 0.0)
        d[0].close()

    @case
    def symreg_recipe_of_a_table():
        import scidavisPlugins as SP
        for w in M.app.windows():
            if type(w).__name__ == "Table":
                w.confirmClose(False); w.close()
        t = M.newTable("pend", 2, 20)
        for r in range(1, 21):
            t.setCell(1, r, 0.1 * r); t.setCell(2, r, 2.006 * math.sqrt(0.1 * r))
        events()
        d = SP.run("symreg", "dialog.open_dialog")
        d = d or [w for w in QtWidgets.QApplication.topLevelWidgets() if type(w).__name__ == "SymRegDialog"][0]
        check("presets offered for cosmology", not d.cb_tmpl_preset.isHidden())
        d.cb_mode.setCurrentIndex(1)
        check("no cosmology presets for a table", d.cb_tmpl_preset.isHidden() and d.lbl_preset.isHidden())
        check("two columns: no error column", d.cb_e.currentIndex() == 0, d.cb_e.currentIndex())
        d.sp_gens.setValue(2); d.sp_pop.setValue(20)
        d._start_search()
        check("search found models", bool(d._displayed_models))
        d._export_to_note()
        note = [w for w in M.app.windows() if w.name().startswith("SymReg_Recipe")][0]
        text = note.text()
        check("the recipe has no cosmology", "cosmolog" not in text and "w_eff" not in text, text)
        ns = {}
        exec(compile(text, "recipe", "exec"), ns)
        check("the recipe runs", len(ns["y"]) == 200)
        d.close()


start(tests, "Python")
