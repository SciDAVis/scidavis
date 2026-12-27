"""The menu bar: its menus for each kind of window, what can be chosen, keys, the three languages, the list of windows."""
import collections, os, re, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from menu_case import *

CTRL = MOD.ControlModifier


def tests():
    ALWAYS, LAST = ["File", "Edit", "View", "Scripting"], ["Windows", "Help"]
    titles = lambda: [t for t, m in menus()]

    def press(key, mod=MOD.NoModifier):
        M.app.activateWindow()
        Q.qWait(20)
        Q.keyClick(M.app, key, mod)
        Q.qWait(30)

    @case
    def ctrl_w():
        """The first time no menu has been opened yet; Qt has the same key in the menu of the title."""
        d = table("Src", [1, 2], [3, 4])
        make = dict(note=lambda: M.newNote("Ends"), table=lambda: M.newTable("Ends", 2, 2), matrix=lambda: M.newMatrix("Ends", 2, 2), graph=lambda: M.plot(d, ("2",), 2))
        for i in range(2):
            for kind, f in make.items():
                w = f(); w.show(); activate(w); w.confirmClose(False); Q.qWait(30)
                name = w.name()
                Q.keyClick(W.QApplication.focusWidget() or M.app, KEY.Key_W, CTRL); Q.qWait(50)
                check("Ctrl+W closes a %s%s" % (kind, ", the menu Windows was opened" if i else ""), name not in [x.name() for x in windows()], name)
            dict(menus())["Windows"].aboutToShow.emit()
        d.confirmClose(False); d.close(); Q.qWait(30)

    t = table("Data", [1, 2, 3, 4], [1, 4, 9, 16])
    m, n, e = matrix("Mat", [[1, 2], [3, 5]]), M.newNote("Words"), M.newGraph("Empty")
    g = M.plot(t, ("2",), 2); g.show()
    kinds = [(t, ["Plot", "Analysis", "Table"]), (m, ["3D Plot", "Matrix"]), (n, []), (g, ["Graph", "Tools", "Analysis", "Format"]), (e, ["Graph", "Tools", "Analysis", "Format"])]
    if opengl():
        kinds.append((new_windows(lambda: (activate(m), call("plot3DPolygons")), "Graph3D")[0], ["Format"]))

    @case
    def menus_of_a_window():
        for w, own in kinds + kinds[::-1]:                      # each after another one
            activate(w)
            name = w.name()
            check(name + ": its menus", titles() == ALWAYS + own + LAST, titles())
            graph, tab = own[-1:] == ["Format"], w is t
            can = {("File", "Export table to text / CSV..."): tab, ("File", "Export Graph"): graph, ("File", "Save As Template..."): w is not n,
                   ("File", "Print..."): True, ("Edit", "Copy Selection"): graph and "Tools" in own or not graph, ("Windows", "Close Window"): True}
            got = {p: entry(*p).isEnabled() for p in can}
            bad = {p: v for p, v in got.items() if v != can[p]}
            check(name + ": what can be chosen", not bad, bad)

    @case
    def without_windows():
        """An empty folder, the only window hidden or closed: nothing may happen to windows nobody sees."""
        root = M.app.activeFolder()
        everything = lambda f: sorted((w.name(), w.numCols() if hasattr(w, "numCols") else 0) for w in f.windows()) + sum((everything(x) for x in f.folders()), [])
        closed = [("File", "Export Graph"), ("File", "Print..."), ("File", "Print All Plots..."), ("File", "Save As Template..."), ("File", "Export table to text / CSV..."),
                  ("Edit", "Cut Selection"), ("Edit", "Copy Selection"), ("Edit", "Paste Selection"), ("Edit", "Delete Selection")]

        def nothing(what, tabs):
            Q.qWait(60)
            check(what + ": only the general menus", titles() == ALWAYS + (["Help"] if tabs else LAST), titles())
            bad = [p for p in closed if entry(*p).isEnabled()]
            check(what + ": nothing to print, export or copy", not bad, bad)
            if not tabs:
                got = [p[-1] for p, a in entries(dict(menus())["Windows"], ("Windows",))]
                check(what + ": in Windows only the list", "Data" in got and "Close Window" not in got and "Duplicate" not in got, got)
            old = everything(root)
            press(KEY.Key_W, CTRL)
            check(what + ": Ctrl+W touches no unseen window", everything(root) == old, set(old) ^ set(everything(root)))

        for tabs in (True, False):
            how = "tabs, " if tabs else "floating, "
            call("applyTabbedWindows", QtCore.Q_ARG(bool, tabs)); Q.qWait(30)
            M.app.setActiveFolder(root)
            activate(t)
            for w in root.windows():
                w.confirmClose(False)
            f = M.Folder("Nothing%d" % tabs); root.addChild(f)
            M.app.setActiveFolder(f)
            nothing(how + "an empty folder", tabs)
            only = M.newNote("Only%d" % tabs); activate(only); Q.qWait(30)
            check(how + "a window opened there: its menus", titles() == ALWAYS + LAST, titles())
            only.confirmClose(False)
            call("hideActiveWindow")
            nothing(how + "the only window hidden", tabs)
            only = M.newMatrix("End%d" % tabs, 2, 2); activate(only); only.confirmClose(False); Q.qWait(30)
            call("closeActiveWindow")
            nothing(how + "the last window closed", tabs)
            M.app.setActiveFolder(root); Q.qWait(50)
            activate(t)
            check(how + "back: the menus of the table", titles() == ALWAYS + ["Plot", "Analysis", "Table"] + LAST, titles())
            a, b = M.newNote("One%d" % tabs), M.newNote("Two%d" % tabs)
            activate(b); call("hideActiveWindow"); Q.qWait(50)
            now = M.app.findChild(W.QMdiArea).activeSubWindow()
            check(how + "one of many hidden: another one is current", now is not None and now is not b and now.isVisible(), now and now.name())
            got = [x[-1] for x, act in entries(dict(menus())["Windows"], ("Windows",))]
            check(how + "and its commands are there", "Close Window" in got, got)
            for w in (a, b):
                w.confirmClose(False); w.close()
        call("applyTabbedWindows", QtCore.Q_ARG(bool, True)); Q.qWait(30)

    activate(t)
    entry_menu = dict(menus())

    @case
    def order_and_languages():
        def letter(s):
            found = re.search(r"&([^&\s])", s.replace("&&", ""))
            return found and found[1].lower()

        def look(menu, path, code):
            menu.aboutToShow.emit()
            acts = [a for a in menu.actions() if a.isVisible()]
            line = "".join("-" if a.isSeparator() else "x" for a in acts)
            if "--" in line or line[:1] == "-" or line[-1:] == "-":
                wrong["separators"].append((path, line))
            real = [a for a in acts if not a.isSeparator()]
            names = collections.Counter(plain(a.text()) for a in real)
            wrong["twice"] += [(path, x) for x, k in names.items() if k > 1]
            wrong["empty"] += [path for a in real if not a.text().strip() or a.menu() and not a.menu().actions()]
            if code != "en" and path[-1] not in lists:
                wrong["not translated"] += [(path, a.text()) for a in real if not re.match(r"&\d+ ", a.text()) and re.search("[a-z]{3}", names_out(a.text())) and not re.search("[а-яіїєґ]", a.text().lower())]
            for a in real:
                texts.append(a.text())
                if a.menu():
                    look(a.menu(), path + (plain(a.text()),), code)
        names_out = lambda s: re.sub("scidavis|gnuplot|github", "", s.lower())
        first = {}
        for code in ("en", "uk", "ru", "en"):
            language(code)
            for w, own in kinds:
                activate(w)
                wrong, texts = collections.defaultdict(list), []
                bar = M.app.menuBar().actions()
                lists = [plain(a.text()) for a in bar if a.menu() is entry_menu["Windows"]]
                for a in bar:
                    texts.append(a.text())
                    look(a.menu(), (plain(a.text()),), code)
                letters = collections.Counter(filter(None, (letter(a.text()) for a in bar)))
                wrong["the same letter with Alt"] = [x for x, k in letters.items() if k > 1]
                for what in ("separators", "twice", "empty", "not translated", "the same letter with Alt"):
                    check("%s, %s: %s" % (code, w.name(), what), not wrong[what], wrong[what])
                if code == "en":
                    check("%s: the same menus after the other languages" % w.name(), first.setdefault(w.name(), texts) == texts, set(texts) ^ set(first[w.name()]))
            bars = [b.windowTitle() for b in M.app.findChildren(W.QToolBar) if b.windowTitle()]
            check(code + ": the toolbars have different names", len(set(bars)) == len(bars), bars)
    @case
    def keys():
        """One key, one command."""
        for w, own in kinds:
            activate(w)
            found = collections.defaultdict(set)
            for title, menu in menus():
                for p, a in entries(menu, (title,)):
                    if not a.shortcut().isEmpty():
                        found[a.shortcut().toString()].add(p)
            for a in M.app.actions():
                if a.isEnabled() and not a.shortcut().isEmpty() and a.shortcut().toString() in found:
                    found[a.shortcut().toString()].add(next(p for p in found[a.shortcut().toString()]) if plain(a.text()) in [p[-1] for p in found[a.shortcut().toString()]] else ("window", a.text()))
            bad = {k: v for k, v in found.items() if len(v) > 1}
            check("%s: %d keys, each for one command" % (w.name(), len(found)), len(found) > 15 and not bad, bad)
        for w in (t, m):
            activate(w)
        area = M.app.findChild(W.QMdiArea)
        now = lambda: area.activeSubWindow().name()
        got = []
        for i in range(2):
            press(KEY.Key_F6); got.append(now())
        check("F6: the window used before, and back", got == ["Data", "Mat"], got)
        seen = set()
        shown = {w.name() for w in area.subWindowList() if not w.isHidden()}
        for i in shown:
            press(KEY.Key_F5); seen.add(now())
        check("F5: all windows one after another", seen == shown, seen ^ shown)
        activate(m)
        old = [w.name() for w in windows()]
        press(KEY.Key_T, CTRL)
        new = [w for w in windows() if w.name() not in old]
        check("Ctrl+T: a new table", len(new) == 1 and new[0].metaObject().className() == "Table", new)
        for w in new:
            w.confirmClose(False); w.close()

    @case
    def opened_with_the_mouse():
        activate(t)
        b = M.app.menuBar()
        a = [x for x in b.actions() if plain(x.text()) == "Table"][0]
        got = menu(lambda: (Q.mouseClick(b, BTN.LeftButton, MOD.NoModifier, b.actionGeometry(a).center()), Q.qWait(200)), "Add Column")
        check("a click on the menu, Enter on the entry", t.numCols() == 3 and "Sort Table" in got, (t.numCols(), got))

    @case
    def list_of_windows():
        x = M.newNote("Rock & Roll")
        activate(x)
        name = x.name()
        texts = lambda: [a.text() for a in entry_menu["Windows"].actions() if not a.isSeparator()]
        entry_menu["Windows"].aboutToShow.emit()
        check("a name with &: seen as it is", name.replace("&", "&&") in texts(), texts())
        activate(m)
        a = entry("Windows", "Data")
        a.trigger(); Q.qWait(30)
        check("a window is chosen", M.app.findChild(W.QMdiArea).activeSubWindow() is t)
        check("and marked", entry("Windows", "Data").isChecked() and not entry("Windows", "Mat").isChecked())
        many = [M.newNote("Many%d" % i) for i in range(10)]
        entry_menu["Windows"].aboutToShow.emit()
        check("more than nine: the others are in a dialog", "More windows..." in texts() and len([s for s in texts() if s.startswith("Many")]) < 10, texts())
        explorer = [x for x in M.app.findChildren(W.QDockWidget) if x.windowTitle() == "Project Explorer"][0]
        explorer.hide()
        entry("Windows", "More windows...").trigger(); Q.qWait(20)
        check("which shows the explorer", explorer.isVisible())
        drive(entry("Windows", "More windows...").trigger)
        check("or says where to look", len(boxes) == 1 and "project explorer" in boxes[0], boxes)
        for on in (False, True):
            call("applyTabbedWindows", QtCore.Q_ARG(bool, on)); Q.qWait(30)
            can = [entry("Windows", s).isEnabled() for s in ("Cascade", "Tile", "Window Geometry...")]
            check("tabs %s: arranging of windows" % on, can == [not on] * 3, can)
        for w in many + [x]:
            w.confirmClose(False); w.close()

    @case
    def question_closed_in_another_way():
        """The window is closed when Delete is chosen, not when the question just goes away."""
        w = M.newGraph("Kept")
        activate(w)
        w.confirmClose(True)

        def gone():
            d = W.QApplication.activeModalWidget()
            if isinstance(d, W.QMessageBox):
                d.reject()
        timer = QtCore.QTimer(); timer.timeout.connect(lambda: QtCore.QTimer.singleShot(0, gone)); timer.start(20)
        entry("Windows", "Close Window").trigger()
        timer.stop(); Q.qWait(50)
        check("the window is still there", w in windows() and w.isVisible())
        f = tmpfile("menu.sciprj")
        M.rootFolder().save(f)
        check("and is saved", "Kept" in open(f, encoding="utf-8").read())
        w.setWindowLabel("changed"); call("modifiedProject")
        timer.start(20)
        M.app.close()
        timer.stop(); Q.qWait(50)
        check("the same with the question about saving at the end", M.app.isVisible() and w in windows())
        w.confirmClose(False); w.close()


start(tests, lang="en")
