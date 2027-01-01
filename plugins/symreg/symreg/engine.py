"""Hybrid Physics-Informed, Covariance-Aware Symbolic Regression Engine.

Combines:
1. Dimensional-analysis pruning (before numerical evaluation)
2. Structural template / sub-expression locking (human-in-the-loop)
3. Deterministic small-tree seeding (exhaustive low-complexity coverage)
4. Regularized evolutionary search (crossover, mutation, hoist, simplification)
5. Fast C++/GSL Levenberg-Marquardt with full Cholesky covariance whitening
6. Complexity-Accuracy Pareto front with AICc, BIC, and MDL model selection
"""

from __future__ import annotations

from dataclasses import dataclass, field
import math
import random
import time
from typing import Callable, Dict, List, Optional, Sequence, Tuple
import numpy as np

from .dimensions import DIMENSIONLESS, DimVector
from .expr import (
    Binary,
    ExprNode,
    Lit,
    Param,
    Slot,
    Unary,
    Var,
    canonical_key,
    format_expr,
    parse_template,
    promote_literals,
    reindex_params,
    simplify,
)
from .native import (
    CONSTR_E0_EQ_1,
    CONSTR_NONE,
    MODE_DIRECT,
    MODE_E2Z,
    MODE_EZ,
    FitOutcome,
    ProbeData,
    fit_expression,
    predict_probe,
)


@dataclass
class SearchConfig:
    """Configuration for physics-informed symbolic regression."""
    model_mode: int = MODE_DIRECT
    constraints: int = CONSTR_NONE
    var_names: Tuple[str, ...] = ("z",)
    var_dims: Tuple[DimVector, ...] = (DIMENSIONLESS,)
    target_dim: Optional[DimVector] = None
    use_dimensions: bool = True
    allow_dimful_params: bool = True

    # Operator pool
    binary_ops: Tuple[str, ...] = ("add", "sub", "mul", "div", "pow")
    unary_ops: Tuple[str, ...] = ("sq", "cube", "sqrt", "exp", "log")
    literals: Tuple[float, ...] = (1.0, 2.0, 3.0)

    # Template locking (e.g. "c0*(1+z)^3 + [SLOT]" or "[SLOT]" for free search)
    template: str = "[SLOT]"

    # Cosmology nuisance fitting flags
    fit_H0: bool = False
    fit_rd: bool = False
    init_H0: float = 70.0
    init_rd: float = 147.09

    # Complexity & search budget
    max_complexity: int = 16
    max_depth: int = 5
    max_params: int = 4
    population_size: int = 72
    generations: int = 24
    tournament_size: int = 5
    max_lm_iters: int = 45
    n_restarts: int = 2
    seed: int = 42
    backend: str = "auto"  # 'auto', 'cpp_gsl', 'python_scipy'
    criterion: str = "bic"  # 'bic', 'aicc', 'mdl', 'chi2'
    cosmology_basis: bool = False  # include (1+z) building blocks in seeding/mutation
    # 'full': start from the bank of textbook forms; 'none': random initial population only.
    # Use 'none' to measure discovery: the bank already contains many of the usual target laws.
    seed_bank: str = "full"
    # 'rank': numeric literals chosen by the search count as fitted constants in AICc/BIC/MDL;
    # 'none': only the explicit parameters c0, c1, ... count
    literal_accounting: str = "rank"
    # Trees generated per free place in a generation. Dimensional pruning rejects most random trees
    # at almost no cost, so a strict search needs a larger value or its population stays nearly empty.
    tries_factor: int = 4


