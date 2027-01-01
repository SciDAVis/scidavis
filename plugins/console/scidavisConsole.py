"""The IPython console in the window of the program: a window of its own, a tab or a panel, its menu, the
session note. The console itself is made by scidavisIPython.py; the program knows only plugin.json."""
import sys
from PyQt6 import QtCore, QtGui, QtWidgets, sip
import scidavisPlugins as sp

T = sp.translator(__file__)
WINDOW, TAB, PANEL = range(3)
ACTIONS = ("window", "tab", "panel")       # in plugin.json, in this order
NOTE = "IPython_session"
_views = {}                                # windowId of a window of the program -> View


def _alive(obj):
    return obj is not None and not sip.isdeleted(obj)


def _settings():
    import scidavisPanel
    return scidavisPanel._settings()


def _box():
    """The console with its side panel, None if there is none."""
    S = sys.modules.get("scidavisIPython")
    return S._box if S and _alive(S._window) and _alive(S._box) else None


class _Dock(QtWidgets.QDockWidget):
    def __init__(self, view):
        super().__init__("IPython", view.win)
        self.setObjectName("ipythonDock")

    def closeEvent(self, event):
        _settings().setValue("/General/IPythonOpen", False)
        super().closeEvent(event)


class _Tab(QtWidgets.QMdiSubWindow):
    def __init__(self, view):
        super().__init__()
        self.view = view
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_DeleteOnClose, False)
        self.setProperty("explorerType", T("Console"))        # the program shows it in the explorer

    def closeEvent(self, event):
        _settings().setValue("/General/IPythonOpen", False)
        event.ignore()                     # the console and its variables stay, only the tab goes
        QtCore.QTimer.singleShot(0, self.view.drop_tab)


