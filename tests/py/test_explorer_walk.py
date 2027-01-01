"""A random walk of a user who moves, deletes, renames and undoes things in the project explorer. After each step the
folders and windows are compared with a list kept by the test, and in the end with the project opened from its file.
SCIDAVIS_WALK_SEED and SCIDAVIS_WALK_STEPS repeat or prolong a walk."""
import os, random, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from explorer_case import *

SEED = int(os.environ.get("SCIDAVIS_WALK_SEED", "3"))
STEPS = int(os.environ.get("SCIDAVIS_WALK_STEPS", "60"))
ROOT = ""


class Walk:
    def __init__(self, e):
        self.e, self.rnd, self.log, self.n = e, random.Random(SEED), [], 0
        self.parent, self.win = {}, {ROOT: set()}   # folder: its parent; folder: its windows
        self.tables, self.gone, self.here = set(), None, ROOT

    # ---- what the project should be
    def tree(self, f=ROOT):
        return {g: self.tree(g) for g, p in self.parent.items() if p == f}

    def below(self, f):
        return [f] + [x for g, p in self.parent.items() if p == f for x in self.below(g)]

    # ---- steps
    def branch(self, f):
        return self.e.branch(f) if f else self.e.tree.topLevelItem(0)

    def lines(self, k):
        have = sorted(self.win[self.here])
        return self.rnd.sample(have, min(k, len(have)))

    def make(self):
        self.n += 1
        if self.rnd.random() < 0.4 and len(self.parent) < 7:
            f = "F%d" % self.n
            self.e.sub(self.e.folder(self.here) if self.here else self.e.root, f)
            self.parent[f], self.win[f] = self.here, set()
            return "folder " + f
        t = "T%d" % self.n
        if self.rnd.random() < 0.2:
            M.newMatrix(t, 2, 2)
        else:
            self.e.table(t)
        self.tables.add(t); self.win[self.here].add(t)
        return "table " + t

    def open(self):
        f = self.rnd.choice([ROOT] + sorted(self.parent))
        self.e.click(self.e.tree, self.branch(f))
        self.here = f
        return "open " + f

    def open_in_list(self):
        subs = sorted(g for g, p in self.parent.items() if p == self.here)
        if not subs:
            return self.open()
        f = self.rnd.choice(subs)
        if self.rnd.random() < 0.5:
            self.e.click(self.e.lv, self.e.item(f))
        else:
            self.e.lv.setFocus(); self.e.lv.clearSelection(); self.e.lv.setCurrentItem(self.e.item(f))
            self.e.key(Key.Key_Return)
        self.here = f
        return "open in the list " + f

    def up(self):
        self.e.lv.setFocus()
        self.e.key(Key.Key_Backspace)
        self.here = self.parent.get(self.here, ROOT)
        return "Backspace"

    def move_windows(self):
        its, to = self.lines(self.rnd.choice((1, 1, 2, 3))), self.rnd.choice([ROOT] + sorted(self.parent))
        if not its:
            return self.make()
        self.e.drag(self.e.lv, [self.e.item(i) for i in its], self.e.tree, self.branch(to))
        for i in its:
            self.win[self.here].discard(i); self.win[to].add(i)
        return "move %s to %s" % (its, to)

    def move_folder(self):
        if not self.parent:
            return self.make()
        f = self.rnd.choice(sorted(self.parent))
        to = self.rnd.choice([x for x in [ROOT] + sorted(self.parent) if x not in self.below(f)])
        self.e.click(self.e.tree, self.branch(f)); self.here = f
        self.e.drag(self.e.tree, [self.branch(f)], self.e.tree, self.branch(to))
        self.parent[f] = to
        return "move folder %s to %s" % (f, to)

    def delete(self):
        its = self.lines(self.rnd.choice((1, 2)))
        if self.rnd.random() < 0.3:
            its += sorted(g for g, p in self.parent.items() if p == self.here)[:1]
        if not its:
            return self.make()
        self.e.lv.setFocus(); self.e.lv.clearSelection()
        self.e.lv.setCurrentItem(self.e.item(its[0]))
        for i in its:
            self.e.item(i).setSelected(True)
        folders = [i for i in its if i in self.parent]
        self.e.key(Key.Key_Delete, answer="Delete" if len(its) == 1 and not folders else "Yes")
        lost = {i for i in its if i not in self.parent}
        for f in folders:
            for g in self.below(f):
                lost |= self.win.pop(g)
                del self.parent[g]
        self.win[self.here] -= lost
        self.gone = lost
        return "delete %s" % its

    def undo(self):
        lost, self.gone = self.gone, None
        if not lost:
            return self.make()
        self.e.lv.setFocus()
        QtCore.QMetaObject.invokeMethod(self.e.w, "undo", Qt.ConnectionType.DirectConnection); wait(100)
        self.win[self.here] |= lost
        return "undo %s" % sorted(lost)

    def rename(self):
        its = self.lines(1)
        if not its:
            return self.make()
        self.n += 1
        new = "R%d" % self.n
        self.e.lv.setFocus(); self.e.lv.clearSelection(); self.e.lv.setCurrentItem(self.e.item(its[0]))
        self.e.key(Key.Key_F2)
        self.e.type_name(new)
        self.win[self.here].discard(its[0]); self.win[self.here].add(new)
        return "rename %s to %s" % (its[0], new)

    def step(self):
        act = self.undo if self.gone and self.rnd.random() < 0.6 else self.rnd.choice(
            (self.make, self.make, self.open, self.open_in_list, self.up, self.move_windows, self.move_windows, self.move_folder, self.delete, self.rename))
        if act != self.undo:
            self.gone = None
        try:
            self.log.append(act())
        except Exception as x:
            self.log.append("%s: %r" % (act.__name__, x))
            raise

    # ---- what does not agree
    def wrong(self):
        e, bad = self.e, []
        if e.structure() != self.tree():
            bad.append("folders %s, expected %s" % (e.structure(), self.tree()))
        else:
            for f, want in self.win.items():
                have = set(e.content(e.folder(f) if f else e.root))
                if have != want:
                    bad.append("in %s: %s, expected %s" % (f, sorted(have), sorted(want)))
        at = e.tree.currentItem()
        if (ROOT if at is e.tree.topLevelItem(0) else at.text(0)) != self.here:
            bad.append("the open folder is %s, expected %s" % (at.text(0), self.here))
        want = sorted(self.win[self.here] | {g for g, p in self.parent.items() if p == self.here})
        if e.mine() != want:
            bad.append("the list %s, expected %s" % (e.mine(), want))
        tabs = e.area.findChild(QtWidgets.QTabBar)
        shown = sorted(t for t in (tabs.tabText(k) for k in range(tabs.count())) if not t.endswith(".py"))
        if shown != sorted(self.win[self.here]):
            bad.append("the tabs %s, expected %s" % (shown, sorted(self.win[self.here])))
        return bad


