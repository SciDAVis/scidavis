"""IPython console, the program side: saving puts the typed commands into the project note, closing asks.

The program calls the Python module from its event loop (save, close), never from inside a running
script, so this test is a chain of steps: each step queues an action and returns, the next step looks
at the effect (a nested wait inside a script would call Python from Python and crash the interpreter).
"""
import os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *
from PyQt6 import QtCore, QtWidgets

HIST = tmpfile("ipython-program-history.py")
os.environ["SCIDAVIS_IPYTHON_HISTORY"] = HIST
if os.path.exists(HIST):
    os.remove(HIST)

import scidavisIPython as S

app = M.app
state = {}


def queue(name):
    QtCore.QMetaObject.invokeMethod(app, name, QtCore.Qt.ConnectionType.QueuedConnection)


def answer(button_text):
    """Press the button of this kind (Keep / Drop / Cancel) as soon as the question box is shown; its texts go to the list.
    (An exception in this callback would abort the whole program, so it is caught and noted.)"""
    seen = []

    def poll():
        try:
            box = QtWidgets.QApplication.activeModalWidget()
            if not isinstance(box, QtWidgets.QMessageBox):
                QtCore.QTimer.singleShot(30, poll)
                return
            seen.append(box.text())
            role = {"Keep": QtWidgets.QMessageBox.ButtonRole.YesRole, "Drop": QtWidgets.QMessageBox.ButtonRole.NoRole,
                    "Cancel": QtWidgets.QMessageBox.ButtonRole.RejectRole}[button_text]
            btn = [b for b in box.buttons() if box.buttonRole(b) == role]      # by role: any UI language
            if not btn:
                check("button %r exists" % button_text, False, [b.text() for b in box.buttons()])
                box.reject()
                return
            btn[0].click()
        except Exception:
            import traceback
            check("answer callback", False, traceback.format_exc())
    QtCore.QTimer.singleShot(30, poll)
    return seen


def later(name):
    """What the program does at saving and closing, from the event loop."""
    import scidavisConsole
    QtCore.QTimer.singleShot(0, getattr(scidavisConsole.of(app), name))


def note():
    return M.note(S.SESSION_NOTE)


def s0():
    QtCore.QMetaObject.invokeMethod(app, "setScriptingLang", QtCore.Qt.ConnectionType.DirectConnection, QtCore.Q_ARG(str, "Python"))
    S.record("typed_one = 1")
    S.record("typed_two = 2")
    check("two commands wait", S.pending_count() == 2)
    check("no note yet", note() is None)
    later("sync_note")          # what the menu action and saving do


def s1():
    n = note()
    check("sync made the note", n is not None)
    t = n.text() if n else ""
    check("note holds both commands", "typed_one = 1" in t and "typed_two = 2" in t, t)
    check("nothing waits any more", S.pending_count() == 0)
    state["base"] = t
    later("sync_note")


def s2():
    check("a second sync adds nothing", note().text() == state["base"])
    later("ask_keep")


def s3():
    check("nothing pending: no question", QtWidgets.QApplication.activeModalWidget() is None)
    S.record("kept_by_program = 1")
    S.record("second_one = 2")
    app.show()
    state["seen"] = answer("Cancel")
    QtCore.QMetaObject.invokeMethod(app, "close", QtCore.Qt.ConnectionType.QueuedConnection)    # the user closes the window


def s4():
    seen = state["seen"]
    check("the question names the number and the note", len(seen) == 1 and "2" in seen[0] and S.SESSION_NOTE in seen[0], seen)
    check("Cancel keeps the window open", app.isVisible())
    check("Cancel changes nothing", S.pending_count() == 2 and note().text() == state["base"])
    state["seen"] = answer("Drop")
    later("ask_keep")


def s5():
    check("No: the question was shown once", len(state["seen"]) == 1, state["seen"])
    check("No does not touch the note", S.pending_count() == 2 and note().text() == state["base"])
    check("No still leaves the history file", "kept_by_program = 1" in S.load_history())
    state["seen"] = answer("Keep")
    later("ask_keep")


def s6():
    check("Yes: the question was shown once", len(state["seen"]) == 1, state["seen"])
    check("Yes empties the pending list", S.pending_count() == 0)
    t = note().text()
    check("Yes puts the commands into the note", "kept_by_program = 1" in t and "second_one = 2" in t)
    check("old text of the note is kept", t.startswith(state["base"].rstrip()))
    # commands typed for another project window do not belong here: no question, nothing taken
    S.record("for_another_project = 1", owner="424242")
    later("ask_keep")


def s7():
    check("another window's commands raise no question", QtWidgets.QApplication.activeModalWidget() is None)
    later("sync_note")


def s8():
    check("and are not put into this project's note", "for_another_project" not in note().text())
    check("they still wait for their own window", S.pending_count("424242") == 1)
    S._pending[:] = []
    # the user renames the note: the next save still finds it
    state["renamed"] = note()
    M.renameWindow(note(), "My_commands")
    S.record("after_rename = 1")
    later("sync_note")


def s9():
    check("a renamed session note is found again", "after_rename = 1" in state["renamed"].text(), state["renamed"].text()[-60:])
    check("no second session note appears", M.note(S.SESSION_NOTE) is None)
    S.record("x = 1")
    later("sync_note")


def s10():
    check("the note keeps being used after rename (same object)", "x = 1" in state["renamed"].text())
    done()


steps = [s0, s1, s2, s3, s4, s5, s6, s7, s8, s9, s10]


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