@dataclass
class CandidateModel:
    """An evaluated, fitted symbolic expression on the search / Pareto front."""
    expr: ExprNode
    canonical: str
    complexity: int
    n_params: int
    n_eff_params: int
    params: np.ndarray
    param_se: np.ndarray
    chi2: float
    probe_chi2: List[float]
    aicc: float
    bic: float
    mdl: float
    nuisance_H0: float
    nuisance_rd: float
    nuisance_M: float
    nuisance_bao_scale: float
    var_names: Tuple[str, ...] = ("z",)
    model_mode: int = MODE_DIRECT
    constraints: int = CONSTR_NONE
    n_literals: int = 0

    def formula_math(self, substitute_params: bool = True) -> str:
        return format_expr(
            self.expr, self.var_names,
            params=self.params if substitute_params else None,
            style="math",
        )

    def formula_latex(self, substitute_params: bool = False) -> str:
        return format_expr(
            self.expr, self.var_names,
            params=self.params if substitute_params else None,
            style="latex",
        )

    def formula_python(self, substitute_params: bool = True) -> str:
        return format_expr(
            self.expr, self.var_names,
            params=self.params if substitute_params else None,
            style="python",
        )

    def score(self, criterion: str = "bic") -> float:
        if criterion == "aicc":
            return self.aicc
        if criterion == "mdl":
            return self.mdl
        if criterion == "chi2":
            return self.chi2
        return self.bic


@dataclass
class SearchStats:
    elapsed_sec: float = 0.0
    total_generated: int = 0
    pruned_by_dimensions: int = 0
    pruned_by_complexity: int = 0
    deduplicated: int = 0
    evaluated: int = 0
    valid_fits: int = 0
    backend_used: str = "auto"


@dataclass
class SearchResult:
    pareto_front: List[CandidateModel]
    top_models: List[CandidateModel]
    best_model: Optional[CandidateModel]
    stats: SearchStats
    config: SearchConfig
    baseline_chi2: Optional[float] = None
    baseline_bic: Optional[float] = None
    baseline_aicc: Optional[float] = None
    baseline_label: str = ""


def compute_information_criteria(
    chi2: float,
    n_obs: int,
    k_eff: int,
    complexity: int,
    n_op_symbols: int = 12,
) -> Tuple[float, float, float]:
    """Return (AICc, BIC, MDL) for a fitted model."""
    if not math.isfinite(chi2):
        return float("inf"), float("inf"), float("inf")
    n = max(1, int(n_obs))
    k = max(0, int(k_eff))
    aic = chi2 + 2.0 * k
    denom = max(1, n - k - 1)
    aicc = aic + (2.0 * k * (k + 1.0)) / denom
    bic = chi2 + k * math.log(max(n, 2))
    # MDL combines negative log-likelihood (chi2/2), parameter bits, and structural tree bits
    mdl = 0.5 * chi2 + 0.5 * k * math.log(max(n, 2)) + complexity * math.log(max(n_op_symbols, 2))
    return aicc, bic, mdl


def effective_parameter_count(
    node: ExprNode,
    params: Sequence[float],
    probes: Sequence[ProbeData],
    model_mode: int = MODE_DIRECT,
    constraints: int = CONSTR_NONE,
    fit_H0: bool = False,
    fit_rd: bool = False,
    H0: float = 70.0,
    rd: float = 147.09,
    keep_basis_unit: bool = False,
    count_literals: bool = True,
    rtol: float = 1e-6,
) -> Tuple[int, int]:
    """Number of independent continuous degrees of freedom: (k, number of literals).

    Every literal is promoted to a free parameter, and k is the numerical rank of the Jacobian
    of the predictions with respect to parameters, promoted literals and (H0, rd). The rank does
    not depend on how the expression is written: 3*3*c0*x, 2*x/0.87 and c0*x all give 1, and a
    literal that only rescales E(z) under the E(0)=1 normalization adds nothing. Whitening is
    invertible, so diagonal errors are enough here. Offsets and scales profiled inside a probe
    are projected out by predict_probe and must be added by the caller.
    """
    if count_literals:
        tree, vals, n_lits = promote_literals(node, params, keep_basis_unit)
    else:
        tree, vals, n_lits = node, [float(v) for v in params], 0
    n_p = len(vals)
    x0 = np.asarray(vals + ([H0] if fit_H0 else []) + ([rd] if fit_rd else []), dtype=np.float64)
    if x0.size == 0:
        return 0, n_lits
    light = [
        ProbeData(
            name=p.name, X=p.X, y=p.y, sigma=p.sigma, obs_types=p.obs_types,
            marginalize_offset=p.marginalize_offset, marginalize_scale=p.marginalize_scale,
        )
        for p in probes
    ]

    def predict(v: np.ndarray) -> Optional[np.ndarray]:
        h0 = float(v[n_p]) if fit_H0 else H0
        r_d = float(v[-1]) if fit_rd else rd
        parts = []
        for p in light:
            y, _, _ = predict_probe(tree, v[:n_p], p, model_mode, constraints, h0, r_d)
            parts.append(y / p.sigma if p.sigma is not None else y)
        out = np.concatenate(parts)
        return out if np.all(np.isfinite(out)) else None

    base = predict(x0)
    if base is None:
        return int(x0.size), n_lits
    floor = 1e-9 * max(float(np.linalg.norm(base)), 1e-300)
    cols: List[np.ndarray] = []
    unknown = 0
    for i in range(x0.size):
        h = 1e-5 * max(abs(x0[i]), 1e-2)
        up, dn = x0.copy(), x0.copy()
        up[i] += h
        dn[i] -= h
        fu, fd = predict(up), predict(dn)
        if fu is not None and fd is not None:
            col = (fu - fd) / (2.0 * h)
        elif fu is not None or fd is not None:
            col = (fu - base) / h if fu is not None else (base - fd) / h
        else:
            unknown += 1  # cannot be tested: count it, the conservative choice
            continue
        nrm = float(np.linalg.norm(col))
        if nrm * max(abs(x0[i]), 1e-2) > floor:
            cols.append(col / nrm)
    if not cols:
        return unknown, n_lits
    sv = np.linalg.svd(np.column_stack(cols), compute_uv=False)
    return int(np.sum(sv > rtol * sv[0])) + unknown, n_lits


