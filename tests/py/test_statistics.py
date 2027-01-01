"""Column and row statistics: the numbers against Python's statistics, and how the window follows its table: edits,
undo, removed, moved and renamed columns, the project file."""
import os, sys, random, statistics as st
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from dialog_fields import *
from PyQt6 import QtGui
from PyQt6.QtCore import Qt

Sel = QtCore.QItemSelectionModel.SelectionFlag
wait = QtTest.QTest.qWait


def table(name, columns, rows=None):
    """Columns are lists of numbers; None is an empty cell."""
    t = M.newTable(name, len(columns), rows or max(map(len, columns)))
    t.setNames(["c%d" % (i + 1) for i in range(len(columns))])
    for c, col in enumerate(columns):
        for r, v in enumerate(col):
            if v is not None:
                t.setCell(c + 1, r + 1, v)
    return t


def view(w):
    return w.findChildren(W.QTableView)[0]


def select(t, rows=(), cols=()):
    M.app.findChild(W.QMdiArea).setActiveSubWindow(t)
    v = view(t)
    v.clearSelection()
    for c in cols:
        v.selectionModel().select(v.model().index(0, c), Sel.Select | Sel.Columns)
    for r in rows:
        v.selectionModel().select(v.model().index(r, 0), Sel.Select | Sel.Rows)


def names():
    return {w.name() for w in M.app.windows()}


def without_boxes(command):
    """A message box would stop the test: it is closed and its text goes to messages."""
    messages.clear()
    timer = QtCore.QTimer()
    timer.timeout.connect(lambda: [messages.append(b.text()) or b.close() for b in W.QApplication.topLevelWidgets() if isinstance(b, W.QMessageBox)])
    timer.start(50)
    command()
    timer.stop()


def statistics_of(t, rows=(), cols=()):
    select(t, rows, cols)
    before = names()
    without_boxes(lambda: call("showRowStatistics" if rows else "showColStatistics"))
    if messages:
        raise AssertionError(messages)
    new = [w for w in M.app.windows() if w.name() not in before]
    return new[0] if len(new) == 1 else None


def cells(w):
    """What the user sees, row by row; numbers in full precision, an empty cell as None."""
    m = view(w).model()

    def one(r, c):
        text = m.index(r, c).data() or ""
        try:
            float(text)
        except ValueError:
            return text or None
        return w.cell(c + 1, r + 1)
    return [[one(r, c) for c in range(w.numCols())] for r in range(w.numRows())]


def close_all():
    """Only the note of the test is left."""
    for w in list(M.app.windows()):
        if hasattr(w, "cell") or hasattr(w, "activeLayer"):
            try:
                w.confirmClose(False); w.close()
            except RuntimeError:
                pass                                            # it went with its table
    wait(50)


def append(path):
    """The windows that a project brings."""
    before = names()
    without_boxes(lambda: M.app.appendProject(path))
    wait(50)
    check("no message when the project is appended", not messages, messages)
    return [w for w in M.app.windows() if w.name() not in before]


def expected(name, values, rows=None):
    """One line of column statistics."""
    v = [x for x in values if x is not None]
    n = len(v)
    first = lambda x: values.index(x) + 1
    return [name, "[1:%d]" % (len(values) if rows is None else rows),
            st.fmean(v) if n else None, st.stdev(v) if n > 1 else None, st.variance(v) if n > 1 else None, math.fsum(v) if n else None,
            first(max(v)) if n else None, max(v) if n else None, first(min(v)) if n else None, min(v) if n else None, n]


def same(got, want, tol=1e-9):
    if len(got) != len(want):
        return False
    for g, w in zip(got, want):
        if len(g) != len(w):
            return False
        for a, b in zip(g, w):
            if isinstance(a, float) and isinstance(b, (int, float)):
                if not abs(a - b) <= tol * max(1, abs(b)):
                    return False
            elif a != b:
                return False
    return True


