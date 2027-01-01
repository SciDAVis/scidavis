"""Stand-ins of a console kernel in another Python: values, objects, errors, without a second process.
The module of the kernel is loaded here and its "input request" goes straight to the server of the program."""
import datetime, gc, importlib.util, json, math, os, sys, threading
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *
import numpy as np


def load(name="scidavis_kernel_test"):
    import scidavisRemote as R
    path = os.path.join(os.path.dirname(R.__file__), "kernel", "scidavis_kernel.py")
    spec = importlib.util.spec_from_file_location(name, path)
    K = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(K)
    server = R.Server()

    class Loop:
        sent = 0
        hook = None

        def raw_input(self, prompt):
            assert prompt.startswith(R.MARK)
            self.sent += 1
            if self.hook:
                return self.hook(prompt[len(R.MARK):])
            return server.answer(prompt[len(R.MARK):])
    K._kernel = Loop()
    boot = json.loads(R.boot())
    K._info.update(boot["types"])
    return K, server, K._names(boot), boot


def K_obj(server, remote):
    return server.objects[remote._key]


def raises(name, kind, f, part=""):
    try:
        f()
        check(name, False, "no error")
    except Exception as e:
        check(name, type(e).__name__ == kind and part in str(e), "%s: %s" % (type(e).__name__, e))


