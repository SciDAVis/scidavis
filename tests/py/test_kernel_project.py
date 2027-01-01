"""The console, its dialog and the data tools know the project that is open now: saved later, or opened in another window."""
import os, sys, tempfile
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
TMP = tempfile.mkdtemp(prefix="scidavis proj ")
os.environ["SCIDAVIS_KERNEL_SETTINGS"] = os.path.join(TMP, "kernel.json")
from harness import *
from PyQt6 import QtCore, QtGui, QtTest, QtWidgets
import scidavisIPython as S
import scidavisKernels as K
import scidavisTools, scidavisPanel, scidavisPlugins

D = QtCore.Qt.ConnectionType.DirectConnection


def environment(d):
    """Nothing starts it: any file will do for the interpreter."""
    sub, exe = ("Scripts", "python.exe") if K.WINDOWS else ("bin", "python3")
    os.makedirs(os.path.join(d, ".venv", sub))
    open(os.path.join(d, ".venv", "pyvenv.cfg"), "w").write("home = x\nuv = 0.1\nversion_info = 3.11.14\n")
    open(os.path.join(d, ".venv", sub, exe), "w").write("x")


def windows():
    return [w for w in QtWidgets.QApplication.topLevelWidgets() if w.metaObject().className() == "ApplicationWindow" and w.isVisible()]


def drop(w, path):
    """Open a project as a user does: the file is dropped on the window."""
    m = QtCore.QMimeData()
    m.setUrls([QtCore.QUrl.fromLocalFile(path)])
    a = (QtCore.Qt.DropAction.CopyAction, m, QtCore.Qt.MouseButton.LeftButton, QtCore.Qt.KeyboardModifier.NoModifier)
    enter, e = QtGui.QDragEnterEvent(QtCore.QPoint(5, 5), *a), QtGui.QDropEvent(QtCore.QPointF(5, 5), *a)
    QtWidgets.QApplication.sendEvent(w, enter)
    QtWidgets.QApplication.sendEvent(w, e)
    QtTest.QTest.qWait(1000)


def near(d):
    items = [d.tree.topLevelItem(i) for i in range(d.tree.topLevelItemCount())]
    return [os.path.basename(os.path.dirname(K.root_of(i.text(4)))) for i in items if i.text(3) == "near the project"]


def activate(d):
    QtWidgets.QApplication.sendEvent(d, QtCore.QEvent(QtCore.QEvent.Type.WindowActivate))


def tests():
    if sys.stdout is None:             # -x in a program that was started without a console
        sys.stdout = sys.stderr = open(os.devnull, "w", encoding="utf-8")
    a, b = os.path.join(TMP, "a"), os.path.join(TMP, "b")
    os.makedirs(a), os.makedirs(b)
    first = windows()[0]
    w = S.create()
    ns = w.kernel_manager.kernel.shell.user_ns
    check("the console leaves the main module in its place", sys.modules["__main__"] is S.__main__ is M)

    # the dialog is open while the project is saved and its environment is made
    d = S.choose_python()
    check("no project, nothing near it", near(d) == [], near(d))
    M.newTable("InB", 2, 3)
    M.rootFolder().save(os.path.join(b, "b.sciprj"))
    M.newTable("InA", 2, 3)
    M.rootFolder().save(os.path.join(a, "a.sciprj"))
    drop(first, os.path.join(a, "a.sciprj"))
    QtCore.QMetaObject.invokeMethod(first, "savedProject", D)
    second = [x for x in windows() if x is not first][0]
    first.close()
    QtTest.QTest.qWait(500)
    activate(d) if S._is_alive(d) else None
    d = S.choose_python()
    check("no environment yet", near(d) == [], near(d))
    d.msg.setPlainText("keep")
    activate(d)
    check("nothing new: the dialog is left alone", d.msg.toPlainText() == "keep")
    environment(a)
    activate(d)
    check("an environment made meanwhile appears", near(d) == ["a"], near(d))
    check("the choice in the list stays", d.tree.currentItem() is not None)

    # another project is another window, the first one is gone
    check("one main module still", sys.modules["__main__"] is S.__main__ is M)
    check("app is the open window", M.app is second or M.app.property("projectFile") == second.property("projectFile"), M.app.windowTitle())
    names = lambda l: sorted(t.name() for t in l)
    check("the data tools see its tables", names(scidavisTools._tables()) == ["InA", "InB"], names(scidavisTools._tables()))
    check("the plugins too", names(scidavisPlugins.tables()) == ["InA", "InB"])
    check("the folder for the console", os.path.basename(S._project_dir()) == "a", S._project_dir())
    w = S.create()
    sh = w.kernel_manager.kernel.shell
    sh.user_ns["graph"] = "mine"
    r = sh.run_cell("t = table('InA'); n = t.numRows(); newTable('New', 1, 2)")
    check("the console works with it", r.success and sh.user_ns["n"] == 3 and M.table("New") is not None, r.error_in_exec)
    check("a name taken by the user stays", sh.user_ns["graph"] == "mine")
    M.from_a_script = 5
    check("a name made by a script is in the console", sh.run_cell("k = from_a_script + 1").success and sh.user_ns["k"] == 6)
    environment(b)
    QtCore.QMetaObject.invokeMethod(second, "savedProject", D)
    drop(second, os.path.join(b, "b.sciprj"))
    QtCore.QMetaObject.invokeMethod(second, "savedProject", D)
    second.close()
    QtTest.QTest.qWait(500)
    d = S.choose_python()
    check("the environment of the third window", near(d) == ["b"], near(d))
    check("its tables", names(scidavisTools._tables()) == ["InB"], names(scidavisTools._tables()))


start(tests, lang="Python")
