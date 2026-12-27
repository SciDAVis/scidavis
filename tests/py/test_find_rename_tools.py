"""Find, Rename window, the editor of a colour map, fit of several peaks chosen with the mouse."""
import math, os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from file_dialogs import *

Q = QtTest.QTest
LEFT = QtCore.Qt.MouseButton.LeftButton


def tests():
    root = M.rootFolder()

    def current():
        w = M.app.findChildren(W.QMdiArea)[0].currentSubWindow()
        return w and w.name()

    def find(text, **boxes_):
        """Titles of the check boxes: true or false."""
        def work(d):
            d.findChildren(W.QComboBox)[0].setEditText(text)
            for b in d.findChildren(W.QCheckBox):
                for k, v in boxes_.items():
                    if b.text().replace("&", "").startswith(k.replace("_", " ")):
                        b.setChecked(v)
            button(d, "Find").click()
            d.close()
        drive(lambda: call("showFindDialogue"), work)
        return current()

    @case
    def find_without_folders():
        a, b = M.newTable("Alpha", 2, 2), M.newTable("Beta-one", 2, 2)
        a.setWindowLabel("measured in May")
        check("begin of a name, capital letters do not matter", find("beta") == "Beta-one", current())
        check("nothing found, there is no folder below: a message", find("nothing here") == "Beta-one" and len(boxes) == 1, boxes)
        check("a label", find("measured", Window_Labels=True, Window_Names=False) == "Alpha" and not boxes, boxes)
        find("ALPHA", Case_Sensitive=True)
        check("case sensitive", len(boxes) == 1, boxes)
        find("Alph", Partial=False)
        check("the whole name", len(boxes) == 1, boxes)
        find("nothing", Folder_Names=True)
        check("no folder of this name: a message", len(boxes) == 1, boxes)

    @case
    def find_in_folders():
        """tree: root > one > two; root > other"""
        lv = [w for w in M.app.findChildren(W.QTreeWidget) if w.metaObject().className() == "FolderListView" and w.topLevelItemCount()]
        tree = [w for w in lv if w.topLevelItem(0).text(0) == root.name()][0]

        top = tree.topLevelItem(0)

        def folder_with(table):
            tree.setCurrentItem(top)
            Q.qWait(20)
            call("addFolder")
            tree.closePersistentEditor(tree.currentItem())
            Q.qWait(20)
            M.newTable(table, 2, 2)
            return tree.currentItem()
        one, two = folder_with("Inside"), folder_with("Outside")
        check("two folders side by side", top.childCount() == 2 and one is not two, top.childCount())
        tree.setCurrentItem(top)
        Q.qWait(20)
        check("a window of a folder below is found and its folder opened", find("Insi") == "Inside" and tree.currentItem() is one and not boxes,
              (current(), boxes, tree.currentItem().text(0)))
        find("Outside")
        check("a folder beside the current one is not searched", len(boxes) == 1 and tree.currentItem() is one, (boxes, tree.currentItem().text(0)))
        tree.setCurrentItem(top)
        Q.qWait(20)
        find("Inside", Include_Subfolders=False)
        check("without subfolders", len(boxes) == 1 and tree.currentItem() is top, boxes)
        find(two.text(0), Folder_Names=True, Window_Names=False)
        check("a folder by its name", not boxes and tree.currentItem() is two, (boxes, tree.currentItem().text(0)))
        tree.setCurrentItem(top)
        Q.qWait(20)

    @case
    def rename():
        t = M.newTable("Old", 2, 3)
        for r in (1, 2, 3):
            t.setCell(1, r, r); t.setCell(2, r, r * r)
        g = M.plot(t, "2", 1)

        def name(new, label=None):
            def work(d):
                d.findChildren(W.QLineEdit)[0].setText(new)
                if label is not None:
                    d.findChildren(W.QTextEdit)[0].setPlainText(label)
                button(d, "OK").click()
                if d.isVisible():
                    d.reject()
            activate(t)
            drive(lambda: call("renameActiveWindow"), work)
        name("New name", "a\nlabel")
        check("a new name and label", (t.name(), t.windowLabel()) == ("Newname", "a label"), (t.name(), t.windowLabel()))
        check("the curve goes with its table", list(g.activeLayer().curveNames()) == ["Newname_2"], g.activeLayer().curveNames())
        t.setCell(2, 1, 7.0)
        Q.qWait(30)
        check("and follows it", g.activeLayer().curve(0).y(0) == 7.0, g.activeLayer().curve(0).y(0))
        name("a_b")
        check("an underscore becomes a minus, with a message", t.name() == "a-b" and len(boxes) == 1, (t.name(), boxes))
        for bad in ("", "Alpha", "x/y", "2"):
            name(bad)
            check("%r is refused with one message" % bad, t.name() == "a-b" and len(boxes) == 1, (t.name(), boxes))
        name("Дані")
        check("letters of any language", t.name() == "Дані" and not boxes, (t.name(), boxes))

    @case
    def peaks_with_the_mouse():
        t = M.newTable("Pk", 2, 101)
        for r in range(101):
            x = r / 10
            t.setCell(1, r + 1, x)
            t.setCell(2, r + 1, 5 * math.exp(-2 * ((x - 3) / 1.0) ** 2) + 3 * math.exp(-2 * ((x - 7) / 1.5) ** 2))
        g = M.plot(t, "2", 0)
        g.resize(700, 560); g.show(); Q.qWait(100)
        l = g.activeLayer()
        l.enableAutoscaling(False); l.setScale(2, 0, 10); l.setScale(0, 0, 10); l.replot()
        activate(g)
        c = l.canvas()

        def two(d):
            d.setIntValue(2)
            d.accept()
        before = [w.name() for w in windows()]
        drive(lambda: call("fitMultiPeakGauss"), two)
        r = c.contentsRect()
        for x, y in ((3, 5), (7, 3)):
            p = QtCore.QPoint(r.left() + round(x / 10 * (r.width() - 1)), r.top() + round((1 - y / 10) * (r.height() - 1)))
            Q.mouseClick(c, LEFT, pos=p)
            Q.mouseClick(c, LEFT, pos=p)
            Q.mouseDClick(c, LEFT, pos=p)
            Q.qWait(30)
        Q.qWait(100)
        logs = [w.toPlainText() for w in M.app.findChildren(W.QTextEdit) if "R^2" in w.toPlainText() or "Chi^2" in w.toPlainText()]
        check("the fit is in the log", bool(logs), logs)
        import re
        num = [float(v) for v in re.findall(r"= *(-?\d[\d.]*(?:e[+-]?\d+)?) *\+/-", logs[-1])] if logs else []
        want = [0, 5 * math.sqrt(math.pi / 2), 3, 1, 3 * 1.5 * math.sqrt(math.pi / 2), 7, 1.5]
        near = lambda v: any(abs(v - n) < 1e-3 for n in num)
        check("areas, centres and widths of both peaks", len(num) >= 6 and all(near(v) for v in want[1:]), (num, logs and logs[-1][-900:]))
        check("no tool and no mark is left", not [w for w in c.findChildren(W.QWidget) if "Tool" in w.metaObject().className()])
        W.QApplication.restoreOverrideCursor()
        call("pickPointerCursor")

    @case
    def tool_given_up():
        t = M.newTable("Gu", 2, 5)
        for r in range(5):
            t.setCell(1, r + 1, r); t.setCell(2, r + 1, r)
        g = M.plot(t, "2", 0); g.show(); activate(g); Q.qWait(50)
        drive(lambda: call("fitMultiPeakLorentz"), lambda d: (d.setIntValue(3), d.accept()))
        call("pickPointerCursor")
        g.confirmClose(False); g.close()
        drive(lambda: call("fitMultiPeakLorentz"), lambda d: d.reject())
        check("the tool is given up, the graph closed: nothing breaks", True)

    @case
    def colour_map():
        m = M.newMatrix("Cm", 4, 4)
        for r in range(4):
            for c in range(4):
                m.setCell(r + 1, c + 1, 10.0 * (r * 4 + c))
        activate(m)
        g = new_windows(lambda: call("plotColorMap"), "MultiLayer")[0]
        activate(g)
        got = {}

        def work(d):
            tree = d.findChildren(W.QTreeWidget)[0]
            it = tree.topLevelItem(0)
            while it.childCount():
                it = it.child(0)
            tree.setCurrentItem(it)
            Q.qWait(20)
            for b in d.findChildren(W.QRadioButton):
                if "Custom" in b.text():
                    b.setChecked(True)
            e = [w for w in d.findChildren(W.QWidget) if w.metaObject().className() == "ColorMapEditor"][0]
            show_page(e)
            tab = e.findChildren(W.QTableWidget)[0]
            ins, dele = button(e, "Insert"), button(e, "Delete")
            levels = lambda: [float(tab.item(i, 0).text()) for i in range(tab.rowCount())]
            got["start"] = levels()
            got["free"] = (ins.isEnabled(), dele.isEnabled())
            tab.setCurrentCell(tab.rowCount() - 1, 0)
            got["last"] = (ins.isEnabled(), dele.isEnabled())
            ins.click()
            got["inserted"] = levels()
            tab.item(1, 0).setText("30")
            got["edited"] = levels()
            tab.item(1, 0).setText("999")
            got["refused"] = levels()
            for i in range(5):                                  # until only the ends are left
                tab.setCurrentCell(1, 0)
                if dele.isEnabled():
                    dele.click()
            got["ends"] = levels()
            tab.setCurrentCell(1, 0)
            ins.click()
            tab.item(1, 0).setText("40")
            button(d, "Apply").click()
            button(d, "OK").click()
            if d.isVisible():
                d.reject()
        with_dialog(lambda: call("showGeneralPlotDialog"), work)
        check("levels of the default map", got.get("start", [0])[0] == 0 and got["start"][-1] == 150, got)
        check("the last level cannot be deleted, one can be put before it", got["last"] == (True, False), got["last"])
        check("a level in the middle", len(got["inserted"]) == len(got["start"]) + 1 and got["inserted"][-2] == sum(got["start"][-2:]) / 2, got["inserted"])
        check("a level typed", got["edited"][1] == 30, got["edited"])
        check("a level outside of the range is refused", got["refused"][1] == 30, got["refused"])
        check("the ends stay", got["ends"] == [0, 150], got["ends"])
        f = tmpfile("cm.sciprj"); root.save(f)
        text = open(f, encoding="utf-8").read()
        import re
        stops = re.findall(r"<Stop>([^<\t]*)\t", text)
        check("saved with the map", stops and all(abs(float(s) - 40 / 150) < 1e-5 for s in stops), stops)


start(tests, lang="en")
