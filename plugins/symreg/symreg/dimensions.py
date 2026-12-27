"""SI Dimensional Analysis algebra for physics-informed symbolic regression.

Represents physical dimensions as a 7-tuple of rational exponents over SI base units:
    (M [kg], L [m], T [s], I [A], Theta [K], N [mol], J [cd])
Supports exact fractional exponents (e.g., sqrt(L) -> L^(1/2)), parsing standard
physics/astronomy unit strings like "km/(s*Mpc)", "Mpc", "m/s^2", "eV", "1",
and validating operator dimensional consistency during symbolic tree generation.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import re
from typing import Dict, Optional, Tuple


_ZERO = Fraction(0)
_ONE = Fraction(1)
_HALF = Fraction(1, 2)


@dataclass(frozen=True)
class DimVector:
    """Exact SI base-unit exponent vector (M, L, T, I, Theta, N, J)."""
    m: Fraction = _ZERO
    l: Fraction = _ZERO
    t: Fraction = _ZERO
    i: Fraction = _ZERO
    th: Fraction = _ZERO
    n: Fraction = _ZERO
    j: Fraction = _ZERO

    @classmethod
    def from_ints(cls, m=0, l=0, t=0, i=0, th=0, n=0, j=0) -> "DimVector":
        return cls(
            Fraction(m), Fraction(l), Fraction(t),
            Fraction(i), Fraction(th), Fraction(n), Fraction(j),
        )

    def is_dimensionless(self) -> bool:
        return (
            self.m == 0 and self.l == 0 and self.t == 0
            and self.i == 0 and self.th == 0 and self.n == 0 and self.j == 0
        )

    def __mul__(self, other: "DimVector") -> "DimVector":
        return DimVector(
            self.m + other.m, self.l + other.l, self.t + other.t,
            self.i + other.i, self.th + other.th, self.n + other.n, self.j + other.j,
        )

    def __truediv__(self, other: "DimVector") -> "DimVector":
        return DimVector(
            self.m - other.m, self.l - other.l, self.t - other.t,
            self.i - other.i, self.th - other.th, self.n - other.n, self.j - other.j,
        )

    def power(self, exp: Fraction) -> "DimVector":
        return DimVector(
            self.m * exp, self.l * exp, self.t * exp,
            self.i * exp, self.th * exp, self.n * exp, self.j * exp,
        )

    def format_si(self) -> str:
        if self.is_dimensionless():
            return "1"
        names = ("kg", "m", "s", "A", "K", "mol", "cd")
        vals = (self.m, self.l, self.t, self.i, self.th, self.n, self.j)
        parts = []
        for name, v in zip(names, vals):
            if v == 0:
                continue
            if v == 1:
                parts.append(name)
            elif v.denominator == 1:
                parts.append(f"{name}^{v.numerator}")
            else:
                parts.append(f"{name}^({v.numerator}/{v.denominator})")
        return " ".join(parts)


DIMENSIONLESS = DimVector()

# Common SI, CGS, and astrophysics/cosmology unit symbols -> DimVector
UNIT_TABLE: Dict[str, DimVector] = {
    "1": DIMENSIONLESS,
    "": DIMENSIONLESS,
    "dimless": DIMENSIONLESS,
    "dimensionless": DIMENSIONLESS,
    "rad": DIMENSIONLESS,
    "deg": DIMENSIONLESS,
    "mag": DIMENSIONLESS,
    "z": DIMENSIONLESS,
    # Mass
    "kg": DimVector.from_ints(m=1),
    "g": DimVector.from_ints(m=1),
    "mg": DimVector.from_ints(m=1),
    "Msun": DimVector.from_ints(m=1),
    # Length
    "m": DimVector.from_ints(l=1),
    "cm": DimVector.from_ints(l=1),
    "mm": DimVector.from_ints(l=1),
    "um": DimVector.from_ints(l=1),
    "nm": DimVector.from_ints(l=1),
    "km": DimVector.from_ints(l=1),
    "au": DimVector.from_ints(l=1),
    "AU": DimVector.from_ints(l=1),
    "pc": DimVector.from_ints(l=1),
    "kpc": DimVector.from_ints(l=1),
    "Mpc": DimVector.from_ints(l=1),
    "Gpc": DimVector.from_ints(l=1),
    "ly": DimVector.from_ints(l=1),
    # Time
    "s": DimVector.from_ints(t=1),
    "ms": DimVector.from_ints(t=1),
    "us": DimVector.from_ints(t=1),
    "ns": DimVector.from_ints(t=1),
    "min": DimVector.from_ints(t=1),
    "h": DimVector.from_ints(t=1),
    "hr": DimVector.from_ints(t=1),
    "day": DimVector.from_ints(t=1),
    "yr": DimVector.from_ints(t=1),
    "Myr": DimVector.from_ints(t=1),
    "Gyr": DimVector.from_ints(t=1),
    # Current, Temperature, Amount, Luminosity
    "A": DimVector.from_ints(i=1),
    "mA": DimVector.from_ints(i=1),
    "K": DimVector.from_ints(th=1),
    "mK": DimVector.from_ints(th=1),
    "mol": DimVector.from_ints(n=1),
    "cd": DimVector.from_ints(j=1),
    # Derived SI / Physics / Astrophysics
    "Hz": DimVector.from_ints(t=-1),
    "kHz": DimVector.from_ints(t=-1),
    "MHz": DimVector.from_ints(t=-1),
    "GHz": DimVector.from_ints(t=-1),
    "N": DimVector.from_ints(m=1, l=1, t=-2),
    "J": DimVector.from_ints(m=1, l=2, t=-2),
    "erg": DimVector.from_ints(m=1, l=2, t=-2),
    "eV": DimVector.from_ints(m=1, l=2, t=-2),
    "keV": DimVector.from_ints(m=1, l=2, t=-2),
    "MeV": DimVector.from_ints(m=1, l=2, t=-2),
    "GeV": DimVector.from_ints(m=1, l=2, t=-2),
    "W": DimVector.from_ints(m=1, l=2, t=-3),
    "Pa": DimVector.from_ints(m=1, l=-1, t=-2),
    "bar": DimVector.from_ints(m=1, l=-1, t=-2),
    "C": DimVector.from_ints(i=1, t=1),
    "V": DimVector.from_ints(m=1, l=2, t=-3, i=-1),
    "Ohm": DimVector.from_ints(m=1, l=2, t=-3, i=-2),
    "F": DimVector.from_ints(m=-1, l=-2, t=4, i=2),
    "T": DimVector.from_ints(m=1, t=-2, i=-1),
    "H": DimVector.from_ints(m=1, l=2, t=-2, i=-2),
}

_TOKEN_RE = re.compile(r"\s*([A-Za-z_][A-Za-z0-9_]*|[0-9]+(?:/[0-9]+)?|[*/^()\-])")


def parse_units(unit_str: Optional[str]) -> Optional[DimVector]:
    """Parse a unit string like 'km/(s*Mpc)', 'm/s^2', 'J/(mol*K)', '1' into DimVector.

    Returns DIMENSIONLESS for empty/'1', or None if the string cannot be parsed.
    """
    if unit_str is None:
        return DIMENSIONLESS
    s = unit_str.strip()
    if s.startswith("[") and s.endswith("]"):
        s = s[1:-1].strip()
    if not s or s in ("1", "-", "none", "None", "dimensionless", "dimless"):
        return DIMENSIONLESS

    # Replace unicode middle-dot / minus / superscripts
    s = s.replace("·", "*").replace("⋅", "*").replace("−", "-").replace("**", "^")
    tokens = _TOKEN_RE.findall(s)
    if not tokens:
        return None
    pos = 0

    def peek() -> Optional[str]:
        return tokens[pos] if pos < len(tokens) else None

    def consume() -> str:
        nonlocal pos
        tok = tokens[pos]
        pos += 1
        return tok

    def parse_expr() -> Optional[DimVector]:
        val = parse_factor()
        if val is None:
            return None
        while peek() in ("*", "/"):
            op = consume()
            rhs = parse_factor()
            if rhs is None:
                return None
            val = (val * rhs) if op == "*" else (val / rhs)
        return val

    def parse_factor() -> Optional[DimVector]:
        tok = peek()
        if tok is None:
            return None
        if tok == "(":
            consume()
            val = parse_expr()
            if val is None or peek() != ")":
                return None
            consume()
        elif tok in UNIT_TABLE:
            consume()
            val = UNIT_TABLE[tok]
        elif tok == "1":
            consume()
            val = DIMENSIONLESS
        else:
            return None

        if peek() == "^":
            consume()
            sign = 1
            if peek() == "-":
                consume()
                sign = -1
            if peek() == "(":
                consume()
                if peek() == "-":
                    consume()
                    sign *= -1
                num_tok = consume() if peek() else ""
                if peek() == "/":
                    consume()
                    den_tok = consume() if peek() else ""
                    exp = Fraction(int(num_tok), int(den_tok)) * sign
                else:
                    exp = Fraction(num_tok) * sign
                if peek() != ")":
                    return None
                consume()
            else:
                exp_tok = consume() if peek() else ""
                try:
                    exp = Fraction(exp_tok) * sign
                except Exception:
                    return None
            val = val.power(exp)
        return val

    try:
        res = parse_expr()
    except Exception:
        return None
    if res is None or pos != len(tokens):
        return None
    return res


def extract_unit_from_comment(comment: str) -> str:
    """Extract a unit enclosed in [...] or (...) from a SciDAVis column comment."""
    if not comment:
        return "1"
    m = re.search(r"\[([^\]]+)\]", comment)
    if m:
        return m.group(1).strip()
    m = re.search(r"\(([^)]+)\)", comment)
    if m and parse_units(m.group(1).strip()) is not None:
        return m.group(1).strip()
    if parse_units(comment.strip()) is not None:
        return comment.strip()
    return "1"


def infer_op_dimension(
    op: str,
    left: Optional[DimVector],
    right: Optional[DimVector] = None,
    right_literal: Optional[float] = None,
) -> Tuple[bool, Optional[DimVector]]:
    """Check dimensional consistency of an operator and return (valid, result_dim).

    A dimension of `None` represents a free/wildcard dimension (e.g. a fitted physical
    constant whose units can absorb a required dimension).
    """
    if op in ("add", "sub"):
        if left is None and right is None:
            return True, None
        if left is None:
            return True, right
        if right is None:
            return True, left
        if left != right:
            return False, None
        return True, left

    if op == "mul":
        if left is None or right is None:
            return True, None
        return True, left * right

    if op == "div":
        if left is None or right is None:
            return True, None
        return True, left / right

    if op == "pow":
        # Exponent must be dimensionless!
        if right is not None and not right.is_dimensionless():
            return False, None
        if left is None:
            return True, None
        if left.is_dimensionless():
            return True, DIMENSIONLESS
        if right_literal is not None:
            # Allow rational exponents like 2, 3, 0.5, -1, 1.5
            frac = Fraction(right_literal).limit_denominator(6)
            if abs(float(frac) - right_literal) < 1e-6:
                return True, left.power(frac)
        return False, None

    if op in ("neg", "abs"):
        return True, left
    if op == "sq":
        return True, (None if left is None else left.power(Fraction(2)))
    if op == "cube":
        return True, (None if left is None else left.power(Fraction(3)))
    if op == "sqrt":
        return True, (None if left is None else left.power(_HALF))
    if op == "inv":
        return True, (None if left is None else left.power(Fraction(-1)))
    if op in ("exp", "log", "sin", "cos", "tanh"):
        if left is not None and not left.is_dimensionless():
            return False, None
        return True, DIMENSIONLESS

    return True, None
