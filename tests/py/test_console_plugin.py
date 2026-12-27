"""The IPython console is a plugin: without it nothing of it is left in the program, and it can be switched on again."""
import os, sys, tempfile
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
os.environ["SCIDAVIS_KERNEL_SETTINGS"] = os.path.join(tempfile.mkdtemp(), "kernel.json")
from harness import *
from PyQt6 import QtCore, QtGui, QtTest, QtWidgets

Qt = QtCore.Qt


def wait(ms=300):
    QtTest.QTest.qWait(ms)


def window():
    return [w for w in QtWidgets.QApplication.topLevelWidgets() if w.metaObject().className() == "ApplicationWindow" and w.isVisible()][0]


def action(text):
    return [a for a in window().findChildren(QtGui.QAction) if a.text().replace("&", "").startswith(text)]


def switch(on):
    """Manage plugins..., the tick of the console."""
    found = []
    def tick():
        d = QtWidgets.QApplication.activeModalWidget()
        tree = d.findChild(QtWidgets.QTreeWidget)
        for i in range(tree.topLevelItemCount()):
            it = tree.topLevelItem(i)
            if "IPython console" in it.text(0):
                found.append(it.text(0))
                it.setCheckState(0, Qt.CheckState.Checked if on else Qt.CheckState.Unchecked)
        d.close()
    QtCore.QTimer.singleShot(400, tick)
    action("Manage plugins")[0].trigger()
    wait()
    return found


def seen():
    """What of the console can be seen: its menu, the panel action, the button of a note."""
    menu = [m.menuAction().isVisible() for m in window().findChildren(QtWidgets.QMenu) if m.title().replace("&", "") == "IPython Console"]
    return menu + [a.isVisible() for a in window().findChildren(QtGui.QAction, "plugin_console_show") + action("To IPython")]


def explorer():
    """Lines of the console in the list of windows."""
    return [t.topLevelItem(i) for t in window().findChildren(QtWidgets.QTreeWidget) for i in range(t.topLevelItemCount()) if t.topLevelItem(i).text(0) == "IPython"]


def tests():
    loaded = [m for m in sys.modules if m in ("scidavisConsole", "scidavisIPython", "IPython", "qtconsole")]
    check("a console nobody has opened is not loaded", not loaded, loaded)
    n = M.newNote("code.py")
    check("with the plugin: the menu, the panel, the button", len(seen()) >= 3 and all(seen()), seen())
    action("In a panel at the bottom")[0].trigger()
    wait()
    import scidavisIPython as S
    where = os.path.normcase(os.path.abspath(S.__file__))
    check("the code is in the plugin", os.path.join("plugins", "console") in where, where)
    dock = window().findChild(QtWidgets.QDockWidget, "ipythonDock")
    check("the console is open", dock.isVisible() and S._is_alive(S._window))

    # as a tab it has a line in the explorer; another folder makes that list anew
    action("In a tab")[0].trigger()
    wait()
    check("a tab: a line in the explorer", len(explorer()) == 1 and explorer()[0].text(1) == "Console")
    folders = [t for t in window().findChildren(QtWidgets.QTreeWidget) if t.topLevelItemCount() == 1 and t.topLevelItem(0).text(0) == M.rootFolder().name()][0]
    QtCore.QMetaObject.invokeMethod(window(), "addFolder", Qt.ConnectionType.DirectConnection)
    folders.setCurrentItem(folders.topLevelItem(0).child(0))
    wait()
    check("another folder: the line is there", len(explorer()) == 1)
    folders.setCurrentItem(folders.topLevelItem(0))
    wait()
    window().findChild(QtGui.QAction, "plugin_console_show").trigger()
    wait()
    check("the tab is closed, the line is gone", not explorer() and S._is_alive(S._window) and not S._window.isVisible())
    folders.setCurrentItem(folders.topLevelItem(0).child(0))
    folders.setCurrentItem(folders.topLevelItem(0))
    wait()
    check("no line comes back", not explorer())
    action("In a panel at the bottom")[0].trigger()
    wait()
    bar = [b for b in window().findChildren(QtWidgets.QToolBar) if window().findChild(QtGui.QAction, "plugin_console_show") in b.actions()]
    marks = [a.isChecked() for a in action("In a ")]
    M.app.switchToLanguage("uk")
    M.app.switchToLanguage("en")
    check("the menu is made anew: the marks and the button stay", marks == [a.isChecked() for a in action("In a ")] == [False, False, True] and len(bar) == 1
          and window().findChild(QtGui.QAction, "plugin_console_show") in bar[0].actions(), marks)

    check("it is in the list of plugins", switch(False))
    check("switched off: nothing is left to see", not any(seen()), seen())
    check("its window is gone", not dock.isVisible() and not S._is_alive(S._window))
    check("nothing opens it", not action("In a panel at the bottom") and not dock.isVisible() and not S._is_alive(S._window))
    M.newNote("second.py")
    check("a new note has no button of it either", not any(seen()), seen())
    t = M.newTable("T", 2, 3)
    set_formula(t, 2, "i * 2")
    check("scripts and formulas work without it", column(t, 2) == [2, 4, 6], column(t, 2))

    switch(True)
    check("switched on again", all(seen()), seen())
    action("In a panel at the bottom")[0].trigger()
    wait()
    S._window.execute("print('rows', table('T').numRows())")
    wait()
    check("the console works again", dock.isVisible() and "rows 3" in S._window._control.toPlainText())


start(tests, lang="Python")
