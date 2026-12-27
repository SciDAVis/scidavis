"""Numeric functions shared by the plugins (no GUI; numpy and scipy only).

Expression   a formula typed by the user: only arithmetic and known functions, never arbitrary code
PythonModel  a Python function typed by the user as a model for fit_models: any code, run on request only
fit_models   least squares for one or several data sets with shared parameters, bands of the curve
propagate    error of a calculated value, linear or Monte Carlo
Unit         dimensions of a formula from the units of its variables
"""
import ast
import math
import re
from fractions import Fraction

import numpy as np

FUNCTIONS = {
    "sin": np.sin, "cos": np.cos, "tan": np.tan, "asin": np.arcsin, "acos": np.arccos, "atan": np.arctan,
    "sinh": np.sinh, "cosh": np.cosh, "tanh": np.tanh, "exp": np.exp, "ln": np.log, "log": np.log,
    "log10": np.log10, "log2": np.log2, "sqrt": np.sqrt, "abs": np.abs, "atan2": np.arctan2,
    "min": np.minimum, "max": np.maximum,
}
CONSTANTS = {"pi": math.pi}
_BIN = {ast.Add: np.add, ast.Sub: np.subtract, ast.Mult: np.multiply, ast.Div: np.divide, ast.Pow: np.power}
_UNARY = {ast.USub: np.negative, ast.UAdd: np.positive}


class Expression:
    """Expression("a*exp(-x/t) + c"); names() are the free names; ex(a=1, x=array, ...) evaluates it.
    ^ is a power; ln and log are natural logarithms, log10 is decimal."""

    def __init__(self, text):
        self.text = text.strip()
        if not self.text:
            raise ValueError("empty formula")
        try:
            self.tree = ast.parse(self.text.replace("^", "**"), mode="eval").body
        except (SyntaxError, ValueError) as e:
            raise ValueError("formula: %s" % getattr(e, "msg", e)) from None
        self._names = []
        self._check(self.tree)

    def _check(self, n):
        if isinstance(n, ast.Constant):
            if isinstance(n.value, bool) or not isinstance(n.value, (int, float)):
                raise ValueError("formula: only numbers are allowed, not %r" % (n.value,))
        elif isinstance(n, ast.Name):
            if n.id in FUNCTIONS:
                raise ValueError("formula: %s needs an argument in brackets" % n.id)
            if n.id not in CONSTANTS and n.id not in self._names:
                self._names.append(n.id)
        elif isinstance(n, ast.BinOp) and type(n.op) in _BIN:
            self._check(n.left)
            self._check(n.right)
        elif isinstance(n, ast.UnaryOp) and type(n.op) in _UNARY:
            self._check(n.operand)
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and not n.keywords:
            if n.func.id not in FUNCTIONS:
                raise ValueError("formula: unknown function %s" % n.func.id)
            want = 2 if n.func.id in ("atan2", "min", "max") else 1
            if len(n.args) != want:
                raise ValueError("formula: %s needs %d argument(s)" % (n.func.id, want))
            for a in n.args:
                self._check(a)
        else:
            raise ValueError("formula: this construction is not allowed")

    def names(self):
        return list(self._names)

    def __call__(self, **values):
        def ev(n):
            if isinstance(n, ast.Constant):
                return float(n.value)
            if isinstance(n, ast.Name):
                return values[n.id] if n.id in values else CONSTANTS[n.id]
            if isinstance(n, ast.BinOp):
                return _BIN[type(n.op)](ev(n.left), ev(n.right))
            if isinstance(n, ast.UnaryOp):
                return _UNARY[type(n.op)](ev(n.operand))
            return FUNCTIONS[n.func.id](*[ev(a) for a in n.args])
        with np.errstate(all="ignore"):
            return ev(self.tree)


