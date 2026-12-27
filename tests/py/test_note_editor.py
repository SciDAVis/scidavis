"""The editor of notes: keys and context menu, comments, moved lines, running, functions, import and export."""
import os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from context_menu import *

CTRL, ALT, SHIFT = MOD.ControlModifier, MOD.AltModifier, MOD.ShiftModifier


def tests():
    def note(name, text):
        n = M.newNote(name)
        n.setText(text)
        n.show(); activate(n); Q.qWait(10)
        e = [c for c in n.findChildren(W.QWidget) if c.metaObject().className() == "CodeEdit"][0]
        e.setFocus()
        Q.keyClick(e, KEY.Key_Home, CTRL)
        return n, e

    def press(e, *keys):
        for k in keys:
            Q.keyClick(e, *(k if isinstance(k, tuple) else (k,)))

    ask = lambda e, *path, **k: menu(lambda: right_click(e, QtCore.QPoint(40, 10)), *path, **k)

    @case
    def comments():
        for name in ("Cm.py", "Cm"):
            src = "a = 1\n  b = 'Їжак'\n\n# c = 3"
            n, e = note(name, src)
            press(e, (KEY.Key_A, CTRL), (KEY.Key_Slash, CTRL))
            check(name + ": all lines get a comment sign, empty ones do not", n.text() == "# a = 1\n  # b = 'Їжак'\n\n# # c = 3", n.text())
            press(e, (KEY.Key_A, CTRL), (KEY.Key_Slash, CTRL))
            check(name + ": and lose it", n.text() == src, n.text())
            press(e, (KEY.Key_Home, CTRL))
            ask(e, "Toggle comment")
            check(name + ": one line, by the menu", n.text().startswith("# a = 1\n  b"), n.text())
            press(e, (KEY.Key_Z, CTRL))
            check(name + ": one Undo", n.text() == src, n.text())

    @case
    def lines():
        n, e = note("Ln.py", "one\ntwo\nthree")
        press(e, (KEY.Key_Down, ALT))
        check("Alt+Down", n.text() == "two\none\nthree", n.text())
        press(e, (KEY.Key_Up, ALT))
        check("Alt+Up", n.text() == "one\ntwo\nthree", n.text())
        ask(e, "Duplicate line")
        check("Duplicate line", n.text() == "one\none\ntwo\nthree", n.text())
        ask(e, "Undo")
        check("Undo", n.text() == "one\ntwo\nthree", n.text())
        ask(e, "Redo")
        check("Redo", n.text() == "one\none\ntwo\nthree", n.text())
        ask(e, "Undo")
        press(e, (KEY.Key_Home, CTRL))
        ask(e, "Indent")
        check("Indent", n.text().split("\n")[0].strip() == "one" and n.text()[0] in " \t", n.text())
        ask(e, "Outdent")
        check("Outdent", n.text() == "one\ntwo\nthree", n.text())
        ask(e, "Select All"); ask(e, "Copy")
        check("Select All, Copy", clipboard().replace("\r", "") == "one\ntwo\nthree", clipboard())
        ask(e, "Cut")
        check("Cut", n.text() == "", n.text())
        ask(e, "Paste")
        check("Paste", n.text().replace("\r", "") == "one\ntwo\nthree", n.text())

    @case
    def running():
        n, e = note("Rn.py", "6*7")
        press(e, (KEY.Key_Return, CTRL))
        check("Evaluate: the value as a comment", "#> 42" in n.text(), n.text())
        press(e, (KEY.Key_Z, CTRL))
        check("one Undo takes it away", n.text() == "6*7", n.text())
        n, e = note("Rn2.py", "x_menu = 5\nprint(x_menu)")
        press(e, (KEY.Key_J, CTRL))
        import __main__
        check("Ctrl+J: this line only", "5\n" not in n.text().split("print")[1], n.text())
        press(e, (KEY.Key_J, CTRL | SHIFT))
        check("Ctrl+Shift+J: all", "\n5" in n.text(), n.text())
        n, e = note("Rn3.py", "1/0")
        ask(e, "Execute")
        check("an error is written as a comment", "\n#> " in n.text() and "ZeroDivisionError" in n.text(), n.text())
        n, e = note("Rn4.py", "# %%\nprint('one')\n# %%\nprint('two')")
        press(e, KEY.Key_Down)
        ask(e, "Run Cell and Advance")
        ask(e, "Run Cell")
        check("cells by the menu", "#> one" in n.text() and "#> two" in n.text(), n.text())
        ask(e, "Autoexec")
        check("Autoexec", n.autoexec())
        ask(e, "Autoexec")
        check("and off", not n.autoexec())

    @case
    def formulas():
        n, e = note("Mu", "x")
        n2, e2 = note("Mu.py", "x")
        check("the functions of muParser are not offered to Python", "Functions" not in ask(e2))
        got = ask(e)
        if "Functions" in got:
            press(e, (KEY.Key_A, CTRL))
            ask(e, "Functions", "s", "sin")
            check("Functions: around the selection", n.text() == "sin(x)", n.text())

    @case
    def text_notes():
        n, e = note("Txt.md", "# title\ntext")
        got = ask(e)
        check("a text is not run", "Execute" not in got and "Toggle comment" not in got and "Copy" in got, got)
        press(e, (KEY.Key_Slash, CTRL), (KEY.Key_J, CTRL), (KEY.Key_J, CTRL | SHIFT), (KEY.Key_Return, CTRL))
        n.execute(); n.executeAll()
        check("nor changed by those keys", n.text() == "# title\ntext", repr(n.text()))

    @case
    def files():
        n, e = note("Fl.py", "s = 'Їжак 漢'\nt = 2")
        f = tmpfile("note_out")
        for x in (f + ".py", f + ".txt"):
            if os.path.exists(x):
                os.remove(x)
        ask(e, "Export", works=[choose_files(f + ".py")])
        check("Export: UTF-8", os.path.exists(f + ".py") and open(f + ".py", encoding="utf-8").read() == "s = 'Їжак 漢'\nt = 2")
        n2, e2 = note("Fl2.py", "")
        ask(e2, "Import", works=[choose_files(f + ".py")])
        check("Import: the same text", n2.text().rstrip("\n") == n.text(), n2.text())
        ask(e2, "Undo")
        check("one Undo", n2.text() == "", n2.text())
        with open(f + ".txt", "wb") as o:
            o.write("\ufeffa\r\nb\r\n".encode("utf-8"))
        n2.importASCII(f + ".txt")
        check("a file of Windows: no marks, no doubled lines", n2.text().replace("\r", "") == "a\nb\n" and "\ufeff" not in n2.text(), repr(n2.text()))
        boxes.clear()
        drive(lambda: n2.importASCII(tmpfile("no such file.txt")))
        check("no such file: a message", len(boxes) == 1 and "no such file" in boxes[0], boxes)
        drive(lambda: n2.exportASCII(tmpfile("no such folder/x.txt")))
        check("no such folder: a message", len(boxes) == 1, boxes)

    @case
    def view():
        n, e = note("Vw.py", "a")
        size = e.font().pointSize()
        for text in ("Larger", "Smaller", "Reset size"):
            ask(e, "View", text)
        for text in ("Line numbers", "Show invisible characters", "Wrap long lines"):
            ask(e, "View", text)
            ask(e, "View", text)
        check("the view does not change the text", n.text() == "a", n.text())


start(tests, lang="en")
