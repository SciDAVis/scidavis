"""Jupyter notebooks: import into a note, export, round trip."""
import os, sys, json
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *
from PyQt6 import QtCore, QtGui, QtTest, QtWidgets


def code(src, **k):
    return dict({"cell_type": "code", "source": src, "metadata": {}, "outputs": [], "execution_count": None}, **k)


def md(src):
    return {"cell_type": "markdown", "source": src, "metadata": {}}


PNG = {"output_type": "display_data", "data": {"image/png": "aGVsbG8="}, "metadata": {}}
CELLS = [md(["# Дослід\n", "\n", "Формула $U = IR$"]), code(["%matplotlib inline\n", "!pip list\n", "x = 6 * 7"], outputs=[PNG], execution_count=3),
         code('s = """\n%d items\n"""\ny = s % 5  # %%time'), code("%%time\nz = 1"), {"cell_type": "raw", "source": "raw text", "metadata": {}},
         code("print(x)", metadata={"title": "The end"}), code("")]


def src(c):
    return "".join(c["source"])


def tests():
    f = tmpfile("Мій блокнот (1).ipynb")

    def write(cells, **k):
        json.dump(dict({"cells": cells, "metadata": {"author": "me"}, "nbformat": 4, "nbformat_minor": 4}, **k), open(f, "w", encoding="utf-8"))
    write(CELLS)

    @case
    def import_and_export():
        n0 = len(M.app.windows())
        M.app.open(f)
        check("one new note", len(M.app.windows()) == n0 + 1)
        n = [w for w in M.app.windows() if "Мій блокнот" in w.name()][0]
        t = n.text()
        check("a Python note with a valid name", n.name().endswith("Мій блокнот _1_.py"), n.name())
        check("text cell", t.startswith("# %% [markdown]\n# # Дослід\n#\n# Формула $U = IR$\n\n# %%\n"), t)
        check("IPython commands are comments", "# %matplotlib inline\n# !pip list\nx = 6 * 7" in t, t)
        check("a text in quotes is not touched", '"""\n%d items\n"""' in t, t)
        check("title and raw", "# %% The end\nprint(x)" in t and "# %% [raw]\n# raw text" in t, t)
        g = tmpfile("nb_out.ipynb")
        if os.path.exists(g):
            os.remove(g)
        n.exportASCII(g)
        nb = json.load(open(g, encoding="utf-8"))
        check("round trip: kinds", [c["cell_type"] for c in nb["cells"]] == [c["cell_type"] for c in CELLS], nb["cells"])
        check("round trip: sources", [src(c) for c in nb["cells"]] == [src(c) for c in CELLS], [src(c) for c in nb["cells"]])
        ids = [c["id"] for c in nb["cells"]]
        check("valid 4.5: ids, outputs", (nb["nbformat"], nb["nbformat_minor"]) == (4, 5) and len(set(ids)) == len(ids)
              and all("outputs" in c and "execution_count" in c for c in nb["cells"] if c["cell_type"] == "code"))
        try:
            import nbformat
            nbformat.validate(nbformat.read(g, 4))
            check("nbformat accepts it", True)
        except ImportError:
            pass
        n.setText(t.replace("print(x)", "print(x + 1)"))
        n.exportASCII(f)
        nb = json.load(open(f, encoding="utf-8"))
        check("saved over: results of unchanged cells stay", nb["cells"][1]["outputs"] == [PNG] and nb["cells"][1]["execution_count"] == 3, nb["cells"][1])
        check("saved over: changed cell and file data", src(nb["cells"][5]) == "print(x + 1)" and nb["metadata"] == {"author": "me"}, nb)

    @case
    def plain_script_and_markdown():
        n = M.app.newNote("plain.py")
        n.setText("a = 1\n# comment\n\n# %%\nb = 2\n")
        g = tmpfile("nb_plain.ipynb")
        n.exportASCII(g)
        check("text before the first marker is a cell", [src(c) for c in json.load(open(g, encoding="utf-8"))["cells"]] == ["a = 1\n# comment", "b = 2"])
        n = M.app.newNote("text.md")
        n.importASCII(f)
        check("into a Markdown note", n.text().startswith("# Дослід\n\nФормула") and "```python\n%matplotlib inline" in n.text(), n.text())

    @case
    def old_format_and_damage():
        old = tmpfile("nb3.ipynb")
        json.dump({"nbformat": 3, "metadata": {}, "worksheets": [{"cells": [{"cell_type": "heading", "level": 2, "source": "T"},
                   {"cell_type": "code", "input": "q = 1"}]}]}, open(old, "w"))
        M.app.open(old)
        n = [w for w in M.app.windows() if w.name().endswith("nb3.py")][0]
        check("format 3", n.text() == "# %% [markdown]\n# ## T\n\n# %%\nq = 1\n", n.text())
        bad = tmpfile("bad.ipynb")
        open(bad, "w").write("{not json")
        k, seen = len(M.app.windows()), []

        def close():
            d = QtWidgets.QApplication.activeModalWidget()
            seen.append(d.text())
            d.done(0)
        QtCore.QTimer.singleShot(400, close)
        M.app.open(bad)
        QtTest.QTest.qWait(200)
        check("a damaged file: a message, no empty note", len(seen) == 1 and len(M.app.windows()) == k, (seen, len(M.app.windows()) - k))


start(tests)