class PythonModel:
    """def f(x, a, b=2): ... as a model: names() are x and the parameters, defaults their start values.

    The code is run here, with all rights of the program. The last function of the text is the model;
    np and the names of numpy.* that formulas have (exp, sin, pi ...) are ready. The function gets x as an array;
    if it can only work with one number, it is called for each point. tick(), if set, is called before each call."""

    step = 1e-4     # relative step of the derivatives: results of solvers and integrals are not smooth to 1e-8

    def __init__(self, text):
        self.text = text
        self.tick = None
        self._pointwise = False
        try:
            tree = ast.parse(text, "<function>")
        except (SyntaxError, ValueError) as e:
            raise ValueError("line %s: %s" % (getattr(e, "lineno", None) or "?", getattr(e, "msg", e))) from None
        funcs = [n.name for n in tree.body if isinstance(n, ast.FunctionDef)]
        if not funcs:
            raise ValueError("no function: write def f(x, a, b): ...")
        self.name = funcs[-1]
        ns = {k: v for k, v in FUNCTIONS.items() if k not in ("min", "max")}     # Python has its own
        ns.update({**CONSTANTS, "np": np, "numpy": np, "math": math, "__name__": "fit_function"})
        try:
            exec(compile(tree, "<function>", "exec"), ns)
        except Exception as e:
            raise ValueError(self._where(e)) from None
        self.f = ns[self.name]
        args = next(n for n in reversed(tree.body) if isinstance(n, ast.FunctionDef) and n.name == self.name).args
        if args.vararg or args.kwarg or args.kwonlyargs or args.posonlyargs:
            raise ValueError("%s: only plain arguments, def %s(x, a, b)" % (self.name, self.name))
        names = [a.arg for a in args.args]
        if len(names) < 2 or names[0] != "x":
            raise ValueError("%s: the first argument is x, the others are the parameters" % self.name)
        self._names = names
        self.defaults = {}
        values = self.f.__defaults__ or ()
        for n, v in zip(names[len(names) - len(values):], values):
            try:
                self.defaults[n] = float(v)
            except (TypeError, ValueError):
                raise ValueError("%s: the start value of %s is not a number" % (self.name, n)) from None

    @staticmethod
    def _where(e):
        line, tb = None, e.__traceback__
        while tb is not None:
            if tb.tb_frame.f_code.co_filename == "<function>":
                line = tb.tb_lineno
            tb = tb.tb_next
        return "%s%s: %s" % ("line %d: " % line if line else "", type(e).__name__, e)

    def names(self):
        return list(self._names)

    def signature(self):
        return "%s(%s)" % (self.name, ", ".join(self._names))

    def _points(self, x, p):
        out = np.empty(x.size)
        for i, v in enumerate(x.ravel()):
            if self.tick is not None and i % 50 == 0:
                self.tick()
            out[i] = self.f(float(v), **p)
        return out.reshape(x.shape)

    def __call__(self, x, **p):
        if self.tick is not None:
            self.tick()
        x = np.asarray(x, float)
        p = {k: float(v) for k, v in p.items()}
        with np.errstate(all="ignore"):
            try:
                if self._pointwise:
                    return self._points(x, p)
                try:
                    y = np.asarray(self.f(x.copy(), **p), float)      # the function may change its x
                    if y.shape not in ((), x.shape):
                        raise TypeError("the function gives %s values for %s points" % (y.shape, x.shape))
                    return y
                except (TypeError, ValueError):       # if x > 0, math.exp(x), quad(..., 0, x)
                    try:
                        y = self._points(x, p)
                    except (TypeError, ValueError):
                        y = None
                    if y is None:
                        raise                         # the error of the call with the array says more
                    self._pointwise = True
                    return y
            except (Cancelled, KeyboardInterrupt):
                raise
            except Exception as e:
                raise ValueError(self._where(e)) from None


class Cancelled(Exception):
    """Raised by PythonModel.tick to stop a fit."""


