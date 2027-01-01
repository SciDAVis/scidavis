"""Regression tests for bugs and performance issues fixed from PROJECT-REVIEW.md."""
import os, sys, math, time, gzip
sys.path.insert(0, os.environ.get("SCIDAVIS_TESTS_DIR") or os.path.dirname(os.path.abspath(sys.argv[0])))
import __main__ as M
from harness import check, near, near_list, case, start, tmpfile, select_columns, set_formula


def _read_proj(path):
    raw = open(path, "rb").read()
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    return raw.decode("utf-8", "replace")


def run():
    @case
    def test_sys_argv_windows_path():
        # -x with Windows backslash path must not trigger unicodeescape SyntaxError
        check("sys.argv[0] ends with test_review_fixes.py",
              len(sys.argv) >= 1 and sys.argv[0].replace("\\", "/").endswith("test_review_fixes.py"),
              repr(sys.argv))

    @case
    def test_codeedit_insert_order_and_note_rename():
        n = M.newNote("note_insert_test")
        n.confirmClose(False)
        n.insert("first\n")
        n.insert("second\n")
        check("note.insert preserves order", n.text() == "first\nsecond\n", repr(n.text()))

        # Notes should allow '.', '_' and '-' in names
        M.app.renameWindow(n, "analysis_v2.py")
        check("rename Note with _ and .", n.name() == "analysis_v2.py", n.name())

        # Del / clearSelection on a Note with no selection must NOT wipe the entire note
        from PyQt6 import QtCore
        n.show()
        n.setFocus()
        QtCore.QMetaObject.invokeMethod(M.app, "clearSelection",
                                        QtCore.Qt.ConnectionType.DirectConnection)
        check("clearSelection without selection does not wipe Note",
              n.text() == "first\nsecond\n", repr(n.text()))
        n.close()

    @case
    def test_gil_python_table_recalculate():
        # Switching muParser -> Python and calling t.recalculate() used to segfault in PyObject_Malloc
        from PyQt6 import QtCore
        QtCore.QMetaObject.invokeMethod(M.app, "setScriptingLang",
                                        QtCore.Qt.ConnectionType.DirectConnection,
                                        QtCore.Q_ARG(str, "Python"))
        t = M.newTable("PyRecalc", 2, 10)
        t.confirmClose(False)
        for r in range(1, 11):
            t.setCell(1, r, float(r))
        set_formula(t, 2, 'col("1") * 3.0 + 1.0')
        near_list("Python table recalculate values", [t.cell(2, r) for r in range(1, 6)],
                  [4.0, 7.0, 10.0, 13.0, 16.0])

        # Also create/close several Notes across language switches (exercises PythonScript GIL)
        for k in range(3):
            nt = M.newNote("gil_note_%d" % k)
            nt.confirmClose(False)
            nt.insert("x = %d + 1\n" % k)
            nt.executeAll()
            nt.close()

        QtCore.QMetaObject.invokeMethod(M.app, "setScriptingLang",
                                        QtCore.Qt.ConnectionType.DirectConnection,
                                        QtCore.Q_ARG(str, "muParser"))
        t.close()

    @case
    def test_table_col_nan_and_setcol():
        t = M.newTable("ColNan", 2, 4)
        t.confirmClose(False)
        t.setCol(1, [1.0, float("nan"), 3.0, 4.0])
        c1 = t.col(1)
        check("t.col returns NaN for invalid cell",
              c1[0] == 1.0 and math.isnan(c1[1]) and c1[2] == 3.0 and c1[3] == 4.0, repr(c1))
        check("t.setCol marks NaN cell invalid", t.column(0).isInvalid(1))
        t.close()

    @case
    def test_table_sort_speed_and_validity():
        n = 5000
        t = M.newTable("SortPerf", 2, n)
        t.confirmClose(False)
        t.setCol(1, [float(n - i) for i in range(n)])
        t.setCol(2, [float(i) for i in range(n)])
        # Mark row 0 invalid in col 2, then sort together by leading column "1" ascending
        t.column(1).setInvalid(0, True)
        t0 = time.perf_counter()
        t.sort(1, 0, "1")
        dt = time.perf_counter() - t0
        check("Table.sort 5000x2 under 0.5s (got %.3fs)" % dt, dt < 0.5, "dt=%.3fs" % dt)
        near("sort col1[0]", t.cell(1, 1), 1.0)
        near("sort col1[-1]", t.cell(1, n), float(n))
        # Row 0 (key=n) moved to last index n-1
        check("invalid cell moved to sorted row", t.column(1).isInvalid(n - 1))
        check("first row is valid after sort", not t.column(1).isInvalid(0))
        t.close()

    @case
    def test_boxplot_no_crash():
        t = M.newTable("BoxData", 2, 10)
        t.confirmClose(False)
        t.setCol(1, [float(i) for i in range(1, 11)])
        t.setCol(2, [2.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 12.0, 15.0])
        g = M.plot(t, "2", 13)  # Graph::Box = 13
        check("BoxPlot created without crash", g is not None and g.activeLayer().numCurves() == 1)
        if g:
            g.confirmClose(False)
            g.close()
        t.close()

    @case
    def test_fit_rsquare():
        t = M.newTable("FitR2", 2, 6)
        t.confirmClose(False)
        xs = [0.0, 1.0, 2.0, 3.0, 4.0, 5.0]
        ys = [1.2, 2.8, 5.1, 6.9, 9.2, 10.8]
        t.setCol(1, xs)
        t.setCol(2, ys)
        g = M.plot(t, "2", 1)  # Scatter
        g.confirmClose(False)
        f = M.LinearFit(g.activeLayer(), "FitR2_2")
        f.fit()
        r2 = f.rSquare()
        mean_y = sum(ys) / len(ys)
        a, b = f.results()
        ss_res = sum((y - (a + b * x)) ** 2 for x, y in zip(xs, ys))
        ss_tot = sum((y - mean_y) ** 2 for y in ys)
        want_r2 = 1.0 - ss_res / ss_tot
        near("Fit.rSquare matches 1 - SS_res/SS_tot", r2, want_r2, tol=1e-6)
        g.close()
        t.close()

    @case
    def test_integration_trapezoid():
        t = M.newTable("IntData", 2, 11)
        t.confirmClose(False)
        t.setCol(1, [float(i) for i in range(11)])
        t.setCol(2, [float(i) for i in range(11)])
        g = M.plot(t, "2", 0)  # Line
        g.confirmClose(False)
        integ = M.Integration(g.activeLayer(), "IntData_2", 0.0, 10.0)
        integ.run()
        near("Integration.result() on y=x [0,10]", integ.result(), 50.0, tol=1e-6)
        g.close()
        t.close()

    @case
    def test_matrix_invert_large_diag():
        # 200x200 diagonal matrix with diag=100 has det=10^400 (overflows double to inf),
        # yet condition number is 1 and inverse is 0.01 * I
        n = 200
        m = M.newMatrix("BigDiag", n, n)
        m.confirmClose(False)
        for i in range(1, n + 1):
            m.setCell(i, i, 100.0)
        m.invert()
        near("Matrix.invert 200x200 diag(100) [1,1]", m.cell(1, 1), 0.01, tol=1e-9)
        near("Matrix.invert 200x200 diag(100) [200,200]", m.cell(n, n), 0.01, tol=1e-9)
        near("Matrix.invert 200x200 off-diag [1,2]", m.cell(1, 2), 0.0, tol=1e-9)
        m.close()

    @case
    def test_sciprj_note_before_table_order():
        # Previously rawSaveFolder() failed to flush QTextStream before Table::saveToDevice(),
        # corrupting .sciprj files whenever a Note preceded a Table!
        p = tmpfile("note-before-table.sciprj")
        if os.path.exists(p):
            os.remove(p)
        n = M.newNote("FirstNote")
        n.confirmClose(False)
        n.insert("hello from note\nline 2")
        t = M.newTable("SecondTable", 2, 3)
        t.confirmClose(False)
        t.setCol(1, [10.0, 20.0, 30.0])
        t.setCol(2, [1.5, 2.5, 3.5])
        M.rootFolder().save(p)
        raw = _read_proj(p)
        pos_note_start = raw.find("<note>\nFirstNote")
        pos_note_end = raw.find("</note>", pos_note_start) if pos_note_start != -1 else -1
        pos_table_start = raw.find("<table\nSecondTable")
        if pos_table_start == -1:
            pos_table_start = raw.find("<table>\nSecondTable")
        if pos_table_start == -1:
            pos_table_start = raw.rfind("SecondTable")
        check("Note closed cleanly before Table in .sciprj",
              pos_note_start != -1 and pos_note_end != -1 and pos_table_start != -1
              and pos_note_end < pos_table_start,
              "note_start=%d note_end=%d table_start=%d" % (pos_note_start, pos_note_end, pos_table_start))
        check("Note text intact in .sciprj", "hello from note" in raw)
        check("Table data intact in .sciprj", "3.5" in raw)
        n.close()
        t.close()
        if os.path.exists(p):
            os.remove(p)

    @case
    def test_scidavisutil_py3():
        import scidavisUtil
        v1 = scidavisUtil.value(10.0, 1.0)
        v2 = scidavisUtil.value(2.0, 0.2)
        q = v1 / v2
        near("scidavisUtil value / value", q.val, 5.0, tol=1e-9)
        q2 = 10.0 / v2
        near("scidavisUtil float / value", q2.val, 5.0, tol=1e-9)
        p = v2 ** 3.0
        near("scidavisUtil value ** 3", p.val, 8.0, tol=1e-9)

    @case
    def test_muparser_col_name_perf():
        n = 10000
        t = M.newTable("MupPerf", 2, n)
        t.confirmClose(False)
        t.setCol(1, [float(i) for i in range(n)])
        t0 = time.perf_counter()
        set_formula(t, 2, 'col("1") * 2 + 1')
        dt = time.perf_counter() - t0
        check("muParser col(\"1\") 10k under 1s (%.3fs)" % dt, dt < 1.0,
              "dt=%.3f" % dt)
        near("muParser col(\"1\") row 1", t.cell(2, 1), 1.0)
        near("muParser col(\"1\") row 10000", t.cell(2, n), float(2 * (n - 1) + 1))
        t.close()

    @case
    def test_pr38_fit_zero_dof_and_bad_eval():
        # #13: dof == 0 with UnknownErrors must report NaN errors and "n/a" in legendInfo
        t = M.newTable("FitZeroDof", 2, 2)
        t.confirmClose(False)
        t.setCol(1, [1.0, 2.0])
        t.setCol(2, [3.0, 5.0])
        g = M.plot(t, "2", 1)
        g.confirmClose(False)
        f = M.NonLinearFit(g.activeLayer(), "FitZeroDof_2")
        f.setParameters("a", "b")
        f.setFormula("a + b*x")
        f.setInitialValues(0.5, 1.5)
        f.fit()
        errs = f.errors()
        check("zero-dof UnknownErrors returns NaN standard errors",
              len(errs) == 2 and all(math.isnan(e) for e in errs), repr(errs))
        leg = f.legendInfo()
        check("zero-dof legendInfo shows n/a", "n/a" in leg, leg)
        g.close()
        t.close()

    @case
    def test_pr38_gnuplot_cr_and_percent_arg():
        # #5 & #11: \r in title must not inject a command; %1 in filename must not corrupt dt %7
        from PyQt6 import QtCore
        t = M.newTable("GpSec", 2, 3)
        t.confirmClose(False)
        t.setCol(1, [1.0, 2.0, 3.0])
        t.setCol(2, [2.0, 4.0, 6.0])
        g = M.plot(t, "2", 0)
        g.confirmClose(False)
        l = g.activeLayer()
        l.setTitle("safe\r system 'echo pwned'")
        # Trigger export via GnuplotExport directly using a path containing %1
        d = tmpfile("run%1")
        os.makedirs(d, exist_ok=True)
        plt = os.path.join(d, "test%1.plt")
        # Use File dialog helper or direct export via active window if exposed;
        # we check write via exportGnuplot using file_dialogs.choose_files
        from table_case import activate, drive, choose_files, call
        activate(g)
        drive(lambda: call("exportGnuplot"), choose_files(plt[:-4]))
        check("gnuplot file with %1 created", os.path.isfile(plt), plt)
        if os.path.isfile(plt):
            txt = open(plt, encoding="utf-8").read()
            check("gnuplot \\r sanitized (no raw CR)", "\r" not in txt, repr(txt[:300]))
            check("gnuplot %1 path did not corrupt dt specifier",
                  " dt 1 " in txt and "'test%1_1.dat'" in txt, txt)
        g.close()
        t.close()

    @case
    def test_pr38_plugin_sys_path_append():
        # #9: scidavisPlugins.run must append plugin dir to end of sys.path, never insert at 0
        import scidavisPlugins as SP
        d = SP.plugin_dir("symreg")
        while d in sys.path:
            sys.path.remove(d)
        SP.run("symreg", "native_available")
        check("plugin dir appended at end of sys.path",
              d in sys.path and sys.path[0] != d and sys.path[-1] == d,
              (sys.path[0], sys.path[-1], d))

    @case
    def test_pr38_symreg_bounds_check():
        # #17: native sr_eval_rpn rejects out-of-bounds param and var indices cleanly
        import ctypes
        import symreg.native as sn
        if not sn.native_available():
            return
        lib = sn.load_native_dll()
        SrProgram = sn._CSrProgram
        # Bad param index (arg=5 when n_params=1)
        ops = (ctypes.c_int32 * 1)(1)    # SR_OP_PARAM
        args = (ctypes.c_int32 * 1)(5)
        lits = (ctypes.c_double * 1)(0.0)
        prog = SrProgram(ops, args, lits, 1, 1, 1)
        params = (ctypes.c_double * 1)(2.0)
        X = (ctypes.c_double * 2)(1.0, 2.0)
        out = (ctypes.c_double * 2)(0.0, 0.0)
        rc_p = lib.sr_eval_rpn(ctypes.byref(prog), params, 2, X, out)
        check("symreg rejects out-of-bounds SR_OP_PARAM", rc_p == -1, rc_p)
        # Bad var index (arg=3 when n_vars=1)
        ops2 = (ctypes.c_int32 * 1)(0)   # SR_OP_VAR
        args2 = (ctypes.c_int32 * 1)(3)
        prog2 = SrProgram(ops2, args2, lits, 1, 0, 1)
        rc_v = lib.sr_eval_rpn(ctypes.byref(prog2), None, 2, X, out)
        check("symreg rejects out-of-bounds SR_OP_VAR", rc_v == -1, rc_v)

    @case
    def test_pr38_python_doit_non_identifier_globals():
        # #18: non-identifier key in global dict must not break eval-mode __doit__ compilation
        from PyQt6 import QtCore
        QtCore.QMetaObject.invokeMethod(M.app, "setScriptingLang",
                                        QtCore.Qt.ConnectionType.DirectConnection,
                                        QtCore.Q_ARG(str, "Python"))
        M.__dict__["a-b"] = 123
        try:
            t = M.newTable("PyDoit", 2, 3)
            t.confirmClose(False)
            t.setCol(1, [1.0, 2.0, 3.0])
            # Multi-line Python formula triggers __doit__ wrapper compilation
            set_formula(t, 2, 'v = col("1")\nreturn v * 10.0')
            near_list("Python multi-line formula works with non-identifier global",
                      [t.cell(2, 1), t.cell(2, 2), t.cell(2, 3)], [10.0, 20.0, 30.0])
            t.close()
        finally:
            M.__dict__.pop("a-b", None)
            QtCore.QMetaObject.invokeMethod(M.app, "setScriptingLang",
                                            QtCore.Qt.ConnectionType.DirectConnection,
                                            QtCore.Q_ARG(str, "muParser"))


start(run)
