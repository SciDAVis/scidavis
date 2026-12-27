import os, sys, math
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *

def tests():
    N = 8
    t = M.newTable("F", 6, N)
    for i in range(N):
        t.setCell(1, i + 1, i + 1.0)

    @case
    def row_number_and_power():
        set_formula(t, 2, "i"); set_formula(t, 3, "i^2")
        near_list("i", column(t, 2), range(1, N + 1))
        near_list("i^2", column(t, 3), [k * k for k in range(1, N + 1)])

    @case
    def column_reference_and_arithmetic():
        set_formula(t, 4, 'col("1")*2+1')
        near_list("2x+1", column(t, 4), [2 * k + 1 for k in range(1, N + 1)])

    @case
    def functions_and_constants():
        set_formula(t, 5, 'sin(pi*col("1")/4)+exp(0)+ln(e)')
        want = [math.sin(math.pi * k / 4) + 2 for k in range(1, N + 1)]
        near_list("sin/exp/ln/pi/e", column(t, 5), want, 1e-9)

    @case
    def condition_operator():
        set_formula(t, 6, '(col("1")>3)?col("1"):0')
        near_list("?: condition", column(t, 6), [k if k > 3 else 0 for k in range(1, N + 1)])



start(tests)
