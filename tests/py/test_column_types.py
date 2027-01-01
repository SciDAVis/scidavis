"""Types of columns and what the conversions do, rows and columns by the menus, designations, export to TeX."""
import os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from table_case import *

D = QtCore.QDateTime


def tests():
    def convert(name, source, mode, want, back=None, kind=None):
        """want: texts of the cells after the conversion; back: the numbers or texts after the way back."""
        t = M.newTable(name, 1, len(source))
        c = t.column(0)
        if isinstance(source[0], str):
            c.setColumnMode("Text")
        if kind:
            c.setColumnMode(kind)
        for r, v in enumerate(source):
            if v is not None:
                (c.setTextAt if isinstance(v, str) else c.setDateTimeAt if isinstance(v, D) else c.setValueAt)(r, v)
        before = cells(t), str(c.columnMode())
        c.setColumnMode(mode)
        got = cells(t)[0]
        check("%s: %s" % (name, mode), got == want, got)
        check("%s: an empty cell stays empty" % name, all(c.isInvalid(r) == (w == "") for r, w in enumerate(want)), [c.isInvalid(r) for r in range(len(want))])
        call("undo") if False else None
        if back is not None:
            c.setColumnMode(before[1].split(".")[-1])
            check("%s: and back" % name, cells(t)[0] == back, cells(t)[0])
        t.confirmClose(False); t.close()

    @case
    def conversions():
        convert("NumText", [1.5, None, -2, 1e20], "Text", ["1.5", "", "-2", "1e+20"], ["1.5", "", "-2", "1e+20"])
        convert("TextNum", ["1.5", "", "abc", "2e3"], "Numeric", ["1.5", "", "", "2000"], ["1.5", "", "", "2000"])
        convert("NumMonth", [1, 12, None, 3], "Month", ["January", "December", "", "March"], ["1", "12", "", "3"])
        convert("NumDay", [1, 7, None, 3], "Day", ["Monday", "Sunday", "", "Wednesday"], ["1", "7", "", "3"])
        convert("TextMonth", ["Mar", "May", "", "11", "x"], "Month", ["March", "May", "", "November", ""], ["March", "May", "", "November", ""])
        convert("TextDay", ["Tue", "Friday", "", "7", "x"], "Day", ["Tuesday", "Friday", "", "Sunday", ""], ["Tuesday", "Friday", "", "Sunday", ""])
        t = M.newTable("Dt", 1, 3)
        c = t.column(0)
        c.setColumnMode("Text")
        for r, v in enumerate(("2026-12-26 13:45:10", "", "no date")):
            c.setTextAt(r, v)
        c.setColumnMode("DateTime")
        d = c.dateTimeAt(0)
        check("text to date", d.date() == QtCore.QDate(2026, 12, 26) and d.time().toString("HH:mm:ss") == "13:45:10", d.toString())
        check("no text, wrong text: no date", c.isInvalid(1) and c.isInvalid(2), (cells(t)))
        c.setColumnMode("Numeric")
        x = c.valueAt(0)
        c.setColumnMode("DateTime")
        d2 = c.dateTimeAt(0)
        check("date to number and back, to the second", abs(d.msecsTo(d2)) < 1000 and c.isInvalid(1), (x, d2.toString()))
        c.setColumnMode("Month")
        check("date to month", t.text(1, 1) == "December" and t.text(1, 2) == "", cells(t))
        c.setColumnMode("Day")
        check("date to day", t.text(1, 1) == "Saturday" and t.text(1, 2) == "", cells(t))

    @case
    def saved_types():
        t = M.newTable("Sv", 5, 3)
        for k, (mode, v) in enumerate((("Numeric", 1.25), ("Text", "a <b> & \"c\""), ("Month", D(1900, 4, 1, 0, 0, 0)), ("Day", D(1900, 1, 4, 0, 0, 0)), ("DateTime", D(2026, 2, 3, 4, 5, 6)))):
            c = t.column(k)
            c.setColumnMode(mode)
            (c.setTextAt if isinstance(v, str) else c.setDateTimeAt if isinstance(v, D) else c.setValueAt)(1, v)
        f = tmpfile("types.sciprj")
        M.rootFolder().save(f)
        new = new_windows(lambda: M.app.appendProject(f), "Table")
        mine = [n for n in new if n.numCols() == 5][0]
        check("types and cells after opening", cells(mine) == cells(t) and [str(mine.column(k).columnMode()) for k in range(5)] == [str(t.column(k).columnMode()) for k in range(5)], (cells(mine), cells(t)))
        d = new_windows(lambda: (activate(t), call("clone")), "Table")[0]
        check("types and cells of a copy", cells(d) == cells(t), cells(d))

    @case
    def rows():
        A, B = [1, None, 3, 4], ["a", "b", "", "d"]
        t = table("Rw", A, B)
        was = cells(t)
        for text, sel, want in (("Insert Empty Rows", (1, 2, 2, 3), [["1", "", "", "", "3", "4"], ["a", "", "", "b", "", "d"]]),
                                ("Remove Rows", (1, 2, 2, 3), [["1", "4"], ["a", "d"]]),
                                ("Clear Rows", (1, 1, 2, 2), [["", "", "3", "4"], ["", "", "", "d"]])):
            select(t, sel)
            entry(t, text)
            check(text, cells(t) == want, cells(t))
            undone(text, t, cells, was)
            call("undo")

    @case
    def columns():
        t = table("Cs", [1, 2], ["a", "b"], [5, 6])
        was = cells(t)
        names = lambda: [t.colName(c) for c in range(1, t.numCols() + 1)]
        old = names()
        select(t, (2, 1, 2, 2))
        entry(t, "Insert Empty Columns")
        check("an empty column before the selected one", cells(t) == [was[0], ["", ""], was[1], was[2]] and len(set(names())) == 4, (cells(t), names()))
        undone("insert a column", t, cells, was)
        call("undo")
        check("the names are back", names() == old, names())
        select(t, (1, 1, 2, 2))
        entry(t, "Remove Columns")
        check("remove columns", cells(t) == was[2:], cells(t))
        undone("remove columns", t, cells, was)
        call("undo")
        check("the names and types are back", names() == old and "Text" in str(t.column(1).columnMode()), (names(), t.column(1).columnMode()))
        select(t, (2, 1, 3, 2))
        entry(t, "Clear Columns")
        check("clear columns", cells(t) == [was[0], ["", ""], ["", ""]], cells(t))
        undone("clear columns", t, cells, was)
        call("undo")
        pd = lambda: [str(t.column(k).plotDesignation()).split(".")[-1] for k in range(3)]
        old = pd()
        for text, want in (("X", "X"), ("Z", "Z"), ("X Error", "xErr"), ("Y Error", "yErr"), ("None", "noDesignation"), ("Y", "Y")):
            select(t, (2, 1, 3, 2))
            command(t, text)
            check("set as " + text, pd() == [old[0], want, want], pd())
        t.removeCol(["no such column"])
        check("a column that is not there is not removed", t.numCols() == 3)

    @case
    def tex():
        t = table("Tex", [1.5, None], ["50 % & more_x", "$a_1$"])
        t.column(1).setName("speed_1")
        f = tmpfile("table.tex")
        if os.path.exists(f):
            os.remove(f)
        activate(t)

        select(t, (1, 1, 2, 2))

        def save(d):
            for b in d.findChildren(W.QCheckBox):
                b.setChecked(True)
            choose_files(f)(d)
        entry(t, "Export to TeX...", save)
        check("a file", os.path.exists(f), boxes)
        text = open(f, encoding="utf-8").read()
        check("special signs of TeX are written so that TeX accepts them, formulas are left", "50 \\% \\& more\\_x" in text and "$a_1$" in text and "speed\\_1" in text and "\\caption{Tex}" in text, text)
        check("an empty cell is empty", "\n  & $a_1$" in text, text)


start(tests, lang="en")
