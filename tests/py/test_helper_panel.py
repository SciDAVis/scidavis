"""The helper panel is a part of the console: it goes with it, folds, keeps its width, and works after another project is opened."""
import os, sys, tempfile
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
TMP = tempfile.mkdtemp(prefix="scidavis panel ")
os.environ["SCIDAVIS_KERNEL_SETTINGS"] = os.path.join(TMP, "kernel.json")
from harness import *
from PyQt6 import QtCore, QtGui, QtTest, QtWidgets

D = QtCore.Qt.ConnectionType.DirectConnection


def wait(ms=300):
    QtTest.QTest.qWait(ms)


def windows():
    return [w for w in QtWidgets.QApplication.topLevelWidgets() if w.metaObject().className() == "ApplicationWindow" and w.isVisible()]


def action(w, text):
    return [a for a in w.findChildren(QtGui.QAction) if a.text().replace("&", "").startswith(text)][0]


def console(w):
    """View > IPython Console, the same as the button of the toolbar."""
    return w.findChild(QtGui.QAction, "plugin_console_show")


def click(side):
    QtTest.QTest.mouseClick(side.button, QtCore.Qt.MouseButton.LeftButton)


def drop(w, path):
    m = QtCore.QMimeData()
    m.setUrls([QtCore.QUrl.fromLocalFile(path)])
    a = (QtCore.Qt.DropAction.CopyAction, m, QtCore.Qt.MouseButton.LeftButton, QtCore.Qt.KeyboardModifier.NoModifier)
    enter, e = QtGui.QDragEnterEvent(QtCore.QPoint(5, 5), *a), QtGui.QDropEvent(QtCore.QPointF(5, 5), *a)
    QtWidgets.QApplication.sendEvent(w, enter)
    QtWidgets.QApplication.sendEvent(w, e)


def holder(w, name):
    p = w
    while p is not None and not p.objectName() == name:
        p = QtWidgets.QWidget.parentWidget(p)
    return p


