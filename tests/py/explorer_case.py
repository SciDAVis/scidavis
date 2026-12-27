"""The project explorer driven like a user does: for test_explorer*.py and test_folder_walk.py."""
import os
from types import SimpleNamespace
from harness import *
from PyQt6 import QtCore, QtGui, QtTest, QtWidgets

Qt = QtCore.Qt
Key, LEFT = Qt.Key, Qt.MouseButton.LeftButton
NONE, CTRL, SHIFT = Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.ControlModifier, Qt.KeyboardModifier.ShiftModifier


def windows():
    return [x for x in QtWidgets.QApplication.topLevelWidgets() if x.metaObject().className() == "ApplicationWindow" and x.isVisible()]


def wait(ms=250):
    QtTest.QTest.qWait(ms)


def explorer(w):
    """The project explorer of this window, driven like a user does."""
    w.resize(1300, 900)
    show_explorer(w)
    area = w.findChild(QtWidgets.QMdiArea)

    def shown_name():
        sub = area.activeSubWindow()
        return sub.objectName() if sub else ""

    dock = w.findChild(QtWidgets.QDockWidget, "explorerWindow")
    w.resizeDocks([dock], [420], Qt.Orientation.Vertical)
    lv, tree = (w.findChild(QtWidgets.QTreeWidget, n) for n in ("lv", "folders"))
    root = M.rootFolder()

    def names():
        return [lv.topLevelItem(i).text(0) for i in range(lv.topLevelItemCount())]

    def mine():
        """Without the note of the test itself."""
        return sorted(n for n in names() if not n.endswith(".py"))

    def chosen():
        return sorted(i.text(0) for i in lv.selectedItems())

    def item(name):
        return lv.topLevelItem(names().index(name))

    def branch(name):
        return tree.findItems(name, Qt.MatchFlag.MatchExactly | Qt.MatchFlag.MatchRecursive)[0]

    def structure(it=None):
        it = it or tree.topLevelItem(0)
        return {it.child(i).text(0): structure(it.child(i)) for i in range(it.childCount())}

    def folder(name):
        def find(f):
            for g in f.folders():
                if g.name() == name:
                    return g
                r = find(g)
                if r:
                    return r
        return find(root)

    def content(f):
        return sorted(x.name() for x in f.windows() if not x.name().endswith(".py"))

    def spot(view, it, edge=False):
        view.scrollToItem(it)
        bar = view.horizontalScrollBar()        # a deep folder in a narrow tree
        bar.setValue(bar.value() + view.visualItemRect(it).left() - 10 if view is tree else 0)
        r = view.visualItemRect(it)
        x = r.left() + 30 if view is tree else 40
        return QtCore.QPoint(x, r.top() + 1 if edge else r.center().y())

    def click(view, it, mod=NONE, double=False):
        w.activateWindow()
        pos = view.viewport().mapTo(w, spot(view, it))
        QtTest.QTest.mouseClick(w.windowHandle(), LEFT, mod, pos)
        if double:
            QtTest.QTest.mouseDClick(w.windowHandle(), LEFT, mod, pos)
        wait()

    def key(k, mod=NONE, answer=None):
        """Presses the key; the texts of the questions, each answered with this button (or closed)."""
        w.activateWindow()
        asked = []

        def reply():
            for d in QtWidgets.QApplication.topLevelWidgets():
                if isinstance(d, QtWidgets.QDialog) and d.isVisible():
                    asked.append(d.text() if isinstance(d, QtWidgets.QMessageBox) else d.metaObject().className())
                    b = [b for b in d.findChildren(QtWidgets.QAbstractButton) if b.text().replace("&", "") == answer]
                    b[0].click() if b else d.close()
        timer = QtCore.QTimer()
        timer.timeout.connect(reply)
        timer.start(80)
        QtTest.QTest.keyClick(w.windowHandle(), k, mod)
        wait()
        timer.stop()
        return asked

    def type_name(text, end=Key.Key_Return):
        ed = QtWidgets.QApplication.focusWidget()
        if not isinstance(ed, QtWidgets.QLineEdit):
            return False
        ed.selectAll()
        QtTest.QTest.keyClicks(ed, text)
        QtTest.QTest.keyClick(ed, end)
        wait()
        return True

    def drag(src, its, dst, to, edge=False):
        """What the program does while the user drags: the lines are taken, moved over the target, dropped."""
        src.clearSelection()
        for i in its:
            i.setSelected(True)
        src.dragItems.emit(list(its))
        mime = src.model().mimeData([src.indexFromItem(i) for i in its])
        p, a = spot(dst, to, edge), (Qt.DropAction.MoveAction, mime, LEFT, NONE)
        QtWidgets.QApplication.sendEvent(dst.viewport(), QtGui.QDragEnterEvent(p, *a))
        move = QtGui.QDragMoveEvent(p, *a)
        QtWidgets.QApplication.sendEvent(dst.viewport(), move)
        if move.isAccepted():
            QtWidgets.QApplication.sendEvent(dst.viewport(), QtGui.QDropEvent(QtCore.QPointF(p), *a))
        else:
            QtWidgets.QApplication.sendEvent(dst.viewport(), QtGui.QDragLeaveEvent())
        wait()
        return move.isAccepted()

    def table(name):
        t = M.newTable(name, 2, 3)
        for i in (1, 2, 3):
            t.setCell(1, i, i); t.setCell(2, i, i * i)
        return t

    def sub(parent, name):
        f = M.Folder(name)
        parent.addChild(f)
        return f

    def go(f):
        M.app.setActiveFolder(f)
        wait()

    return SimpleNamespace(**locals())
