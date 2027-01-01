"""Typed Symbolic Expression AST, Simplifier, Template Locker, LaTeX & RPN Compiler.

Zero external dependencies beyond Python stdlib and NumPy.
Supports:
- Multi-variable inputs (x0, x1, ...; default variable name 'z' for cosmology or 'x')
- Optimizable parameters (c0, c1, ...) and fixed integer/rational literals
- Template / sub-expression locking (e.g. 'c0*(1+z)^3 + [SLOT]')
- Dimensional consistency checking via `dimensions.py`
- Compilation to flat RPN bytecode for `scidavis_symreg.dll`
- Clean LaTeX and executable Python / SciDAVis formula formatting
"""

from __future__ import annotations

from dataclasses import dataclass
import math
import re
from typing import Dict, List, Optional, Sequence, Tuple
import numpy as np

from .dimensions import DIMENSIONLESS, DimVector, infer_op_dimension


# Must match enum SrOpcode in symreg/scidavis_symreg.h
OP_VAR   = 0
OP_PARAM = 1
OP_LIT   = 2
OP_ADD   = 10
OP_SUB   = 11
OP_MUL   = 12
OP_DIV   = 13
OP_POW   = 14
OP_NEG   = 20
OP_SQRT  = 21
OP_EXP   = 22
OP_LOG   = 23
OP_SIN   = 24
OP_COS   = 25
OP_TANH  = 26
OP_ABS   = 27
OP_SQ    = 28
OP_CUBE  = 29
OP_INV   = 30

BINARY_OPS = {
    "add": (OP_ADD, "+", 1),
    "sub": (OP_SUB, "-", 1),
    "mul": (OP_MUL, "*", 2),
    "div": (OP_DIV, "/", 2),
    "pow": (OP_POW, "^", 3),
}

UNARY_OPS = {
    "neg":  OP_NEG,
    "sqrt": OP_SQRT,
    "exp":  OP_EXP,
    "log":  OP_LOG,
    "sin":  OP_SIN,
    "cos":  OP_COS,
    "tanh": OP_TANH,
    "abs":  OP_ABS,
    "sq":   OP_SQ,
    "cube": OP_CUBE,
    "inv":  OP_INV,
}

# Structural complexity weights (information-theoretic / MDL cost per node)
OP_COST = {
    "var": 1, "param": 1, "lit": 1, "slot": 1,
    "add": 1, "sub": 1, "mul": 1, "div": 1, "neg": 1,
    "sq": 1, "cube": 2, "inv": 1, "sqrt": 2, "pow": 2,
    "exp": 2, "log": 2, "sin": 2, "cos": 2, "tanh": 2, "abs": 2,
}