# ---- error propagation -------------------------------------------------------------------------
def propagate(expr, values, errors, method="linear", samples=20000, seed=1):
    """(f, sigma_f) for independent errors. values/errors: {name: array or number}.
    linear: sqrt(sum (df/dv * sigma_v)^2) with central differences; mc: normal random samples."""
    names = expr.names()
    vals = {n: np.asarray(values[n], float) for n in names}
    errs = {n: np.abs(np.asarray(errors.get(n, 0.0), float)) for n in names}
    f = np.asarray(expr(**vals), float)
    shape = np.broadcast_shapes(f.shape, *[v.shape for v in vals.values()], *[e.shape for e in errs.values()])
    if method == "mc":
        rng = np.random.default_rng(seed)
        out = np.empty(int(np.prod(shape)) if shape else 1)
        flat_v = {n: np.broadcast_to(vals[n], shape).ravel() for n in names}
        flat_e = {n: np.broadcast_to(errs[n], shape).ravel() for n in names}
        for i in range(out.size):
            draw = {n: rng.normal(flat_v[n][i], flat_e[n][i], samples)
                    if np.isfinite(flat_e[n][i]) else np.full(samples, np.nan) for n in names}
            r = np.broadcast_to(np.asarray(expr(**draw), float), (samples,))
            out[i] = np.std(r, ddof=1) if np.isfinite(r).all() else np.nan
        return np.broadcast_to(f, shape).copy(), out.reshape(shape)
    var = np.zeros(shape)
    for n in names:
        # the step is small against both the value and its error, yet far above rounding
        h = np.maximum(np.abs(vals[n]) * 6e-6, 1e-3 * errs[n])
        h = np.where(h > 0, h, 6e-6)
        up, dn = dict(vals), dict(vals)
        up[n], dn[n] = vals[n] + h, vals[n] - h
        d = (expr(**up) - expr(**dn)) / (up[n] - dn[n])
        var = var + np.where(errs[n] == 0, 0.0, (d * errs[n]) ** 2)
    return np.broadcast_to(f, shape).copy(), np.sqrt(var)


# ---- least squares -------------------------------------------------------------------------------
class FitResult:
    """names, values, errors (nan for fixed ones), cov (of the free parameters), chi2, dof, r2 ...
    params(i): the parameters of data set i; band(i, x): (y, sigma of the curve)."""

    def params(self, i):
        return {p: self.full[self.index[i][p]] for p in self.pnames}

    def predict(self, i, x):
        return np.broadcast_to(np.asarray(self.model(x=np.asarray(x, float), **self.params(i)), float),
                               np.shape(x)).copy()

    def band(self, i, x):
        x = np.asarray(x, float)
        y = self.predict(i, x)
        J = np.zeros((x.size, len(self.free)))
        for k, j in enumerate(self.free):
            h = max(abs(self.full[j]) * getattr(self.model, "step", 1e-6), 1e-3 * self.errors[j] if np.isfinite(self.errors[j]) else 0, 1e-12)
            keep = self.full[j]
            self.full[j] = keep + h
            up = self.predict(i, x)
            self.full[j] = keep - h
            dn = self.predict(i, x)
            self.full[j] = keep
            J[:, k] = (up - dn) / (2 * h)
        s2 = np.einsum("ij,jk,ik->i", J, self.cov, J)
        return y, np.sqrt(np.maximum(s2, 0))

    def t_factor(self, level=0.95):
        from scipy import stats
        return float(stats.t.ppf(0.5 + level / 2, self.dof)) if self.dof > 0 else float("nan")


