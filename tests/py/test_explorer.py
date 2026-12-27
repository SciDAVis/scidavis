"""The project explorer works like any file manager: keys, clicks, several lines, dragging, deleting."""
import os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from explorer_case import *


def tests():
    w = windows()[0]
    e = explorer(w)
    lv, tree, area, root, shown_name, names, mine, chosen, item, branch, structure, folder, content, click, key, type_name, drag, table, sub, go = (getattr(e, n) for n in (
        "lv", "tree", "area", "root", "shown_name", "names", "mine", "chosen", "item", "branch", "structure", "folder", "content", "click", "key", "type_name", "drag", "table", "sub", "go"))
    T = {n: table(n) for n in ("T1", "T2", "T3", "T4")}
    A = sub(root, "A"); sub(root, "B")
    A1 = sub(A, "A1"); sub(A, "A2"); sub(A1, "Deep")
    for f, n in (("A", "TA"), ("A1", "TA1"), ("A2", "TA2"), ("Deep", "TD")):
        go(folder(f))
        T[n] = table(n)
    go(folder("B")); go(root)

    @case
    def keys():
        check("the list shows the folder", mine() == ["A", "B", "T1", "T2", "T3", "T4"], names())
        click(lv, item("T1"))
        check("a click shows the table, the keys stay in the list", shown_name() == "T1" and lv.hasFocus() and chosen() == ["T1"], (shown_name(), chosen()))
        key(Key.Key_Down)
        check("arrow: the next line", chosen() == ["T2"] and lv.hasFocus(), chosen())
        key(Key.Key_Return)
        now = QtWidgets.QApplication.focusWidget()
        check("Enter opens the table and goes into it", shown_name() == "T2" and now is not None and T["T2"].isAncestorOf(now), (shown_name(), now))
        lv.setFocus()
        lv.setCurrentItem(item("A"))
        key(Key.Key_Return)
        check("Enter opens the folder", mine() == ["A1", "A2", "TA"] and lv.hasFocus(), (names(), lv.hasFocus()))
        key(Key.Key_Backspace)
        check("Backspace: the folder above, on the line of the one that was left", "T1" in names() and chosen() == ["A"] and lv.hasFocus(), (names(), chosen()))
        key(Key.Key_Backspace)
        check("Backspace in the project folder does nothing", "T1" in names(), names())
        click(tree, branch("A1"))
        key(Key.Key_Backspace)
        check("Backspace in the tree", tree.currentItem().text(0) == "A" and tree.hasFocus(), tree.currentItem().text(0))
        key(Key.Key_Up)
        check("arrow in the tree", tree.currentItem() is tree.topLevelItem(0) and "T1" in names(), names())

    @case
    def clicks():
        click(lv, item("A"))
        check("a click opens the folder, the keys stay in the list", mine() == ["A1", "A2", "TA"] and lv.hasFocus(), names())
        go(root)
        shown = shown_name()
        click(lv, item("T1")); click(lv, item("T3"), CTRL)
        check("Ctrl adds a line and shows nothing", chosen() == ["T1", "T3"] and shown_name() == "T1", (chosen(), shown))
        click(lv, item("T1"))
        check("a click on one of the chosen lines chooses this one", chosen() == ["T1"], chosen())
        click(lv, item("T3"), SHIFT)
        check("Shift takes the lines between", chosen() == ["T1", "T2", "T3"], chosen())
        key(Key.Key_A, CTRL)
        check("Ctrl+A takes all", chosen() == sorted(names()), chosen())
        click(lv, item("T4"), double=True)
        now = QtWidgets.QApplication.focusWidget()
        check("a double click goes into the table", shown_name() == "T4" and now is not None and T["T4"].isAncestorOf(now), now)

    @case
    def rename():
        click(lv, item("T4"))
        key(Key.Key_F2)
        check("F2: a new name", type_name("Tnew") and "Tnew" in names() and T["T4"].name() == "Tnew", names())
        lv.setFocus()
        key(Key.Key_F2)
        check("Esc keeps the name", type_name("Other", Key.Key_Escape) and "Tnew" in names() and T["T4"].name() == "Tnew", names())
        click(tree, branch("B"))
        key(Key.Key_F2)
        check("F2 in the tree", type_name("Bnew") and folder("Bnew") is not None, structure())
        tree.setFocus()
        key(Key.Key_F2)
        type_name("Other", Key.Key_Escape)
        click(tree, tree.topLevelItem(0))
        click(tree, branch("Bnew"), double=True)
        check("Esc in the tree; a later double click does not rename", folder("Bnew") is not None and not isinstance(QtWidgets.QApplication.focusWidget(), QtWidgets.QLineEdit), structure())
        go(root)

    @case
    def dragging():
        click(lv, item("T1"))
        ok = drag(lv, [item("T1"), item("T2")], tree, branch("Bnew"))
        check("two tables go into a folder of the tree", ok and content(folder("Bnew")) == ["T1", "T2"], content(folder("Bnew")))
        check("the user stays in the folder", mine() == ["A", "Bnew", "T3", "Tnew"], names())
        tabs = [x.name() for x in T.values() if x.isVisible()]
        check("only the tables of this folder are on the screen", set(tabs) <= {"T3", "Tnew"} and shown_name() in ("T3", "Tnew"), (tabs, shown_name()))
        ok = drag(lv, [item("T3")], lv, item("A"), edge=True)
        check("on a folder of the list, near the edge of the line", ok and content(folder("A")) == ["T3", "TA"], content(folder("A")))
        check("nothing can be dropped on a table", not drag(lv, [item("A")], lv, item("Tnew")))
        before = structure()
        drag(tree, [branch("A")], tree, branch("A"))
        check("a folder on itself: nothing happens", structure() == before, structure())
        click(tree, branch("A"))
        ok = drag(tree, [branch("A")], tree, branch("Bnew"))
        check("a folder with subfolders keeps its structure", structure() == {"Bnew": {"A": {"A1": {"Deep": {}}, "A2": {}}}}, structure())
        check("and its windows", [content(folder(f)) for f in ("A", "A1", "A2", "Deep")] == [["T3", "TA"], ["TA1"], ["TA2"], ["TD"]], [content(folder(f)) for f in ("A", "A1", "A2", "Deep")])
        check("the folder that was dragged is still open", tree.currentItem().text(0) == "A" and mine() == ["A1", "A2", "T3", "TA"], names())
        check("its table is on the screen", shown_name() in ("T3", "TA") and area.activeSubWindow().isVisible())
        drag(tree, [branch("A")], tree, tree.topLevelItem(0))
        check("back to the project folder", structure() == {"Bnew": {}, "A": {"A1": {"Deep": {}}, "A2": {}}}, structure())
        for f, n in (("Deep", "TD"), ("A2", "TA2"), ("Bnew", "T1")):
            click(tree, branch(f))
            check("the moved window is shown: " + n, T[n].isVisible() and n in names() and T[n].text(1, 3) == "3", names())
        go(root)
        split = tree.parentWidget()
        while not isinstance(split, QtWidgets.QSplitter):
            split = split.parentWidget()
        sizes = split.sizes()
        dock = w.findChild(QtWidgets.QDockWidget, "explorerWindow")
        w.resizeDocks([dock], [700], Qt.Orientation.Horizontal); wait()
        split.setSizes([1, 2000]); wait()
        bar, deep = tree.horizontalScrollBar(), branch("Deep")
        need = tree.visualItemRect(deep).left() + bar.value() + tree.fontMetrics().horizontalAdvance("Deep")
        check("a narrow tree can be scrolled to the end of the deepest name", tree.columnWidth(0) > need and bar.maximum() >= tree.columnWidth(0) - tree.viewport().width() > 0, (tree.columnWidth(0), need, bar.maximum(), tree.viewport().width()))
        split.setSizes([400, 500]); wait()
        check("a wide one has no scroll bar", bar.maximum() == 0 and tree.columnWidth(0) == tree.viewport().width(), (bar.maximum(), tree.columnWidth(0), tree.viewport().width()))
        split.setSizes(sizes); wait()

    @case
    def mouse_drag():
        """A drag with the mouse: it starts with all the chosen lines, and shows no window."""
        got = []
        lv.dragItems.connect(lambda its: got.append(sorted(i.text(0) for i in its)))
        go(folder("Bnew"))
        click(lv, item("T1")); click(lv, item("T2"), CTRL)
        shown = shown_name()
        h, p = w.windowHandle(), lv.viewport().mapTo(w, e.spot(lv, item("T2")))
        QtTest.QTest.mousePress(h, LEFT, NONE, p)
        wait(200)
        check("pressing one of the chosen lines keeps them all and shows nothing", chosen() == ["T1", "T2"] and shown_name() == shown, chosen())
        QtTest.QTest.mouseRelease(h, LEFT, NONE, p)
        wait()
        go(root)

    @case
    def deleting():
        go(folder("Bnew"))
        click(lv, item("T1")); click(lv, item("T2"), CTRL)
        asked = key(Key.Key_Delete, answer="No")
        check("several: one question, No keeps them", len(asked) == 1 and mine() == ["T1", "T2"], (asked, names()))
        asked = key(Key.Key_Delete, answer="Yes")
        check("Yes deletes them all", len(asked) == 1 and mine() == [], (asked, names()))
        check("the keys stay in the empty list", w.focusWidget() is lv, w.focusWidget())
        key(Key.Key_Backspace)
        check("Backspace from an empty folder", "A" in names(), names())
        lv.setFocus()
        lv.clearSelection()
        lv.setCurrentItem(item("A"))
        asked = key(Key.Key_Delete, answer="No")
        check("a folder in the list: No keeps it", len(asked) == 1 and "A" in names() and folder("A") is not None, asked)
        asked = key(Key.Key_Delete, answer="Yes")
        check("Yes deletes it with its subfolders", len(asked) == 1 and structure() == {"Bnew": {}} and "A" not in names(), (asked, structure(), names()))
        click(tree, branch("Bnew"))
        asked = key(Key.Key_Delete, answer="Yes")
        check("a folder in the tree", len(asked) == 1 and structure() == {} and tree.currentItem() is tree.topLevelItem(0), (asked, structure()))
        check("the rest is there", mine() == ["Tnew"] and T["T4"].text(1, 3) == "3", names())
        click(tree, tree.topLevelItem(0))
        asked = key(Key.Key_Delete, answer="Yes")
        check("the project folder cannot be deleted", asked == [] and mine() == ["Tnew"], (asked, names()))

    @case
    def new_folders():
        for _ in range(3):
            go(root)
            tree.setFocus()
            key(Key.Key_F7)
            type_name("New Folder (2)") if _ == 0 else key(Key.Key_Return)
        made = list(structure())
        check("F7: new folders have different names", len(made) == 3 and len(set(made)) == 3, made)


start(tests, None)