def tests():
    M.newTable("Data", 2, 5)
    first = windows()[0]
    first.resize(1300, 800)
    action(first, "In a panel at the bottom").trigger()
    wait()
    import scidavisIPython as S
    import scidavisPanel as P
    s = P._settings()
    P._side.fold(True)
    w, side = S._window, P._side
    check("one box holds the console and the panel", w.parentWidget() is side.parentWidget() and holder(side, "ipythonDock") is not None)
    check("folded: only the button", not P.visible() and side.button.isVisible() and side.width() < 40, side.width())
    check("no window of its own", first.findChild(QtWidgets.QDockWidget, "helperDock") is None)
    wide = w.width()
    check("the console opened for the first time is wider than the explorer beside it", holder(side, "ipythonDock").width() > first.width() // 2, (holder(side, "ipythonDock").width(), first.width()))

    QtTest.QTest.mouseClick(side.button, QtCore.Qt.MouseButton.LeftButton)
    wait()
    check("the button opens it beside the console", P.visible() and w.width() < wide and w.width() > side.width() > 140, (wide, w.width(), side.width()))
    rows = [side.panel.proj.topLevelItem(i).text(0) for i in range(side.panel.proj.topLevelItemCount())]
    check("the project is in it", any(r.startswith("Data ") for r in rows), rows)
    split = side.parentWidget()
    split.moveSplitter(split.width() - 400, 1)
    wait()
    width = side.width()
    check("the width follows the mouse", 380 < width < 410, width)
    click(side)
    check("the button folds it", not P.visible())
    check("folded is remembered", str(s.value("/General/HelperPanel")).lower() == "false")
    click(side)
    wait()
    check("the same width again", abs(side.width() - width) < 4, (side.width(), width))
    check("width and state are remembered", int(s.value("/General/HelperWidth")) == width and str(s.value("/General/HelperPanel")).lower() == "true")
    if os.environ.get("SCIDAVIS_SHOTS"):
        first.grab().save(os.path.join(os.environ["SCIDAVIS_SHOTS"], "helper.png"))

    for mode, name in (("In a tab", ""), ("In a separate window", "ipythonDock"), ("In a panel at the bottom", "ipythonDock")):
        action(first, mode).trigger()
        wait()
        check("the button of the toolbar is pressed: " + mode, console(first).isChecked())
        check("it goes with the console: " + mode, P.visible() and P._side is side and side.window() is w.window()
              and abs(side.width() - width) < 4, (P.visible(), side.width()))

    dock = holder(side, "ipythonDock")
    bars = [b for b in first.findChildren(QtWidgets.QToolBar) if console(first) in b.actions()]
    check("it is in a toolbar, with an icon", len(bars) == 1 and not console(first).icon().isNull(), bars)
    check("no button of the panel in the menus", not [a for a in first.findChildren(QtGui.QAction) if a.text().replace("&", "").startswith("Side panel")])
    for mode in ("In a tab", "In a separate window", "In a panel at the bottom"):
        action(first, mode).trigger()
        wait()
        console(first).trigger()
        wait()
        check("the button closes the console: " + mode, not w.isVisible() and not console(first).isChecked() and str(s.value("/General/IPythonOpen")).lower() == "false")
        console(first).trigger()
        wait()
        check("and opens it at the same place: " + mode, w.isVisible() and console(first).isChecked() and P.visible()
              and (holder(side, "ipythonDock") is None) == (mode == "In a tab") and (w.window() is not first) == (mode == "In a separate window"))
    dock.close()
    wait()
    check("closed by its own button: the toolbar shows it", not console(first).isChecked())
    check("closed by the user: not opened at the next start", str(s.value("/General/IPythonOpen")).lower() == "false")
    console(first).trigger()
    wait()
    check("the menu opens the closed console with the panel", P.visible() and str(s.value("/General/IPythonOpen")).lower() == "true")

    # the position of the console is kept too
    first.addDockWidget(QtCore.Qt.DockWidgetArea.TopDockWidgetArea, dock)
    wait()

    # another project is opened while the old window is still there (it asks about saving)
    project = os.path.join(TMP, "p.sciprj")
    M.rootFolder().save(project)
    QtCore.QMetaObject.invokeMethod(first, "saveSettings", D)
    QtCore.QMetaObject.invokeMethod(first, "modifiedProject", D)       # a changed project is not closed by a drop
    drop(first, project)
    second = [x for x in windows() if x is not first][-1]
    wait(2000)
    check("the console went over to the new window by itself", S._is_alive(S._window) and S._window.window() is second, S._window.window())
    check("the old window has no empty frame", not dock.isVisible())
    settle(first)
    first.close()
    wait(600)
    check("it lives after the old window is closed", S._is_alive(S._window) and P.visible())
    check("and works with the new project", S._window.project_window is M.app and M.app.property("projectFile").endswith("p.sciprj"))
    new = second.findChild(QtWidgets.QDockWidget, "ipythonDock")
    check("the console is where it was", second.dockWidgetArea(new) == QtCore.Qt.DockWidgetArea.TopDockWidgetArea, second.dockWidgetArea(new))
    check("the same width of the panel", abs(P._side.width() - width) < 4, P._side.width())
    click(P._side)
    check("the button works in the new window: folded", not P.visible())
    click(P._side)
    check("and open again", P.visible())
    check("the button of the toolbar is pressed in the new window", console(second).isChecked())

    # nothing of the closed consoles stays: a kernel for each project took 10 MB and two threads
    import psutil
    kernel, threads = S._window.builtin[0].kernel, psutil.Process().num_threads()
    for i in range(3):
        settle(windows()[-1], "newProject")
        wait()
        action(windows()[-1], "In a panel at the bottom").trigger()
        wait()
    check("one built-in kernel for the whole program", S._window.builtin[0].kernel is kernel and len(kernel.frontends) == 1, len(kernel.frontends))
    check("no threads are left behind", psutil.Process().num_threads() <= threads + 2, (threads, psutil.Process().num_threads()))
    S._window.execute("t = newTable('After', 1, 2); print('rows', t.numRows())")
    wait()
    check("the console works with the last project", "rows 2" in S._window._control.toPlainText() and M.table("After") is not None)


start(tests, lang="Python")