@dataclass(frozen=True)
class ExprNode:
    """Immutable expression AST node."""
    kind: str  # 'var', 'param', 'lit', 'unary', 'binary', 'slot'
    op: str = ""
    val: float = 0.0
    index: int = 0
    left: Optional["ExprNode"] = None
    right: Optional["ExprNode"] = None

    def size(self) -> int:
        if self.kind in ("var", "param", "lit", "slot"):
            return 1
        if self.kind == "unary":
            return 1 + self.left.size()
        return 1 + self.left.size() + self.right.size()

    def complexity(self) -> int:
        if self.kind in ("var", "param", "lit", "slot"):
            return OP_COST[self.kind]
        if self.kind == "unary":
            return OP_COST.get(self.op, 2) + self.left.complexity()
        return OP_COST.get(self.op, 1) + self.left.complexity() + self.right.complexity()

    def depth(self) -> int:
        if self.kind in ("var", "param", "lit", "slot"):
            return 1
        if self.kind == "unary":
            return 1 + self.left.depth()
        return 1 + max(self.left.depth(), self.right.depth())

    def uses_var(self) -> bool:
        if self.kind == "var":
            return True
        if self.kind == "unary":
            return self.left.uses_var()
        if self.kind == "binary":
            return self.left.uses_var() or self.right.uses_var()
        return False

    def count_params(self) -> int:
        if self.kind == "param":
            return 1
        if self.kind == "unary":
            return self.left.count_params()
        if self.kind == "binary":
            return self.left.count_params() + self.right.count_params()
        return 0

    def has_slot(self) -> bool:
        if self.kind == "slot":
            return True
        if self.kind == "unary":
            return self.left.has_slot()
        if self.kind == "binary":
            return self.left.has_slot() or self.right.has_slot()
        return False

    def fill_slot(self, subtree: "ExprNode") -> "ExprNode":
        if self.kind == "slot":
            return subtree
        if self.kind == "unary":
            return ExprNode("unary", op=self.op, left=self.left.fill_slot(subtree))
        if self.kind == "binary":
            return ExprNode(
                "binary", op=self.op,
                left=self.left.fill_slot(subtree),
                right=self.right.fill_slot(subtree),
            )
        return self

    def all_subtrees(self) -> List[Tuple[Tuple[int, ...], "ExprNode"]]:
        """Return list of (path, node) where path is tuple of 0 (left) / 1 (right)."""
        res: List[Tuple[Tuple[int, ...], ExprNode]] = [((), self)]
        if self.kind == "unary":
            for p, n in self.left.all_subtrees():
                res.append(((0,) + p, n))
        elif self.kind == "binary":
            for p, n in self.left.all_subtrees():
                res.append(((0,) + p, n))
            for p, n in self.right.all_subtrees():
                res.append(((1,) + p, n))
        return res

    def replace_at(self, path: Tuple[int, ...], replacement: "ExprNode") -> "ExprNode":
        if not path:
            return replacement
        head, tail = path[0], path[1:]
        if self.kind == "unary":
            return ExprNode("unary", op=self.op, left=self.left.replace_at(tail, replacement))
        if self.kind == "binary":
            if head == 0:
                return ExprNode("binary", op=self.op, left=self.left.replace_at(tail, replacement), right=self.right)
            return ExprNode("binary", op=self.op, left=self.left, right=self.right.replace_at(tail, replacement))
        return self

    def check_dimensions(
        self,
        var_dims: Sequence[DimVector],
        target_dim: Optional[DimVector] = None,
        allow_dimful_params: bool = True,
    ) -> Tuple[bool, Optional[DimVector]]:
        """Check whether the expression is dimensionally consistent.

        Returns (is_valid, inferred_dimension).
        """
        if self.kind == "var":
            d = var_dims[self.index] if self.index < len(var_dims) else DIMENSIONLESS
            if target_dim is not None and d != target_dim:
                return False, None
            return True, d
        if self.kind == "lit":
            if target_dim is not None and DIMENSIONLESS != target_dim:
                return False, None
            return True, DIMENSIONLESS
        if self.kind == "param":
            d = None if allow_dimful_params else DIMENSIONLESS
            if target_dim is not None and d is not None and d != target_dim:
                return False, None
            return True, d
        if self.kind == "slot":
            return True, None
        if self.kind == "unary":
            ok, dl = self.left.check_dimensions(var_dims, None, allow_dimful_params)
            if not ok:
                return False, None
            ok_op, d_out = infer_op_dimension(self.op, dl)
            if not ok_op:
                return False, None
            if target_dim is not None and d_out is not None and d_out != target_dim:
                return False, None
            return True, d_out
        if self.kind == "binary":
            ok1, dl = self.left.check_dimensions(var_dims, None, allow_dimful_params)
            if not ok1:
                return False, None
            ok2, dr = self.right.check_dimensions(var_dims, None, allow_dimful_params)
            if not ok2:
                return False, None
            rlit = self.right.val if self.right.kind == "lit" else None
            ok_op, d_out = infer_op_dimension(self.op, dl, dr, right_literal=rlit)
            if not ok_op:
                return False, None
            if target_dim is not None and d_out is not None and d_out != target_dim:
                return False, None
            return True, d_out
        return True, None


# Constructors
def Var(index: int = 0) -> ExprNode:
    return ExprNode("var", index=index)


def Param(index: int = 0) -> ExprNode:
    return ExprNode("param", index=index)


def Lit(val: float) -> ExprNode:
    return ExprNode("lit", val=float(val))


def Slot() -> ExprNode:
    return ExprNode("slot")


def Unary(op: str, child: ExprNode) -> ExprNode:
    return ExprNode("unary", op=op, left=child)


