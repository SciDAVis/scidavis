"""Folders of a project: the window on the screen is the one the program works with (menus, double clicks)."""
import os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *
from PyQt6 import QtCore, QtGui, QtTest, QtWidgets

Qt = QtCore.Qt
LEFT, NONE = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
PROJ = tmpfile("folders.sciprj")


def windows():
    return [w for w in QtWidgets.QApplication.topLevelWidgets() if w.metaObject().className() == "ApplicationWindow" and w.isVisible()]


def wait(ms=300):
    QtTest.QTest.qWait(ms)


def open_project(path):
    m = QtCore.QMimeData()
    m.setUrls([QtCore.QUrl.fromLocalFile(path)])
    a = (Qt.DropAction.CopyAction, m, LEFT, NONE)
    w = windows()[0]
    QtWidgets.QApplication.sendEvent(w, QtGui.QDragEnterEvent(QtCore.QPoint(5, 5), *a))
    QtWidgets.QApplication.sendEvent(w, QtGui.QDropEvent(QtCore.QPointF(5, 5), *a))
    wait(600)
    return [w for w in windows() if str(w.property("projectFile")).endswith(os.path.basename(path))][0]


def click(widget, pos):
    """As from the system: the program looks at the pressed buttons."""
    top = widget.window()
    QtTest.QTest.mouseClick(top.windowHandle(), LEFT, NONE, widget.mapTo(top, pos))


def row(view, item):
    """A point on the name in the first column (the columns are wider than the list)."""
    return QtCore.QPoint(40, view.visualItemRect(item).center().y())


def double_click(widget, pos):
    """Classes of the dialogs that open."""
    seen = []

    def close():
        for d in QtWidgets.QApplication.topLevelWidgets():
            if isinstance(d, QtWidgets.QDialog) and d.isVisible():
                seen.append(d.metaObject().className())
                d.close()
    timer = QtCore.QTimer()
    timer.timeout.connect(close)
    timer.start(100)
    top = widget.window()
    QtTest.QTest.mouseDClick(top.windowHandle(), LEFT, NONE, widget.mapTo(top, pos))     # press, release, double click, release
    wait()
    timer.stop()
    return seen


