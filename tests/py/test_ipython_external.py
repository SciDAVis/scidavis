"""The IPython console with a kernel in another Python: commands, project, errors, input, interrupt, crash, switching."""
import os, sys, time
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *
from ext_kernel import *
import numpy as np
from PyQt6 import QtCore


def tests():
    py = find()
    if not py:
        return
    w = S.create()
    QtTest.QTest.qWait(300)
    S.run_b64(__import__("base64").b64encode(b"here = 41").decode())
    until(lambda: "here = 41" in text(), 10)
    QtTest.QTest.qWait(300)
    check("the welcome text of the built-in one", "IPython" in text().split("In [")[0], text()[:300])
    check("started with the built-in one", S.current_python() == "" and w.remote is None)
    check("use_python", S.use_python(py) is True)
    check("ready", ready(), text() + w.remote.log_text())

    def out(name, code, part, status="ok", s=30):
        r = run(code, s)
        check(name, r[0] == status and part in r[1], r)

    @case
    def who():
        out("another process", "import os, sys; print(os.getpid() != %d)" % os.getpid(), "True")
        r = run("print(sys.executable)")
        check("the chosen interpreter", K.same([l for l in r[1].splitlines() if l.lower().endswith(".exe")][-1], py), r)
        check("the prompt tells it", "[" + K.label(py) + "] In [" in text())
        check("announced once", text().count(S._t("now", w.remote.python)) == 1, text()[:600])
        out("own variables", "here", "NameError", "error")

    @case
    def project():
        out("new table", "t = newTable('Ext', 3, 5); t.setCol(1, np.arange(8)); t.setCol(2, np.arange(8)**2.); t.setNames(['x','y','z']); t", "<Table Ext of SciDAVis>")
        t = M.table("Ext")
        check("it is in the project", t is not None and t.numRows() == 8 and t.cell(2, 8) == 49)
        t.setCell(2, 1, 5.5)
        out("changes in the program are seen", "print(t.col('y')[0])", "5.5")
        out("plot and settings", "g = plot(t, 'y', 2); l = g.activeLayer(); l.setTitle('Назва ґ'); l.setCanvasColor('#ffeeee'); print(g.name())", "")
        g = [x for x in M.app.windows() if type(x).__name__ in ("Graph", "MultiLayer")]
        check("the graph", g and g[-1].activeLayer().canvasColor().name() == "#ffeeee", g)
        out("fit", "f = LinearFit(l, 'Ext_y'); f.fit(); print(len(f.results()))", "2")
        out("numpy result is an array", "type(t.col(1)).__module__, t.col(1).mean()", "3.5")
        out("many calls in a loop", "for i in range(1, 6): t.setCell(3, i, i)\nprint(np.nansum(t.col(3)))", "15")

    @case
    def other_things_of_ipython():
        out("error of the user", "1/0", "ZeroDivisionError", "error")
        r = run("t.col('zz')")
        check("error of the program, without our own lines", r[0] == "error" and "No column 'zz'" in r[1] and "scidavis_kernel.py" not in r[1], r[1])
        out("syntax error", "a b", "SyntaxError", "error")
        out("unicode", "print('Їжак 漢 \U0001f600')", "Їжак 漢")
        out("magic", "%timeit -n1 -r1 1+1", "loop")
        out("help", "?t.col", "")
        out("a thread is told why it cannot", "import threading\ndef q():\n    try: t.name()\n    except Exception as e: print(e)\nh=threading.Thread(target=q); h.start(); h.join()", "main thread")
        out("a subprocess", "import subprocess; print(subprocess.run([sys.executable,'-c','print(6*7)'],capture_output=True,text=True).stdout)", "42")
        c = w.kernel_client
        got = []
        c.shell_channel.message_received.connect(got.append)
        c.complete("t.setC", 6)
        c.complete("newTa", 5)
        until(lambda: sum(m["msg_type"] == "complete_reply" for m in got) == 2, 10)
        m = [x for g in got if g["msg_type"] == "complete_reply" for x in g["content"]["matches"]]
        check("completion", any("setCol" in x for x in m) and any("newTable" in x for x in m), m)

    @case
    def input_and_interrupt():
        got = begin("print('hello', input('who? '))")
        check("input() asks", until(lambda: "who?" in text() and w._reading, 10))
        w._control.insertPlainText("Оля")
        QtTest.QTest.keyClick(w._control, QtCore.Qt.Key.Key_Return)
        check("input() answers", until(lambda: got, 10) and "hello Оля" in text(), text()[-300:])
        got = begin("import time\nwhile True: time.sleep(.01)")
        QtTest.QTest.qWait(400)
        t0 = time.monotonic()
        QtTest.QTest.qWait(50)
        check("the program works meanwhile", not got and time.monotonic() - t0 < .5 and M.table("Ext").numRows() == 8)
        w.interrupt_kernel()
        check("interrupt", until(lambda: got, 10) and got[0]["status"] == "error" and "KeyboardInterrupt" in text()[-700:], text()[-700:])
        got = begin("while True: t.numRows()")
        QtTest.QTest.qWait(400)
        w.interrupt_kernel()
        check("interrupt of a loop with calls to the program", until(lambda: got, 10) and got[0]["status"] == "error", text()[-500:])
        out("in step again", "print(t.numRows(), t.names())", "8 ['x', 'y', 'z']")

    @case
    def many_interrupts():
        # an interrupt in the middle of a message broke the connection in one case of seven
        bad = 0
        for i in range(25):
            got = begin("while True: t.numRows()")
            QtTest.QTest.qWait(60 + 7 * i % 90)
            w.interrupt_kernel()
            bad += not until(lambda: got, 5) or "rows 8" not in run("print('rows', t.numRows())", 5)[1]
            if bad:
                break
            until(prompt, 5)
        check("25 interrupts, the connection is whole", not bad)

    @case
    def big_data():
        t0 = time.monotonic()
        out("a million numbers there and back", "a = np.random.rand(1000000); b = newTable('Big', 1, 1); b.setCol(1, a); print((b.col(1) == a).all())", "True", s=60)
        check("in reasonable time", time.monotonic() - t0 < 25, time.monotonic() - t0)
        out("much text", "for i in range(3000): print('line', i)", "line 2999")

    @case
    def cells_of_notes():
        import base64
        send = lambda c: S.run_b64(base64.b64encode(c.encode()).decode())
        send("import time; time.sleep(.5); q1 = 1")
        send("q2 = q1 + 1")
        send("print('sum', q1 + q2)")
        check("cells wait for each other", until(lambda: "sum 3" in text(), 15), text()[-500:])
        until(lambda: not w._executing, 5)
        send("time.sleep(.3); 1/0   # stop")
        send("print('must' + 'not')")
        until(lambda: "# stop" in text() and not w._waiting and prompt(), 15)
        QtTest.QTest.qWait(300)
        check("after an error the rest is not run", "mustnot" not in text(), text()[-500:])
        out("then works", "print(q2)", "2")

    @case
    def side_panel():
        run("my_variable = [1, 2, 3]")
        check("variables", until(lambda: any(r[0] == "my_variable" for r in (w.var_rows or [])), 10), w.var_rows)
        names = [r[0] for r in w.var_rows or []]
        check("only those of the user", "newTable" not in names and "np" not in names, names[:20])

    @case
    def history():
        h = S.load_history()
        check("commands are remembered", any("newTable('Ext'" in str(x) for x in h), h[-5:])
        check("service requests are not", not any("scidavis_kernel" in str(x) for x in h))

    @case
    def crash():
        pid = w.remote.proc.pid
        w.execute("import os; os._exit(3)")
        check("restarted by itself", until(lambda: w.remote and w.remote.proc and w.remote.proc.pid != pid and w.remote.is_ready, 20))
        ready()
        out("works, with the project", "table('Ext').numRows()", "8")
        check("the text is not lost", "os._exit(3)" in text(), text()[-900:])
        pid = w.remote.proc.pid
        w.execute("time_ = 5")
        until(lambda: not w._executing)
        w.remote.restart_kernel()
        ready()
        check("restart by hand", w.remote.proc.pid != pid and not alive(pid))
        out("with clean variables", "time_", "NameError", "error")

    @case
    def switching():
        old = w.remote
        pid, d = old.proc.pid, old.dir
        check("back to the built-in one", S.use_python("") and w.remote is None and S.current_python() == "")
        until(lambda: not alive(pid), 5)
        check("the process is gone, its files too", not alive(pid) and not os.path.exists(d))
        QtTest.QTest.qWait(300)
        r = run("print(here + 1)")
        check("the built-in kernel kept its variables", "42" in r[1], r)
        check("no prompt of the other one", w._prompt.strip().startswith("In ["), w._prompt)
        n = len(text())
        check("there is no such Python", S.use_python(os.path.join(TMP, "none")) is False and "none" in text()[n:] and w.remote is None)
        until(prompt, 5)
        r = run("print(here + 2)")
        check("still works", "43" in r[1], r)
        for _ in range(3):
            S.use_python(py)
            S.use_python("")
        S.use_python(py)
        check("quick changes", ready())
        out("works after them", "print(6 * 7)", "42")
        check("remembered", K.same(w.chosen, py))

    @case
    def does_not_start():
        real = K.SCRIPT
        K.SCRIPT = os.path.join(TMP, "no_such_script.py")
        S.use_python(py)
        check("falls back to the built-in one", until(lambda: w.remote is None, 20))
        K.SCRIPT = real
        QtTest.QTest.qWait(300)
        check("with the reason", "no_such_script" in text()[-1500:] and S._t("back") in text(), text()[-600:])
        check("the choice of the user stays", w.chosen != "")
        r = run("print(here + 3)")
        check("the built-in one works", "44" in r[1], r)

    if w.remote is not None:
        w.remote.shutdown()


start(tests, lang="Python")
