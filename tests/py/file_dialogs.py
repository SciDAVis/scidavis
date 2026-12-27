"""Dialogs that are accepted, and file dialogs without a person, for the tests of import and export."""
from dialog_fields import *

W.QApplication.setAttribute(QtCore.Qt.ApplicationAttribute.AA_DontUseNativeDialogs)     # ours, not the ones of Windows
boxes = []          # the texts of the messages
answers = []        # buttons for the next questions, "Yes" when there is none


def drive(opener, *works, limit=8000):
    """Runs opener(); each dialog that comes up is given to the next work(dialog), which closes it. Messages are
    answered and their texts put in `boxes`. What the works returned."""
    boxes.clear()
    todo, got, errors = list(works), [], []

    def look():
        d = W.QApplication.activeModalWidget()
        if d is None:
            return
        if isinstance(d, W.QMessageBox):                        # again, if it was closed before it began to wait
            if not d.property("driven"):
                d.setProperty("driven", True)
                boxes.append(d.text())
            want = answers.pop(0) if answers else None
            b = [x for x in d.buttons() if x.text().replace("&", "") == want]
            b[0].click() if b else d.accept() if len(d.buttons()) < 2 else d.buttons()[0].click()
            return
        if d.property("driven"):                                # its work is not finished, or left it open
            return
        d.setProperty("driven", True)
        try:
            if not todo:
                errors.append(AssertionError("one more dialog: " + d.windowTitle()))
                d.reject()
            else:
                got.append(todo.pop(0)(d))
        except Exception as x:
            errors.append(x)
            d.reject()
    timer = QtCore.QTimer()
    timer.timeout.connect(lambda: QtCore.QTimer.singleShot(0, look))     # a timer does not fire inside its own slot
    timer.start(30)
    stop = QtCore.QTimer()                                      # a dialog that does not close
    stop.setSingleShot(True)
    stop.timeout.connect(lambda: [w.reject() for w in [W.QApplication.activeModalWidget()] if isinstance(w, W.QDialog)])
    stop.start(limit)
    try:
        opener()
    finally:
        timer.stop()
        stop.stop()
    if errors:
        raise errors[0]
    if todo:
        raise AssertionError("%d dialogs did not open" % len(todo))
    return got


def choose_files(*paths, filter=None, options=None):
    """Work for drive(): the files are written into the line of the dialog, Open or Save is pressed."""
    def work(d):
        if options:
            options(d)
        if filter:
            d.selectNameFilter(filter)
            d.filterSelected.emit(filter)
        paths_ = [os.path.abspath(p) for p in paths]
        if d.fileMode() == W.QFileDialog.FileMode.Directory:
            d.setDirectory(os.path.dirname(paths_[0]))
        line = d.findChild(W.QLineEdit, "fileNameEdit")
        line.setText(paths_[0] if len(paths_) == 1 else " ".join('"%s"' % p for p in paths_))
        d.accept()
    return work


def box(d, text):
    """The check box or radio button with this text."""
    return [b for b in d.findChildren(W.QAbstractButton) if b.text().replace("&", "").startswith(text)][0]


def combo(d, item):
    """The combo box that has this item."""
    return [c for c in d.findChildren(W.QComboBox) if c.findText(item) >= 0][0]


def activate(w):
    if w.folder() is not M.app.activeFolder():               # only its windows can be active
        M.app.setActiveFolder(w.folder())
    M.app.findChild(W.QMdiArea).setActiveSubWindow(w)
    QtTest.QTest.qWait(20)


def windows(kind=None):
    return [w for w in M.app.windows() if kind is None or w.metaObject().className() == kind]


def new_windows(command, kind=None):
    before = [w.name() for w in windows()]
    command()
    QtTest.QTest.qWait(20)
    return [w for w in windows(kind) if w.name() not in before]
