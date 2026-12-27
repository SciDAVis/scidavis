"""The program is started empty with a console in another Python, then a project is opened (it gets a window of its own)."""
import glob, os, sys, tempfile
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
TMP = tempfile.mkdtemp(prefix="scidavis newproj ")
os.environ["SCIDAVIS_KERNEL_SETTINGS"] = os.path.join(TMP, "kernel.json")
# nothing of the console is imported here: the order of the imports in the program is a part of the test
from harness import *
from PyQt6 import QtCore, QtGui, QtTest, QtWidgets

D = QtCore.Qt.ConnectionType.DirectConnection


def windows():
    return [w for w in QtWidgets.QApplication.topLevelWidgets() if w.metaObject().className() == "ApplicationWindow" and w.isVisible()]


def drop(w, path):
    m = QtCore.QMimeData()
    m.setUrls([QtCore.QUrl.fromLocalFile(path)])
    a = (QtCore.Qt.DropAction.CopyAction, m, QtCore.Qt.MouseButton.LeftButton, QtCore.Qt.KeyboardModifier.NoModifier)
    enter, e = QtGui.QDragEnterEvent(QtCore.QPoint(5, 5), *a), QtGui.QDropEvent(QtCore.QPointF(5, 5), *a)
    QtWidgets.QApplication.sendEvent(w, enter)
    QtWidgets.QApplication.sendEvent(w, e)


def kernel_dirs():
    return [d for d in glob.glob(os.path.join(tempfile.gettempdir(), "scidavis-kernel-*")) if os.path.exists(os.path.join(d, "connection.json"))]


def panel(w):
    """The console with the helper panel."""
    if not w.findChild(QtGui.QAction, "plugin_console_show").isChecked():
        w.findChild(QtGui.QAction, "plugin_console_show").trigger()
    import scidavisPanel
    scidavisPanel._side.fold(False)


def tests():
    project = os.path.join(TMP, "p.sciprj")
    t = M.newTable("Data", 2, 7)
    M.rootFolder().save(project)
    first = windows()[0]
    before = set(kernel_dirs())
    panel(first)                       # what the program does itself when the panel was open at the end
    QtTest.QTest.qWait(500)
    check("the program and the console have one main module", sys.modules["scidavisRemote"].__main__ is sys.modules["__main__"] is sys.modules["scidavisIPython"].__main__
          if "scidavisRemote" in sys.modules else sys.modules["scidavisIPython"].__main__ is sys.modules["__main__"])
    import ext_kernel as X
    py = X.find()
    if py:
        X.S.use_python(py)
        X.ready()
        X.run("before = 1")
        check("a project without a file: nothing to remember", X.K.load()["projects"] == {})
        first.setProperty("lastFileDir", TMP)       # a new title without a file is not a saved project
        first.setWindowTitle("x")
        check("still nothing", X.K.load()["projects"] == {})
        X.K.remember(project, py)
        old = X.S._window.remote
        check("a kernel in another Python", old is not None and old.is_alive())
    full = set(sys.modules["scidavisRemote"].namespace()[0]) if "scidavisRemote" in sys.modules else set()

    settle(first)       # no questions at closing
    drop(first, project)
    first.close()
    QtTest.QTest.qWait(500)
    second = windows()[-1]
    check("one window, the project", len(windows()) == 1 and second.property("projectFile").endswith("p.sciprj"), [w.windowTitle() for w in windows()])
    import scidavisRemote
    names = set(scidavisRemote.namespace()[0])
    check("the console gets all the functions of the program", {"table", "newTable", "plot", "graph", "note"} <= names and (not full or names == full), sorted(names))
    if not py:
        return
    check("the kernel of the closed console has ended", X.until(lambda: not old.is_alive(), 5))
    if not X.S._is_alive(X.S._window):
        panel(second)
    check("the Python of this project starts", X.until(lambda: X.S._is_alive(X.S._window) and X.S._window.remote is not None, 10))
    X.ready()
    X.run("print('rows', table('Data').numRows())")
    check("table() works in it", "rows 7" in X.text(), X.text()[-600:])
    X.run("newTable('Made', 2, 4)")
    check("newTable() too", M.table("Made") is not None, X.text()[-600:])
    r = X.S._window.remote
    X.S.use_python("")
    check("and it ends when the built-in one is chosen", X.until(lambda: not r.is_alive(), 5))
    check("the built-in one is remembered for the project", X.K.python_for(project) == "")
    # Save: the title changes when the project gets its file
    X.S.use_python(py)
    X.ready()
    X.K.save(projects={})
    second.setWindowTitle("saved")
    check("remembered when the project is saved", X.K.same(X.K.python_for(project), py))
    r = X.S._window.remote
    settle(second)       # no questions at closing
    other = os.path.join(TMP, "other.sciprj")
    M.rootFolder().save(other)
    check("the creation time of a table survives opening and saving", '<table creation_time=' + '""' not in open(other, encoding="utf-8").read())     # the note in it has this script
    drop(second, other)
    second.close()
    QtTest.QTest.qWait(500)
    third = windows()[-1]
    if not X.S._is_alive(X.S._window):
        panel(third)
    QtTest.QTest.qWait(1500)
    check("another project starts with the built-in one", third.property("projectFile").endswith("other.sciprj") and X.S._window.remote is None)
    check("and the kernel of the first one has ended", X.until(lambda: not r.is_alive(), 5))
    left = set(kernel_dirs()) - before
    check("no connection files are left", not left, left)


start(tests, lang=None)