def Binary(op: str, left: ExprNode, right: ExprNode) -> ExprNode:
    return ExprNode("binary", op=op, left=left, right=right)


def reindex_params(node: ExprNode) -> Tuple[ExprNode, int]:
    """Assign sequential parameter indices 0..k-1 left-to-right."""
    counter = [0]

    def walk(n: ExprNode) -> ExprNode:
        if n.kind == "param":
            idx = counter[0]
            counter[0] += 1
            return Param(idx)
        if n.kind == "unary":
            return Unary(n.op, walk(n.left))
        if n.kind == "binary":
            return Binary(n.op, walk(n.left), walk(n.right))
        return n

    return walk(node), counter[0]


def _is_basis_unit(n: ExprNode) -> bool:
    """The building block (1 + x0), a declared vocabulary item in cosmology mode."""
    if n.kind != "binary" or n.op != "add":
        return False
    a, b = n.left, n.right
    if a.kind == "var":
        a, b = b, a
    return a.kind == "lit" and a.val == 1.0 and b.kind == "var" and b.index == 0


def promote_literals(
    node: ExprNode,
    params: Sequence[float],
    keep_basis_unit: bool = False,
) -> Tuple[ExprNode, List[float], int]:
    """Turn every numeric literal into a free parameter that starts at the literal's value.

    Returns (promoted tree, its parameter values, number of promoted literals). With
    `keep_basis_unit` the 1 of the building block (1 + x0) stays a literal.
    """
    values: List[float] = []
    n_lits = [0]

    def walk(n: ExprNode) -> ExprNode:
        if n.kind == "param":
            values.append(float(params[n.index]))
            return Param(len(values) - 1)
        if n.kind == "lit":
            values.append(float(n.val))
            n_lits[0] += 1
            return Param(len(values) - 1)
        if keep_basis_unit and _is_basis_unit(n):
            return n
        if n.kind == "unary":
            return Unary(n.op, walk(n.left))
        if n.kind == "binary":
            left = walk(n.left)
            return Binary(n.op, left, walk(n.right))
        return n

    tree = walk(node)
    return tree, values, n_lits[0]


def _clean_literal(v: float) -> Optional[ExprNode]:
    """Allow literal folding only for clean integers/halves to prevent BIC constant-cheating."""
    if not math.isfinite(v) or abs(v) > 6.0:
        return None
    if abs(v - round(v)) < 1e-9:
        return Lit(float(int(round(v))))
    if abs(v * 2.0 - round(v * 2.0)) < 1e-9:
        return Lit(round(v * 2.0) / 2.0)
    return None