class View:
    """The console as one window of the program shows it. There is one console, so only one of them holds it."""
    def __init__(self, win):
        self.win, self.id = win, str(win.property("windowId"))
        self.dock = self.tab = self.note = None

    # ---- the place ----
    def holds(self):
        box = _box()
        return box is not None and any(_alive(h) and h.widget() is box for h in (self.dock, self.tab))

    def open(self, mode=None):
        import scidavisIPython as S
        s = _settings()
        if mode is None:
            try:
                mode = int(s.value("/General/IPythonMode", WINDOW))
            except (TypeError, ValueError):
                mode = WINDOW
        mode = mode if mode in (WINDOW, TAB, PANEL) else WINDOW
        s.setValue("/General/IPythonMode", mode)
        s.setValue("/General/IPythonOpen", True)
        try:
            S.create()
        except Exception as e:
            QtWidgets.QMessageBox.critical(self.win, T("IPython Console"), T(
                "Could not start the IPython console (is the python folder with IPython and qtconsole present?):") + "\n%s: %s" % (type(e).__name__, e))
            return
        box = _box()
        for v in list(_views.values()):
            if v is not self:
                v.release()                # the window of another project must not keep an empty frame
        if _alive(self.dock) and self.dock.widget() is box:
            self.dock.setWidget(None)
        if mode == TAB:
            self._open_tab(box)
        else:
            self.drop_tab()
            self._open_dock(box, floating=mode == WINDOW)
        box.setFocus()
        self.sync()

    def _open_tab(self, box):
        area = self.win.findChild(QtWidgets.QMdiArea)
        if _alive(self.dock):
            self.dock.hide()
        if not _alive(self.tab):
            self.tab = _Tab(self)
            area.addSubWindow(self.tab)
        self.tab.setWindowTitle("IPython")
        self.tab.setWidget(box)
        box.show()
        self.tab.show()
        if area.viewMode() == QtWidgets.QMdiArea.ViewMode.TabbedView:
            self.tab.showMaximized()
        else:
            self.tab.resize(800, 500)
        area.setActiveSubWindow(self.tab)
        self._call("syncPluginItems")

    def _open_dock(self, box, floating):
        first = False
        if not _alive(self.dock):
            self.dock = _Dock(self)
            self.dock.visibilityChanged.connect(lambda *_: self.sync())
            # the layout was restored before this dock existed; addDockWidget() forgets the saved place
            if not self.win.restoreDockWidget(self.dock):
                self.win.addDockWidget(QtCore.Qt.DockWidgetArea.BottomDockWidgetArea, self.dock)
                first = True
        dock = self.dock
        dock.setWidget(box)
        box.show()
        placed = floating and dock.isFloating()
        dock.setFloating(floating)
        if floating and not placed:
            dock.resize(900, 600)
            c = self.win.geometry().center()
            dock.move(c.x() - 450, c.y() - 300)
        dock.show()
        dock.raise_()
        if first and not floating:
            self._share_bottom()

    def _share_bottom(self):
        """The first time: the console gets the larger part beside the project explorer, not the rest."""
        bottom = QtCore.Qt.DockWidgetArea.BottomDockWidgetArea
        others = [d for d in self.win.findChildren(QtWidgets.QDockWidget) if d is not self.dock and d.isVisible()
                  and not d.isFloating() and self.win.dockWidgetArea(d) == bottom]
        if others:
            w = self.win.width()
            self.win.resizeDocks([self.dock] + others, [w * 6 // 10] + [w * 4 // 10 // len(others)] * len(others),
                                 QtCore.Qt.Orientation.Horizontal)

    def drop_tab(self):
        """Take the console out of the tab and remove the tab."""
        tab, self.tab = self.tab, None
        if not _alive(tab):
            return
        box = tab.widget()
        if box is not None:
            tab.setWidget(None)
            box.setParent(None)
            box.hide()
        self.win.findChild(QtWidgets.QMdiArea).removeSubWindow(tab)
        sip.delete(tab)
        self._call("syncPluginItems")
        self.sync()

    def release(self):
        """Another window takes the console, or it is switched off."""
        if not _alive(self.win):
            return
        box = _box()
        if _alive(self.dock) and (box is None or self.dock.widget() is box):
            self.dock.setWidget(None)
            self.dock.hide()
        self.drop_tab()

    def toggle(self):
        """The button of the toolbar: opens the console where it was, or closes it."""
        if self.holds() and _box().isVisible():
            (self.tab if _alive(self.tab) else self.dock).close()
        else:                              # closed, behind another panel or in another window of the program
            self.open()
        self.sync()

    def sync(self):
        """Marks in the menu and the toolbar: where the console is now."""
        if not _alive(self.win):
            return
        dock = _alive(self.dock) and self.dock.widget() is not None and not self.dock.isHidden()
        tab = _alive(self.tab)
        now = {"window": dock and self.dock.isFloating(), "tab": tab, "panel": dock and not self.dock.isFloating(), "show": dock or tab}
        for name, on in now.items():
            a = self.win.findChild(QtGui.QAction, "plugin_console_" + name)
            if a is not None:
                a.setChecked(bool(on))

    def _call(self, slot):
        QtCore.QMetaObject.invokeMethod(self.win, slot, QtCore.Qt.ConnectionType.DirectConnection)

    # ---- the commands in the project ----
    def pending(self):
        import scidavisIPython as S
        return S.pending_count(self.id)

    def _find_note(self):
        """The session note, or the first free name for it: a table or a graph with that name is not touched."""
        name, i = NOTE, 2
        while True:
            w = next((x for x in self.win.windows() if x.name() == name), None)
            if w is None or w.metaObject().className() == "Note":
                return w, name
            name, i = "%s_%d" % (NOTE, i), i + 1

    def sync_note(self):
        """Put the commands typed since the last time into the note of the project. Returns how many."""
        import scidavisIPython as S
        n = self.pending()
        if not n:
            return 0
        note, name = (self.note, "") if _alive(self.note) else self._find_note()       # found again if it was renamed
        fresh = note is None or not note.text().strip()
        add = S.take_addition(self.id, fresh)
        if note is None:
            area = self.win.findChild(QtWidgets.QMdiArea)
            before = area.activeSubWindow()
            note = self.win.newNote(name)
            if before is not None and before is not note:       # the user goes on working where they are
                area.setActiveSubWindow(before)
        self.note = note
        note.setText(add if fresh else note.text().strip() + "\n\n" + add)
        self._call("modifiedProject")
        return n

    def save_note(self):
        if not self.sync_note():
            QtWidgets.QMessageBox.information(self.win, T("IPython Console"), T("There are no new commands to save."))

    def ask_keep(self):
        """Before the project goes away: keep the commands in a note? False = do not close."""
        n = self.pending()
        if not n:
            return True
        box = QtWidgets.QMessageBox(QtWidgets.QMessageBox.Icon.Question, T("IPython Console"),
                                    T("Commands of the IPython console that are not in the project: %d", n) + "\n\n"
                                    + T("Keep them in the note \"%s\"? (They stay in the console history file in any case.)", NOTE), parent=self.win)
        keep = box.addButton(T("Keep in the note"), QtWidgets.QMessageBox.ButtonRole.YesRole)
        drop = box.addButton(T("Do not keep"), QtWidgets.QMessageBox.ButtonRole.NoRole)
        box.addButton(QtWidgets.QMessageBox.StandardButton.Cancel)
        box.setDefaultButton(keep)
        box.exec()
        pressed = box.clickedButton()
        if pressed is keep:
            self.sync_note()
        answer = pressed is keep or pressed is drop
        box.deleteLater()
        return answer


def of(win):
    """The View of a window of the program."""
    key = str(win.property("windowId"))
    if key not in _views or not _alive(_views[key].win):
        view = _views[key] = View(win)

        def gone(*_):                      # sip does not notice the end of an object made by the program
            view.win = None
            _views.pop(key, None)
        win.destroyed.connect(gone)
    return _views[key]


def here():
    return of(sp.window())


# ---- plugin.json: menu entries ----
def window():
    here().open(WINDOW)


def tab():
    here().open(TAB)


def panel():
    here().open(PANEL)


def toggle():
    here().toggle()


def save_note():
    here().save_note()


def choose_python():
    v = here()
    if not (v.holds() and _box().isVisible()):
        v.open()
    import scidavisKernelDialog
    scidavisKernelDialog.show()


# ---- plugin.json: events of the program ----
def start():
    """The console was open when the program was closed, or in the window of the project before this one."""
    if not (here().holds() and _box().isVisible()):
        here().open()


def before_save():
    here().sync_note()


def before_close():
    return None if here().ask_keep() else "cancel"


def theme():
    import scidavisIPython as S
    S.apply_theme()


def unload():
    """Switched off in Manage plugins: nothing of the console stays in the window."""
    box = _box()
    for v in list(_views.values()):
        v.release()
    if box is not None:
        box.deleteLater()                  # a kernel in another Python ends with it


def send_code(data):
    """Run a cell of a note in the console, as if typed there."""
    box = _box()
    if box is None or not box.isVisible():
        here().open()
    if _box() is not None:
        import scidavisIPython as S
        S.run_b64(data)


def run_code(run, data):
    """Run a note in the kernel of the console, without the console."""
    import scidavisIPython as S
    S.run_note(run, data)


def stop_code():
    import scidavisIPython as S
    S.stop_notes()
