"""Colours of the light and the dark theme: everything can be read (measured on the picture, not in the palette),
the colours chosen by the user stay, and a graph never depends on the theme."""
import os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from menu_case import *

THEMES = ((1, "dark"), (0, "light"))


def light(c):
    f = lambda v: v / 3294.6 if v <= 10 else ((v / 255 + .055) / 1.055) ** 2.4
    return .2126 * f(c >> 16 & 255) + .7152 * f(c >> 8 & 255) + .0722 * f(c & 255)


def contrast(img, r):
    """Between the most frequent colour of this part and the one farthest from it, 1 to 21 as in the rules of the web."""
    r, n = r.intersected(img.rect()), {}
    for y in range(r.top(), r.bottom() + 1):
        for x in range(r.left(), r.right() + 1):
            c = img.pixel(x, y) & 0xffffff
            n[c] = n.get(c, 0) + 1
    if not n:
        return 0
    back = light(max(n, key=n.get))
    return max((max(v, back) + .05) / (min(v, back) + .05) for v in map(light, n))


def colours(img):
    """The colours of at least one pixel in 50."""
    n = {}
    for y in range(img.height()):
        for x in range(img.width()):
            c = img.pixel(x, y) & 0xffffff
            n[c] = n.get(c, 0) + 1
    return sorted(c for c in n if n[c] * 50 > img.width() * img.height())


def text_of(w):
    if isinstance(w, (W.QLabel, W.QCheckBox, W.QRadioButton, W.QPushButton, W.QLineEdit, W.QAbstractSpinBox)):
        return w.text()
    if isinstance(w, W.QComboBox):
        return w.currentText()
    return "tabs" if isinstance(w, W.QTabBar) and w.count() else "header" if isinstance(w, W.QHeaderView) and w.count() else ""


def unreadable(d):
    """(how many texts, [those that cannot be read]) of what is seen of d now."""
    img, bad, n = d.grab().toImage(), [], 0
    k = img.devicePixelRatio()
    pixels = lambda r: QtCore.QRect(int(r.x() * k), int(r.y() * k), int(r.width() * k), int(r.height() * k))
    for w in d.findChildren(W.QWidget):
        if not w.isVisible() or w.visibleRegion().isEmpty() or not text_of(w).strip():
            continue
        seen = w.visibleRegion().boundingRect().translated(w.mapTo(d, QtCore.QPoint(0, 0)))
        if seen.width() < 12 or seen.height() < 8:
            continue
        part = seen.adjusted(3, 3, -3, -3)
        if part.width() > 250:                                  # the text of a button too, of a field at its left end
            part = QtCore.QRect(part.center().x() - 125 if isinstance(w, W.QPushButton) else part.x(), part.y(), 250, part.height())
        if part.height() > 60:                                  # the text of a label stands in the middle
            rows = isinstance(w, W.QHeaderView) and w.orientation() == QtCore.Qt.Orientation.Vertical
            part = QtCore.QRect(part.x(), part.y() if rows else part.center().y() - 20, part.width(), 40)
        n += 1
        c = contrast(img, pixels(part))
        if c < (4.5 if w.isEnabled() else 2.2):
            bad.append((type(w).__name__, text_of(w)[:30], w.isEnabled(), round(c, 1)))
        if isinstance(w, (W.QCheckBox, W.QRadioButton)) and w.isEnabled() and not w.isChecked():
            o = W.QStyleOptionButton()
            o.initFrom(w)
            what = W.QStyle.SubElement.SE_CheckBoxIndicator if isinstance(w, W.QCheckBox) else W.QStyle.SubElement.SE_RadioButtonIndicator
            box = w.style().subElementRect(what, o, w).translated(w.mapTo(d, QtCore.QPoint(0, 0)))
            if seen.contains(box):
                c = contrast(img, pixels(box.adjusted(-2, -2, 2, 2)))
                if c < 2.5:
                    bad.append(("the frame of " + type(w).__name__, text_of(w)[:30], round(c, 1)))
    return n, bad


def every_page(d):
    n, bad = 0, []

    def now():
        nonlocal n
        Q.qWait(10)
        k, b = unreadable(d)
        n += k
        bad.extend(x for x in b if x not in bad)

    def tabs():
        now()
        for t in d.findChildren(W.QTabWidget):
            if t.isVisible():
                for i in range(t.count()):
                    t.setCurrentIndex(i)
                    now()
    lists = [x for x in d.findChildren(W.QListWidget) if x.isVisible() and x.count() > 1] if d.findChildren(W.QStackedWidget) else []
    for x in lists[:1]:
        for i in range(x.count()):
            x.setCurrentRow(i)
            tabs()
    if not lists:
        tabs()
    return n, bad