def works(name, w, graph):
    c = graph.activeLayer().canvas()
    tabs = w.findChild(QtWidgets.QMdiArea).findChild(QtWidgets.QTabBar)
    check(name + ": the tab of the graph is selected", tabs.tabText(tabs.currentIndex()) == graph.name(), tabs.tabText(tabs.currentIndex()))
    seen = double_click(c, QtCore.QPoint(c.width() // 2, c.height() // 2))
    check(name + ": a double click opens the dialog of the curves", seen == ["PlotDialog"], seen)


def tests():
    root, names = M.rootFolder(), {}
    for n in ("One", "Two"):
        f = M.Folder(n)
        root.addChild(f)
        M.app.setActiveFolder(f)
        t = M.newTable("T" + n, 2, 9)
        for i in range(1, 10):
            t.setCell(1, i, i); t.setCell(2, i, i * i)
        g = M.plot(t, "2", 1)
        names[n] = g.name()
        M.newNote("N" + n)
        M.app.setActiveFolder(root)
        wait(100)
        M.app.setActiveFolder(f)
        tabs = windows()[0].findChild(QtWidgets.QMdiArea).findChild(QtWidgets.QTabBar)
        i = [tabs.tabText(k) for k in range(tabs.count())].index(names[n])
        QtTest.QTest.mouseClick(tabs, LEFT, NONE, tabs.tabRect(i).center())    # the graph is the last one used
        wait(100)
    root.save(PROJ)

    first = windows()[0]
    w = open_project(PROJ)
    settle(first)       # no questions about the project that was open
    first.close()
    wait()
    # with tabs the windows of a folder that is not open are outside of the work area: they go with their project
    alone = [x.objectName() for x in QtWidgets.QApplication.topLevelWidgets() if isinstance(x, QtWidgets.QMdiSubWindow) and not x.objectName().endswith(".py")]
    check("nothing is left of the closed project", len(alone) == 3, alone)
    w.resize(1200, 800)
    show_explorer(w)
    root = M.app.rootFolder()
    tree = [t for t in w.findChildren(QtWidgets.QTreeWidget) if t.topLevelItemCount() == 1 and t.topLevelItem(0).childCount() == 2][0]
    tree.expandAll()
    QtCore.QMetaObject.invokeMethod(w, "savedProject", Qt.ConnectionType.DirectConnection)
    save = [a for a in w.findChildren(QtGui.QAction) if a.shortcut().toString() == "Ctrl+S"]
    for n, name in enumerate(("One", "Two", "One")):
        QtTest.QTest.mouseClick(tree.viewport(), LEFT, NONE, tree.visualItemRect(tree.topLevelItem(0).child(n % 2)).center())
        wait()
        if n < 2:
            check("another folder is not a change of the project", len(save) == 1 and not save[0].isEnabled(), len(save))
        f = root.folder(name)
        g = f.graph(names[name])
        check(name + ": its windows are shown", all(x.isVisible() for x in f.windows()) and not any(x.isVisible() for x in root.folder("Two" if name == "One" else "One").windows()))
        bar = w.findChild(QtWidgets.QMdiArea).findChild(QtWidgets.QTabBar)
        check(name + ": a tab for each window", sorted(bar.tabText(k) for k in range(bar.count())) == sorted(x.name() for x in f.windows()), [bar.tabText(k) for k in range(bar.count())])
        works("folder %s (%d)" % (name, n + 1), w, g)
        QtCore.QMetaObject.invokeMethod(w, "savedProject", Qt.ConnectionType.DirectConnection)

    # a click on a window in the list of the explorer
    f = root.folder("One")
    lv = w.findChild(QtWidgets.QTreeWidget, "lv")
    for name in ("NOne", names["One"], "TOne", names["One"]):
        other = name if name in [x.name() for x in f.windows()] else [x.name() for x in f.windows() if x.metaObject().className() == "Note"][0]
        item = lv.findItems(other, Qt.MatchFlag.MatchExactly)[0]
        click(lv.viewport(), row(lv, item))
        wait(150)
        tabs = w.findChild(QtWidgets.QMdiArea).findChild(QtWidgets.QTabBar)
        check("chosen in the list: " + other, tabs.tabText(tabs.currentIndex()) == other, tabs.tabText(tabs.currentIndex()))
    check("to look at the windows is not a change of the project", not save[0].isEnabled())
    works("chosen in the list", w, f.graph(names["One"]))

    # a folder in the list: one click opens it; the second click of a double click does nothing more
    for clicks in (1, 2):
        tree.setCurrentItem(tree.topLevelItem(0))
        wait(600)
        point = row(lv, lv.findItems("Two", Qt.MatchFlag.MatchExactly)[0])
        seen = double_click(lv.viewport(), point) if clicks == 2 else click(lv.viewport(), point)
        wait()
        check("%d click(s) on a folder in the list open it" % clicks, tree.currentItem().text(0) == "Two" and M.app.activeFolder().name() == "Two" and not seen,
              (tree.currentItem().text(0), seen))
    wait(600)
    works("a folder opened in the list", w, root.folder("Two").graph(names["Two"]))

    # a double click on a window in the list shows it, without a dialog
    tree.setCurrentItem(tree.topLevelItem(0).child(0))
    wait(600)
    seen = double_click(lv.viewport(), row(lv, lv.findItems("TOne", Qt.MatchFlag.MatchExactly)[0]))
    check("a double click on a window in the list opens no dialog", seen == [], seen)

    # the menu of a folder in the list does not open it, and a click opens it afterwards
    for what, key in (("nothing", None), ("properties", "P"), ("rename, Esc", "F2"), ("rename", "F2")):
        tree.setCurrentItem(tree.topLevelItem(0))
        wait(600)
        point = row(lv, lv.findItems("Two", Qt.MatchFlag.MatchExactly)[0])
        menus, dialogs = [], []

        def choose():
            m = QtWidgets.QApplication.activePopupWidget()
            if not m:
                return
            menus.append(m)
            acts = m.actions()
            act = acts[-1] if key == "P" else [x for x in acts if x.shortcut().toString() == key][0] if key else None
            if act:
                m.setActiveAction(act)
                QtTest.QTest.keyClick(m, Qt.Key.Key_Return)
            else:
                m.close()
        QtCore.QTimer.singleShot(200, choose)
        lv.customContextMenuRequested.emit(point)
        wait()
        for d in w.findChildren(QtWidgets.QMessageBox):
            if d.isVisible():
                dialogs.append(d.text())
                d.close()
        check("menu of a folder, %s: it is not opened" % what, len(menus) == 1 and M.app.activeFolder().name() == root.name(), (len(menus), M.app.activeFolder().name()))
        if key == "P":
            check("the properties are of this folder", len(dialogs) == 1 and dialogs[0].startswith("Two"), dialogs)
        if key == "F2":
            edit = tree.findChild(QtWidgets.QLineEdit)
            check("the name is edited", edit is not None and edit.text() == "Two", edit and edit.text())
            if what == "rename":
                edit.setText("Three")
                QtTest.QTest.keyClick(edit, Qt.Key.Key_Return)
            else:
                QtTest.QTest.keyClick(edit, Qt.Key.Key_Escape)
            wait()
        name = "Three" if what == "rename" else "Two"
        found = lv.findItems(name, Qt.MatchFlag.MatchExactly)
        check("menu of a folder, %s: its name in the list" % what, len(found) == 1 and root.folder(name) is not None)
        click(lv.viewport(), row(lv, found[0]))
        wait(600)
        check("menu of a folder, %s: a click opens it" % what, M.app.activeFolder().name() == name and tree.currentItem().text(0) == name, M.app.activeFolder().name())
    tree.setCurrentItem(tree.topLevelItem(0))
    wait()
    QtTest.QTest.mouseClick(tree.viewport(), LEFT, NONE, tree.visualItemRect(tree.topLevelItem(0).child(0)).center())
    wait()
    check("the tree works after a rename", M.app.activeFolder().name() == "One", M.app.activeFolder().name())
    click(lv.viewport(), row(lv, lv.findItems(names["One"], Qt.MatchFlag.MatchExactly)[0]))
    wait()
    works("after the menus", w, root.folder("One").graph(names["One"]))

    # the file that is open is not opened once more; a new project takes the place of the window
    open_project(PROJ)
    check("the same file: no second window", windows() == [w], len(windows()))
    settle(w, "newProject")
    wait(600)
    left = windows()
    check("a new project: one window, and it is seen", len(left) == 1 and left[0] is not w and left[0].windowOpacity() == 1, [x.windowTitle() for x in left])

    # from the start page: the old window goes when the new one is seen
    w = left[0]
    settle(w, "showStartPage")
    page = [d for d in w.findChildren(QtWidgets.QDialog) if d.metaObject().className() == "WelcomePage"][0]
    gaps = []

    class Watch(QtCore.QObject):
        def eventFilter(self, o, e):
            if e.type() == QtCore.QEvent.Type.Hide:
                gaps.append(not any(x is not o and x.windowOpacity() == 1 for x in windows()))
            return False
    watch = Watch()
    w.installEventFilter(watch)
    lst = [l for l in page.findChildren(QtWidgets.QListWidget) if l.count() and "folders" in l.item(0).text()][0]
    lst.itemActivated.emit(lst.item(0))
    wait(1500)
    left = windows()
    check("from the start page: one window", len(left) == 1 and str(left[0].property("projectFile")).endswith("folders.sciprj"), len(left))
    check("from the start page: there is always a window on the screen", gaps == [False], gaps)
    settle(left[0])


start(tests, None)
