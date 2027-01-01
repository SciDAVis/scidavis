"""Context menus in the tests: opened with the right button, an entry is chosen as with the keyboard."""
from table_case import *
from PyQt6 import QtGui

Q = QtTest.QTest
BTN, MOD, KEY = QtCore.Qt.MouseButton, QtCore.Qt.KeyboardModifier, QtCore.Qt.Key
plain = lambda s: s.split("\t")[0].replace("&", "")


def menu(opener, *path, works=()):
    """Opens a menu, chooses the entry path (a submenu, its entry); the texts of the entries that can be chosen."""
    seen = []

    def look():
        m = W.QApplication.activePopupWidget()
        if not isinstance(m, W.QMenu) or seen:
            return
        seen.append([plain(a.text()) for a in m.actions() if not a.isSeparator() and a.isVisible()])
        a = None
        inner = m
        for text in path:
            found = [x for x in inner.actions() if plain(x.text()) == text]
            if not found:
                m.close()
                return
            a = found[0]
            inner = a.menu() or inner
        if len(path) == 1:                              # as with the keyboard
            m.setActiveAction(a)
            Q.keyClick(m, KEY.Key_Return)
        elif a:
            m.close()
            a.trigger()
        else:
            m.close()
    t = QtCore.QTimer()
    t.timeout.connect(look)
    t.start(20)
    problem = None
    try:
        drive(opener, *works)
    except AssertionError as x:
        problem = x
    finally:
        t.stop()
    if not seen:
        raise AssertionError("no menu")
    if path and path[0] not in seen[0]:
        raise AssertionError((path, seen[0]))
    if problem:
        raise problem
    return seen[0]


def right_click(w, pos):
    w = w.findChild(W.QWidget, "qt_scrollarea_viewport", QtCore.Qt.FindChildOption.FindDirectChildrenOnly) or w
    W.QApplication.sendEvent(w, QtGui.QContextMenuEvent(QtGui.QContextMenuEvent.Reason.Mouse, pos, w.mapToGlobal(pos)))
