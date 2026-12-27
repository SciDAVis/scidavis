"""The language is changed while the program runs: nothing on the screen stays in the old one."""
import os, re, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *
from ext_kernel import find, S, K
from PyQt6 import QtCore, QtGui, QtTest, QtWidgets
import scidavisPlugins

Q = QtWidgets
CYRILLIC = re.compile("[\u0400-\u04ff]")


def switch(code):
    QtCore.QMetaObject.invokeMethod(M.app, "switchToLanguage", QtCore.Qt.ConnectionType.DirectConnection, QtCore.Q_ARG(str, code))
    QtTest.QTest.qWait(300)


def texts():
    """{where: text} of the window: actions, menus, titles, tabs, labels, buttons, headers, lists, tool tips."""
    out = {}
    app = M.app
    def add(o, kind, text):
        if text:
            out["%s %s %s %d" % (type(o).__name__, o.objectName(), kind, id(o))] = text
    for a in app.findChildren(QtGui.QAction):
        for kind in ("text", "toolTip", "statusTip"):
            add(a, kind, getattr(a, kind)())
    for w in app.findChildren(Q.QWidget):
        if isinstance(w, (Q.QPlainTextEdit, Q.QTextEdit)):
            continue
        add(w, "toolTip", w.toolTip())
        add(w, "whatsThis", w.whatsThis())
        if isinstance(w, (Q.QDockWidget, Q.QToolBar)):
            add(w, "title", w.windowTitle())
        if isinstance(w, (Q.QGroupBox, Q.QMenu)):
            add(w, "title", w.title())
        if isinstance(w, (Q.QLabel, Q.QAbstractButton)):
            add(w, "text", w.text())
        if isinstance(w, Q.QLineEdit):
            add(w, "placeholder", w.placeholderText())
        if isinstance(w, Q.QTabWidget):
            for i in range(w.count()):
                add(w, "tab%d" % i, w.tabText(i))
        if isinstance(w, Q.QComboBox):
            for i in range(w.count()):
                add(w, "item%d" % i, w.itemText(i))
        if isinstance(w, Q.QTreeWidget):
            for i in range(w.columnCount()):
                add(w, "header%d" % i, w.headerItem().text(i))
            for i in range(w.topLevelItemCount()):
                add(w, "row%d" % i, w.topLevelItem(i).text(0))
    return out


def left():
    return {k: v for k, v in texts().items() if CYRILLIC.search(v)}


def tests():
    M.newTable("Data", 2, 5)
    M.newMatrix("Mat", 3, 3)
    M.newNote("Remark")
    M.newGraph("Plot1")
    w = S.create()
    import scidavisPanel
    scidavisPanel.toggle()
    QtTest.QTest.qWait(300)
    py = find()
    if py:
        S.use_python(py)
    S.use_python("")
    english = texts()
    check("the test starts in English", not left(), left())
    line = "Python of the console: Built-in Python"
    check("the console has written its line", line in w._control.toPlainText())

    switch("uk")
    check("the Python parts know the language at once", scidavisPlugins.lang() == "uk")
    panel = scidavisPanel._side.panel
    check("tabs of the helper panel", [panel.tabText(i) for i in range(3)] == ["Проєкт", "Змінні", "Шпаргалка"])
    said = w._control.toPlainText()
    check("the lines of the console", line not in said and S._t("now", S._t("builtin")) in said, said[-400:])
    if py:
        check("the line with a path keeps the path", S._t("now", py) in said and S._t("names") in said, said[-600:])
    w.execute("print(6 * 7)")
    QtTest.QTest.qWait(500)
    check("the console works on", "42" in w._control.toPlainText(), w._control.toPlainText()[-300:])

    switch("en")
    rest = left()
    check("nothing Ukrainian is left", not rest, "\n" + "\n".join("%s: %r" % x for x in sorted(rest.items())))
    def words(t):          # the menus are made anew, so the texts are compared and not the objects
        return {v for k, v in t.items() if " row" not in k and "\n\n" not in v}      # not the help of the function chosen in a table
    lost = words(english) - words(texts())
    check("the English texts are the same as before", not lost, sorted(lost))
    said = w._control.toPlainText()
    check("the console is in English again", line in said and not CYRILLIC.search(said.replace(py or "\0", "")), said[-600:])


start(tests, lang="Python")
