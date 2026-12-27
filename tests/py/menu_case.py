"""The menu bar for the tests: its entries as a user sees them, for each kind of window."""
from context_menu import *
from PyQt6 import sip


def menus():
    """[(title, menu)] of the menu bar."""
    return [(plain(a.text()), a.menu()) for a in M.app.menuBar().actions()]


def entries(menu, path=(), closed=False):
    """[(path, action)] of the entries that can be chosen, submenus too; closed: also those that cannot."""
    out = []
    menu.aboutToShow.emit()
    for a in menu.actions():
        if a.isSeparator() or not a.isVisible() or not (closed or a.isEnabled()):
            continue
        p = path + (plain(a.text()),)
        out += entries(a.menu(), p, closed) if a.menu() else [(p, a)]
    return out


def entry(*path):
    """The action of this entry, closed or not; the menus are filled anew."""
    menu, a = dict(menus())[path[0]], None
    for text in path[1:]:
        menu.aboutToShow.emit()
        found = [x for x in menu.actions() if not x.isSeparator() and plain(x.text()) == text]
        if not found:
            raise AssertionError((path, [x.text() for x in menu.actions()]))
        a = found[0]
        menu = a.menu()
    return a


def language(code):
    call("switchToLanguage", QtCore.Q_ARG(str, code))
    Q.qWait(30)


PROJ = tmpfile("menu-commands.sciprj")
# choose_everything: not chosen, they end the program, start another one, or ask the internet
SKIP = {"Quit", "New Project", "Restart Scripting", "Open in gnuplot", "Search for Updates", "Clear list",
        "Print...", "Print All Plots..."}      # the dialog of Windows, see test_print.py
# nothing to do in the window of this test
IDLE = {"": {"Delete Fit Tables", "Clear Log Information", "In a separate window"},
        "Table": {"Set Column(s) As/Y", "Recalculate"},
        "Matrix": {"Cut Selection", "Copy Selection", "Delete Selection", "Recalculate"},
        "Note": {"Undo", "Cut Selection", "Copy Selection", "Delete Selection", "Execute All"},
        "Graph": {"Undo", "Delete Selection", "Automatic Layout", "Disable tools", "Zoom Out"},
        "Empty graph": {"Undo", "Delete Selection", "Automatic Layout", "Disable tools", "Zoom Out"},
        "3D plot": set()}


class Urls(QtCore.QObject):
    seen = []

    @QtCore.pyqtSlot(QtCore.QUrl)
    def go(self, u):
        self.seen.append(u.toString())


def choose_everything(*kinds):
    """Chooses every entry of the menus in a new window of each kind: something has to happen, without errors."""
    urls = Urls()
    for scheme in ("http", "https", "file", "mailto"):
        QtGui.QDesktopServices.setUrlHandler(scheme, urls.go)
    data = table("Base", [1, 2, 3, 4, 5, 6, 7, 8], [1, 4, 9, 16, 9, 4, 2, 1])
    clip = W.QApplication.clipboard()

    def a_table():
        t = table("T", [1, 2, 3, 4], [1, 4, 9, 16])
        select_columns(t, (2,))
        return t

    def a_note():
        n = M.newNote("Nt"); n.setText("1+2")
        return n

    def a_3d_plot():
        m = matrix("Mx", [[1, 2, 3], [3, 5, 4], [2, 2, 1]]); activate(m)
        return new_windows(lambda: call("plot3DPolygons"), "Graph3D")[0]
    make = {"Table": a_table, "Matrix": lambda: matrix("Mx", [[1, 2], [3, 5]]), "Note": a_note, "Graph": lambda: M.plot(data, ("2",), 2), "Empty graph": lambda: M.newGraph("Em")}
    if opengl():
        make["3D plot"] = a_3d_plot

    def state(w):
        M.rootFolder().save(PROJ)
        area = M.app.findChild(W.QMdiArea)
        return dict(project=open(PROJ, encoding="utf-8").read(), windows=[(x.name(), x.isVisible()) for x in windows()], active=str(area.activeSubWindow()),
                    marks=sorted((a.text(), a.isChecked()) for k in (M.app, w) for a in k.findChildren(QtGui.QAction) if a.isCheckable()),
                    panels=[(x.windowTitle(), x.isVisible()) for k in (W.QDockWidget, W.QToolBar) for x in M.app.findChildren(k)],
                    controls=[(x.isVisible(), x.currentIndex()) for x in w.findChildren(W.QTabWidget)], fields=[(type(x).__name__, x.isVisible(), x.hasFocus()) for x in w.findChildren(W.QWidget)],
                    clipboard=clip.text() + str(clip.mimeData().formats()), status=[x.text() for x in M.app.statusBar().findChildren(W.QLabel)])

    chosen = set()                      # View and Help are the same for all windows
    for kind in kinds:
        if kind not in make:                # no OpenGL
            continue
        new = make[kind]
        w = new(); w.show(); activate(w)
        paths = [p for title, m in menus() for p, a in entries(m, (title,))]
        paths = [p for p in dict.fromkeys(paths) if p[-1] not in SKIP and p[1] not in ("Recent Projects", "Recent Data Files") and not (p in chosen and p[0] in ("View", "Help"))]
        chosen.update(paths)
        silent, broken = [], []
        for p in paths:
            old = {x.name() for x in windows()}
            w = new(); w.show(); activate(w)
            clip.setText("kept")
            for x in M.app.statusBar().findChildren(W.QLabel):
                x.setText("")
            urls.seen.clear()
            opened = []

            def look():
                x = W.QApplication.activeModalWidget() or W.QApplication.activePopupWidget()
                if x is None:
                    return
                opened.append((type(x).__name__, x.windowTitle(), x.text() if isinstance(x, W.QMessageBox) else ""))
                if isinstance(x, W.QMessageBox) and len(x.buttons()) > 1:
                    x.buttons()[-1].click()
                else:
                    x.reject() if isinstance(x, W.QDialog) else x.close()
            timer = QtCore.QTimer()
            timer.timeout.connect(lambda: QtCore.QTimer.singleShot(0, look))
            timer.start(25)
            try:
                a = entry(*p)
                before = dict(state(w), chosen=a.isChecked())
                a.trigger()
                Q.qWait(40)
                for x in W.QApplication.topLevelWidgets():
                    if isinstance(x, W.QDialog) and x.isVisible():
                        opened.append((type(x).__name__, x.windowTitle(), ""))
                        x.close()
                for pause in (0, 200, 800):                     # a busy computer needs longer
                    Q.qWait(pause)
                    after = dict(state(w), chosen=a.isChecked() if not sip.isdeleted(a) else None)
                    changed = [k for k in before if before[k] != after[k]]
                    if opened or urls.seen or changed:
                        break
                if not (opened or urls.seen or changed):
                    silent.append("/".join(p[1:]))
                broken += [(p, x) for x in opened if "Script Error" in x[1] or "Traceback" in x[2]]
            except Exception as x:
                broken.append((p, repr(x)))
            timer.stop()
            for x in windows():
                if x.name() not in old:
                    x.confirmClose(False); x.close()
            call("pickPointerCursor")
            call("savedProject")
        idle = IDLE[""] | IDLE[kind]
        known = lambda s: s in idle or s.split("/")[-1] in idle
        check("%s: %d entries chosen, no errors" % (kind, len(paths)), len(paths) > 20 and not broken, broken)
        check(kind + ": each one does something", not [s for s in silent if not known(s)], [s for s in silent if not known(s)])