def simplify(node: ExprNode) -> ExprNode:
    """Algebraic simplification & canonicalization to collapse redundant trees."""
    if node.kind in ("var", "param", "lit", "slot"):
        return node

    if node.kind == "unary":
        c = simplify(node.left)
        op = node.op
        # Fold unary ops on pure constants or params without creating hidden float constants
        if c.kind == "lit":
            val = None
            try:
                if op == "neg": val = -c.val
                elif op == "sq": val = c.val * c.val
                elif op == "cube": val = c.val ** 3
                elif op == "abs": val = abs(c.val)
                elif op == "sqrt" and c.val >= 0: val = math.sqrt(c.val)
                elif op == "exp" and abs(c.val) < 50: val = math.exp(c.val)
                elif op == "log" and c.val > 0: val = math.log(c.val)
                elif op == "sin": val = math.sin(c.val)
                elif op == "cos": val = math.cos(c.val)
                elif op == "tanh": val = math.tanh(c.val)
                elif op == "inv" and abs(c.val) > 1e-12: val = 1.0 / c.val
            except Exception:
                val = None
            if val is not None:
                clean = _clean_literal(val)
                return clean if clean is not None else Param(0)
        if c.kind == "param":
            # Any unary function of a free parameter is just a reparameterized free parameter!
            if op in ("neg", "exp", "log", "inv", "sq", "cube", "sqrt", "sin", "cos", "tanh", "abs"):
                return Param(0)
        # Double-negation / inverse cancellations
        if op == "neg" and c.kind == "unary" and c.op == "neg":
            return c.left
        if op == "inv" and c.kind == "unary" and c.op == "inv":
            return c.left
        if op == "log" and c.kind == "unary" and c.op == "exp":
            return c.left
        if op == "exp" and c.kind == "unary" and c.op == "log":
            return c.left
        if op == "sq" and c.kind == "unary" and c.op == "sqrt":
            return c.left
        if op == "abs" and c.kind == "unary" and c.op in ("abs", "sq", "exp", "sqrt"):
            return c
        if op == "sq" and c.kind == "unary" and c.op == "neg":
            return Unary("sq", c.left)
        return Unary(op, c)

    if node.kind == "binary":
        l = simplify(node.left)
        r = simplify(node.right)
        op = node.op

        # Both literals -> fold only if result is a clean small integer/half, else Param(0)
        if l.kind == "lit" and r.kind == "lit":
            val = None
            try:
                if op == "add": val = l.val + r.val
                elif op == "sub": val = l.val - r.val
                elif op == "mul": val = l.val * r.val
                elif op == "div" and abs(r.val) > 1e-12: val = l.val / r.val
                elif op == "pow" and (l.val >= 0 or abs(r.val - round(r.val)) < 1e-9) and abs(r.val) < 20:
                    val = l.val ** r.val
            except Exception:
                val = None
            if val is not None:
                clean = _clean_literal(val)
                return clean if clean is not None else Param(0)

        # Pure constant sub-expressions containing only params & lits -> single Param
        if l.kind in ("param", "lit") and r.kind in ("param", "lit") and (l.kind == "param" or r.kind == "param"):
            return Param(0)

        # Identities with literals
        if op == "add":
            if l.kind == "lit" and l.val == 0.0: return r
            if r.kind == "lit" and r.val == 0.0: return l
            if l == r and not l.has_slot():
                return Binary("mul", Lit(2.0), l)
            # Canonical ordering for commutative add
            if canonical_key(l) > canonical_key(r):
                l, r = r, l
            return Binary("add", l, r)

        if op == "sub":
            if r.kind == "lit" and r.val == 0.0: return l
            if l.kind == "lit" and l.val == 0.0: return Unary("neg", r)
            if l == r and not l.has_slot() and l.count_params() == 0:
                return Lit(0.0)
            return Binary("sub", l, r)

        if op == "mul":
            if (l.kind == "lit" and l.val == 0.0) or (r.kind == "lit" and r.val == 0.0):
                return Lit(0.0)
            if l.kind == "lit" and l.val == 1.0: return r
            if r.kind == "lit" and r.val == 1.0: return l
            if l.kind == "lit" and l.val == -1.0: return Unary("neg", r)
            if r.kind == "lit" and r.val == -1.0: return Unary("neg", l)
            if l == r and not l.has_slot() and l.count_params() == 0:
                return Unary("sq", l)
            # Collapse param * (param * expr) -> param * expr
            if l.kind == "param" and r.kind == "binary" and r.op == "mul":
                if r.left.kind in ("param", "lit"):
                    return Binary("mul", Param(0), r.right)
                if r.right.kind in ("param", "lit"):
                    return Binary("mul", Param(0), r.left)
            if r.kind == "param" and l.kind == "binary" and l.op == "mul":
                if l.left.kind in ("param", "lit"):
                    return Binary("mul", Param(0), l.right)
                if l.right.kind in ("param", "lit"):
                    return Binary("mul", Param(0), l.left)
            if canonical_key(l) > canonical_key(r):
                l, r = r, l
            return Binary("mul", l, r)

        if op == "div":
            if l.kind == "lit" and l.val == 0.0: return Lit(0.0)
            if r.kind == "lit" and r.val == 1.0: return l
            if l.kind == "lit" and l.val == 1.0: return Unary("inv", r)
            if l == r and not l.has_slot() and l.count_params() == 0:
                return Lit(1.0)
            return Binary("div", l, r)

        if op == "pow":
            if r.kind == "lit":
                if r.val == 0.0: return Lit(1.0)
                if r.val == 1.0: return l
                if r.val == 2.0: return Unary("sq", l)
                if r.val == 3.0: return Unary("cube", l)
                if r.val == 0.5: return Unary("sqrt", l)
                if r.val == -1.0: return Unary("inv", l)
            if l.kind == "lit" and l.val == 1.0:
                return Lit(1.0)
            return Binary("pow", l, r)

    return node


