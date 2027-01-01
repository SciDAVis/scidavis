"""Formulas of a column in Python: the values, and that a formula is compiled once, not for each row."""
import math, os, sys, time
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *


def tests():
    N = 8
    t = M.newTable("FP", 5, N)
    for i in range(N):
        t.setCell(1, i + 1, i + 1.0)

    @case
    def expressions():
        set_formula(t, 2, 'i*10+j')
        near_list("i and j of each row", column(t, 2), [k * 10 + 2 for k in range(1, N + 1)])
        set_formula(t, 3, '5*log10(col("1"))+25')
        near_list("a function of another column", column(t, 3), [5 * math.log10(k) + 25 for k in range(1, N + 1)])
        set_formula(t, 4, 'col("1", 1)+cell(2, i)+tablecol("FP", "1")')
        near_list("col with a row, cell, tablecol", column(t, 4), [1 + k * 10 + 2 + k for k in range(1, N + 1)])

    @case
    def several_lines():
        set_formula(t, 5, 'v = col("1")\nif v > 3: return v * v\nreturn 0')
        near_list("statements with return", column(t, 5), [k * k if k > 3 else 0 for k in range(1, N + 1)])
        set_formula(t, 5, 'i+1')
        near_list("an expression after it", column(t, 5), [k + 1 for k in range(1, N + 1)])

    @case
    def many_rows():
        n = 50000
        b = M.newTable("Big", 2, n)
        t0 = time.perf_counter()
        set_formula(b, 2, 'i*2.0')
        took = time.perf_counter() - t0
        check("the last rows", [b.cell(2, r) for r in (1, n - 1, n)] == [2.0, 2.0 * (n - 1), 2.0 * n])
        # 6.5 s when the formula was compiled for each row, about 0.2 s without that
        check("50000 rows in less than 3 s", took < 3, "%.2f s" % took)


start(tests, "Python")