def shows(what, w, want):
    got = cells(w)
    check(what, same(got, want), (got, want))


def remove_columns(t, *cols):
    select(t, cols=cols)
    [a for a in t.actions() if a.text().replace("&", "") == "Remove Columns"][0].trigger()


def undo():
    M.app.setFocus()
    call("undo")


def redo():
    M.app.setFocus()
    call("redo")


def tests():
    rnd = random.Random(5)

    @case
    def numbers_of_columns():
        a = [rnd.gauss(5, 2) for _ in range(50)]
        b = [rnd.uniform(-1e6, 1e6) for _ in range(50)]
        c = [1e9 + i % 3 for i in range(50)]                    # a small spread on a large value
        d = [None if i % 4 == 0 else float(-i) for i in range(50)]
        t = table("Num", [a, b, c, d])
        s = statistics_of(t, cols=range(4))
        shows("statistics of four columns", s, [expected("c%d" % (i + 1), v) for i, v in enumerate((a, b, c, d))])
        s = statistics_of(t, cols=(1, 3))
        shows("only the selected columns", s, [expected("c2", b), expected("c4", d)])

    @case
    def numbers_of_rows():
        data = [[rnd.gauss(0, 1) for _ in range(6)] for _ in range(5)]
        data[2][1] = data[0][3] = None
        t = table("Rows", data)
        s = statistics_of(t, rows=(1, 3, 4))
        want = []
        for r in (1, 3, 4):
            v = [c[r] for c in data if c[r] is not None]
            want.append([r + 1, 5, st.fmean(v), st.stdev(v), st.variance(v), sum(v), max(v), min(v), len(v)])
        shows("statistics of the selected rows", s, want)
        t.setCell(1, 2, 100)
        v = [100] + [c[1] for c in data[1:] if c[1] is not None]
        want[0] = [2, 5, st.fmean(v), st.stdev(v), st.variance(v), sum(v), 100, min(v), len(v)]
        shows("a row follows an edit", s, want)
        remove_columns(t, 0)
        want = []
        for r in (1, 3, 4):
            v = [c[r] for c in data[1:] if c[r] is not None]
            want.append([r + 1, 4, st.fmean(v), st.stdev(v), st.variance(v), sum(v), max(v), min(v), len(v)])
        shows("rows after a column is removed", s, want)
        t.setNumRows(4)
        shows("a row that is gone is empty", s, want[:2] + [[5, 4] + [None] * 6 + [0]])

    @case
    def few_values():
        # the range of the rows ends with the last value that was ever there
        t = table("Few", [[None, 5.0, None], [None, None, None], [2.0, 2.0, 2.0]])
        s = statistics_of(t, cols=(0, 1, 2))
        shows("one value has no deviation, no values have nothing, equal values: the first row",
              s, [expected("c1", [None, 5.0]), expected("c2", []), expected("c3", [2.0] * 3)])
        t.setCell(2, 3, 7)
        shows("the empty column gets a value", s, [expected("c1", [None, 5.0]), expected("c2", [None, None, 7.0]), expected("c3", [2.0] * 3)])
        t.column(2).clear()
        shows("a column that was emptied does not keep the old numbers", s,
              [expected("c1", [None, 5.0]), expected("c2", [None, None, 7.0]), expected("c3", [])])
        s = statistics_of(t, rows=(0, 1))
        shows("a row with one value and one without", s, [[1, 3] + [None] * 6 + [0], [2, 3, 5, None, None, 5, 5, 5, 1]])

    @case
    def nothing_selected():
        t = table("Nosel", [[1, 2]])
        for name in ("showColStatistics", "showRowStatistics"):
            select(t)
            before = names()
            without_boxes(lambda: call(name))
            check(name + " without a selection: a message, no window", len(messages) == 1 and names() == before, (messages, names() - before))

    @case
    def text_column():
        t = table("Txt", [[1, 2, 3], [4, 5, 6]])
        s = statistics_of(t, cols=(0, 1))
        t.column(1).setColumnMode("Text")
        shows("a column that became text has no numbers", s, [expected("c1", [1.0, 2.0, 3.0]), expected("c2", [None] * 3)])

    @case
    def undo_and_redo():
        a, b = [1.0, 2.0, 6.0], [4.0, 5.0, 9.0]
        t = table("Und", [a, b])
        s = statistics_of(t, cols=(0, 1))
        old = [expected("c1", a), expected("c2", b)]
        t.setCell(1, 1, 50); t.setCell(2, 3, -50)
        new1, new2 = expected("c1", [50.0, 2.0, 6.0]), expected("c2", [4.0, 5.0, -50.0])
        shows("two edits", s, [new1, new2])
        undo()
        check("undo changes the table back, not the statistics", t.cell(2, 3) == 9 and t.cell(1, 1) == 50, (t.cell(2, 3), t.cell(1, 1)))
        shows("the statistics follow the undo", s, [new1, old[1]])
        undo()
        check("the second undo", t.cell(1, 1) == 1, t.cell(1, 1))
        shows("the statistics are the first ones", s, old)
        redo(); redo()
        check("both can be redone", (t.cell(1, 1), t.cell(2, 3)) == (50, -50), (t.cell(1, 1), t.cell(2, 3)))
        shows("the statistics follow the redo", s, [new1, new2])

    @case
    def columns_removed_moved_renamed():
        cols = [[float(10 * c + r * r) for r in range(4)] for c in range(5)]
        t = table("Mov", cols)
        s = statistics_of(t, cols=(0, 1, 3))
        e = lambda *which: [expected("c%d" % (i + 1), cols[i]) for i in which]
        remove_columns(t, 1)
        shows("the line of the removed column is gone, and only that", s, e(0, 3))
        cols[3][0] = 777.0
        t.setCell("c4", 1, 777)
        shows("the columns after it are still followed", s, e(0, 3))
        t.setCell("c5", 1, -1)
        shows("a column that was not chosen does not get in", s, e(0, 3))
        undo(); undo(); undo()
        cols[3][0] = 30.0
        check("undo brings the column back", [t.colName(i + 1) for i in range(t.numCols())] == ["c1", "c2", "c3", "c4", "c5"], [t.colName(i + 1) for i in range(t.numCols())])
        shows("undo brings its line back", s, e(0, 1, 3))
        view(t).horizontalHeader().moveSection(3, 0)
        check("a column is moved", t.colName(1) == "c4", [t.colName(i + 1) for i in range(t.numCols())])
        cols[3][1] = 5000.0
        t.setCell("c4", 2, 5000)
        shows("a moved column is followed", s, e(0, 1, 3))
        t.setColName("c4", "speed")
        want = e(0, 1) + [expected("speed", cols[3])]
        shows("a new name", s, want)
        cols[3][1] = 6000.0
        t.setCell("speed", 2, 6000)
        shows("a renamed column is followed", s, e(0, 1) + [expected("speed", cols[3])])
        t.setNumRows(2)
        shows("fewer rows", s, [expected("c1", cols[0][:2]), expected("c2", cols[1][:2]), expected("speed", cols[3][:2])])

    @case
    def plot_of_statistics():
        t = table("Plt", [[1, 2, 3], [4, 5, 9]])
        s = statistics_of(t, cols=(0, 1))
        g = M.plot(s, s.colName(8), 1)
        c = g.activeLayer().curve(0)
        y = lambda: [c.y(i) for i in range(c.dataSize())]
        check("a graph of the maxima", y() == [3, 9], y())
        t.setCell(2, 1, 100)
        check("the graph follows the table", y() == [3, 100], y())

    @case
    def table_deleted():
        t = table("Del", [[1, 2, 3], [4, 5, 9]])
        s = statistics_of(t, cols=(0, 1))
        r = statistics_of(t, rows=(0, 1))
        gone = {t.name(), s.name(), r.name()}
        t.confirmClose(False); t.close()
        wait(50)
        check("the statistics go with their table", not gone & names(), gone & names())
        t = table("Clo", [[1, 2, 3], [4, 5, 9]])
        s = statistics_of(t, cols=(0, 1))
        name = s.name()
        s.confirmClose(False); s.close()
        wait(50)
        t.setCell(1, 1, 8); remove_columns(t, 0)
        check("the table lives on without its statistics", name not in names() and t.numCols() == 1)

    @case
    def project():
        root = M.rootFolder()
        close_all()
        t = table("Prj", [[1, 2, 6], [4, 5, 9], [0, 0, 1]])
        s = statistics_of(t, cols=(0, 2))
        r = statistics_of(t, rows=(0, 2))
        sname, rname = s.name(), r.name()
        s.setColName(3, "my_mean")
        g = M.plot(s, "my_mean", 1)
        f = tmpfile("stat.sciprj")
        root.save(f)
        want = cells(s), cells(r)
        new = append(f)
        find = lambda start: [w for w in new if w.name().startswith(start) and hasattr(w, "cell")]
        t2 = [w for w in new if hasattr(w, "cell") and w.name().startswith("Prj") and w.numCols() == 3]
        s2, r2 = find(sname), find(rname)
        check("the table and both statistics are there again", (len(t2), len(s2), len(r2)) == (1, 1, 1), [w.name() for w in new])
        t2, s2, r2 = t2[0], s2[0], r2[0]
        shows("the numbers of the columns are the same", s2, want[0])
        shows("the numbers of the rows are the same", r2, want[1])
        t2.setCell(1, 1, -99)
        a = expected("c1", [-99.0, 2.0, 6.0]); b = expected("c3", [0.0, 0.0, 1.0])
        shows("the statistics that were opened follow their table", s2, [a, b])
        shows("the row too", r2, [[1, 3, st.fmean([-99, 4, 0]), st.stdev([-99, 4, 0]), st.variance([-99, 4, 0]), -95, 4, -99, 3], want[1][1]])
        shows("the first ones stay", s, want[0])
        g2 = [w for w in new if hasattr(w, "activeLayer")][0]
        c = g2.activeLayer().curves()
        check("the graph that was opened shows its own statistics", len(c) == 1 and abs(c[0].y(0) - st.fmean([-99, 2, 6])) < 1e-9, [k.y(0) for k in c])

    @case
    def table_in_a_later_folder():
        """The statistics are read before their table."""
        close_all()
        t = table("Late", [[1, 2, 6], [4, 5, 9]])
        s = statistics_of(t, cols=(1,))
        f = tmpfile("late.sciprj")
        M.rootFolder().save(f)
        text = open(f, encoding="utf-8").read()
        k = 0
        while True:                                             # cut the tables out
            i = text.find("<table>\n", k)
            if i < 0:
                break
            j = text.index("\n</table>\n", text.index("\ngeometry\t", i)) + 10
            if 'name="Late"' in text[i:j]:
                late = text[i:j]
                text = text[:i] + text[j:]
                break
            k = j
        p = text.rindex("<log>")
        text = text[:p] + "<folder>\tdeep\t01.01.2026 10:00\t01.01.2026 10:00\n" + late + "</folder>\n" + text[p:]
        open(f, "w", encoding="utf-8", newline="").write(text)
        new = append(f)
        t2 = [w for w in new if w.name().startswith("Late") and hasattr(w, "cell") and w.numCols() == 2][0]
        s2 = [w for w in new if w.name().startswith(s.name())][0]
        t2.setCell(2, 1, 40)
        shows("the statistics find a table that is in a later folder", s2, [expected("c2", [40.0, 5.0, 9.0])])
        # and a project where the table is not at all
        text = text.replace(late, "")
        f = tmpfile("alone.sciprj")
        open(f, "w", encoding="utf-8", newline="").write(text.replace("<StatisticsOf>\tLate", "<StatisticsOf>\tNowhere"))
        s3 = [w for w in append(f) if w.name().startswith(s.name())]
        check("without its table the numbers that were saved stay", len(s3) == 1 and same(cells(s3[0]), [expected("c2", [4.0, 5.0, 9.0])]), s3 and cells(s3[0]))

    @case
    def graph_of_a_deleted_table():
        """The names of the first column are on its axis: without the table the project was called corrupted."""
        close_all()
        t = table("Gone", [[1, 2, 6], [4, 5, 9]])
        s = statistics_of(t, cols=(0, 1))
        M.plot(s, s.colName(3), 1)
        t.confirmClose(False); t.close()
        wait(50)
        f = tmpfile("gone.sciprj")
        M.rootFolder().save(f)
        check("the graph is there", len([w for w in append(f) if hasattr(w, "activeLayer")]) == 1)

    @case
    def old_file():
        """<TableStatistics> of QtiPlot and old SciDAVis: no numbers in the file."""
        close_all()
        t = table("Old", [[1, 2, 6], [4, 5, 9]])
        f = tmpfile("old.sciprj")
        M.rootFolder().save(f)
        text = open(f, encoding="utf-8").read()
        p = text.rindex("<log>")
        head = "\t".join(n + d for n, d in zip(("Col", "Rows", "Mean", "StandardDev", "Variance", "Sum", "iMax", "Max", "iMin", "Min", "N"), ["[X]"] + ["[Y]"] * 10))
        old = ("<TableStatistics>\nOldStats\t%s\tcol\t01.01.2010 10:00\nTargets\t1\ngeometry\t0\t0\t500\t300\nheader\t" + head
               + "\nWindowLabel\tfrom an old file\t2\n</TableStatistics>\n")
        open(f, "w", encoding="utf-8", newline="").write(text[:p] + old % "Old" + (old % "Missing").replace("OldStats", "OldLost") + text[p:])
        new = append(f)
        s2 = [w for w in new if w.name().startswith("OldStats")]
        check("the old statistics are opened, the ones without a table are left out", len(s2) == 1 and not [w for w in new if w.name() == "OldLost"], [w.name() for w in new])
        shows("their numbers are calculated", s2[0], [expected("c2", [4.0, 5.0, 9.0])])


    @case
    def opened_in_a_new_window():
        """File > Open reads a project in another way than Append; the last case, for the old window closes."""
        close_all()
        t = table("Opn", [[1, 2, 6], [4, 5, 9]])
        statistics_of(t, cols=(0, 1))
        f = tmpfile("open-stat.sciprj")
        M.rootFolder().save(f)
        call("savedProject")
        wins = lambda: [w for w in W.QApplication.topLevelWidgets() if w.metaObject().className() == "ApplicationWindow" and w.isVisible()]
        m = QtCore.QMimeData()
        m.setUrls([QtCore.QUrl.fromLocalFile(f)])
        a = (Qt.DropAction.CopyAction, m, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        w = wins()[0]
        W.QApplication.sendEvent(w, QtGui.QDragEnterEvent(QtCore.QPoint(5, 5), *a))
        W.QApplication.sendEvent(w, QtGui.QDropEvent(QtCore.QPointF(5, 5), *a))
        wait(600)
        new = [x for x in wins() if str(x.property("projectFile")).endswith("open-stat.sciprj")]
        check("the project is open", len(new) == 1, len(new))
        find = lambda kind: [x for x in new[0].findChildren(W.QMdiSubWindow) if x.metaObject().className() == kind]
        check("its statistics are statistics, not a plain table", (len(find("Table")), len(find("TableStatistics"))) == (1, 1), [x.metaObject().className() for x in new[0].findChildren(W.QMdiSubWindow)])
        find("Table")[0].setCell(2, 1, 40)
        shows("they follow the table", find("TableStatistics")[0], [expected("c1", [1.0, 2.0, 6.0]), expected("c2", [40.0, 5.0, 9.0])])


start(tests, lang="en")