def canonical_key(node: ExprNode) -> str:
    """Canonical structural signature (ignoring parameter numbering) for deduplication."""
    if node.kind == "var":
        return f"v{node.index}"
    if node.kind == "param":
        return "c"
    if node.kind == "lit":
        if abs(node.val - round(node.val)) < 1e-9:
            return f"#{int(round(node.val))}"
        return f"#{node.val:.4g}"
    if node.kind == "slot":
        return "[SLOT]"
    if node.kind == "unary":
        return f"{node.op}({canonical_key(node.left)})"
    return f"{node.op}({canonical_key(node.left)},{canonical_key(node.right)})"


@dataclass
class CompiledRPN:
    ops: np.ndarray     # int32
    args: np.ndarray    # int32
    lits: np.ndarray    # float64
    n_params: int
    n_vars: int


def compile_rpn(node: ExprNode, n_vars: int = 1) -> Tuple[CompiledRPN, ExprNode]:
    """Compile an expression AST into flat RPN bytecode arrays for the C++/GSL VM."""
    indexed, n_params = reindex_params(node)
    ops: List[int] = []
    args: List[int] = []
    lits: List[float] = []

    def emit(n: ExprNode):
        if n.kind == "var":
            ops.append(OP_VAR)
            args.append(n.index)
            lits.append(0.0)
        elif n.kind == "param":
            ops.append(OP_PARAM)
            args.append(n.index)
            lits.append(0.0)
        elif n.kind == "lit":
            ops.append(OP_LIT)
            args.append(0)
            lits.append(float(n.val))
        elif n.kind == "unary":
            emit(n.left)
            ops.append(UNARY_OPS[n.op])
            args.append(0)
            lits.append(0.0)
        elif n.kind == "binary":
            emit(n.left)
            emit(n.right)
            ops.append(BINARY_OPS[n.op][0])
            args.append(0)
            lits.append(0.0)
        else:
            raise ValueError(f"Cannot compile unfilled node kind: {n.kind}")

    emit(indexed)
    prog = CompiledRPN(
        ops=np.asarray(ops, dtype=np.int32),
        args=np.asarray(args, dtype=np.int32),
        lits=np.asarray(lits, dtype=np.float64),
        n_params=n_params,
        n_vars=max(1, n_vars),
    )
    return prog, indexed


def eval_expr_numpy(
    node: ExprNode,
    X: np.ndarray,
    params: Optional[Sequence[float]] = None,
) -> np.ndarray:
    """Pure-NumPy vectorized evaluator (used as fallback & benchmark baseline)."""
    if X.ndim == 1:
        X2 = X[np.newaxis, :]
    else:
        X2 = X
    n_pts = X2.shape[1]
    p = params if params is not None else ()

    with np.errstate(all="ignore"):
        def ev(n: ExprNode) -> np.ndarray:
            if n.kind == "var":
                return X2[n.index]
            if n.kind == "param":
                return np.full(n_pts, float(p[n.index]), dtype=np.float64)
            if n.kind == "lit":
                return np.full(n_pts, float(n.val), dtype=np.float64)
            if n.kind == "unary":
                a = ev(n.left)
                op = n.op
                if op == "neg": return -a
                if op == "sq": return a * a
                if op == "cube": return a * a * a
                if op == "abs": return np.abs(a)
                if op == "inv": return np.where(np.abs(a) > 1e-15, 1.0 / a, np.nan)
                if op == "sqrt": return np.where(a >= 0.0, np.sqrt(np.maximum(a, 0.0)), np.nan)
                if op == "exp": return np.where(np.abs(a) < 120.0, np.exp(np.clip(a, -120.0, 120.0)), np.nan)
                if op == "log": return np.where(a > 1e-15, np.log(np.maximum(a, 1e-15)), np.nan)
                if op == "sin": return np.sin(a)
                if op == "cos": return np.cos(a)
                if op == "tanh": return np.tanh(a)
                raise ValueError(op)
            if n.kind == "binary":
                a = ev(n.left)
                b = ev(n.right)
                op = n.op
                if op == "add": return a + b
                if op == "sub": return a - b
                if op == "mul": return a * b
                if op == "div": return np.where(np.abs(b) > 1e-15, a / b, np.nan)
                if op == "pow":
                    safe_b = np.clip(b, -50.0, 50.0)
                    neg_a = a < 0.0
                    is_int = np.abs(safe_b - np.round(safe_b)) < 1e-9
                    bad = (neg_a & ~is_int) | ((a == 0.0) & (safe_b <= 0.0)) | (np.abs(b) > 50.0)
                    base = np.where(bad, 1.0, a)
                    res = np.power(base, np.where(neg_a & is_int, np.round(safe_b), safe_b))
                    return np.where(bad, np.nan, res)
            raise ValueError(n.kind)

        return ev(node)


