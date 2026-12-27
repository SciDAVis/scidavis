"""Tiny test harness for SciDAVis scripts: python scidavis.exe -x tests/py/test_xxx.py

Each test file calls check()/near() (or decorates functions with @case) and ends with done().
The results go to the file named in the environment variable SCIDAVIS_TEST_OUT; the program quits.
The assertions test the program's own functions (tables, formulas, fits, analysis, import/export,
projects); Python is only the way to call them.
"""
import __main__ as M
import math, os, sys, tempfile, traceback

# the Python chosen for the console by the user of this copy must not matter
os.environ.setdefault("SCIDAVIS_KERNEL_SETTINGS", os.path.join(tempfile.gettempdir(), "scidavis-test-kernel-%d.json" % os.getpid()))

# tests/coverage/coverage.sh: which lines of the Python parts are executed
_save_coverage = None
if os.environ.get("SCIDAVIS_COVERAGE"):
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "coverage"))
    import pymonitor
    _save_coverage = pymonitor.start(os.environ["SCIDAVIS_COVERAGE"])

_res = []
_out = os.environ.get("SCIDAVIS_TEST_OUT") or os.path.join(tempfile.gettempdir(), "scidavis-test.txt")


def _own_dialogs():
    """File dialogs of Qt and not of the system: a test cannot type into those (on a real screen, as in CI)."""
    from PyQt6 import QtCore
    QtCore.QCoreApplication.setAttribute(QtCore.Qt.ApplicationAttribute.AA_DontUseNativeDialogs)


_own_dialogs()


def check(name, ok, detail=""):
    _res.append((name, bool(ok), str(detail)))


def near(name, got, want, tol=1e-9):
    try:
        ok = abs(got - want) <= tol * max(1.0, abs(want))
    except Exception:
        ok = False
    check(name, ok, "got %r, want %r" % (got, want))


def near_list(name, got, want, tol=1e-9):
    got, want = list(got), list(want)
    ok = len(got) == len(want) and all(abs(a - b) <= tol * max(1.0, abs(b)) for a, b in zip(got, want))
    check(name, ok, "got %r, want %r" % (got, want))


def case(fn):
    """Run fn now; an exception is a failure of the case, not of the whole file."""
    try:
        fn()
    except Exception:
        check(fn.__name__, False, traceback.format_exc())
    return fn


def tmpfile(name):
    return os.path.join(tempfile.gettempdir(), "scidavis-test-" + name).replace("\\", "/")


# ---- driving the table GUI controls like a user does -------------------------------------------
def _qt():
    from PyQt6 import QtCore, QtTest, QtWidgets
    return QtCore, QtTest, QtWidgets


def select_columns(t, cols):
    """Select whole columns (1-based) by clicking their headers, as a user does."""
    QtCore, QtTest, QtWidgets = _qt()
    t.show()
    hv = [h for h in t.findChildren(QtWidgets.QHeaderView) if h.orientation() == QtCore.Qt.Orientation.Horizontal][0]
    for n, c in enumerate(cols):
        x = hv.sectionViewportPosition(c - 1) + hv.sectionSize(c - 1) // 2
        mod = QtCore.Qt.KeyboardModifier.NoModifier if n == 0 else QtCore.Qt.KeyboardModifier.ControlModifier
        QtTest.QTest.mouseClick(hv.viewport(), QtCore.Qt.MouseButton.LeftButton, mod, QtCore.QPoint(x, 5))


def set_formula(t, col, expr):
    """Type a formula into the Formula tab for a column and press Apply."""
    QtCore, QtTest, QtWidgets = _qt()
    select_columns(t, [col])
    t.findChild(QtWidgets.QTabWidget).setCurrentIndex(2)
    box = t.findChild(QtWidgets.QTextEdit, "formula_box")
    box.setPlainText(expr)
    t.findChild(QtWidgets.QPushButton, "set_formula_button").click()


def column(t, c):
    return [t.cell(c, r + 1) for r in range(t.numRows())]


def start(tests, lang="muParser"):
    """Run tests() once the event loop is running, with the table scripting language set to lang
    (the formulas of a column are evaluated by muParser or by Python, as the user chooses)."""
    from PyQt6 import QtCore
    def go():
        try:
            if lang:
                QtCore.QMetaObject.invokeMethod(M.app, "setScriptingLang", QtCore.Qt.ConnectionType.DirectConnection,
                                                QtCore.Q_ARG(str, lang))
            tests()
        except Exception:
            check("tests() itself", False, traceback.format_exc())
        done()
    QtCore.QTimer.singleShot(800, go)


def show_explorer(win):
    """The project explorer can have been closed before."""
    from PyQt6 import QtTest, QtWidgets
    win.findChild(QtWidgets.QDockWidget, "explorerWindow").show()
    QtTest.QTest.qWait(200)


def settle(win, *more):
    """No questions when this window is closed: its commands are in the note and the project counts as saved.
    Then the other slots."""
    from PyQt6 import QtCore
    if "scidavisConsole" in sys.modules:
        sys.modules["scidavisConsole"].of(win).sync_note()
    for name in ("savedProject",) + more:
        QtCore.QMetaObject.invokeMethod(win, name, QtCore.Qt.ConnectionType.DirectConnection)


def done():
    ok = sum(1 for r in _res if r[1])
    bad = [r for r in _res if not r[1]]
    with open(_out, "w", encoding="utf-8") as f:
        for name, good, detail in _res:
            f.write(("PASS " if good else "FAIL ") + name + ("" if good else ": " + detail) + "\n")
        f.write("SUMMARY %d passed, %d failed\n" % (ok, len(bad)))
    # the script runs before the event loop starts: quit() has to wait for it
    from PyQt6 import QtCore
    from PyQt6.QtCore import QTimer
    from PyQt6.QtWidgets import QApplication

    def finish():
        # the test project is thrown away: without this quit() asks 'Save changes to project?' (and, after
        # IPython commands, 'Keep them in the note?'), and a machine nobody sits at (CI) waits for ever
        try:
            settle(M.app)
        except Exception:
            pass
        if _save_coverage:
            _save_coverage()
        QApplication.quit()
    QTimer.singleShot(300, finish)
