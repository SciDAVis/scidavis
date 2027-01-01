"""The fields for formulas of tables and matrices: buttons, the context menu, keys, running of the text, import and export."""
import os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from context_menu import *

CTRL, SHIFT, ALT = MOD.ControlModifier, MOD.ShiftModifier, MOD.AltModifier


def tests():
    t = table("A", [1, 2, 4], [None] * 3)
    m = matrix("Mx", [[1, 2], [3, 4]])

    def box(w):
        activate(w)
        tabs = w.findChild(W.QTabWidget)
        b = w.findChild(W.QTextEdit, "formula_box")
        for i in range(tabs.count()):
            if tabs.widget(i).isAncestorOf(b):
                tabs.setCurrentIndex(i)
        b.setPlainText(""); b.setFocus(); Q.qWait(10)
        return b

    def ask(b, *path, works=()):
        return menu(lambda: right_click(b, QtCore.QPoint(5, 5)), *path, works=works)

    def press(b, key, mod=MOD.NoModifier):
        Q.keyClick(b, key, mod); Q.qWait(5)

    @case
    def buttons():
        for w in (t, m):
            b = box(w)
            names, add = w.findChild(W.QComboBox, "add_function_combobox"), w.findChild(W.QPushButton, "add_function_button")
            names.setCurrentIndex(names.findText("sqrt"))
            Q.mouseClick(add, BTN.LeftButton)
            check(w.name() + ": the cursor is between the brackets", b.toPlainText() == "sqrt()" and b.textCursor().position() == 5, (b.toPlainText(), b.textCursor().position()))
            b.setPlainText("i+1"); b.selectAll()
            Q.mouseClick(add, BTN.LeftButton)
            check(w.name() + ": around the selection", b.toPlainText() == "sqrt(i+1)", b.toPlainText())
            b.setPlainText("")
            names.setCurrentIndex(names.findText("()?():"))
            Q.mouseClick(add, BTN.LeftButton)
            check(w.name() + ": the condition has no brackets around", b.toPlainText() == "()?():()" and b.textCursor().position() == 1, (b.toPlainText(), b.textCursor().position()))
        b = box(t)
        refs = t.findChild(W.QComboBox, "add_reference_combobox")
        refs.setCurrentIndex(0)
        Q.mouseClick(t.findChild(W.QPushButton, "add_reference_button"), BTN.LeftButton)
        check("a reference to a column", b.toPlainText() == refs.itemText(0) and refs.count() >= 2, (b.toPlainText(), refs.count()))
        b = box(m)
        Q.mouseClick(m.findChild(W.QPushButton, "add_cell_button"), BTN.LeftButton)
        check("a reference to a cell", b.toPlainText() == "cell(i, j)", b.toPlainText())

    @case
    def functions_in_the_menu():
        b = box(t)
        got = ask(b)
        check("entries", all(x in got for x in ("Execute", "Execute All", "Evaluate Expression", "Import", "Export", "Functions")) and "Autoexec" not in got, got)
        b.setPlainText("i"); b.selectAll()
        ask(b, "Functions", "s", "sin")
        check("Functions: around the selection", b.toPlainText() == "sin(i)", b.toPlainText())
        fun = [x for x in b.findChildren(W.QMenu) if x.title() == "&Functions"][0]
        n = len(fun.findChildren(W.QMenu))
        ask(b); ask(b)
        check("the menus do not pile up", len(fun.findChildren(W.QMenu)) == n, (n, len(fun.findChildren(W.QMenu))))

    @case
    def running():
        b = box(t)
        b.setPlainText("6*7")
        ask(b, "Evaluate Expression")
        check("Evaluate", b.toPlainText().split("\n")[0] == "6*7" and "#> 42" in b.toPlainText(), b.toPlainText())
        b.setPlainText("1+1\n2+3")
        ask(b, "Execute")
        check("Execute: this line only", b.toPlainText().split("\n") == ["1+1", "2", "2+3"], b.toPlainText())
        b.setPlainText("a=4\na*5")
        ask(b, "Execute All")
        check("Execute All: the value of the last line", b.toPlainText().split("\n")[-1] == "20", b.toPlainText())
        b.setPlainText("1+")
        ask(b, "Execute All")
        check("a mistake: a comment", "\n#> " in b.toPlainText() and not boxes, (b.toPlainText(), boxes))
        colour = lambda: b.document().firstBlock().blockFormat().background().color()
        b.setPlainText("1+1")
        ask(b, "Execute")
        good = colour()
        b.setPlainText("1+")
        ask(b, "Execute")
        check("right is green, wrong is red", good.green() > good.red() and colour().red() > colour().green(), (good.name(), colour().name()))

    @case
    def cells_of_the_text():
        b = box(t)
        b.setPlainText("# %%\n2+2\n# %%\n3+3")
        c = b.textCursor(); c.setPosition(6); b.setTextCursor(c)
        press(b, KEY.Key_Return, SHIFT)
        check("Shift+Enter: the cell, the cursor goes on", b.toPlainText().split("\n") == ["# %%", "2+2", "#> 4", "# %%", "3+3"] and b.textCursor().block().text() == "3+3", b.toPlainText())
        press(b, KEY.Key_Return, ALT)
        press(b, KEY.Key_Return, ALT)
        check("Alt+Enter twice: one result", b.toPlainText().count("#> 6") == 1 and b.toPlainText().count("#> 4") == 1, b.toPlainText())

    @case
    def typing():
        b = box(t)
        Q.keyClicks(b, "  a=1"); press(b, KEY.Key_Return); Q.keyClicks(b, "b")
        check("a new line begins as the last one", b.toPlainText() == "  a=1\n  b", repr(b.toPlainText()))

    @case
    def files():
        b = box(t)
        f = tmpfile("formula")
        for e in ("", ".txt"):
            if os.path.exists(f + e):
                os.remove(f + e)
        b.setPlainText("i*2 # Їжак\ni+1")
        ask(b, "Export", works=[choose_files(f)])
        check("Export", os.path.exists(f + ".txt") and open(f + ".txt", encoding="utf-8").read() == "i*2 # Їжак\ni+1", os.path.exists(f))
        b.setPlainText("")
        ask(b, "Import", works=[choose_files(f + ".txt")])
        check("Import: the same text", b.toPlainText().rstrip("\n") == "i*2 # Їжак\ni+1", b.toPlainText())
        b.undo()
        check("one Undo", b.toPlainText() == "", b.toPlainText())
        open(f + ".txt", "wb").write(b"\xef\xbb\xbfa\r\nb\r\n")
        ask(b, "Import", works=[choose_files(f + ".txt")])
        check("a file of Windows", b.toPlainText() == "a\nb\n", repr(b.toPlainText()))


start(tests)