def fit_models(formula, data, params, scale_errors=None):
    """Fit y = formula(x; params) to several data sets at once. formula: text, Expression or PythonModel.

    data: [(x, y, err or None), ...]; params: [{"name", "value" (number or one per data set),
    "shared": bool, "fixed": bool, "min", "max"}, ...]. Parameters that are not shared get a value for
    each data set (named a_1, a_2 ...). With errors the residuals are weighted by 1/err.
    scale_errors: multiply the parameter errors by sqrt(chi2/dof); default: only without err columns."""
    from scipy.optimize import least_squares
    model = Expression(formula) if isinstance(formula, str) else formula
    step = getattr(model, "step", None)
    pnames = [p["name"] for p in params]
    missing = [n for n in model.names() if n != "x" and n not in pnames]
    if missing:
        raise ValueError("no parameter %s" % ", ".join(missing))
    sets = []
    weighted = [e is not None for _, _, e in data]
    if any(weighted) and not all(weighted):
        raise ValueError("either all data sets or none must have errors")
    for x, y, e in data:
        x, y = np.asarray(x, float), np.asarray(y, float)
        m = np.isfinite(x) & np.isfinite(y)
        if e is not None:
            e = np.asarray(e, float)
            m &= np.isfinite(e) & (e > 0)
        if not m.any():
            raise ValueError("a data set has no complete points")
        sets.append((x[m], y[m], e[m] if e is not None else np.ones(int(m.sum()))))
    names, full, lo, hi, fixed, index = [], [], [], [], [], [dict() for _ in sets]
    for p in params:
        shared = p.get("shared", False) or len(sets) == 1
        for i in range(1 if shared else len(sets)):
            v = p.get("value", 1.0)
            v = float(v[i] if isinstance(v, (list, tuple, np.ndarray)) else v)
            names.append(p["name"] if shared else "%s_%d" % (p["name"], i + 1))
            full.append(v)
            a, b = p.get("min"), p.get("max")
            lo.append(-np.inf if a is None else float(a))
            hi.append(np.inf if b is None else float(b))
            fixed.append(bool(p.get("fixed")))
            for k in (range(len(sets)) if shared else [i]):
                index[k][p["name"]] = len(full) - 1
    full, lo, hi = np.array(full), np.array(lo), np.array(hi)
    if np.any(lo >= hi):
        raise ValueError("a lower limit is not below the upper limit")
    free = [j for j in range(len(full)) if not fixed[j]]
    npts = sum(len(s[0]) for s in sets)
    if not free:
        raise ValueError("all parameters are fixed")
    if npts < len(free):
        raise ValueError("%d points are not enough for %d parameters" % (npts, len(free)))

    r = FitResult()
    r.model, r.pnames, r.index, r.names, r.free = model, pnames, index, names, free
    r.full = full.copy()

    def residuals(q):
        r.full[free] = q
        return np.concatenate([(r.predict(i, x) - y) / e for i, (x, y, e) in enumerate(sets)])

    start = np.clip(full[free], lo[free], hi[free])
    if not np.isfinite(residuals(start)).all():
        raise ValueError("the function has no finite value for the initial parameters")
    bounded = np.isfinite(lo[free]).any() or np.isfinite(hi[free]).any()
    sol = least_squares(residuals, start, bounds=(lo[free], hi[free]) if bounded else (-np.inf, np.inf),
                        method="trf" if bounded else "lm", x_scale="jac" if bounded else 1.0,
                        diff_step=step, xtol=1e-12, ftol=1e-12, gtol=1e-12, max_nfev=20000)
    r.full[free] = sol.x
    r.converged = bool(sol.success)
    r.message = sol.message
    r.chi2 = float(2 * sol.cost)
    r.dof = npts - len(free)
    r.weighted = all(weighted)
    # covariance from the SVD of the Jacobian (central differences: the one of the solver is too rough
    # to see that two parameters do the same); a direction without information gives infinite errors
    J = np.empty((npts, len(free)))
    for k, j in enumerate(free):
        h = max(abs(r.full[j]) * (step or 1e-5), 1e-8)
        q = r.full[free]
        up, dn = q.copy(), q.copy()
        up[k] += h
        dn[k] -= h
        J[:, k] = (residuals(up) - residuals(dn)) / (2 * h)
        r.full[free] = q
    norm = np.sqrt((J ** 2).sum(axis=0))
    r.singular = bool(not np.isfinite(J).all() or (norm == 0).any())
    if not r.singular:
        _, s, vt = np.linalg.svd(J / norm, full_matrices=False)
        r.singular = bool(s[-1] <= 1e-9 * s[0])
    r.cov = (np.full((len(free), len(free)), np.inf) if r.singular
             else (vt.T / s ** 2) @ vt / np.outer(norm, norm))
    r.scaled = (not r.weighted) if scale_errors is None else bool(scale_errors)
    if r.scaled and not r.singular:
        r.cov = r.cov * (r.chi2 / r.dof if r.dof > 0 else np.nan)
    r.errors = np.full(len(full), np.nan)
    r.errors[free] = np.sqrt(np.diag(r.cov))
    r.values = r.full.copy()
    ally = np.concatenate([(y - np.average(y, weights=1 / e ** 2)) / e for _, y, e in sets])
    r.r2 = 1 - r.chi2 / float(ally @ ally) if ally @ ally > 0 else float("nan")
    r.sets = sets
    r.residuals = [y - r.predict(i, x) for i, (x, y, _) in enumerate(sets)]
    return r


