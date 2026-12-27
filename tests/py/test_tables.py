import os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *

def tests():
    @case
    def basic_shape_and_cells():
        t = M.newTable("T", 3, 5)
        check("rows", t.numRows() == 5)
        check("cols", t.numCols() == 3)
        for i in range(5):
            t.setCell(1, i + 1, i * 1.5)
        near_list("cells readback", column(t, 1), [0, 1.5, 3, 4.5, 6])

    @case
    def column_names_and_resize():
        t = M.newTable("T2", 2, 3)
        t.setColName(1, "x"); t.setColName(2, "y")
        check("names", [t.colName(1), t.colName(2)] == ["x", "y"], [t.colName(1), t.colName(2)])
        t.setNumRows(8); t.setNumCols(4)
        check("resize", t.numRows() == 8 and t.numCols() == 4)

    @case
    def sort_numeric():
        t = M.newTable("T3", 2, 5)
        xs = [5, 3, 9, 1, 7]
        for i, v in enumerate(xs):
            t.setCell(1, i + 1, v); t.setCell(2, i + 1, v * 10)
        t.sortColumn(1, 0) if False else t.sort(0, 0, "")   # whole table by the leading column, ascending
        near_list("sorted x", column(t, 1), sorted(xs))
        near_list("y follows x", column(t, 2), [v * 10 for v in sorted(xs)])

    @case
    def export_import_roundtrip():
        t = M.newTable("T4", 2, 4)
        vals = [(1.5, 10.25), (2.5, -3.0), (3.5, 0.125), (4.5, 1e-3)]
        for i, (a, b) in enumerate(vals):
            t.setCell(1, i + 1, a); t.setCell(2, i + 1, b)
        f = tmpfile("t4.csv")
        check("export returns true", t.exportASCII(f, ";", False, False))
        check("export wrote a file", os.path.getsize(f) > 0)
        u = M.newTable("T4b", 2, 4)
        u.importASCII(f, ";", 0, False, True, False, False)
        near_list("imported col 1", column(u, 1), [a for a, _ in vals])
        near_list("imported col 2", column(u, 2), [b for _, b in vals])
        os.remove(f)

    @case
    def export_keeps_every_digit():
        t = M.newTable("T4c", 2, 4)
        vals = [123456789.123456789, 1 / 3, 1e-10 + 1e-17, -2.718281828459045]
        for i, v in enumerate(vals):
            t.setCell(1, i + 1, v); t.setCell(2, i + 1, 0.1)
        f = tmpfile("t4c.csv")
        check("export returns true", t.exportASCII(f, ";", False, False))
        text = open(f).read()
        check("0.1 stays short (no 0.10000000000000001)", text.splitlines()[0].endswith(";0.1"), text)
        u = M.newTable("T4d", 2, 4)
        u.importASCII(f, ";", 0, False, True, False, False)
        near_list("all digits survive export + import", column(u, 1), vals, tol=1e-15)
        os.remove(f)

    @case
    def clone_is_independent():
        t = M.newTable("T5", 1, 3)
        for i in range(3):
            t.setCell(1, i + 1, i + 1)
        c = t.clone()
        t.setCell(1, 1, 99)
        near("clone keeps old value", c.cell(1, 1), 1.0)



    @case
    def window_can_be_renamed_with_cyrillic():
        t = M.newTable("Latin", 2, 2)
        t.setName("Таблиця")            # the explorer rename goes the same way
        check("a Cyrillic name is accepted", t.name() == "Таблиця", t.name())


start(tests, lang=None)
