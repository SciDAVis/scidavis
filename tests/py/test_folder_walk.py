"""A random walk over folders, windows and tabs: after each step the tab, the window on the screen, the active
window of the program and the line of the explorer are the same one, and every tab fills the work area.
SCIDAVIS_WALK_SEED and SCIDAVIS_WALK_STEPS repeat or prolong a walk."""
import os, random, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *
from PyQt6 import QtCore, QtTest, QtWidgets

Qt = QtCore.Qt
LEFT, NONE = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
SEED = int(os.environ.get("SCIDAVIS_WALK_SEED", "7"))
STEPS = int(os.environ.get("SCIDAVIS_WALK_STEPS", "70"))
PROJ = tmpfile("walk.sciprj")


def main_window():
    return [w for w in QtWidgets.QApplication.topLevelWidgets() if w.metaObject().className() == "ApplicationWindow" and w.isVisible()][-1]


def wait(ms=200):
    QtTest.QTest.qWait(ms)


def click(widget, pos):
    top = widget.window()
    QtTest.QTest.mouseClick(top.windowHandle(), LEFT, NONE, widget.mapTo(top, pos))


def row(view, item):
    return QtCore.QPoint(40, view.visualItemRect(item).center().y())


class Walk:
    def __init__(self, w, seed):
        self.w, self.rnd, self.log = w, random.Random(seed), []
        self.area = w.findChild(QtWidgets.QMdiArea)
        self.tabs = self.area.findChild(QtWidgets.QTabBar)
        self.lv = w.findChild(QtWidgets.QTreeWidget, "lv")
        self.tree = [t for t in w.findChildren(QtWidgets.QTreeWidget) if t is not self.lv and t.topLevelItemCount() == 1 and t.topLevelItem(0).childCount() == 2][0]
        self.tree.expandAll()

    def tree_items(self):
        out, todo = [], [self.tree.topLevelItem(0)]
        while todo:
            i = todo.pop()
            out.append(i)
            todo += [i.child(k) for k in range(i.childCount())]
        return out

    def step(self):
        kind = self.rnd.choice(("tree", "tree", "list", "list", "list", "tab", "tab", "script", "double", "resize", "plot"))
        if kind == "tree":
            i = self.rnd.choice(self.tree_items())
            what = i.text(0)
            click(self.tree.viewport(), QtCore.QPoint(self.tree.visualItemRect(i).left() + 25, self.tree.visualItemRect(i).center().y()))
        elif kind in ("list", "double") and self.lv.topLevelItemCount():
            i = self.lv.topLevelItem(self.rnd.randrange(self.lv.topLevelItemCount()))
            what, p = i.text(0), row(self.lv, i)
            if kind == "double":
                top = self.lv.window()
                QtTest.QTest.mouseDClick(top.windowHandle(), LEFT, NONE, self.lv.viewport().mapTo(top, p))
            else:
                click(self.lv.viewport(), p)
        elif kind == "tab" and self.tabs.count():
            k = self.rnd.randrange(self.tabs.count())
            what = self.tabs.tabText(k)
            QtTest.QTest.mouseClick(self.tabs, LEFT, NONE, QtCore.QPoint(self.tabs.tabRect(k).left() + 15, self.tabs.tabRect(k).center().y()))
        elif kind == "resize":
            what = "%dx%d" % (self.rnd.randrange(900, 1400), self.rnd.randrange(600, 900))
            self.w.resize(*map(int, what.split("x")))
        elif kind == "plot" and len(M.app.activeFolder().windows()) in (2, 3, 4):
            t = [x for x in M.app.activeFolder().windows() if x.metaObject().className() == "Table"][0]
            what = M.plot(t, "2", 1).name()
        else:
            kind = "script"
            f = self.rnd.choice([M.rootFolder().folder("One"), M.rootFolder().folder("Two"), M.rootFolder()])
            what = f.name()
            M.app.setActiveFolder(f)
        self.log.append("%s %s" % (kind, what))
        wait()

    def wrong(self):
        """What does not agree."""
        bad = []
        f = M.app.activeFolder()
        names = sorted(x.name() for x in f.windows())
        tabs = [self.tabs.tabText(k) for k in range(self.tabs.count())]
        if self.tree.currentItem().text(0) != f.name():
            bad.append("the tree is at %s, the folder is %s" % (self.tree.currentItem().text(0), f.name()))
        if sorted(tabs) != names:
            bad.append("tabs %s, windows %s" % (tabs, names))
        if not names:
            return bad
        tab = self.tabs.tabText(self.tabs.currentIndex())
        a = self.area.activeSubWindow()
        if a is None or a.windowTitle() != tab:
            bad.append("tab %s, active %s" % (tab, a and a.windowTitle()))
        v = self.area.viewport()
        x = v.childAt(v.width() // 2, v.height() // 2)
        while x is not None and not isinstance(x, QtWidgets.QMdiSubWindow):
            x = x.parentWidget()
        if x is None or x.windowTitle() != tab:
            bad.append("tab %s, on the screen %s" % (tab, x and x.windowTitle()))
        elif not x.isMaximized() or x.size() != v.size():
            bad.append("%s does not fill the work area: maximized %s, %s in %s" % (tab, x.isMaximized(), x.geometry(), v.size()))
        line = self.lv.currentItem()
        marked = [self.lv.topLevelItem(k).text(0) for k in range(self.lv.topLevelItemCount()) if self.lv.topLevelItem(k).isSelected()]
        if marked != [tab]:
            bad.append("tab %s, marked in the list %s" % (tab, marked))
        return bad


def tests():
    root = M.rootFolder()

    def fill(f, n, graphs):
        M.app.setActiveFolder(f)
        t = M.newTable("T" + n, 2, 9)
        for i in range(1, 10):
            t.setCell(1, i, i); t.setCell(2, i, i * i)
        for _ in range(graphs):
            M.plot(t, "2", 1)
    one, two, sub = M.Folder("One"), M.Folder("Two"), M.Folder("Sub")
    root.addChild(one); root.addChild(two); one.addChild(sub)
    fill(one, "One", 1); fill(sub, "Sub", 2); fill(two, "Two", 1)
    M.newNote("NTwo")
    M.app.setActiveFolder(two)
    root.save(PROJ)
    first = main_window()
    settle(first)
    for name, w in (("made here", first), ("opened", None)):
        if w is None:
            settle(first)    # the graphs of the walk: no question
            m = QtCore.QMimeData()
            m.setUrls([QtCore.QUrl.fromLocalFile(PROJ)])
            from PyQt6 import QtGui
            a = (Qt.DropAction.CopyAction, m, LEFT, NONE)
            QtWidgets.QApplication.sendEvent(first, QtGui.QDragEnterEvent(QtCore.QPoint(5, 5), *a))
            QtWidgets.QApplication.sendEvent(first, QtGui.QDropEvent(QtCore.QPointF(5, 5), *a))
            wait(700)
            w = [x for x in QtWidgets.QApplication.topLevelWidgets() if x.metaObject().className() == "ApplicationWindow" and x is not first and x.isVisible()][0]
            wait(400)        # the window that was not used closes by itself
        w.resize(1200, 800)
        show_explorer(w)
        walk = Walk(w, SEED)
        wait(400)
        found = []
        for n in range(STEPS):
            walk.step()
            bad = walk.wrong()
            if bad:
                found.append("step %d after %s: %s" % (n + 1, " > ".join(walk.log[-4:]), "; ".join(bad)))
        check("%s: %d random steps, everything agrees" % (name, STEPS), not found, "%d wrong; " % len(found) + " | ".join(found[:4]))
    settle(w)


start(tests, None)