# ---- text output -----------------------------------------------------------------------------------
def format_error(value, error):
    """(value, error) as texts: the error with two digits, the value to the same decimal place."""
    if not (math.isfinite(value) and math.isfinite(error)) or error <= 0:
        return "%.6g" % value, ""
    digits = 1 - math.floor(math.log10(error))
    digits = 1 - math.floor(math.log10(round(error, digits)))   # 0.0999 -> 0.10
    if -4 <= digits <= 8:
        d = max(0, digits)
        return "%.*f" % (d, round(value, digits)), "%.*f" % (d, round(error, digits))
    e = math.floor(math.log10(max(abs(value), error)))
    d = max(0, digits + e)
    return "%.*fe%d" % (d, value / 10.0 ** e, e), "%.*fe%d" % (d, error / 10.0 ** e, e)


def latex_number(value, error):
    r"""\num{1.23 +- 0.04} for siunitx."""
    v, e = format_error(value, error)
    if not e:
        return r"\num{%s}" % v
    if "e" in v:
        (vm, ex), em = v.split("e"), e.split("e")[0]
        return r"\num{%s +- %s e%s}" % (vm, em, ex)
    return r"\num{%s +- %s}" % (v, e)


def latex_escape(s):
    return re.sub(r"([_%&#$])", r"\\\1", str(s))


def latex_table(result, caption=""):
    rows = [r"  %s & %s \\" % (latex_escape(n), latex_number(v, e))
            for n, v, e in zip(result.names, result.values, result.errors)]
    stat = r"\chi^2/\mathrm{dof} = %.4g/%d" % (result.chi2, result.dof)
    return "\n".join([r"% \usepackage{booktabs,siunitx}", r"\begin{table}", r"  \centering",
                      r"  \caption{%s ($%s$, $R^2 = %.5f$)}" % (latex_escape(caption), stat, result.r2),
                      r"  \begin{tabular}{ll}", r"  \toprule",
                      r"  Parameter & Value \\", r"  \midrule"] + rows +
                     [r"  \bottomrule", r"  \end{tabular}", r"\end{table}", ""])


# ---- units -------------------------------------------------------------------------------------------
_BASE = "kg m s A K mol cd".split()
_UNITS = {"m": "m", "g": "kg", "kg": "kg", "s": "s", "A": "A", "K": "K", "mol": "mol", "cd": "cd",
          "Hz": "s^-1", "N": "kg m s^-2", "Pa": "kg m^-1 s^-2", "J": "kg m^2 s^-2", "W": "kg m^2 s^-3",
          "C": "A s", "V": "kg m^2 s^-3 A^-1", "F": "kg^-1 m^-2 s^4 A^2", "Ohm": "kg m^2 s^-3 A^-2",
          "S": "kg^-1 m^-2 s^3 A^2", "Wb": "kg m^2 s^-2 A^-1", "T": "kg s^-2 A^-1", "H": "kg m^2 s^-2 A^-2",
          "eV": "kg m^2 s^-2", "min": "s", "h": "s", "l": "m^3", "L": "m^3", "bar": "kg m^-1 s^-2",
          "rad": "", "deg": "", "%": "", "1": ""}