def _fmt_num(v: float) -> str:
    if abs(v - round(v)) < 1e-9 and abs(v) < 1e6:
        return str(int(round(v)))
    return f"{v:.4g}"


def format_expr(
    node: ExprNode,
    var_names: Sequence[str] = ("z",),
    params: Optional[Sequence[float]] = None,
    style: str = "math",  # 'math', 'python', 'latex'
) -> str:
    """Format an expression tree as human-readable math, executable Python, or LaTeX."""
    indexed, _ = reindex_params(node)

    def fmt(n: ExprNode, parent_prec: int = 0) -> str:
        if n.kind == "var":
            return var_names[n.index] if n.index < len(var_names) else f"x{n.index}"
        if n.kind == "slot":
            return r"\square" if style == "latex" else "[SLOT]"
        if n.kind == "lit":
            return _fmt_num(n.val)
        if n.kind == "param":
            if params is not None and n.index < len(params):
                return _fmt_num(float(params[n.index]))
            return f"c_{{{n.index}}}" if style == "latex" else f"c{n.index}"

        if n.kind == "unary":
            op = n.op
            if op == "neg":
                inner = fmt(n.left, 2)
                s = f"-{inner}"
                return f"({s})" if parent_prec > 1 else s
            if op == "sq":
                inner = fmt(n.left, 4)
                if style == "python":
                    return f"({inner})**2"
                if style == "latex":
                    return f"({inner})^{{2}}" if n.left.kind in ("binary", "unary") else f"{inner}^{{2}}"
                return f"({inner})^2" if n.left.kind in ("binary", "unary") else f"{inner}^2"
            if op == "cube":
                inner = fmt(n.left, 4)
                if style == "python":
                    return f"({inner})**3"
                if style == "latex":
                    return f"({inner})^{{3}}" if n.left.kind in ("binary", "unary") else f"{inner}^{{3}}"
                return f"({inner})^3" if n.left.kind in ("binary", "unary") else f"{inner}^3"
            if op == "inv":
                inner = fmt(n.left, 3)
                if style == "latex":
                    return rf"\frac{{1}}{{{fmt(n.left, 0)}}}"
                return f"(1/{inner})" if parent_prec >= 2 else f"1/{inner}"
            if op == "sqrt":
                if style == "latex":
                    return rf"\sqrt{{{fmt(n.left, 0)}}}"
                if style == "python":
                    return f"np.sqrt({fmt(n.left, 0)})"
                return f"sqrt({fmt(n.left, 0)})"
            if op in ("exp", "log", "sin", "cos", "tanh", "abs"):
                inner = fmt(n.left, 0)
                if style == "latex":
                    if op == "abs":
                        return rf"\left|{inner}\right|"
                    if op == "log":
                        return rf"\ln\left({inner}\right)"
                    return rf"\{op}\left({inner}\right)"
                if style == "python":
                    return f"np.{op}({inner})"
                return f"{op}({inner})"

        if n.kind == "binary":
            op = n.op
            _, sym, prec = BINARY_OPS[op]
            if op == "div" and style == "latex":
                return rf"\frac{{{fmt(n.left, 0)}}}{{{fmt(n.right, 0)}}}"
            if op == "pow":
                l_s = fmt(n.left, 4)
                r_s = fmt(n.right, 4)
                if style == "python":
                    s = f"({l_s})**({r_s})"
                elif style == "latex":
                    base = f"({l_s})" if n.left.kind in ("binary", "unary") else l_s
                    s = f"{base}^{{{fmt(n.right, 0)}}}"
                else:
                    base = f"({l_s})" if n.left.kind in ("binary", "unary") else l_s
                    exp = f"({r_s})" if n.right.kind in ("binary", "unary") else r_s
                    s = f"{base}^{exp}"
                return f"({s})" if parent_prec > prec else s

            l_s = fmt(n.left, prec)
            r_s = fmt(n.right, prec + (1 if op in ("sub", "div") else 0))
            if op == "mul":
                joiner = r" \cdot " if style == "latex" else "*"
            elif op in ("add", "sub"):
                joiner = f" {sym} "
            else:
                joiner = sym
            s = f"{l_s}{joiner}{r_s}"
            return f"({s})" if parent_prec > prec else s

        return "?"

    return fmt(indexed, 0)