def extract_pareto_front(models: Sequence[CandidateModel]) -> List[CandidateModel]:
    """Extract non-dominated (complexity, chi2) Pareto front ordered by increasing complexity."""
    best_by_c: Dict[int, CandidateModel] = {}
    for m in models:
        if not math.isfinite(m.chi2):
            continue
        prev = best_by_c.get(m.complexity)
        if prev is None or m.chi2 < prev.chi2:
            best_by_c[m.complexity] = m

    front: List[CandidateModel] = []
    best_chi2_so_far = float("inf")
    for c in sorted(best_by_c.keys()):
        cand = best_by_c[c]
        if cand.chi2 < best_chi2_so_far - 1e-6:
            front.append(cand)
            best_chi2_so_far = cand.chi2
    return front


class SymbolicRegressionEngine:
    """Physics-informed evolutionary + enumerative symbolic regression engine."""

    def __init__(self, probes: Sequence[ProbeData], config: SearchConfig):
        self.probes = list(probes)
        self.cfg = config
        self.rng = random.Random(config.seed)
        self.n_vars = len(config.var_names)
        self.n_obs = sum(p.n_pts for p in self.probes)
        self.n_nuis_params = (
            (1 if config.fit_H0 else 0)
            + (1 if config.fit_rd else 0)
            + sum(1 for p in self.probes if p.marginalize_offset or p.marginalize_scale)
        )
        self.template_node = parse_template(config.template, config.var_names)
        self.has_template = (self.template_node.kind != "slot") and self.template_node.has_slot()
        self.cache: Dict[str, Optional[CandidateModel]] = {}
        self.all_valid: List[CandidateModel] = []
        self.stats = SearchStats()
        self._op_vocab_size = len(config.binary_ops) + len(config.unary_ops) + self.n_vars + 2

    def _random_leaf(self) -> ExprNode:
        r = self.rng.random()
        if self.cfg.cosmology_basis and r < 0.35:
            # Physically natural redshift expansion factor (1 + z)
            return Binary("add", Lit(1.0), Var(0))
        if r < 0.55:
            return Var(self.rng.randrange(self.n_vars))
        if r < 0.85:
            return Param(0)
        if self.cfg.literals:
            return Lit(self.rng.choice(self.cfg.literals))
        return Param(0)

    def _random_tree(self, max_depth: int, grow: bool = True) -> ExprNode:
        if max_depth <= 1 or (grow and self.rng.random() < 0.35):
            return self._random_leaf()
        use_unary = bool(self.cfg.unary_ops) and (not self.cfg.binary_ops or self.rng.random() < 0.33)
        if use_unary:
            op = self.rng.choice(self.cfg.unary_ops)
            return Unary(op, self._random_tree(max_depth - 1, grow=grow))
        op = self.rng.choice(self.cfg.binary_ops)
        left = self._random_tree(max_depth - 1, grow=grow)
        if op == "pow":
            # Keep exponents physically sensible (small literals or a free parameter)
            r = self.rng.random()
            if r < 0.45:
                right = Param(0)
            elif r < 0.80:
                right = Lit(self.rng.choice([2.0, 3.0, 0.5, -1.0, 1.5]))
            else:
                right = self._random_tree(min(2, max_depth - 1), grow=True)
        else:
            right = self._random_tree(max_depth - 1, grow=grow)
        return Binary(op, left, right)

    def _mutate(self, tree: ExprNode) -> ExprNode:
        nodes = tree.all_subtrees()
        if not nodes:
            return self._random_tree(3)
        mode = self.rng.random()
        if mode < 0.35:
            # Subtree replacement
            path, _ = self.rng.choice(nodes)
            return tree.replace_at(path, self._random_tree(min(3, self.cfg.max_depth)))
        if mode < 0.60:
            # Point operator mutation
            path, sub = self.rng.choice(nodes)
            if sub.kind == "binary" and self.cfg.binary_ops:
                new_op = self.rng.choice(self.cfg.binary_ops)
                return tree.replace_at(path, Binary(new_op, sub.left, sub.right))
            if sub.kind == "unary" and self.cfg.unary_ops:
                new_op = self.rng.choice(self.cfg.unary_ops)
                return tree.replace_at(path, Unary(new_op, sub.left))
            if sub.kind in ("var", "param", "lit"):
                return tree.replace_at(path, self._random_leaf())
        if mode < 0.80:
            # Wrap a random subtree in a new unary or binary operation
            path, sub = self.rng.choice(nodes)
            if self.cfg.unary_ops and self.rng.random() < 0.45:
                op = self.rng.choice(self.cfg.unary_ops)
                return tree.replace_at(path, Unary(op, sub))
            op = self.rng.choice(self.cfg.binary_ops)
            if self.rng.random() < 0.5:
                return tree.replace_at(path, Binary(op, sub, self._random_leaf()))
            return tree.replace_at(path, Binary(op, self._random_leaf(), sub))
        # Hoist mutation (shrinks tree -> combats bloat!)
        non_root = [n for p, n in nodes if p]
        if non_root:
            return self.rng.choice(non_root)
        return tree

    def _crossover(self, a: ExprNode, b: ExprNode) -> ExprNode:
        na = a.all_subtrees()
        nb = b.all_subtrees()
        if not na or not nb:
            return a
        path_a, _ = self.rng.choice(na)
        _, sub_b = self.rng.choice(nb)
        return a.replace_at(path_a, sub_b)

    def _seed_expressions(self) -> List[ExprNode]:
        """Deterministic physics & cosmology seed bank for Phase 1 coverage."""
        seeds: List[ExprNode] = []
        v0 = Var(0)
        one = Lit(1.0)
        zp1 = Binary("add", one, v0)  # (1 + z)

        if self.has_template:
            # Subtrees to fill [SLOT] inside a locked template (e.g. c0*(1+z)^3 + [SLOT])
            seeds.extend([
                Param(0),
                Binary("mul", Param(0), v0),
                Binary("mul", Param(0), zp1),
                Binary("mul", Param(0), Unary("sq", zp1)),
                Binary("mul", Param(0), Unary("cube", zp1)),
                Binary("mul", Param(0), Binary("pow", zp1, Param(0))),
                Binary("add", Param(0), Binary("mul", Param(0), v0)),
                Binary("add", Param(0), Binary("mul", Param(0), Binary("div", v0, zp1))),
                Binary("add", Param(0), Binary("mul", Param(0), Unary("log", zp1))),
                Binary("mul", Param(0), Unary("exp", Binary("mul", Param(0), v0))),
                Binary("mul", Param(0), Unary("exp", Binary("mul", Param(0), Binary("div", v0, zp1)))),
                Binary("mul", Binary("mul", Param(0), Binary("pow", zp1, Param(0))),
                       Unary("exp", Binary("mul", Param(0), Binary("div", v0, zp1)))),
                Binary("mul", Param(0), Unary("tanh", Binary("mul", Param(0), v0))),
                Binary("add", Param(0), Binary("mul", Param(0), Unary("sq", v0))),
                Binary("mul", Param(0), Unary("sqrt", zp1)),
                Binary("div", Param(0), zp1),
                Binary("div", Param(0), Binary("add", one, Binary("mul", Param(0), v0))),
            ])
            return seeds

        if self.cfg.cosmology_basis:
            # Canonical cosmological expansion laws (in E(z) or E^2(z) form)
            seeds.extend([
                # 0-param / 1-param Einstein-de Sitter & linear
                Unary("cube", zp1),
                Unary("sq", zp1),
                zp1,
                Binary("add", one, Binary("mul", Param(0), v0)),
                Binary("pow", zp1, Param(0)),
                # Flat LambdaCDM: c0*(1+z)^3 + 1 (1 param under CONSTR_NORM_E0) and c0*(1+z)^3 + c1
                Binary("add", Binary("mul", Param(0), Unary("cube", zp1)), one),
                Binary("add", Binary("mul", Param(0), Unary("cube", zp1)), Param(0)),
                # Open/Curved LambdaCDM: c0*(1+z)^3 + c1*(1+z)^2 + 1
                Binary("add",
                       Binary("add", Binary("mul", Param(0), Unary("cube", zp1)),
                              Binary("mul", Param(0), Unary("sq", zp1))),
                       one),
                # wCDM: c0*(1+z)^3 + (1+z)^c1 (2 params under CONSTR_NORM_E0)
                Binary("add",
                       Binary("mul", Param(0), Unary("cube", zp1)),
                       Binary("pow", zp1, Param(0))),
                # Cardassian / DGP-like: c0*(1+z)^3 + (1+z)^1.5 and c0*(1+z)^3 + c1*(1+z)^1.5 + 1
                Binary("add",
                       Binary("mul", Param(0), Unary("cube", zp1)),
                       Unary("sqrt", Unary("cube", zp1))),
                Binary("add",
                       Binary("add", Binary("mul", Param(0), Unary("cube", zp1)),
                              Binary("mul", Param(0), Unary("sqrt", Unary("cube", zp1)))),
                       one),
                # Log-dark-energy: c0*(1+z)^3 + 1 + c1*log(1+z)
                Binary("add",
                       Binary("add", Binary("mul", Param(0), Unary("cube", zp1)), one),
                       Binary("mul", Param(0), Unary("log", zp1))),
                # Linear-in-z DE: c0*(1+z)^3 + 1 + c1*z
                Binary("add",
                       Binary("add", Binary("mul", Param(0), Unary("cube", zp1)), one),
                       Binary("mul", Param(0), v0)),
                # Rational z/(1+z) DE: c0*(1+z)^3 + 1 + c1*z/(1+z)
                Binary("add",
                       Binary("add", Binary("mul", Param(0), Unary("cube", zp1)), one),
                       Binary("mul", Param(0), Binary("div", v0, zp1))),
                # Exponential DE: c0*(1+z)^3 + exp(c1*z/(1+z))
                Binary("add",
                       Binary("mul", Param(0), Unary("cube", zp1)),
                       Unary("exp", Binary("mul", Param(0), Binary("div", v0, zp1)))),
                # Exact CPL form: c0*(1+z)^3 + (1+z)^c1*exp(c2*z/(1+z))
                Binary("add",
                       Binary("mul", Param(0), Unary("cube", zp1)),
                       Binary("mul",
                              Binary("pow", zp1, Param(0)),
                              Unary("exp", Binary("mul", Param(0), Binary("div", v0, zp1))))),
                # Tanh emergent DE: c0*(1+z)^3 + 1 + c1*tanh(c2*z)
                Binary("add",
                       Binary("add", Binary("mul", Param(0), Unary("cube", zp1)), one),
                       Binary("mul", Param(0), Unary("tanh", Binary("mul", Param(0), v0)))),
                # Simple power + constant / sqrt variants (useful when model_mode == MODE_EZ)
                Unary("sqrt", Binary("add", Binary("mul", Param(0), Unary("cube", zp1)), Param(0))),
                Unary("sqrt", Binary("add", Binary("mul", Param(0), Unary("cube", zp1)),
                                     Binary("mul", Param(0), Binary("pow", zp1, Param(0))))),
            ])
        else:
            # General physics 1D / multi-var seed bank
            for vi in range(self.n_vars):
                vi_node = Var(vi)
                seeds.extend([
                    vi_node,
                    Binary("mul", Param(0), vi_node),
                    Binary("add", Binary("mul", Param(0), vi_node), Param(0)),
                    Binary("mul", Param(0), Unary("sq", vi_node)),
                    Binary("add", Binary("mul", Param(0), Unary("sq", vi_node)),
                           Binary("add", Binary("mul", Param(0), vi_node), Param(0))),
                    Binary("mul", Param(0), Binary("pow", vi_node, Param(0))),
                    Binary("mul", Param(0), Unary("exp", Binary("mul", Param(0), vi_node))),
                    Binary("add", Binary("mul", Param(0), Unary("exp", Binary("mul", Param(0), vi_node))), Param(0)),
                    Binary("mul", Param(0), Unary("inv", vi_node)),
                    Binary("mul", Param(0), Unary("inv", Unary("sq", vi_node))),
                    Binary("div", Binary("mul", Param(0), vi_node), Binary("add", Param(0), vi_node)),
                    Binary("mul", Param(0), Unary("log", Binary("add", one, vi_node))),
                    Binary("mul", Param(0), Unary("sin", Binary("mul", Param(0), vi_node))),
                    Binary("mul", Param(0), Unary("cos", Binary("mul", Param(0), vi_node))),
                ])
            if self.n_vars >= 2:
                v1 = Var(1)
                seeds.extend([
                    Binary("mul", v0, v1),
                    Binary("div", v0, v1),
                    Binary("mul", Param(0), Binary("mul", v0, v1)),
                    Binary("mul", Param(0), Binary("div", v0, v1)),
                    Binary("mul", Param(0), Binary("mul", v0, Unary("sq", v1))),
                    Binary("mul", Param(0), Binary("div", v0, Unary("sq", v1))),
                    Binary("mul", Param(0), Unary("sqrt", Binary("div", v0, v1))),
                    Binary("mul", Param(0), Unary("sqrt", Binary("mul", v0, v1))),
                    Binary("add", Binary("mul", Param(0), v0), Binary("mul", Param(0), v1)),
                    Unary("sqrt", Binary("add", Unary("sq", v0), Unary("sq", v1))),
                ])
            if self.n_vars >= 3:
                v1, v2 = Var(1), Var(2)
                seeds.extend([
                    Binary("mul", v0, Binary("mul", v1, v2)),
                    Binary("div", Binary("mul", v0, v1), v2),
                    Binary("div", Binary("mul", v0, v1), Unary("sq", v2)),
                    Binary("mul", Param(0), Binary("div", Binary("mul", v0, v1), Unary("sq", v2))),
                ])

        return seeds

    def evaluate_subtree(self, raw_subtree: ExprNode) -> Optional[CandidateModel]:
        """Validate, simplify, dimension-check, cache-check, and LM-fit a candidate tree."""
        self.stats.total_generated += 1

        full = self.template_node.fill_slot(raw_subtree) if self.has_template else raw_subtree
        simp = simplify(full)
        indexed, n_params = reindex_params(simp)

        comp = indexed.complexity()
        if comp > self.cfg.max_complexity or indexed.depth() > self.cfg.max_depth + 2:
            self.stats.pruned_by_complexity += 1
            return None
        if n_params > self.cfg.max_params:
            self.stats.pruned_by_complexity += 1
            return None
        if not indexed.uses_var():
            self.stats.pruned_by_complexity += 1
            return None

        # Dimensional-analysis pruning (before any numerical work!)
        if self.cfg.use_dimensions:
            target = self.cfg.target_dim
            if self.cfg.model_mode in (MODE_EZ, MODE_E2Z):
                target = DIMENSIONLESS
            ok_dim, _ = indexed.check_dimensions(
                self.cfg.var_dims,
                target_dim=target,
                allow_dimful_params=self.cfg.allow_dimful_params,
            )
            if not ok_dim:
                self.stats.pruned_by_dimensions += 1
                return None

        key = canonical_key(indexed)
        if key in self.cache:
            self.stats.deduplicated += 1
            return self.cache[key]

        self.stats.evaluated += 1

        # Multi-start initial guesses tailored for physics / cosmology
        guesses: List[List[float]] = []
        if n_params > 0:
            if self.cfg.cosmology_basis:
                guesses.append([0.3 if i == 0 else (0.7 if i == 1 else 0.1) for i in range(n_params)])
                if self.cfg.n_restarts >= 2:
                    guesses.append([0.3 if i == 0 else (0.7 if i == 1 else -0.5) for i in range(n_params)])
                if self.cfg.n_restarts >= 3:
                    guesses.append([1.0] * n_params)
            else:
                guesses.append([1.0] * n_params)
                if self.cfg.n_restarts >= 2:
                    guesses.append([0.5 if i % 2 == 0 else -0.5 for i in range(n_params)])
                if self.cfg.n_restarts >= 3:
                    guesses.append([2.0] * n_params)
        else:
            guesses.append([])

        best_out: Optional[FitOutcome] = None
        for g in guesses:
            out = fit_expression(
                indexed,
                self.probes,
                model_mode=self.cfg.model_mode,
                constraints=self.cfg.constraints,
                fit_H0=self.cfg.fit_H0,
                fit_rd=self.cfg.fit_rd,
                init_H0=self.cfg.init_H0,
                init_rd=self.cfg.init_rd,
                init_params=g,
                max_iters=self.cfg.max_lm_iters,
                backend=self.cfg.backend,
            )
            self.stats.backend_used = out.backend
            if out.success and (best_out is None or out.chi2 < best_out.chi2):
                best_out = out
                # If reduced chi2 is already excellent, skip extra restarts to save time
                if out.chi2 < 1.2 * max(1, self.n_obs):
                    break

        if best_out is None or not best_out.success or not math.isfinite(best_out.chi2):
            self.cache[key] = None
            return None

        # Reject unphysically huge parameters (numerical degeneracy)
        if best_out.params.size and np.max(np.abs(best_out.params)) > 1e8:
            self.cache[key] = None
            return None

        # Count effective parameters: if E(0)=1 is enforced as constraint, 1 degree of freedom is constrained
        constrained_dof = 1 if (self.cfg.constraints & CONSTR_E0_EQ_1 and n_params > 0) else 0
        n_lits = 0
        if self.cfg.literal_accounting == "rank":
            n_marg = sum(1 for p in self.probes if p.marginalize_offset or p.marginalize_scale)
            k_rank, n_lits = effective_parameter_count(
                indexed, best_out.params, self.probes, self.cfg.model_mode, self.cfg.constraints,
                self.cfg.fit_H0, self.cfg.fit_rd, best_out.nuisance_H0, best_out.nuisance_rd,
                keep_basis_unit=self.cfg.cosmology_basis,
            )
            k_eff = max(0, k_rank - constrained_dof) + n_marg
        else:
            k_eff = max(0, n_params - constrained_dof) + self.n_nuis_params
        aicc, bic, mdl = compute_information_criteria(
            best_out.chi2, self.n_obs, k_eff, comp, self._op_vocab_size
        )

        cand = CandidateModel(
            expr=indexed,
            canonical=key,
            complexity=comp,
            n_params=n_params,
            n_eff_params=k_eff,
            params=best_out.params,
            param_se=best_out.param_se,
            chi2=best_out.chi2,
            probe_chi2=best_out.probe_chi2,
            aicc=aicc,
            bic=bic,
            mdl=mdl,
            nuisance_H0=best_out.nuisance_H0,
            nuisance_rd=best_out.nuisance_rd,
            nuisance_M=best_out.nuisance_M,
            nuisance_bao_scale=best_out.nuisance_bao_scale,
            var_names=self.cfg.var_names,
            model_mode=self.cfg.model_mode,
            constraints=self.cfg.constraints,
            n_literals=n_lits,
        )
        self.stats.valid_fits += 1
        self.cache[key] = cand
        self.all_valid.append(cand)
        return cand

    def run(
        self,
        progress_cb: Optional[Callable[[int, int, List[CandidateModel], SearchStats], bool]] = None,
    ) -> SearchResult:
        """Execute Phase 1 (seeding) + Phase 2 (regularized evolutionary search).

        `progress_cb(gen, total_gens, pareto_front, stats)` returns False to cancel early.
        """
        t0 = time.perf_counter()
        population: List[Tuple[ExprNode, CandidateModel]] = []

        # Phase 1: Deterministic seed bank (skipped with seed_bank="none")
        for seed_tree in (self._seed_expressions() if self.cfg.seed_bank == "full" else ()):
            cand = self.evaluate_subtree(seed_tree)
            if cand is not None:
                population.append((seed_tree, cand))

        # Top up initial population with random trees
        attempts = 0
        max_init_attempts = self.cfg.population_size * 2 * self.cfg.tries_factor
        while len(population) < self.cfg.population_size and attempts < max_init_attempts:
            attempts += 1
            depth = self.rng.randint(2, min(4, self.cfg.max_depth))
            t = self._random_tree(depth, grow=(attempts % 2 == 0))
            cand = self.evaluate_subtree(t)
            if cand is not None:
                population.append((t, cand))

        crit = self.cfg.criterion
        if progress_cb is not None:
            self.stats.elapsed_sec = time.perf_counter() - t0
            if progress_cb(0, self.cfg.generations, extract_pareto_front(self.all_valid), self.stats) is False:
                return self._finalize(t0)

        # Phase 2: Regularized Evolutionary Search
        for gen in range(1, self.cfg.generations + 1):
            if not population:
                break
            population.sort(key=lambda pair: pair[1].score(crit))
            # Elitism: preserve Pareto front + top performers
            elites_by_key: Dict[str, Tuple[ExprNode, CandidateModel]] = {}
            for pair in population[: max(6, self.cfg.population_size // 5)]:
                elites_by_key[pair[1].canonical] = pair

            offspring: List[Tuple[ExprNode, CandidateModel]] = list(elites_by_key.values())
            n_target = self.cfg.population_size
            tries = 0
            max_tries = n_target * self.cfg.tries_factor

            def tournament() -> ExprNode:
                k = min(self.cfg.tournament_size, len(population))
                sample = self.rng.sample(population, k)
                sample.sort(key=lambda pair: pair[1].score(crit))
                return sample[0][0]

            while len(offspring) < n_target and tries < max_tries:
                tries += 1
                r = self.rng.random()
                if r < 0.45 and len(population) >= 2:
                    child = self._crossover(tournament(), tournament())
                elif r < 0.88:
                    child = self._mutate(tournament())
                else:
                    child = self._random_tree(self.rng.randint(2, min(4, self.cfg.max_depth)))

                cand = self.evaluate_subtree(child)
                if cand is not None:
                    offspring.append((child, cand))

            population = offspring
            self.stats.elapsed_sec = time.perf_counter() - t0
            if progress_cb is not None:
                if progress_cb(gen, self.cfg.generations, extract_pareto_front(self.all_valid), self.stats) is False:
                    break

        return self._finalize(t0)

    def _finalize(self, t0: float) -> SearchResult:
        self.stats.elapsed_sec = time.perf_counter() - t0
        crit = self.cfg.criterion
        sorted_all = sorted(self.all_valid, key=lambda m: m.score(crit))
        pareto = extract_pareto_front(self.all_valid)
        best = sorted_all[0] if sorted_all else None
        return SearchResult(
            pareto_front=pareto,
            top_models=sorted_all[:25],
            best_model=best,
            stats=self.stats,
            config=self.cfg,
        )


def run_symbolic_regression(
    probes: Sequence[ProbeData],
    config: Optional[SearchConfig] = None,
    progress_cb: Optional[Callable[[int, int, List[CandidateModel], SearchStats], bool]] = None,
) -> SearchResult:
    """High-level entry point for physics-informed, covariance-aware symbolic regression."""
    cfg = config or SearchConfig()
    engine = SymbolicRegressionEngine(probes, cfg)
    return engine.run(progress_cb=progress_cb)