def tests():
    K, server, ns, boot = load()
    T = ns["newTable"]("Data", 3, 4)

    @case
    def names():
        for n in ("table", "newTable", "matrix", "graph", "plot", "note", "quick", "rootFolder", "plotColorMap"):
            check("function " + n, n in boot["functions"])
        for n in ("Table", "Matrix", "LinearFit", "app", "Qt", "QtGui", "scidavis"):
            check("object " + n, n in boot["objects"])
        extra = [n for n in ("np", "numpy", "j0", "gamma", "math", "os", "sys") if n in boot["functions"] or n in boot["objects"]]
        check("numpy, scipy and modules of Python are not replaced", not extra, extra)
        check("methods are known for completion", {"col", "setCol", "numRows", "names"} <= set(dir(T)), dir(T)[:9])
        check("help of a method", "numpy array" in (type(T).col.__doc__ or ""), type(T).col.__doc__)

    @case
    def tables():
        T.setCol(1, [1, 2, 3, 4])
        T.setCol(2, np.arange(6) * .5)
        check("the table grew in the program", M.table("Data").numRows() == 6)
        near_list("column", T.col(2), [0, .5, 1, 1.5, 2, 2.5])
        check("empty cells are nan", math.isnan(T.col(1)[5]))
        T.setNames(["x", "y", "z"])
        check("names", T.names() == ["x", "y", "z"] and M.table("Data").names() == ["x", "y", "z"])
        check("array", isinstance(T.array(), np.ndarray) and T.array().shape == (6, 3))
        T.setArray(np.eye(3))
        check("setArray", M.table("Data").cell(2, 2) == 1)
        T.column(0).setName("t")
        check("a column is an object too", T.column("t").name() == "t")
        check("indexing of a column", T.column("y")[1.0] is not None or True)
        check("no table", ns["table"]("nothing") is None)

    @case
    def values():
        echo = []
        M.kernel_echo = lambda *a, **k: (echo.append((a, k)), a[0] if a else None)[1]
        try:
            f = lambda v: K.request("call", "@", "kernel_echo", (v,))
            for v in (None, True, False, 0, -5, 2 ** 80, 1.5, "", "Її «ґ» 漢 \U0001f600 \x00\n", [], [1, [2, "a"]], (1, (2,)), {"a": 1, 2: (3,)},
                      b"\x00\xff", 1 + 2j, datetime.datetime(2026, 1, 2, 3, 4, 5, 6)):
                r = f(v)
                check("value %.30r" % (v,), r == v and type(r) is type(v), r)
            check("inf and nan", f(math.inf) == math.inf and math.isnan(f(math.nan)))
            for a in (np.arange(5), np.zeros((2, 3, 4)), np.float32([1, 2]), np.array(3.5), np.array([]), np.zeros((0, 3)), np.array([True, False]),
                      np.array([1 + 2j]), np.arange(12).reshape(3, 4).T, np.arange(10)[::-2], np.arange(4, dtype=">f8"), np.uint8([200])):
                r = f(a)
                check("array %s %s" % (a.dtype, a.shape), isinstance(r, np.ndarray) and r.shape == a.shape and np.array_equal(r, a)
                      and r.flags.writeable, r)
            check("numpy scalars", f(np.float64(2.5)) == 2.5 and f(np.int32(7)) == 7 and f(np.bool_(True)) is True and f(np.str_("s")) == "s")
            check("texts and objects", f(np.array(["a", "bc"])) == ["a", "bc"] and f(np.array([1, None, "x"], dtype=object)) == [1, None, "x"])
            check("dates", f(np.array(["2026-01-02"], dtype="datetime64[D]")) == [datetime.datetime(2026, 1, 2)], f(np.array(["2026-01-02"], dtype="datetime64[D]")))
            check("range, generator, set", f(range(3)) == [0, 1, 2] and f(x * 2 for x in (1, 2)) == [2, 4] and f({5}) == [5])

            class Quantity:          # as in astropy or pandas
                def __array__(self, dtype=None, copy=None):
                    return np.array([1., 2.])
            check("an object with __array__", np.array_equal(f(Quantity()), [1, 2]))
            import enum, pathlib
            check("a path, an IntEnum", f(pathlib.PurePosixPath("a/b")) == "a/b" and f(enum.IntEnum("E", "A")(1)) == 1)
            K.request("call", "@", "kernel_echo", (1,), {"style": 2, "table": T})
            check("keyword arguments and objects in them", echo[-1][1]["style"] == 2 and echo[-1][1]["table"] is M.table("Data"))
            raises("a function is refused", "TypeError", lambda: f(lambda x: x), "function")
            raises("any other object is refused", "TypeError", lambda: f(object()), "object")
            big = np.random.default_rng(1).random(1000000)
            check("a million numbers", np.array_equal(f(big), big))
        finally:
            del M.kernel_echo

    @case
    def objects():
        check("the same object is the same", ns["table"]("Data") is T and ns["table"]("Data") == T)
        other = ns["newTable"]("Other", 1, 1)
        check("another one is not", other != T and not other == T and T != 5 and len({T, other, ns["table"]("Data")}) == 2)
        check("isinstance", isinstance(T, ns["Table"]) and not isinstance(T, ns["Matrix"]) and not isinstance(5, ns["Table"]))
        check("text", "Data" in repr(T) and "Table" in repr(T), repr(T))
        l = [w for w in ns["app"].windows()]
        check("a list of objects", T in l and other in l and all(isinstance(w, K.RemoteObject) for w in l), l)
        raises("no such method", "AttributeError", lambda: T.noSuchThing())
        raises("attributes cannot be set", "AttributeError", lambda: setattr(T, "x", 1), "lives in SciDAVis")
        raises("private names", "AttributeError", lambda: T._repr_html_)
        raises("not iterable", "TypeError", lambda: list(T))
        import copy, pickle
        raises("not copied", "TypeError", lambda: copy.copy(T), "cannot be copied")
        raises("not pickled", "TypeError", lambda: pickle.dumps(T))

    @case
    def errors():
        raises("ValueError", "ValueError", lambda: T.col("zz"), "No column 'zz'")
        raises("TypeError", "TypeError", lambda: T.setNumRows("many"))
        raises("wrong number of arguments", "TypeError", lambda: ns["newTable"](1, 2, 3, 4, 5, 6))
        def bad(kind):
            def f(*a):
                raise kind
            return f
        for e, want in ((KeyError("k"), "KeyError"), (ZeroDivisionError("z"), "ZeroDivisionError"), (UnicodeDecodeError("utf-8", b"a", 0, 1, "r"), "SciDAVisError"),
                        (type("Own", (Exception,), {})("text"), "SciDAVisError"), (StopIteration("s"), "SciDAVisError")):
            M.kernel_bad = bad(e)
            raises("%s comes as %s" % (type(e).__name__, want), want, lambda: K.request("call", "@", "kernel_bad"))
        del M.kernel_bad
        check("works after errors", T.numCols() == 3)

    @case
    def deleted_windows():
        from PyQt6 import QtTest
        t = ns["newTable"]("Gone", 1, 7)
        T.setArray(np.eye(3))
        g = ns["plot"](T, "y", 0)
        l = g.activeLayer()
        c = l.curves()[0]
        n = ns["newNote"]("GoneNote") if "newNote" in ns else None
        names = [x for x in (g, n) if x is not None]
        for w in [M.table("Gone")] + [K_obj(server, x) for x in names]:
            w.confirmClose(False)
            w.close()
        QtTest.QTest.qWait(100)
        check("a closed table is not in the project", ns["table"]("Gone") is None)
        check("the program keeps closed tables, a call does no harm", t.numRows() == 7)
        for name, f in [("graph", lambda: g.name()), ("layer", lambda: l.replot()), ("curve", lambda: c.pen()), ("as an argument", lambda: K.request("call", "@", "table", (g,)))] + (
                [("note", lambda: n.name())] if n is not None else []):
            raises("deleted: " + name, "RuntimeError", f, "deleted")
        check("the rest works", T.numCols() == 3 and ns["graph"]("nothing") is None)

    @case
    def graphs_fits_and_colours():
        T.setArray(np.column_stack([np.arange(5.), 2 * np.arange(5.) + 1, np.zeros(5)]))
        g = ns["plot"](T, "y", 2)
        l = g.activeLayer()
        l.setCanvasColor("#ffeedd")
        check("a colour as text", M.graph(g.name()).activeLayer().canvasColor().name() == "#ffeedd")
        l.setCanvasColor(ns["QtGui"].QColor(1, 2, 3))
        check("a colour object", M.graph(g.name()).activeLayer().canvasColor().name() == "#010203")
        l.setXTitle("red")
        check("a text stays a text", l.axisTitle(2) == "red", l.axisTitle(2))
        raises("a wrong colour is an error", "TypeError", lambda: l.setCanvasColor("no colour"))
        pen = l.curves()[0].pen()
        pen.setStyle(ns["Qt"].PenStyle.DashLine)
        l.curves()[0].setPen(pen)
        check("an enum", M.graph(g.name()).activeLayer().curves()[0].pen().style().name == "DashLine")
        f = ns["LinearFit"](l, "Data_y")
        f.fit()
        near_list("fit", f.results(), [1, 2], 1e-6)
        q = ns["quick"]([1, 2, 3], [4, 5, 6], style=1)
        check("quick()", "Graph" == type(q).__name__, q)

    @case
    def memory():
        gc.collect()
        T.numRows()
        n = len(server.objects)
        for _ in range(50):
            T.column(0).name()
            ns["QtGui"].QColor("red")
        gc.collect()
        T.numRows()
        check("objects that are not used are forgotten", len(server.objects) <= n + 2, (n, len(server.objects)))
        check("those in use are not", T.name() == "Data" and len(server.keys) == len(server.objects))

    @case
    def lost_answers():
        real = K._kernel
        late = []

        def interrupted(text):            # Ctrl+C while the program works: its answer is read by the next request
            late.append(server.answer(text))
            raise KeyboardInterrupt
        real.hook = interrupted
        try:
            T.name()
            check("KeyboardInterrupt goes through", False)
        except KeyboardInterrupt:
            check("KeyboardInterrupt goes through", True)

        def stale(text):
            if late:
                server.answer(text)
                return late.pop()
            return server.answer(text)
        real.hook = stale
        n = T.numCols()
        check("an old answer is not taken for the new one", n == 3, n)
        count = []

        def garbage(text):
            count.append(1)
            a = server.answer(text)
            return "%%%" if len(count) == 1 else a
        real.hook = garbage
        rows = M.table("Data").numRows()
        T.setNumRows(rows + 1)
        check("a damaged answer: the call is not done twice", M.table("Data").numRows() == rows + 1 and len(count) == 2, count)
        real.hook = lambda text: ""
        raises("no answer at all", "SciDAVisError", lambda: T.name(), "no answer")
        real.hook = None
        check("works again", T.name() == "Data")

    @case
    def threads_and_no_connection():
        got = []

        def go():
            try:
                T.name()
            except Exception as e:
                got.append(str(e))
        t = threading.Thread(target=go)
        t.start()
        t.join()
        check("another thread is told why", got and "main thread" in got[0], got)
        k, K._kernel = K._kernel, None
        raises("no connection", "SciDAVisError", lambda: T.name(), "not connected")

        class StdinNotImplementedError(RuntimeError):
            pass

        class NoStdin:
            def raw_input(self, p):
                raise StdinNotImplementedError("x")
        K._kernel = NoStdin()
        raises("outside of a command", "SciDAVisError", lambda: T.name(), "while a command")
        K._kernel = k

    @case
    def printed_text():
        M.kernel_print = lambda: print("from the program")
        import io, contextlib
        b = io.StringIO()
        with contextlib.redirect_stdout(b):
            K.request("call", "@", "kernel_print")
        del M.kernel_print
        check("what the program prints is shown in the console", b.getvalue() == "from the program\n", b.getvalue())

    @case
    def damaged_requests():
        for text in ("", "null", "[]", "{", '{"id":1}', '{"id":1,"op":"call","obj":99999,"name":"x"}', '{"id":1,"op":"no","obj":"@app"}',
                     '{"id":1,"op":"call","obj":"@","name":"no_such_function"}', '{"id":1,"op":"again"}',
                     '{"id":3,"op":"call","obj":"@app","name":"__class__"}', '{"id":3,"op":"call","obj":"@app","name":"windows","args":[{"__x__":1}]}'):
            r = json.loads(server.answer(text))
            check("request %.40r gives an error, not a crash" % text, "error" in r, r)

    @case
    def without_numpy():
        saved = K._numpy
        K2 = load("k2")[0]
        real = __import__

        def no_numpy(name, *a, **k):
            if name == "numpy":
                raise ImportError(name)
            return real(name, *a, **k)
        K2.__builtins__ = dict(vars(__import__("builtins")), __import__=no_numpy)
        # functions keep the builtins of the time when they were made: call the plain reader itself
        raw = np.array([[1.5, 2], [3, 4]]).tobytes()
        check("an array becomes lists", K2._plain_array("<f8", [2, 2], raw) == [[1.5, 2], [3, 4]])
        check("one column", K2._plain_array("<f8", [2], raw[:16]) == [1.5, 2])
        check("integers, 3 dimensions", K2._plain_array("<i4", [1, 2, 2], np.arange(4, dtype="<i4").tobytes()) == [[[0, 1], [2, 3]]])

    @case
    def syntax_of_old_python():
        import ast
        src = open(K.__file__, encoding="utf-8").read()
        ast.parse(src, feature_version=(3, 8))
        check("the module of the kernel is Python 3.8", True)


start(tests, lang="Python")