# Recursive-descent parser for user templates like "c0*(1+z)^3 + [SLOT]" or "sqrt(c0*(1+z)^3 + [SLOT])"
_EXPR_TOK = re.compile(
    r"\s*(\[SLOT\]|\[\?\]|square|sqrt|cube|exp|log|ln|sin|cos|tanh|abs|c\d+|"
    r"[A-Za-z_][A-Za-z0-9_]*|\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|\*\*|[+\-*/^()])"
)


def parse_template(text: str, var_names: Sequence[str] = ("z",)) -> ExprNode:
    """Parse a formula or template containing optional `[SLOT]` placeholder into an ExprNode."""
    s = (text or "").strip()
    if not s or s in ("[SLOT]", "[?]"):
        return Slot()
    tokens = _EXPR_TOK.findall(s)
    if not tokens:
        raise ValueError(f"Empty or invalid template: {text!r}")
    pos = 0
    var_map = {name: i for i, name in enumerate(var_names)}

    def peek() -> Optional[str]:
        return tokens[pos] if pos < len(tokens) else None

    def consume() -> str:
        nonlocal pos
        t = tokens[pos]
        pos += 1
        return t

    def parse_add() -> ExprNode:
        node = parse_mul()
        while peek() in ("+", "-"):
            op = consume()
            rhs = parse_mul()
            node = Binary("add" if op == "+" else "sub", node, rhs)
        return node

    def parse_mul() -> ExprNode:
        node = parse_pow()
        while peek() in ("*", "/"):
            op = consume()
            rhs = parse_pow()
            node = Binary("mul" if op == "*" else "div", node, rhs)
        return node

    def parse_pow() -> ExprNode:
        node = parse_unary()
        if peek() in ("^", "**"):
            consume()
            rhs = parse_pow()
            node = Binary("pow", node, rhs)
        return node

    def parse_unary() -> ExprNode:
        if peek() == "-":
            consume()
            return Unary("neg", parse_unary())
        if peek() == "+":
            consume()
            return parse_unary()
        return parse_primary()

    def parse_primary() -> ExprNode:
        tok = peek()
        if tok is None:
            raise ValueError("Unexpected end of expression")
        if tok == "(":
            consume()
            node = parse_add()
            if peek() != ")":
                raise ValueError("Missing closing ')'")
            consume()
            return node
        if tok in ("[SLOT]", "[?]"):
            consume()
            return Slot()
        if tok in ("sqrt", "exp", "log", "ln", "sin", "cos", "tanh", "abs", "square", "cube"):
            consume()
            if peek() != "(":
                raise ValueError(f"Expected '(' after {tok}")
            consume()
            arg = parse_add()
            if peek() != ")":
                raise ValueError(f"Missing ')' after {tok}(...)")
            consume()
            op_map = {"ln": "log", "square": "sq"}
            return Unary(op_map.get(tok, tok), arg)
        if re.fullmatch(r"c\d+", tok):
            consume()
            return Param(int(tok[1:]))
        if tok in var_map:
            consume()
            return Var(var_map[tok])
        if tok in ("x", "z") and len(var_map) == 1:
            consume()
            return Var(0)
        try:
            v = float(tok)
            consume()
            return Lit(v)
        except ValueError:
            raise ValueError(f"Unknown token in template: {tok!r}")

    root = parse_add()
    if pos != len(tokens):
        raise ValueError(f"Unexpected trailing token {tokens[pos]!r} in template {text!r}")
    return root
