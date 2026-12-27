"""Project explorer: notes of different kinds (Python script, Markdown, IPython session, plain note)
have their own icon and type; the kind follows a rename."""
import os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *
from PyQt6 import QtWidgets


def rows():
    out = {}
    for tree in M.app.findChildren(QtWidgets.QTreeWidget):
        for i in range(tree.topLevelItemCount()):
            it = tree.topLevelItem(i)
            out[it.text(0)] = it
    return out


def img(it):
    return it.icon(0).pixmap(32, 32).toImage()


def tests():
    @case
    def kinds_differ():
        for n in ("demo.py", "other.py", "readme.md", "IPython_session", "Memo"):
            M.newNote(n)
        r = rows()
        check("all notes are listed", all(n in r for n in ("demo.py", "other.py", "readme.md", "IPython_session", "Memo")), sorted(r))
        types = {n: r[n].text(1) for n in ("demo.py", "readme.md", "IPython_session", "Memo")}
        check("four kinds have four different type texts", len(set(types.values())) == 4, types)
        check("two Python scripts have the same type", r["demo.py"].text(1) == r["other.py"].text(1))
        a, b, c, d = (img(r[n]) for n in ("demo.py", "readme.md", "IPython_session", "Memo"))
        check("py, md, ip and plain icons are all different",
              len({x.cacheKey() for x in (a, b, c, d)}) == 4 and a != b and a != c and a != d and b != c and b != d and c != d)
        check("the same kind gives the same icon", img(r["demo.py"]) == img(r["other.py"]))
        check("the window itself carries the icon too", not M.note("demo.py").windowIcon().isNull())

    @case
    def kind_follows_rename():
        n = M.note("Memo")
        before = rows()["Memo"].text(1)
        M.renameWindow(n, "Memo2")           # still a plain note
        check("rename keeps a plain note plain", rows()["Memo2"].text(1) == before)


start(tests, lang=None)
