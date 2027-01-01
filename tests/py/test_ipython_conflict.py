"""IPython session note: a window of another kind with the name IPython_session is left alone, and
saving the commands does not take over the work area (the window the user works in stays active)."""
import os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *
from PyQt6 import QtCore, QtWidgets

os.environ["SCIDAVIS_IPYTHON_HISTORY"] = tmpfile("ipython-conflict-history.py")
import scidavisIPython as S

app = M.app
state = {}


def mdi():
    return [a for a in app.findChildren(QtWidgets.QMdiArea)][0]


def active_name():
    w = mdi().activeSubWindow()      # the windows of the project are the sub-windows themselves
    return w.windowTitle() if w is not None else None


def s0():
    QtCore.QMetaObject.invokeMethod(app, "setScriptingLang", QtCore.Qt.ConnectionType.DirectConnection, QtCore.Q_ARG(str, "Python"))
    state["table"] = M.newTable(S.SESSION_NOTE, 2, 2)        # a TABLE with the name of the note
    work = M.newTable("Work", 2, 2)
    work.show()
    mdi().setActiveSubWindow(work)
    state["active"] = active_name()
    S.record("c1 = 1")
    QtCore.QTimer.singleShot(0, S.sync_note)


def s1():
    check("the table with that name is untouched", M.table(S.SESSION_NOTE) is not None and M.note(S.SESSION_NOTE) is None)
    n = M.note(S.SESSION_NOTE + "_2")
    check("the commands went to the next free name", n is not None and "c1 = 1" in n.text())
    check("the work area was not taken over", active_name() == state["active"], (active_name(), state["active"]))
    done()


steps = [s0, s1]


def run(i=0):
    try:
        steps[i]()
    except Exception:
        import traceback
        check("step %d" % i, False, traceback.format_exc())
        done()
        return
    if i + 1 < len(steps):
        QtCore.QTimer.singleShot(700, lambda: run(i + 1))


QtCore.QTimer.singleShot(800, run)
