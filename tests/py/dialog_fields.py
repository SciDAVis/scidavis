"""Fields of the settings dialogs, for test_dialog_fields.py: what is set in a dialog and applied is there when the
dialog is opened again."""
from harness import *
from PyQt6 import QtCore, QtTest, QtWidgets as W

DIRECT = QtCore.Qt.ConnectionType.DirectConnection
messages = []       # the message boxes that were closed
EDITORS = (W.QSpinBox, W.QDoubleSpinBox, W.QComboBox, W.QCheckBox, W.QRadioButton, W.QLineEdit, W.QGroupBox)


def call(name, *args):
    QtCore.QMetaObject.invokeMethod(M.app, name, DIRECT, *args)


def opengl():
    """Can this computer draw 3D at all? Qt needs OpenGL 2, Windows without a video driver has 1.1."""
    from PyQt6 import QtGui
    context = QtGui.QOpenGLContext()
    return context.create() and context.format().majorVersion() >= 2


def with_dialog(opener, work):
    """Opens the dialog, modal or not, runs work(dialog) and closes it; what work returned (or raised)."""
    got = {}

    def inside():
        ds = [d for d in W.QApplication.topLevelWidgets() if isinstance(d, W.QDialog) and d.isVisible() and not isinstance(d, W.QMessageBox)]
        if not ds:
            got["error"] = AssertionError("the dialog did not open")
            return
        d = ds[-1]
        try:
            got["value"] = work(d)
        except Exception as x:
            got["error"] = x
        try:
            d.reject()
        except RuntimeError:
            pass                                            # it has closed itself
    def janitor():                                          # a message about a wrong value stops the program
        m = W.QApplication.activeModalWidget()
        if isinstance(m, W.QMessageBox):
            messages.append(m.text())
            m.close()
    clean = QtCore.QTimer()
    clean.timeout.connect(janitor)
    clean.start(150)
    timer = QtCore.QTimer()
    timer.setSingleShot(True)
    timer.timeout.connect(inside)
    timer.start(60)
    opener()
    for _ in range(100):
        if got:
            break
        QtTest.QTest.qWait(10)
    QtTest.QTest.qWait(10)
    clean.stop()
    if "error" in got:
        raise got["error"]
    return got.get("value")


def button(d, text):
    return [b for b in d.findChildren(W.QPushButton) if b.text().replace("&", "") == text][0]


def show_page(w):
    """The dialogs apply the page that is shown."""
    p = w
    while p.parentWidget() is not None:
        q = p.parentWidget()
        if isinstance(q, W.QStackedWidget):
            tabs = q.parentWidget()
            (tabs if isinstance(tabs, W.QTabWidget) else q).setCurrentWidget(p)
        p = q


def fields(d):
    """[(name, widget)]: the name is the class, the number and the text beside it."""
    out, count = [], {}
    for w in d.findChildren(W.QWidget):
        if not isinstance(w, EDITORS) or isinstance(w.parentWidget(), (W.QAbstractSpinBox, W.QComboBox)):
            continue
        if isinstance(w, W.QGroupBox) and not w.isCheckable():
            continue
        kind = type(w).__name__
        count[kind] = count.get(kind, 0) + 1
        out.append(("%s %d%s" % (kind, count[kind], label(w)), w))
    return out


def label(w):
    if isinstance(w, (W.QCheckBox, W.QRadioButton)):
        t = w.text()
    elif isinstance(w, W.QGroupBox):
        t = w.title()
    else:
        t = ""
        y, x = w.y() + w.height() // 2, w.x()
        near = [l for l in (w.parentWidget().findChildren(W.QLabel) if w.parentWidget() else []) if l.parentWidget() is w.parentWidget() and l.x() < x and abs(l.y() + l.height() // 2 - y) < 14]
        if near:
            t = max(near, key=lambda l: l.x()).text()
    return " '%s'" % t.replace("&", "") if t else ""


def value(w):
    if isinstance(w, (W.QSpinBox, W.QDoubleSpinBox)):
        return w.value()
    if isinstance(w, W.QComboBox):
        return w.currentText() if w.isEditable() else w.currentIndex()
    if isinstance(w, W.QLineEdit):
        return w.text()
    return w.isChecked()


def change(w):
    """Another value; False when there is none."""
    old = value(w)
    if isinstance(w, (W.QSpinBox, W.QDoubleSpinBox)):
        w.stepUp()
        if value(w) == old:
            w.stepDown()
    elif isinstance(w, W.QComboBox):
        if w.count() < 2:
            return False
        i = (w.currentIndex() + 1) % w.count()
        if w.isEditable() and w.itemText(i) == old:
            i = (i + 1) % w.count()
        w.setCurrentIndex(i)
        w.activated.emit(i)
    elif isinstance(w, W.QLineEdit):
        try:
            new = "%g" % (float(old.replace(",", ".") or 1) + 1)
        except ValueError:
            new = old + "x"
        w.setFocus()
        w.selectAll()
        QtTest.QTest.keyClicks(w, new)
        w.editingFinished.emit()
    elif isinstance(w, W.QRadioButton):
        if old:
            return False
        w.click()
    elif isinstance(w, W.QGroupBox):
        w.setChecked(not old)
    else:
        w.click()
    return value(w) != old


def put(w, v):
    """The value from before."""
    if isinstance(w, (W.QSpinBox, W.QDoubleSpinBox)):
        w.setValue(v)
    elif isinstance(w, W.QComboBox):
        if w.isEditable():
            w.setEditText(v)
        else:
            w.setCurrentIndex(v)
            w.activated.emit(v)
    elif isinstance(w, W.QLineEdit):
        w.setFocus()
        w.selectAll()
        QtTest.QTest.keyClicks(w, v) if v else w.clear()
        w.editingFinished.emit()
    else:
        w.setChecked(v)


def round_trip(opener, prepare=lambda d: None, skip=(), apply="Apply"):
    """{field: what is wrong} for every field that can be changed, and the number of these fields."""
    def usable(d):
        prepare(d)
        out = []
        for n, w in fields(d):
            show_page(w)
            if w.isEnabled() and w.isVisible():     # the dialog is not opened again for the others
                out.append(n)
        return out
    names = with_dialog(opener, usable)
    bad, done = {}, 0
    for name in names:
        if any(s in name for s in skip):
            continue

        def edit(d):
            prepare(d)
            w = dict(fields(d)).get(name)
            if w is None:
                return None
            show_page(w)
            old = value(w)
            if not w.isEnabled() or not w.isVisible() or not change(w):
                return None
            new = value(w)
            button(d, apply).click()
            QtTest.QTest.qWait(5)
            return new, old

        def read(d):
            prepare(d)
            w = dict(fields(d)).get(name)
            if w is None:
                return None
            now = value(w)
            show_page(w)
            if w.isEnabled() and w.isVisible() and not isinstance(w, W.QRadioButton):
                put(w, new[1])          # the next field is tried with the settings from before
                button(d, apply).click()
            return (now,)
        try:
            new = with_dialog(opener, edit)
            if new is None:
                continue
            done += 1
            now = with_dialog(opener, read)
        except Exception as x:
            bad[name] = repr(x)
            continue
        if now is None or now[0] != new[0]:
            bad[name] = "set %r, then %r" % (new[0], now and now[0])
    return bad, done