_PREFIX = {"Y": 1e24, "Z": 1e21, "E": 1e18, "P": 1e15, "T": 1e12, "G": 1e9, "M": 1e6, "k": 1e3, "h": 1e2,
           "d": 1e-1, "c": 1e-2, "m": 1e-3, "u": 1e-6, "µ": 1e-6, "μ": 1e-6, "n": 1e-9, "p": 1e-12,
           "f": 1e-15, "a": 1e-18, "z": 1e-21, "y": 1e-24}
# symbols of _UNITS that are not 1 in the base units
_FACTOR = {"g": 1e-3, "eV": 1.602176634e-19, "min": 60.0, "h": 3600.0, "l": 1e-3, "L": 1e-3, "bar": 1e5,
           "deg": math.pi / 180, "%": 1e-2}


class Unit:
    """A unit such as "m/s^2" or "mV": its dimension, its factor to the base units and the symbols it
    was written with. The values are never converted, so str() keeps the written symbols when the
    factor is not 1: U [V] / I [mA] is "V mA^-1", not ohms."""

    def __init__(self, powers=None, scale=1.0, symbols=None):
        self.p = {k: Fraction(v) for k, v in (powers or {}).items() if v}
        self.scale = scale
        self.symbols = {k: v for k, v in (symbols or {}).items() if v}

    @classmethod
    def parse(cls, text):
        t = text.strip().replace("·", "*").replace("²", "^2").replace("³", "^3").replace("Ω", "Ohm")
        t = re.sub(r"\s*([*/^])\s*", r"\1", t)
        u, sign = cls(), 1
        for tok in re.findall(r"[*/ ]|[^*/ ]+", t):
            if tok in "* ":
                sign = 1
            elif tok == "/":
                sign = -1
            else:
                m = re.fullmatch(r"([A-Za-zµμ%]+|1)\^?\(?([+-]?\d+(?:/\d+)?)?\)?", tok)
                if not m:
                    raise ValueError("unit %r is not understood" % tok)
                u = u * cls._symbol(m[1]) ** (Fraction(m[2] or 1) * sign)
        return u

    @classmethod
    def _symbol(cls, s):
        base, factor = s, 1.0
        if base not in _UNITS:
            if s[0] in _PREFIX and s[1:] in _UNITS and s[1:] not in ("kg", "%", "1", ""):
                base, factor = s[1:], _PREFIX[s[0]]
            else:
                raise ValueError("unit %r is not known" % s)
        factor *= _FACTOR.get(base, 1.0)
        if base == "g" or base in _BASE:
            powers = {_UNITS.get(base, base): 1}
        else:
            powers = cls.parse(_UNITS[base]).p if _UNITS[base] else {}
        return cls(powers, factor, {s: 1} if s != "1" else {})

    def __mul__(self, o):
        return Unit({k: self.p.get(k, 0) + o.p.get(k, 0) for k in {*self.p, *o.p}}, self.scale * o.scale,
                    {k: self.symbols.get(k, 0) + o.symbols.get(k, 0) for k in {**self.symbols, **o.symbols}})

    def __truediv__(self, o):
        return self * o ** -1

    def __pow__(self, n):
        n = Fraction(n)
        return Unit({k: v * n for k, v in self.p.items()}, self.scale ** float(n),
                    {k: v * n for k, v in self.symbols.items()})

    def __eq__(self, o):
        return self.p == o.p and math.isclose(self.scale, o.scale, rel_tol=1e-9)

    def __str__(self):
        powers = self.p if math.isclose(self.scale, 1.0, rel_tol=1e-9) else self.symbols
        order = _BASE if powers is self.p else list(powers)
        return " ".join(k if powers[k] == 1 else "%s^%s" % (k, powers[k]) for k in order if k in powers) or "1"


def unit_from_comment(comment):
    """The unit in square brackets of a column comment: "voltage [mV]" -> "mV"; None if there is none."""
    m = re.search(r"\[([^\]]*)\]", comment or "")
    return m[1].strip() if m else None