def tests():
    t = table("Data", [1, 2, 3, 4], [1, 4, 9, 16])
    m, n = matrix("Mx", [[1, 2], [3, 5]]), M.newNote("a.py")
    n.setText("import os  # words\nx = 'text' + str(12)\n\ndef f(y):\n    return y\n")
    g = M.plot(t, ("2",), 2); g.show()
    proj = tmpfile("theme.sciprj")

    def preferences(work):
        with_dialog(lambda: call("showPreferencesDialog"), work)
        Q.qWait(50)

    def theme(i):
        def work(d):
            box = [w for k, w in fields(d) if "'Theme'" in k][0]
            show_page(box)
            box.setCurrentIndex(i)
            button(d, "Apply").click()
            Q.qWait(50)
        preferences(work)

    def picture(w):
        return w.grab().toImage()

    @case
    def graph_and_project():
        def now():
            activate(g); Q.qWait(50)
            M.rootFolder().save(proj)
            f = tmpfile("theme.png")
            g.exportImage(f) if hasattr(g, "exportImage") else g.activeLayer().exportImage(f)
            return g.activeLayer().grab().toImage(), open(proj, encoding="utf-8").read(), QtGui.QImage(f)
        call("applyTabbedWindows", QtCore.Q_ARG(bool, False)); Q.qWait(30)      # a tab is a little lower on the dark theme
        g.showNormal(); g.resize(640, 480)
        theme(0)
        first = now()
        for i, name in THEMES:
            theme(i)
            got = now()
            check(name + ": the graph on the screen is the same", got[0] == first[0])
            check(name + ": the exported graph is the same", not got[2].isNull() and got[2] == first[2])
            a, b = [[x for x in text.splitlines() if not x.startswith("geometry")] for text in (got[1], first[1])]
            odd = [(x, y) for x, y in zip(a, b) if x != y]
            check(name + ": the project is the same", len(a) == len(b) and not odd, odd[:5])
        new = {}                                                # {size: {theme: picture}}, the first one after the tabs has another size
        for i, name in THEMES * 4:
            theme(i)
            x = M.plot(t, ("2",), 2); x.showNormal(); x.resize(640, 480); activate(x); Q.qWait(50)
            img = x.activeLayer().grab().toImage()
            new.setdefault((img.width(), img.height()), {})[name] = img
            x.confirmClose(False); x.close(); Q.qWait(20)
        both = [v for v in new.values() if len(v) == 2]
        if both:
            check("a new graph too", all(v["dark"] == v["light"] for v in both), list(new))
        else:                                                   # frames of another width (Windows 11): other sizes, the same colours
            one = {k: colours(img) for v in new.values() for k, img in v.items()}
            check("a new graph too, by its colours", one["dark"] == one["light"], one)

    @case
    def frames_of_the_styles():
        """Frames of another width must not change the graphs, and the size of their texts, for ever."""
        call("applyTabbedWindows", QtCore.Q_ARG(bool, False)); Q.qWait(30)
        style = W.QApplication.style().objectName()
        g.showNormal(); g.resize(640, 480); activate(g); Q.qWait(50)

        def now():
            M.rootFolder().save(proj)
            return [l for l in open(proj, encoding="utf-8").read().splitlines() if l.startswith(("ggeometry", "ScaleFont", "PlotTitle"))]
        first, big = now(), None
        for name in ("Fusion", "Windows", "windowsvista", "Fusion", "Windows"):
            call("changeAppStyle", QtCore.Q_ARG(str, name)); Q.qWait(50)
            got = now()
            check(name + ": the graph keeps its size and its texts", got == first, [x for x in zip(got, first) if x[0] != x[1]][:3])
            check(name + ": and fills its window", g.activeLayer().parentWidget().rect().contains(g.activeLayer().geometry()), (g.activeLayer().parentWidget().size(), g.activeLayer().geometry()))
        g.showMaximized(); Q.qWait(50)
        for name in ("Fusion", "Windows"):
            call("changeAppStyle", QtCore.Q_ARG(str, name)); Q.qWait(50)
            check(name + ": a maximized graph stays inside of its window", g.activeLayer().parentWidget().rect().contains(g.activeLayer().geometry()), (g.activeLayer().parentWidget().size(), g.activeLayer().geometry()))
        g.showNormal()
        call("changeAppStyle", QtCore.Q_ARG(str, style)); Q.qWait(50)
        call("applyTabbedWindows", QtCore.Q_ARG(bool, True)); Q.qWait(30)

    @case
    def tables():
        def colours(w):
            v = w.findChild(W.QTableView)
            v.clearSelection(); v.setCurrentIndex(QtCore.QModelIndex())
            img = v.viewport().grab().toImage()
            r = v.visualRect(v.model().index(1, 0)).adjusted(2, 2, -3, -3)
            k = img.devicePixelRatio()
            r = QtCore.QRect(int(r.x() * k), int(r.y() * k), int(r.width() * k), int(r.height() * k))
            return light(img.pixel(r.topLeft()) & 0xffffff), contrast(img, r)
        for i, name in THEMES:
            theme(i)
            for w in (t, m):
                activate(w); Q.qWait(40)
                back, c = colours(w)
                check("%s: the cells of %s are %s and can be read" % (name, w.name(), name), (back < .1) == (name == "dark") and c > 4.5, (back, c))
            late = table("Late", [1, 2, 3]); activate(late); Q.qWait(40)
            back, c = colours(late)
            check(name + ": a new table too", (back < .1) == (name == "dark") and c > 4.5, (back, c))
            late.confirmClose(False); late.close()

    @case
    def selection():
        """Blue in every style and theme, also while another widget has the focus; not the accent colour of Windows."""
        def style(name=None):
            def work(d):
                box = [w for k, w in fields(d) if isinstance(w, W.QComboBox) and w.findText("Fusion") >= 0][0]
                show_page(box)
                if name:
                    box.setCurrentText(name)
                    button(d, "Apply").click()
                got.extend([box.currentText()] + [box.itemText(i) for i in range(box.count())])
            got = []
            preferences(work)
            return got
        theme(0)
        was, *names = style()
        for name in names + ["dark"]:
            theme(1) if name == "dark" else style(name)
            for w in (t, m):
                activate(w); Q.qWait(30)
                v = w.findChild(W.QTableView)
                h = v.horizontalHeader()
                for focus in (True, False):
                    if focus:
                        Q.mouseClick(h.viewport(), BTN.LeftButton, MOD.NoModifier, QtCore.QPoint(h.sectionViewportPosition(1) + 30, h.height() // 2))
                    else:
                        M.app.findChild(W.QTextEdit).setFocus()
                    Q.qWait(30)
                    img = v.viewport().grab().toImage()
                    k = img.devicePixelRatio()
                    r = v.visualRect(v.model().index(1, 1)).adjusted(4, 4, -4, -4)
                    r = QtCore.QRect(int(r.x() * k), int(r.y() * k), int(r.width() * k), int(r.height() * k))
                    back = QtGui.QColor(img.pixel(r.right(), r.center().y()))
                    c = contrast(img, r)
                    check("%s, %s, focus %s: a chosen column is blue and can be read" % (name, w.name(), focus), back.blue() > back.red() + 60 and c > 4.5, (back.name(), c))
                v.clearSelection()
        theme(0)
        style(was)

    @case
    def own_colours():
        """A colour the user has chosen for the tables is not changed with the theme."""
        def base():
            return t.palette().color(QtGui.QPalette.ColorRole.Base).name()

        def choose(want):
            def work(d):
                pages = d.findChildren(W.QListWidget)[0]
                pages.setCurrentRow([i for i in range(pages.count()) if pages.item(i).text() == "Tables"][0]); Q.qWait(20)
                label = [x for x in d.findChildren(W.QLabel) if x.isVisible() and "Background" in x.text()][0]
                buttons = [b for b in d.findChildren(W.QAbstractButton) if b.isVisible() and not b.text() and b.mapTo(d, QtCore.QPoint(0, 0)).x() > label.mapTo(d, QtCore.QPoint(0, 0)).x()
                           and abs(b.mapTo(d, b.rect().center()).y() - label.mapTo(d, label.rect().center()).y()) < 15]
                tm = QtCore.QTimer()

                def look():
                    x = W.QApplication.activeModalWidget()
                    if isinstance(x, W.QColorDialog):
                        x.setCurrentColor(QtGui.QColor(want)); x.accept()
                tm.timeout.connect(look); tm.start(20)
                buttons[-1].click()
                tm.stop()
                button(d, "Apply").click()
            preferences(work)
        theme(0)
        choose("#ffeecc")
        check("the colour is taken", base() == "#ffeecc", base())
        for i, name in THEMES:
            theme(i)
            check(name + ": it stays", base() == "#ffeecc", base())
        choose("#ffffff")
        theme(1); dark = base(); theme(0)
        check("the usual colours follow the theme again", light(int(dark[1:], 16)) < .1 and base() == "#ffffff", (dark, base()))

    @case
    def notes():
        for i, name in THEMES:
            theme(i)
            activate(n); Q.qWait(40)
            e = n.findChild(W.QAbstractScrollArea)
            img = e.viewport().grab().toImage()
            h = e.viewport().fontMetrics().height()
            back = light(img.pixel(img.width() - 5, img.height() - 5) & 0xffffff)
            check(name + ": the page of a note", (back < .1) == (name == "dark"), back)
            c = contrast(img, QtCore.QRect(0, 0, 400, h * 6))
            check(name + ": its text", c > 4.5, c)
            Q.keyClick(e, KEY.Key_H, MOD.ControlModifier); Q.qWait(30)
            k, bad = unreadable(n)
            check(name + ": find and replace", k >= 2 and not bad, (k, bad))
            Q.keyClick(W.QApplication.focusWidget() or e, KEY.Key_Escape); Q.qWait(20)

    @case
    def icons():
        """The commands of the tool bars and of the menus."""
        for i, name in THEMES:
            theme(i)
            faint, count = [], 0
            for w in (t, m, n, g):
                activate(w); Q.qWait(40)
                for b in M.app.findChildren(W.QToolButton):
                    if b.isVisible() and b.isEnabled() and not b.icon().isNull() and b.width() > 12:
                        img = b.parentWidget().grab(b.geometry()).toImage(); count += 1     # with the bar under it
                        c = contrast(img, img.rect().adjusted(3, 3, -3, -3))
                        if c < 2.5:
                            faint.append((w.name(), b.toolTip() or b.text(), round(c, 1)))
                for title, x in menus():
                    x.popup(QtCore.QPoint(20, 20)); Q.qWait(5)
                    img = x.grab().toImage(); k = img.devicePixelRatio()
                    for a in x.actions():
                        if a.isSeparator() or not a.isVisible():
                            continue
                        r = x.actionGeometry(a); count += 1
                        r = QtCore.QRect(int(r.x() * k), int(r.y() * k), int(r.width() * k), int(r.height() * k))
                        c = contrast(img, r.adjusted(30, 2, -4, -2))
                        if c < (4.5 if a.isEnabled() else 2):
                            faint.append((title, a.text(), a.isEnabled(), round(c, 1)))
                    x.close()
            check("%s: %d icons and entries can be seen" % (name, count), count > 100 and not faint, faint)

    @case
    def kept():
        """The theme is written to the settings."""
        for i, name in THEMES:
            theme(i)
            call("saveSettings")
            folder = os.path.dirname(W.QApplication.applicationFilePath())
            s = QtCore.QSettings(os.path.join(folder, "scidavis.ini"), QtCore.QSettings.Format.IniFormat)
            got = [s.value(k) for k in s.allKeys() if k.endswith("/Theme")]
            check(name + ": it is in the settings", [str(x) for x in got] == [str(i)], got)

    @case
    def dialogs():
        for i, name in THEMES:
            theme(i)
            done, total, left = set(), 0, []
            for w in (g, t, m):
                activate(w)
                if w is t:
                    select_columns(t, (2,))
                todo = [p for title, x in menus() if title not in ("View", "Help", "Windows", "File") for p, a in entries(x, (title,))
                        if (p[-1].endswith("...") or title == "Format") and p[-1] not in SKIP]
                for p in [("Preferences",)] * (w is g) + todo:
                    if p in done:
                        continue
                    done.add(p)
                    seen, begun = [], []

                    def look():
                        d = W.QApplication.activeModalWidget() or next((x for x in W.QApplication.topLevelWidgets() if isinstance(x, W.QDialog) and x.isVisible()), None)
                        if d is None or begun:
                            return
                        begun.append(d)
                        try:
                            if not isinstance(d, W.QFileDialog):
                                seen.append((d.windowTitle(), *every_page(d)))
                        finally:
                            d.reject()
                    timer = QtCore.QTimer()
                    timer.timeout.connect(lambda: QtCore.QTimer.singleShot(0, look))
                    timer.start(20)
                    call("showPreferencesDialog") if len(p) == 1 else entry(*p).trigger()
                    Q.qWait(50)
                    timer.stop()
                    for x in W.QApplication.topLevelWidgets():
                        if isinstance(x, W.QDialog) and x.isVisible():
                            left.append((p, x.windowTitle())); x.close()
                    for title, k, bad in seen:
                        total += k
                        check("%s: %s [%s]" % (name, "/".join(p), title), not bad, bad)
            check(name + ": no dialog stays open", not left, left)
            check("%s: %d texts were looked at" % (name, total), total > 300)


start(tests, lang="en")
