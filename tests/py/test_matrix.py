import os, sys, math
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *


def tests():
    @case
    def determinant_transpose_invert():
        m = M.newMatrix("m", 2, 2)
        m.setRow(0, 0, [2, 3]); m.setRow(1, 0, [1, 3])
        near("determinant", m.determinant(), 3.0)
        m.transpose()
        near_list("transpose", [m.cell(1, 1), m.cell(1, 2), m.cell(2, 1), m.cell(2, 2)], [2, 1, 3, 3])
        m.transpose()
        inv = M.newMatrix("inv", 2, 2)
        inv.setRow(0, 0, [2, 3]); inv.setRow(1, 0, [1, 3])
        inv.invert()
        prod = [[sum(m.cell(i + 1, k + 1) * inv.cell(k + 1, j + 1) for k in range(2)) for j in range(2)] for i in range(2)]
        near_list("A * A^-1 = I", [prod[0][0], prod[0][1], prod[1][0], prod[1][1]], [1, 0, 0, 1], 1e-12)

    @case
    def bigger_matrix_inverse():
        n = 5
        a = M.newMatrix("a5", n, n); b = M.newMatrix("b5", n, n)
        for i in range(n):
            for j in range(n):
                v = (i + 1) * (j + 2) % 7 + (10 if i == j else 0)
                a.setCell(i + 1, j + 1, v); b.setCell(i + 1, j + 1, v)
        b.invert()
        worst = 0.0
        for i in range(n):
            for j in range(n):
                s = sum(a.cell(i + 1, k + 1) * b.cell(k + 1, j + 1) for k in range(n))
                worst = max(worst, abs(s - (1.0 if i == j else 0.0)))
        check("5x5 inverse is accurate", worst < 1e-10, worst)

    @case
    def singular_matrix_is_not_inverted():
        from PyQt6 import QtCore, QtWidgets
        shown = []

        def close_box():
            box = QtWidgets.QApplication.activeModalWidget()
            if box is None:
                QtCore.QTimer.singleShot(30, close_box)
                return
            shown.append(box.text() if hasattr(box, "text") else "?")
            box.accept()
        m = M.newMatrix("sing", 2, 2)
        for (i, j, v) in ((1, 1, 1), (1, 2, 2), (2, 1, 2), (2, 2, 4)):
            m.setCell(i, j, v)
        QtCore.QTimer.singleShot(30, close_box)
        m.invert()
        check("the user is told (a message box, in any UI language)", len(shown) == 1 and len(shown[0]) > 10, shown)
        check("the matrix is left as it was",
              [m.cell(1, 1), m.cell(1, 2), m.cell(2, 1), m.cell(2, 2)] == [1, 2, 2, 4])

    @case
    def formula_and_recalculate():
        m = M.newMatrix("mf", 4, 4)
        m.setFormula("i*10+j")
        m.recalculate()
        near_list("row/column formula", [m.cell(2, 3), m.cell(4, 1), m.cell(1, 4)], [23, 41, 14])

    @case
    def formula_error_box_has_no_hourglass():
        # a wrong formula: the error box must not sit under the wait cursor of the calculation
        from PyQt6 import QtCore, QtGui, QtWidgets
        seen = []

        def look():
            box = QtWidgets.QApplication.activeModalWidget()
            seen.append((box is not None, QtGui.QGuiApplication.overrideCursor()))
            if box is not None:
                box.close()
        m = M.newMatrix("badformula", 3, 3); m.confirmClose(False)
        m.setFormula("i*")
        QtCore.QTimer.singleShot(400, look)
        ok = m.recalculate()
        check("the wrong formula is refused", ok is False, ok)
        check("the error box was shown", bool(seen) and seen[0][0], seen)
        check("no hourglass over the error box", bool(seen) and seen[0][1] is None, seen)
        check("the cursor is normal afterwards", QtGui.QGuiApplication.overrideCursor() is None)

    @case
    def recalculate_without_selection_does_not_crash():
        m = M.newMatrix("mc", 3, 3)
        m.setFormula("1")
        m.recalculate()
        near("whole matrix calculated", sum(m.cell(i + 1, j + 1) for i in range(3) for j in range(3)), 9.0)

    @case
    def dimensions_and_coordinates():
        m = M.newMatrix("md", 3, 3)
        m.setDimensions(6, 7)
        check("dimensions", (m.numRows(), m.numCols()) == (6, 7), (m.numRows(), m.numCols()))
        m.setCoordinates(5.0, 10.0, 50.0, 100.0)
        near_list("coordinates", [m.xStart(), m.xEnd(), m.yStart(), m.yEnd()], [5, 10, 50, 100])


start(tests, lang=None)