def formula_unit(expr, units):
    """Unit of a formula from {name: Unit}; ValueError explains what does not agree."""
    one = Unit()

    def number(n):
        try:
            return Fraction(str(Expression(ast.unparse(n))())).limit_denominator(1000)
        except (KeyError, ValueError):
            raise ValueError("a power with a unit needs a number as the exponent") from None

    def ev(n):
        if isinstance(n, ast.Constant):
            return one
        if isinstance(n, ast.Name):
            return units.get(n.id, one)
        if isinstance(n, ast.UnaryOp):
            return ev(n.operand)
        if isinstance(n, ast.BinOp):
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Mult):
                return a * b
            if isinstance(n.op, ast.Div):
                return a / b
            if isinstance(n.op, ast.Pow):
                if b != one:
                    raise ValueError("an exponent has the unit %s" % b)
                return one if a == one else a ** number(n.right)
            if a != b:
                raise ValueError("%s: units %s and %s cannot be added" % (ast.unparse(n), a, b))
            return a
        args = [ev(a) for a in n.args]
        if n.func.id == "sqrt":
            return args[0] ** Fraction(1, 2)
        if n.func.id == "abs":
            return args[0]
        if n.func.id in ("min", "max", "atan2"):
            if args[0] != args[1]:
                raise ValueError("%s: different units %s and %s" % (n.func.id, args[0], args[1]))
            return one if n.func.id == "atan2" else args[0]
        if args[0] != one:
            raise ValueError("%s of a value with the unit %s" % (n.func.id, args[0]))
        return one
    return ev(expr.tree)


# ---- peaks ---------------------------------------------------------------------------------------------
def peak_shape(kind, x, height, center, fwhm, eta=0.5):
    g = np.exp(-4 * math.log(2) * ((x - center) / fwhm) ** 2)
    lor = 1 / (1 + 4 * ((x - center) / fwhm) ** 2)
    if kind == "gauss":
        return height * g
    if kind == "lorentz":
        return height * lor
    return height * (eta * lor + (1 - eta) * g)      # pseudo-Voigt


def peak_area(kind, height, fwhm, eta=0.5):
    g = height * fwhm * math.sqrt(math.pi / (4 * math.log(2)))
    lor = height * fwhm * math.pi / 2
    return g if kind == "gauss" else lor if kind == "lorentz" else eta * lor + (1 - eta) * g


def guess_peak(x, y, center):
    """(height, center, fwhm) at the data near 'center' (x sorted)."""
    i = int(np.argmin(np.abs(x - center)))
    base = float(np.percentile(y, 10))
    h = float(y[i] - base) or float(np.ptp(y)) or 1.0
    j = k = i
    while j > 0 and (y[j] - base) / h > 0.5:
        j -= 1
    while k < len(x) - 1 and (y[k] - base) / h > 0.5:
        k += 1
    w = float(x[k] - x[j]) or float(np.ptp(x)) / 50
    return h, float(x[i]), min(w, float(np.ptp(x)) / 2)


