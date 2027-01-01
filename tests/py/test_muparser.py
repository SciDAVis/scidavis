"""Formulas of muParser: every function of the list has the value its description promises, columns and cells are found
in every way of writing, an empty cell gives an empty cell, mistakes give a message and change nothing."""
import math, os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from table_case import *


def tests():
    t = table("A", [1, 2, 4, 8], [None] * 4)
    combo_ = t.findChild(W.QComboBox, "add_function_combobox")

    def run(formula, w=t, col=2):
        """The numbers of the column after this formula (None in an empty cell), the messages."""
        drive(lambda: set_formula(w, col, formula))
        return [None if w.text(col, r) == "" else w.cell(col, r) for r in range(1, w.numRows() + 1)]

    def gives(name, formula, want, w=t):
        got = run(formula, w)
        same = len(got) == len(want) and all((a is None) == (b is None) and (a is None or abs(a - b) < 1e-9 * max(1, abs(b))) for a, b in zip(got, want))
        check(name, same and not boxes, (formula, got, list(boxes)))

    known = {"abs(-2)": 2, "acos(0.5)": math.acos(.5), "acosh(2)": math.acosh(2), "asin(0.5)": math.asin(.5), "asinh(2)": math.asinh(2), "atan(2)": math.atan(2),
             "atanh(0.5)": math.atanh(.5), "avg(1,2,6)": 3, "bessel_j0(1)": 0.7651976865579666, "bessel_j1(1)": 0.44005058574493355, "bessel_jn(1,2)": 0.1149034849319005,
             "bessel_jn_zero(0,1)": 2.404825557695773, "bessel_y0(1)": 0.08825696421567697, "bessel_y1(1)": -0.7812128213002887, "bessel_yn(1,2)": -1.6506826068162543,
             "beta(2,3)": 1 / 12, "ceil(1.2)": 2, "cos(1)": math.cos(1), "cosh(1)": math.cosh(1), "erf(0.5)": math.erf(.5), "erfc(0.5)": math.erfc(.5),
             "erfz(0)": 1 / math.sqrt(2 * math.pi), "erfq(0)": .5, "exp(1)": math.e, "floor(-1.2)": -2, "gamma(5)": 24, "gammaln(10)": math.lgamma(10),
             "hazard(0)": 2 / math.sqrt(2 * math.pi), "(1>2)?(3):(4)": 4, "ln(10)": math.log(10), "log(10)": math.log(10), "log10(1000)": 3, "log2(8)": 3, "min(3,1,2)": 1,
             "max(3,1,2)": 3, "mod(7,3)": 1, "pow(2,10)": 1024, "rint(2.6)": 3, "sign(-3)": -1, "sin(1)": math.sin(1), "sinh(1)": math.sinh(1), "sqrt(2)": math.sqrt(2),
             "sum(1,2,3)": 6, "tan(1)": math.tan(1), "tanh(1)": math.tanh(1), "w0(1)": 0.5671432904097838, "wm1(-0.1)": -3.577152063957297}

    @case
    def functions():
        names = [combo_.itemText(i) for i in range(combo_.count())]
        tried = [k.split("(")[0] for k in known]
        check("every function of the list is tried here", set(names) - {"()?():"} == set(tried) - {""}, set(names) ^ set(tried))
        for f, v in known.items():
            gives(f, f, [v] * 4)
        for i in range(combo_.count()):
            combo_.setCurrentIndex(i)
            if names[i] in ("ln", "log", "log10", "log2"):
                want = {"ln": "natural", "log": "natural", "log10": "decimal", "log2": "binary"}[names[i]]
                check(names[i] + ": the description tells the base", want in combo_.toolTip(), combo_.toolTip())
        got = run("sqrt(i-3)")
        check("outside of its domain: not a number", all(math.isnan(x) for x in got[:2]) and got[2:] == [0, 1] and not boxes, got)

    @case
    def grammar():
        gives("priorities", "-2^2+2*3^2/9", [-2] * 4)
        gives("a power of a power", "2^3^2", [512] * 4)
        gives("constants", "(pi+Pi+PI)/3+(e+E)/2-_pi-_e", [0] * 4)
        gives("row and column", "i*10+j", [12, 22, 32, 42])
        gives("a variable, two lines", "a=i*2\na+1", [3, 5, 7, 9])
        gives("semicolons, the last one too", "a=i*2; b=a+1; b;", [3, 5, 7, 9])
        gives("empty lines and a comment before the formula", "\n# the first\n\n i*2 # the row\n# the end\n", [2, 4, 6, 8])
        gives("conditions", "(i>1 && i<4) ? i : -i", [-1, 2, 3, -4])

    @case
    def references():
        p = t.name()
        x = [1, 2, 4, 8]
        for f in ('col("1")', 'col( "1" )', "col(1)", "col( 1 )", "col(3-2)", 'column("1")', 'tablecol("A","1")', 'tablecol("A", "1")', 'tablecol( "A" , 1)', 'column("A/1")',
                  'cell("1",i)', "cell(1,i)", "cell(1, i)", 'col("1", i)', "col(1,i)", 'cell("A/1", i)', "col(1)+0*(col(1)+col(1))"):
            gives("a column: " + f, f, x)
        gives("in one another", 'cell(1, cell(1, 1)+1)', [2] * 4)
        gives("the difference of neighbours, nothing in the last row", "cell(1,i+1)-cell(1,i)", [1, 2, 4, None])
        gives("nothing before the first row", 'cell("1",i-1)', [None, 1, 2, 4])
        s = table("Odd", [1, 2], [None, None], [5, 6], [7, 8])
        s.setColName(3, "a;b # c"); s.setColName(4, "m/s")
        gives("a name with ; and #", 'col("a;b # c")*2', [10, 12], s)
        gives("a name with a slash", 'col("m/s")*2', [14, 16], s)
        gives("from a shorter table", 'tablecol("Odd", 1)', [1, 2, None, None])
        gives("by its path", 'column("/Odd/1")', [1, 2, None, None])

    @case
    def empty_cells():
        h = table("Holes", [1, None, 3], [9, 9, 9])
        for f in ('col("1")*2', "col(1)*2", 'tablecol("Holes",1)*2', 'cell("1",i)*2', "cell(1,i)*2"):
            run("7", h)
            gives("empty in, empty out: " + f, f, [2, None, 6], h)

    @case
    def mistakes():
        run("5")
        for f in ("1+", "nofunction(2)", 'col("none")', "col(9)", 'tablecol("Nowhere","1")', 'tablecol("Nowhere",1)', 'tablecol("A",9)', 'tablecol("A")', "cell(1)", "cell(9,1)", "(1", "sin(", 'col("1"',
                  'column("../../x/1")', 'column("/none/A/1")', 'column("x/y/1")'):
            got = run(f)
            check("a message, the numbers stay: " + f, len(boxes) == 1 and got == [5] * 4, (got, list(boxes)))

    @case
    def text_column():
        s = table("Texts", [1, None, 2.5], ["a", "b", "c"])
        drive(lambda: set_formula(s, 2, "col(1)*2"))
        check("numbers in a column of texts", [s.text(2, r) for r in (1, 2, 3)] == ["2", "", "5"] and not boxes, ([s.text(2, r) for r in (1, 2, 3)], boxes))

    @case
    def matrices():
        m = matrix("Mx", [[0, 0, 0], [0, 0, 0]])
        m.setCoordinates(0, 4, 10, 20)

        def fill(f):
            activate(m)
            m.findChild(W.QTextEdit, "formula_box").setPlainText(f)
            drive(lambda: m.findChild(W.QPushButton, "button_set_formula").click())
            return values(m)
        check("rows and columns", fill("i*10+j") == [[11, 12, 13], [21, 22, 23]], values(m))
        check("their other names", fill("row*10+col") == [[11, 12, 13], [21, 22, 23]], values(m))
        check("its own cells, all before the change", fill("cell(i, 4-j)") == [[13, 12, 11], [23, 22, 21]], values(m))
        check("coordinates", fill("x+100*y") == [[1000, 1002, 1004], [2000, 2002, 2004]], values(m))
        for f in ("cell(3,1)", "cell(1,4)", "cell(0,1)", 'col("1")', "1+"):
            before = values(m)
            check("a message, the numbers stay: " + f, fill(f) == before and len(boxes) == 1, (values(m), list(boxes)))


start(tests)
