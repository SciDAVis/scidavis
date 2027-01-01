"""Import of text files and images, export of tables and graphs: through the dialogs of the menu."""
import os, sys, math
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from file_dialogs import *
from PyQt6 import QtGui


def write(name, text, encoding="utf-8"):
    f = tmpfile(name)
    with open(f, "w", encoding=encoding, newline="") as h:
        h.write(text)
    return f


def fresh(name):
    f = tmpfile(name)
    if os.path.exists(f):
        os.remove(f)
    return f


def options(mode="New Table", separator="TAB", skip=0, names=False, strip=False, simplify=False, numeric=True, decimal=1, remember=False):
    def fill(d):
        combo(d, "New Rows").setCurrentText(mode)
        combo(d, "TAB").setEditText(separator)
        d.findChildren(W.QSpinBox)[0].setValue(skip)
        box(d, "Use first row").setChecked(names)
        box(d, "Remove white").setChecked(strip)
        box(d, "Simplify white").setChecked(simplify)
        box(d, "Numeric data").setChecked(numeric)
        [c for c in d.findChildren(W.QComboBox) if c.itemText(0).startswith("default")][0].setCurrentIndex(decimal)
        box(d, "Remember").setChecked(remember)
    return fill


def imported(files, **o):
    """The new tables of an import."""
    files = [files] if isinstance(files, str) else files
    return new_windows(lambda: drive(lambda: call("importASCII"), choose_files(*files, options=options(**o))))


def cells(t):
    return [[t.text(c, r) for c in range(1, t.numCols() + 1)] for r in range(1, t.numRows() + 1)]


def values(t):
    return [[t.cell(c, r) for c in range(1, t.numCols() + 1)] for r in range(1, t.numRows() + 1)]


def table(name, *columns):
    t = M.newTable(name, len(columns), max(len(c) for c in columns))
    for k, c in enumerate(columns):
        if any(isinstance(v, str) for v in c):
            t.column(t.colName(k + 1)).setColumnMode("Text")
        for i, v in enumerate(c):
            if v is not None:
                (t.setText if isinstance(v, str) else t.setCell)(k + 1, i + 1, v)
    return t


