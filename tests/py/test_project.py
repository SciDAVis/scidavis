import os, sys, gzip
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *

PROJ = tmpfile("roundtrip.sciprj")


def read_project(path):
    raw = open(path, "rb").read()
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    return raw.decode("utf-8", "replace")


def tests():
    @case
    def saved_project_contains_everything():
        # (Loading a project from inside a running script would tear down the script interpreter,
        # so opening is covered by the GUI test; here the saved file itself is checked.)
        t = M.newTable("Data", 2, 6)
        t.setColName(1, "xval"); t.setColName(2, "sqval")
        for i in range(6):
            t.setCell(1, i + 1, i * 0.5)
            t.setCell(2, i + 1, (i * 0.5) ** 2)
        m = M.newMatrix("Mx", 3, 4)
        m.setCell(2, 3, 42.5)
        g = M.plot(t, "sqval", 1)
        n = M.newNote("Memo"); n.setText("hello from the test")
        if os.path.exists(PROJ):
            os.remove(PROJ)
        M.rootFolder().save(PROJ)
        check("project file written", os.path.exists(PROJ) and os.path.getsize(PROJ) > 0)
        txt = read_project(PROJ)
        check("file header with the program version", txt.startswith("SciDAVis "), txt[:30])
        for what in ("Data", "Mx", "Memo", "xval", "sqval", "hello from the test", "42.5", "6.25"):
            check("project contains %r" % what, what in txt)

    @case
    def second_save_is_identical_in_content():
        a, b = tmpfile("same-a.sciprj"), tmpfile("same-b.sciprj")
        M.rootFolder().save(a); M.rootFolder().save(b)
        ta, tb = read_project(a), read_project(b)
        check("saving twice gives the same data", ta.split("\n", 1)[1:] == tb.split("\n", 1)[1:] or ta == tb)


start(tests, lang=None)
