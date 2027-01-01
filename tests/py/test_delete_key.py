"""Del with the project explorer: it deletes the chosen line and never the cells of the table beside it."""
import os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *
from PyQt6 import QtCore, QtTest, QtWidgets

Qt = QtCore.Qt
LEFT, NONE = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
FULL = ["1", "2", "3", "4"]


def wait(ms=400):
    QtTest.QTest.qWait(ms)


def tests():
    w = [x for x in QtWidgets.QApplication.topLevelWidgets() if x.metaObject().className() == "ApplicationWindow" and x.isVisible()][0]
    w.resize(1200, 800)
    show_explorer(w)
    area = w.findChild(QtWidgets.QMdiArea)

    def shown_name():
        sub = area.activeSubWindow()
        return sub.objectName() if sub else ""

    lv, folders = (w.findChild(QtWidgets.QTreeWidget, n) for n in ("lv", "folders"))

    def names():
        return [lv.topLevelItem(i).text(0) for i in range(lv.topLevelItemCount())]

    def point(view, item):
        return view.viewport().mapTo(w, QtCore.QPoint(40, view.visualItemRect(item).center().y()))

    def line(name):
        return point(lv, lv.topLevelItem(names().index(name)))

    def click(pos):
        w.activateWindow()
        QtTest.QTest.mouseClick(w.windowHandle(), LEFT, NONE, pos)
        wait()

    def press_del(answer="Cancel"):
        """Texts of the questions; each is answered with this button."""
        asked = []

        def reply():
            for d in QtWidgets.QApplication.topLevelWidgets():
                if isinstance(d, QtWidgets.QMessageBox) and d.isVisible():
                    asked.append(d.text())
                    b = [b for b in d.buttons() if b.text().replace("&", "") == answer]
                    b[0].click() if b else d.close()
        timer = QtCore.QTimer()
        timer.timeout.connect(reply)
        timer.start(100)
        QtTest.QTest.keyClick(w.windowHandle(), Qt.Key.Key_Delete)
        wait()
        timer.stop()
        return asked

    def table(name):
        t = M.newTable(name, 2, 4)
        for i in range(1, 5):
            t.setCell(1, i, i)
        t.findChildren(QtWidgets.QTableView)[0].selectAll()
        return t

    def cells(t):
        return [t.text(1, i) for i in range(1, 5)]

    a, b, c = table("AA"), table("BB"), table("CC")
    wait()

    click(line("AA"))
    check("one click shows the table", shown_name() == "AA", shown_name())
    check("the keys stay in the list", lv.hasFocus())
    asked = press_del()
    check("Del asks about the chosen table", len(asked) == 1 and "AA" in asked[0], asked)
    check("the cells are not touched", cells(a) == FULL, cells(a))
    check("the table stays after Cancel", "AA" in names(), names())

    click(line("BB"))
    asked = press_del("Delete")
    check("Delete removes the chosen table only", len(asked) == 1 and "BB" in asked[0] and "BB" not in names() and "AA" in names() and "CC" in names(), (asked, names()))
    w.activateWindow()
    wait(100)
    check("the keys are still in the list", lv.hasFocus())
    asked = press_del()
    check("another Del asks again and clears no cells", len(asked) == 1 and cells(a) == FULL and cells(c) == FULL, (asked, cells(a), cells(c)))

    click(point(folders, folders.topLevelItem(0)))
    folders.setFocus()
    asked = press_del()
    check("Del on the project folder does nothing", not asked and cells(a) == FULL and cells(c) == FULL and "AA" in names(), (asked, cells(a), cells(c), names()))

    f = M.Folder("Sub")
    M.rootFolder().addChild(f)
    M.app.setActiveFolder(f)
    d = table("DD")
    wait()
    w.activateWindow()
    folders.setFocus()
    asked = press_del("No")
    check("Del on a folder asks about the folder", len(asked) == 1 and "Sub" in asked[0], asked)
    check("the cells of its table are not touched", cells(d) == FULL, cells(d))
    M.app.setActiveFolder(M.rootFolder())
    wait()

    for pause in (0, 200):          # quicker and slower than the delay of one click
        click(line("CC"))
        pos = line("AA")
        QtTest.QTest.mouseClick(w.windowHandle(), LEFT, NONE, pos)
        if pause:
            wait(pause)
        QtTest.QTest.mouseDClick(w.windowHandle(), LEFT, NONE, pos)
        wait()
        now = QtWidgets.QApplication.focusWidget()
        check("a double click goes into the table (%d ms)" % pause, now is not None and a.isAncestorOf(now) and shown_name() == "AA", now)
    a.findChildren(QtWidgets.QTableView)[0].selectAll()
    asked = press_del()
    check("Del in the table clears its cells", not asked and cells(a) == [""] * 4, (asked, cells(a)))


start(tests, None)