def find_peaks(x, y, prominence=0.1, max_peaks=12):
    """Peaks of sorted data: [(height, center, fwhm)]; prominence is a part of the data range."""
    from scipy import signal
    n = max(3, len(y) // 200 * 2 + 1)
    smooth = np.convolve(np.pad(y, n // 2, mode="edge"), np.ones(n) / n, mode="valid")
    idx, prop = signal.find_peaks(smooth, prominence=prominence * float(np.ptp(smooth)) or None)
    order = np.argsort(prop["prominences"])[::-1][:max_peaks] if len(idx) else []
    return [guess_peak(x, smooth, x[idx[i]]) for i in sorted(order, key=lambda i: x[idx[i]])]


def fit_peaks(x, y, peaks, kind="gauss", baseline=1, err=None):
    """Fit a sum of peaks and a polynomial baseline (degree -1 = none, 0, 1, 2) in one go.
    Returns a FitResult with names h_1 c_1 w_1 [eta_1] ... b0 b1 b2; .component(i, x), .baseline(x)."""
    if not peaks:
        raise ValueError("no peaks")
    xm = float(np.mean(x))
    names, start, lo, hi = [], [], [], []
    span = float(np.ptp(x))
    for i, (h, c, w) in enumerate(peaks, 1):
        names += ["h_%d" % i, "c_%d" % i, "w_%d" % i]
        start += [h, c, w]
        lo += [-np.inf, x.min() - span * 0.1, span * 1e-6]
        hi += [np.inf, x.max() + span * 0.1, span * 5]
        if kind == "voigt":
            names.append("eta_%d" % i)
            start.append(0.5)
            lo.append(0.0)
            hi.append(1.0)
    step = 4 if kind == "voigt" else 3
    nb = baseline + 1
    names += ["b%d" % k for k in range(nb)]
    start += [float(np.percentile(y, 10))] * min(nb, 1) + [0.0] * max(0, nb - 1)
    lo += [-np.inf] * nb
    hi += [np.inf] * nb

    class Sum:
        """the model as a callable with the interface of Expression"""
        def names(self):
            return names

        def __call__(self, x, **p):
            out = np.zeros(np.shape(x))
            for i in range(1, len(peaks) + 1):
                out = out + peak_shape(kind, x, p["h_%d" % i], p["c_%d" % i], p["w_%d" % i], p.get("eta_%d" % i, 0.5))
            for k in range(nb):
                out = out + p["b%d" % k] * (x - xm) ** k
            return out

    class PeakExpression(Expression):
        def __init__(self):
            self._f = Sum()

        def names(self):
            return names

        def __call__(self, **p):
            return self._f(**p)

    r = fit_models(PeakExpression(), [(x, y, err)],
                   [{"name": n, "value": min(max(s, a), b), "min": a, "max": b}
                    for n, s, a, b in zip(names, start, lo, hi)])
    r.kind, r.n_peaks, r.step, r.x_mean = kind, len(peaks), step, xm

    def component(i, xx):
        q = r.values[i * step:(i + 1) * step]
        return peak_shape(kind, xx, *q)

    def base(xx):
        return sum(r.values[len(peaks) * step + k] * (xx - xm) ** k for k in range(nb)) + 0 * xx

    def area(i):
        """(area, error) of peak i with the correlation of its parameters"""
        q = np.array(r.values[i * step:(i + 1) * step])
        f = lambda v: peak_area(kind, v[0], v[2], v[3] if step == 4 else 0.5)
        g = np.zeros(step)
        for k in range(step):
            d = np.zeros(step)
            d[k] = max(abs(q[k]) * 1e-6, 1e-12)
            g[k] = (f(q + d) - f(q - d)) / (2 * d[k])
        c = r.cov[i * step:(i + 1) * step, i * step:(i + 1) * step]
        return f(q), math.sqrt(max(0.0, g @ c @ g)) if np.isfinite(c).all() else float("nan")
    r.component, r.baseline, r.area = component, base, area
    return r


# ---- text files (batch) -----------------------------------------------------------------------------------
def read_columns(path):
    """Numbers of a text file as a 2-D array; the separator and the decimal sign are guessed."""
    with open(path, encoding="utf-8", errors="replace") as f:
        lines = [ln.rstrip("\r\n") for ln in f]
    best = []
    for sep, comma in (("\t", False), ("\t", True), (";", False), (";", True), (",", False), (None, False), (None, True)):
        runs, cur = [], []
        for ln in lines + [""]:
            try:
                parts = [p.strip() for p in ln.split(sep)]
                row = [float(p.replace(",", ".") if comma else p) if p else np.nan for p in parts]
                ok = bool(ln.strip()) and np.isfinite(row).any()
            except ValueError:
                ok = False
            if ok and (not cur or len(row) == len(cur[0])):
                cur.append(row)
            elif ln.strip() or cur:
                runs.append(cur)
                cur = [row] if ok else []
        rows = max(runs + [cur], key=len)
        if rows and (not best or len(rows) * min(len(rows[0]), 2) > len(best) * min(len(best[0]), 2)):
            best = rows
    if not best:
        raise ValueError("no numbers in the file")
    return np.array(best, float)