def tests():
    w = windows()[0]
    walk = Walk(explorer(w))
    for _ in range(4):
        walk.log.append(walk.make())
    bad = []
    for n in range(STEPS):
        walk.step()
        bad = walk.wrong()
        if bad:
            break       # what follows would only repeat it
    check("%d random steps (seed %d)" % (STEPS, SEED), not bad, "step %d: %s | %s" % (n + 1, " > ".join(walk.log[-6:]), "; ".join(bad)))
    path = tmpfile("explorer-walk.sciprj")
    if os.path.exists(path):
        os.remove(path)
    walk.e.root.save(path)
    settle(w)
    m = QtCore.QMimeData()
    m.setUrls([QtCore.QUrl.fromLocalFile(path)])
    a = (Qt.DropAction.CopyAction, m, LEFT, NONE)
    QtWidgets.QApplication.sendEvent(w, QtGui.QDragEnterEvent(QtCore.QPoint(5, 5), *a))
    QtWidgets.QApplication.sendEvent(w, QtGui.QDropEvent(QtCore.QPointF(5, 5), *a))
    wait(1200)
    new = [x for x in windows() if str(x.property("projectFile")).endswith("explorer-walk.sciprj")][0]
    o = explorer(new)
    have = {f: set(o.content(o.folder(f) if f else o.root)) for f in walk.win} if o.structure() == walk.tree() else None
    check("the project from its file is the same", have == walk.win, (o.structure(), walk.tree(), have, walk.win))
    settle(new)


start(tests, None)
