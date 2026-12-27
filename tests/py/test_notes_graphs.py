"""Notes (text kept as typed, a run bar), graph axis titles from the columns, errors in batch scripts."""
import os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *

# --- this part runs while the script is executed in batch mode (-x): a calculation error must not
# --- open a modal box (nobody could press OK), it goes to stderr and the script goes on
m = M.newMatrix("batchsing", 2, 2)
for (i, j, v) in ((1, 1, 1), (1, 2, 2), (2, 1, 2), (2, 2, 4)):
    m.setCell(i, j, v)
_batch_reached = False
m.invert()                      # singular
f = M.newMatrix("batchrect", 2, 3)
f.invert()                      # not square
_batch_reached = True


def tests():
    from PyQt6 import QtWidgets, QtTest, QtGui

    @case
    def batch_errors_do_not_block():
        check("the script went on after two matrix errors", _batch_reached)
        check("the singular matrix was left alone", [m.cell(1, 1), m.cell(1, 2), m.cell(2, 1), m.cell(2, 2)] == [1, 2, 2, 4])

    @case
    def note_keeps_text_as_typed():
        n = M.newNote("Typed")
        n.setText("first\n\nlast line\n\n\n")
        s = n.saveToString("")
        body = s.split("<content>\n", 1)[1].rsplit("\n</content>", 1)[0]
        check("blank lines at the end are saved", body == "first\n\nlast line\n\n\n", repr(body))
        k = M.newNote("Restored")
        k.restore(["<content>", "first", "", "last line", "", "", "</content>"])
        check("and come back", k.text() == "first\n\nlast line\n\n", repr(k.text()))
        old = M.newNote("OldFormat")
        old.restore(["AutoExec\t0", "<content>", "one", "two", "</content>"])
        check("a note saved by an older version still loads", old.text().startswith("one\ntwo"), repr(old.text()))

    @case
    def note_has_a_run_bar():
        n = M.newNote("WithBar")
        bars = n.findChildren(QtWidgets.QToolBar)
        check("a tool bar sits over the text", len(bars) == 1, bars)
        acts = [a.text() for a in bars[0].actions() if a.isVisible()] if bars else []
        check("with three buttons and the choice of the Python", len(acts) == 4, acts)
        n.setText("zz_ran = 1 + 1")
        bars[0].actions()[1].trigger()          # Run all
        from PyQt6 import QtTest
        QtTest.QTest.qWait(300)

    @case
    def plot_buttons_build_a_graph_from_the_selected_columns():
        # the toolbar / menu action of a plot type, like a click (a dead signal-slot link of the
        # plot-type mapper made these buttons do nothing)
        t = M.newTable("Btn", 2, 5)
        for i in range(5):
            t.setCell(1, i + 1, i); t.setCell(2, i + 1, i * i)
        select_columns(t, [2])
        M.app.setActiveWindow(t) if hasattr(M.app, "setActiveWindow") else None
        acts = [a for a in M.app.findChildren(QtGui.QAction) if a.text().replace("&", "") == "Line"]
        check("the Line action exists", len(acts) >= 1, len(acts))
        count = lambda: len(M.app.findChildren(QtWidgets.QMdiSubWindow))
        before = count()
        for a in acts:                       # the plot-type action is the one that builds a graph
            a.trigger()
            QtTest.QTest.qWait(300)
            if count() > before:
                break
        after = count()
        check("a graph window appeared", after == before + 1, (before, after))

    @case
    def axes_are_named_after_the_columns():
        t = M.newTable("Ax", 3, 4)
        t.setColName(1, "time"); t.setColName(2, "speed"); t.setColName(3, "force")
        for i in range(4):
            t.setCell(1, i + 1, i); t.setCell(2, i + 1, i * 2); t.setCell(3, i + 1, i * 3)
        g = M.plot(t, "speed", 1)
        ly = g.activeLayer()
        check("x axis is the x column", ly.axisTitle(2) == "time" or ly.axisTitle(0) == "time" or ly.axisTitle(1) == "time",
              [ly.axisTitle(a) for a in range(4)])
        check("y axis is the y column", "speed" in [ly.axisTitle(a) for a in range(4)], [ly.axisTitle(a) for a in range(4)])
        u = M.newTable("Plain", 2, 3)           # default column names 1, 2: the placeholders stay
        for i in range(3):
            u.setCell(1, i + 1, i); u.setCell(2, i + 1, i)
        h = M.plot(u, "2", 1).activeLayer()
        titles = [h.axisTitle(a) for a in range(4)]
        check("default names are not used as axis titles", "2" not in titles and "1" not in titles, titles)


start(tests, lang=None)