def tests():
    NUM = [[1.0, 2.5], [2.0, -3e-5], [3.0, 1e6]]

    @case
    def separators():
        for sep, text in (("TAB", "\t"), ("SPACE", " "), (";TAB", ";\t"), (",TAB", ",\t"), (";SPACE", "; "), (",SPACE", ", "), (";", ";"),
                          (",", ","), ("|", "|"), ("\\s\\t", " \t")):
            f = write("sep.txt", "".join(text.join(repr(v) for v in row) + "\n" for row in NUM))
            t = imported(f, separator=sep)
            check("separator %s" % sep, len(t) == 1 and values(t[0]) == NUM, [cells(x) for x in t])

    @case
    def lines_and_names():
        text = "A file\nof a device\nt s;U V\n1;2.5\n2;-3e-5\n3;1e6\n"
        t = imported(write("names.txt", text), separator=";", skip=2, names=True)[0]
        check("names from the first row after the ignored lines", [t.colName(1), t.colName(2)] == ["t s", "U V"], [t.colName(1), t.colName(2)])
        check("the numbers below", values(t) == NUM, cells(t))
        t = imported(write("comment.txt", "# x y\n1 2.5\n# in the middle\n2 -3e-5\n3 1e6"), separator="SPACE")[0]
        check("names from a comment, comments are left out, no line end at the end", (t.colName(1), t.colName(2)) == ("x", "y") and values(t) == NUM, cells(t))
        for end in ("\r\n", "\r"):
            t = imported(write("ends.txt", end.join(("1\t2.5", "2\t-3e-5", "3\t1e6", ""))))[0]
            check("line ends %r" % end, values(t) == NUM, cells(t))

    @case
    def spaces():
        text = "  1   2.5  \n 2 \t -3e-5\n3 1e6 \n"
        t = imported(write("wide.txt", text), separator="SPACE", simplify=True)[0]
        check("simplified white space", values(t) == NUM, cells(t))
        t = imported(write("ends2.txt", "  1;2.5  \n 2;-3e-5\n3;1e6 \n"), separator=";", strip=True, numeric=False)[0]
        check("white space at the ends of the lines", cells(t) == [["1", "2.5"], ["2", "-3e-5"], ["3", "1e6"]], cells(t))

    @case
    def decimals():
        german = write("german.txt", "1.234,5;-0,25\n2;3\n")
        t = imported(german, separator=";", decimal=2)[0]
        check("1.234,5 of Germany", values(t) == [[1234.5, -0.25], [2, 3]], values(t))
        # 0,25 was read as 0.25, but 0,125 in the next row as 125
        commas = write("comma.txt", "0,25;1\n0,125;1,000\n1.5;\u22122\n3;text\n1,234.5;1\u00a0000\n")
        t = imported(commas, separator=";", decimal=1)[0]
        check("the dot is the separator: a number with a comma is left empty, not guessed",
              cells(t) == [["", "1"], ["", ""], ["1.5", "-2"], ["3", ""], ["", "1000"]], cells(t))
        check("a message says how many and which", len(boxes) == 1 and ": 4," in boxes[0] and "0,25" in boxes[0]
              and "Decimal Separators" in boxes[0], boxes)
        for k in (2, 3):
            t = imported(write("comma%d.txt" % k, "0,25;1\n0,125;1,000\n"), separator=";", decimal=k)[0]
            check("the comma is chosen (%d): all numbers are read, no message" % k,
                  values(t) == [[0.25, 1], [0.125, 1]] and not boxes, (values(t), boxes))
        t = imported(write("words.txt", "a,b;1\n,;2\n"), separator=";", decimal=1)[0]
        check("a text with a comma is no number: no message", cells(t) == [["", "1"], ["", "2"]] and not boxes, (cells(t), boxes))
        t = table("IntoComma", [1, 2], [3, 4])
        activate(t)
        imported(write("comma4.txt", "0,125;7\n"), mode="New Rows", separator=";", decimal=1)
        check("the same for rows that are added to a table", cells(t) == [["1", "3"], ["2", "4"], ["", "7"]] and len(boxes) == 1, (cells(t), boxes))
        imported(write("recent.txt", "x\n0,125\n1\n"))
        recent = [a for a in M.app.findChildren(QtGui.QAction) if str(a.data() or "").endswith("recent.txt")]
        new = new_windows(lambda: drive(lambda: recent[0].trigger())) if recent else []
        check("recent data: the message too", len(new) == 1 and len(boxes) == 1, (recent, new, boxes))
        shown = []

        def look(d):
            shown.append([c for c in d.findChildren(W.QComboBox) if c.itemText(0).startswith("default")][0].itemText(0))
            options(separator=";", decimal=0)(d)
        t = new_windows(lambda: drive(lambda: call("importASCII"), choose_files(write("dot.txt", "1.5;2\n"), options=look)))[0]
        check("'default' reads the numbers as it shows them: " + shown[0], "1000.0" not in shown[0] or values(t) == [[1.5, 2]], values(t))

    @case
    def text_and_gaps():
        t = imported(write("text.csv", "Київ,1,x\nÜber,,y\n", "utf-8"), separator=",", numeric=False)[0]
        check("text columns", cells(t) == [["Київ", "1", "x"], ["Über", "", "y"]], cells(t))
        t = imported(write("gaps.csv", "1,2,3\n4,,6\n7\n"), separator=",")[0]
        check("empty and missing cells are empty, not 0", cells(t) == [["1", "2", "3"], ["4", "", "6"], ["7", "", ""]], cells(t))

    @case
    def several_files():
        fs = [write("many%d.txt" % i, "%d\t5\n" % i) for i in (1, 2, 3)]
        ts = imported(fs)
        check("each file is a table", sorted(t.cell(1, 1) for t in ts) == [1, 2, 3], len(ts))
        check("the label is the name of the file", all(t.windowLabel().endswith("many%d.txt" % t.cell(1, 1)) for t in ts), [t.windowLabel() for t in ts])

    @case
    def into_the_table():
        f = write("into.txt", "a\tb\tc\n1\t2\t3\n4\t5\t6\n")
        for mode, want, names in (
                ("New Columns", [[10, 20, 1, 2, 3], [30, 40, 4, 5, 6]], None),
                ("New Rows", [[10, 20, 0], [30, 40, 0], [1, 2, 3], [4, 5, 6]], ["a", "b", "c"]),
                ("Overwrite Current Table", [[1, 2, 3], [4, 5, 6]], ["a", "b", "c"])):
            t = table("Into" + mode[:5].strip(), [10, 30], [20, 40])
            activate(t)
            new = imported(f, mode=mode, names=True)
            check(mode + ": no new table", not new, [w.name() for w in new])
            check(mode + ": the numbers", values(t) == want, cells(t))
            if names:
                got = [t.colName(i + 1) for i in range(t.numCols())]
                check(mode + ": the names", got[:2] == names[:2], got)
        t = table("IntoText", ["p", "q"], ["r", "s"])
        activate(t)
        imported(f, mode="New Rows", names=True)
        check("numbers into a text column: a message, nothing is changed", len(boxes) == 1 and cells(t) == [["p", "r"], ["q", "s"]], (boxes, cells(t)))

    @case
    def remembered():
        f = write("rem.txt", "x\n1;2\n")
        imported(f, separator=";", skip=1, remember=True)
        seen = []
        drive(lambda: call("importASCII"), lambda d: (seen.append((combo(d, "TAB").currentText(), d.findChildren(W.QSpinBox)[0].value())), d.reject()))
        check("the options are remembered", seen == [(";", 1)], seen)
        imported(f, separator="TAB", skip=0, remember=True)

    @case
    def export_of_a_table():
        t = table("Exp", [1, 2, 3], [0.1, 1 / 3, None], ["a b", "ю", ""])
        t.setColName(1, "x")

        def dialog(sep="TAB", names=True, selection=False, all_=False):
            def fill(d):
                combo(d, "TAB").setEditText(sep)
                box(d, "Include").setChecked(names); box(d, "Export").setChecked(selection); box(d, "All").setChecked(all_)
                button(d, "OK").click()
            return fill
        activate(t)
        f = fresh("exp.txt")
        drive(lambda: call("showExportASCIIDialog"), dialog(), choose_files(f))
        want = "x\t2\t3\n1\t0.1\ta b\n2\t0.3333333333333333\tю\n3\t\t\n"
        got = open(f, encoding="utf-8").read()
        check("a table with names", got == want, got)
        f = fresh("exp2.csv")
        select_columns(t, (1, 3))
        drive(lambda: call("showExportASCIIDialog"), dialog(",", False, True), choose_files(f[:-4], filter="*.csv"))
        got = open(f, encoding="utf-8").read() if os.path.exists(f) else None
        check("the selection, the suffix of the filter is added", got == "1,a b\n2,ю\n3,\n", got)
        drive(lambda: call("showExportASCIIDialog"), lambda d: (dialog("e")(d), d.reject() if d.isVisible() else None))
        check("a separator that is a part of numbers is refused", len(boxes) == 1, boxes)
        folder = tmpfile("tables-out")
        os.makedirs(folder, exist_ok=True)
        for x in os.listdir(folder):
            os.remove(os.path.join(folder, x))
        call_all = lambda: drive(lambda: call("showExportASCIIDialog"), dialog(all_=True), choose_files(folder))
        call_all()
        names = sorted(w.name() + ".txt" for w in windows("Table"))
        check("all tables: a file each", sorted(os.listdir(folder)) == names, (os.listdir(folder), names))
        for x in names[:-1]:
            open(os.path.join(folder, x), "w").close()
        answers[:] = ["All"]
        call_all()
        check("the question about old files is answered once for all", len(boxes) == 1 and open(os.path.join(folder, "Exp.txt"), encoding="utf-8").read() == want, boxes)

    def graph(name):
        t = table(name, list(range(10)), [i * i for i in range(10)])
        return M.plot(t, "2", 1)

    def kind(path):
        """What the file really is."""
        if not os.path.exists(path):
            return None
        b = open(path, "rb").read(400)
        for k, start in (("png", b"\x89PNG"), ("jpg", b"\xff\xd8"), ("bmp", b"BM"), ("pdf", b"%PDF"), ("eps", b"%!PS")):
            if b.startswith(start):
                return k
        return "svg" if b"<svg" in b else "empty" if not b else repr(b[:20])

    @case
    def export_of_a_graph():
        g = graph("ExG")
        for command in ("exportGraph", "exportLayer"):
            for ext in ("png", "jpg", "bmp", "pdf", "svg"):
                activate(g)
                f = fresh("graph-%s.%s" % (command, ext))
                drive(lambda: call(command), choose_files(f[:-4], filter="*." + ext))
                check("%s, %s" % (command, ext), kind(f) == ext, kind(f))
            for ext in ("eps", "ps"):                           # no PostScript in Qt 6
                f, pdf = fresh("graph-%s.%s" % (command, ext)), fresh("graph-%s.%s.pdf" % (command, ext))
                activate(g)
                drive(lambda: call(command), choose_files(f, filter="*." + ext))
                check("%s, %s: a message, a PDF, no empty file" % (command, ext), len(boxes) == 1 and kind(pdf) == "pdf" and not os.path.exists(f), (boxes, kind(pdf), kind(f)))
            f = fresh("named-%s.pdf" % command)
            activate(g)
            drive(lambda: call(command), choose_files(f, filter="*.png"))
            check("%s: a name with .pdf gives a PDF, whatever the filter is" % command, kind(f) == "pdf", kind(f))
            size = os.path.getsize(f)
            answers[:] = ["No"]
            drive(lambda: call(command), choose_files(f[:-4], filter="*.pdf"))
            check("%s: the suffix is added, the file exists: a question" % command, len(boxes) == 1 and os.path.getsize(f) == size, boxes)
            f = fresh("fig 1.5-%s.png" % command)
            activate(g)
            drive(lambda: call(command), choose_files(f[:-4], filter="*.png"))
            check("%s: a dot in the name is not a suffix" % command, kind(f) == "png", kind(f))

    @case
    def export_of_all_graphs():
        folder = tmpfile("graphs-out")
        os.makedirs(folder, exist_ok=True)
        for x in os.listdir(folder):
            os.remove(os.path.join(folder, x))
        graph("ExA"); graph("ExB")
        names = sorted(w.name() for w in windows("MultiLayer"))
        for ext in ("png", "pdf", "svg"):
            drive(lambda: call("exportAllGraphs"), choose_files(folder, filter="*." + ext))
            got = {n: kind(os.path.join(folder, n + "." + ext)) for n in names}
            check("all graphs as " + ext, set(got.values()) == {ext}, got)
        answers[:] = ["All"]
        drive(lambda: call("exportAllGraphs"), choose_files(folder, filter="*.png"))
        check("one question about old files", len(boxes) == 1, boxes)
        check("no hourglass is left", W.QApplication.overrideCursor() is None)

    @case
    def images():
        img = QtGui.QImage(4, 3, QtGui.QImage.Format.Format_RGB32)
        for y in range(3):
            for x in range(4):
                v = 20 * x + 5 * y
                img.setPixelColor(x, y, QtGui.QColor(v, v, v))
        f = tmpfile("pixels.png")
        img.save(f)
        new = new_windows(lambda: drive(lambda: call("importImage"), choose_files(f)))
        check("an image is imported as a matrix", len(new) == 1 and new[0].metaObject().className() == "Matrix", new)
        m = new[0]
        got = [[m.cell(r + 1, c + 1) for c in range(4)] for r in range(3)]
        check("the matrix has the grey values, y goes up as on a graph", got == [[20 * x + 5 * y for x in range(4)] for y in (2, 1, 0)], got)
        new = new_windows(lambda: drive(lambda: call("loadImage"), choose_files(f)))
        check("an image on a graph", len(new) == 1 and new[0].metaObject().className() == "MultiLayer", new)
        bad = write("bad.png", "this is not an image")
        new = new_windows(lambda: drive(lambda: call("importImage"), choose_files(bad)))
        check("a file that is not an image: a message", not new and len(boxes) == 1, (new, boxes))


start(tests, lang="en")
