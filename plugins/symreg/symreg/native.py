"""Native C++/GSL ctypes bridge (scidavis_symreg.dll) + Pure-Python/SciPy fallback.

Exposes a uniform API for both backends so users get maximum speed with the C++/GSL DLL
and benchmarks can quantitatively measure C++/GSL speedup over pure Python/SciPy.
"""

from __future__ import annotations

import ctypes
from dataclasses import dataclass, field
import os
from pathlib import Path
from typing import List, Optional, Sequence, Tuple
import numpy as np

from .expr import CompiledRPN, ExprNode, compile_rpn, eval_expr_numpy


# Must match symreg/scidavis_symreg.h
MODE_DIRECT = 0
MODE_EZ     = 1
MODE_E2Z    = 2

OBS_DIRECT = 0
OBS_HZ     = 1
OBS_DM_RD  = 2
OBS_DH_RD  = 3
OBS_DV_RD  = 4
OBS_MU     = 5

CONSTR_NONE        = 0
CONSTR_POSITIVE    = 1 << 0
CONSTR_MONO_INC    = 1 << 1
CONSTR_MONO_DEC    = 1 << 2
CONSTR_E0_EQ_1     = 1 << 3
CONSTR_NORM_E0     = 1 << 4
CONSTR_PASS_ORIGIN = 1 << 5

C_KM_S = 299792.458


class _CSrProgram(ctypes.Structure):
    _fields_ = [
        ("ops", ctypes.POINTER(ctypes.c_int32)),
        ("args", ctypes.POINTER(ctypes.c_int32)),
        ("lits", ctypes.POINTER(ctypes.c_double)),
        ("n_ops", ctypes.c_int32),
        ("n_params", ctypes.c_int32),
        ("n_vars", ctypes.c_int32),
    ]


class _CSrProbe(ctypes.Structure):
    _fields_ = [
        ("n_pts", ctypes.c_int32),
        ("n_vars", ctypes.c_int32),
        ("X", ctypes.POINTER(ctypes.c_double)),
        ("y", ctypes.POINTER(ctypes.c_double)),
        ("sigma", ctypes.POINTER(ctypes.c_double)),
        ("L_inv", ctypes.POINTER(ctypes.c_double)),
        ("obs_types", ctypes.POINTER(ctypes.c_int32)),
        ("marginalize_offset", ctypes.c_int32),
        ("marginalize_scale", ctypes.c_int32),
    ]


class _CSrFitResult(ctypes.Structure):
    _fields_ = [
        ("status", ctypes.c_int32),
        ("n_iters", ctypes.c_int32),
        ("n_evals", ctypes.c_int32),
        ("chi2", ctypes.c_double),
        ("probe_chi2", ctypes.c_double * 8),
        ("nuisance_H0", ctypes.c_double),
        ("nuisance_rd", ctypes.c_double),
        ("nuisance_M", ctypes.c_double),
        ("nuisance_bao_scale", ctypes.c_double),
    ]


_DLL_CACHE: Optional[ctypes.CDLL] = None
_DLL_SEARCHED = False


def _find_dll_paths() -> List[Path]:
    # installed plugin: <app>/plugins/symreg/{plugin.json, scidavis_symreg.dll, symreg/native.py}
    plugin = Path(__file__).resolve().parent.parent
    repo = plugin.parent.parent
    cands = []
    for name in ("scidavis_symreg.dll", "libscidavis_symreg.so", "libscidavis_symreg.dylib"):
        cands.append(plugin / name)
    # source tree: built by the SciDAVis build or on its own (plugins/build-plugin.sh)
    for b in ("build-qt6/plugins/symreg/native", "build-plugins/symreg", "dist-qt6/plugins/symreg"):
        cands.append(repo / b / "scidavis_symreg.dll")
    return cands


def load_native_dll() -> Optional[ctypes.CDLL]:
    global _DLL_CACHE, _DLL_SEARCHED
    if _DLL_SEARCHED:
        return _DLL_CACHE
    _DLL_SEARCHED = True

    # Ensure MSYS2 / dist DLL search directories are registered on Windows Python 3.8+
    dll_dirs = []
    if hasattr(os, "add_dll_directory"):
        here = Path(__file__).resolve().parent
        # libgsl*.dll lives next to scidavis.exe (<app>/plugins/symreg/symreg -> <app>)
        for d in [here.parent, here.parent.parent.parent]:
            if d.is_dir():
                try:
                    dll_dirs.append(os.add_dll_directory(str(d)))
                except OSError:
                    pass

    for path in _find_dll_paths():
        if path.is_file():
            try:
                lib = ctypes.CDLL(str(path))
                lib.sr_cholesky_whitener.argtypes = [
                    ctypes.c_int32,
                    ctypes.POINTER(ctypes.c_double),
                    ctypes.POINTER(ctypes.c_double),
                ]
                lib.sr_cholesky_whitener.restype = ctypes.c_int32

                lib.sr_eval_rpn.argtypes = [
                    ctypes.POINTER(_CSrProgram),
                    ctypes.POINTER(ctypes.c_double),
                    ctypes.c_int32,
                    ctypes.POINTER(ctypes.c_double),
                    ctypes.POINTER(ctypes.c_double),
                ]
                lib.sr_eval_rpn.restype = ctypes.c_int32

                lib.sr_predict_probe.argtypes = [
                    ctypes.POINTER(_CSrProgram),
                    ctypes.POINTER(ctypes.c_double),
                    ctypes.c_int32,
                    ctypes.c_int32,
                    ctypes.POINTER(_CSrProbe),
                    ctypes.c_double,
                    ctypes.c_double,
                    ctypes.POINTER(ctypes.c_double),
                    ctypes.POINTER(ctypes.c_double),
                    ctypes.POINTER(ctypes.c_double),
                ]
                lib.sr_predict_probe.restype = ctypes.c_int32

                lib.sr_fit_joint_lm.argtypes = [
                    ctypes.POINTER(_CSrProgram),
                    ctypes.c_int32,
                    ctypes.c_int32,
                    ctypes.c_int32,
                    ctypes.POINTER(_CSrProbe),
                    ctypes.c_int32,
                    ctypes.c_int32,
                    ctypes.c_double,
                    ctypes.c_double,
                    ctypes.c_int32,
                    ctypes.POINTER(ctypes.c_double),
                    ctypes.POINTER(ctypes.c_double),
                    ctypes.POINTER(_CSrFitResult),
                ]
                lib.sr_fit_joint_lm.restype = ctypes.c_int32

                lib.sr_cosmology_diagnostics.argtypes = [
                    ctypes.POINTER(_CSrProgram),
                    ctypes.POINTER(ctypes.c_double),
                    ctypes.c_int32,
                    ctypes.c_int32,
                    ctypes.c_int32,
                    ctypes.POINTER(ctypes.c_double),
                    ctypes.POINTER(ctypes.c_double),
                    ctypes.POINTER(ctypes.c_double),
                    ctypes.POINTER(ctypes.c_double),
                    ctypes.POINTER(ctypes.c_double),
                ]
                lib.sr_cosmology_diagnostics.restype = ctypes.c_int32

                _DLL_CACHE = lib
                return lib
            except OSError:
                continue
    return None


def native_available() -> bool:
    return load_native_dll() is not None


@dataclass
class ProbeData:
    """Single observational dataset (curve or cosmological probe) with optional full covariance."""
    name: str
    X: np.ndarray                         # shape (n_pts,) or (n_vars, n_pts), float64
    y: np.ndarray                         # shape (n_pts,), float64
    sigma: Optional[np.ndarray] = None    # shape (n_pts,), float64
    cov: Optional[np.ndarray] = None      # shape (n_pts, n_pts), float64
    obs_types: Optional[np.ndarray] = None  # shape (n_pts,), int32
    marginalize_offset: bool = False
    marginalize_scale: bool = False
    L_inv: Optional[np.ndarray] = field(default=None, repr=False)

    def __post_init__(self):
        self.X = np.ascontiguousarray(self.X, dtype=np.float64)
        if self.X.ndim == 1:
            self.X = np.ascontiguousarray(self.X[np.newaxis, :], dtype=np.float64)
        self.y = np.ascontiguousarray(self.y, dtype=np.float64).ravel()
        n = self.y.size
        if self.X.shape[1] != n:
            raise ValueError(f"Probe {self.name}: X has {self.X.shape[1]} points, y has {n}")
        if self.obs_types is not None:
            self.obs_types = np.ascontiguousarray(self.obs_types, dtype=np.int32).ravel()
        if self.cov is not None:
            self.cov = np.ascontiguousarray(self.cov, dtype=np.float64)
            if self.cov.shape != (n, n):
                raise ValueError(f"Probe {self.name}: cov shape {self.cov.shape} != ({n}, {n})")
            if self.L_inv is None:
                self.L_inv = compute_cholesky_whitener(self.cov)
            if self.sigma is None:
                self.sigma = np.sqrt(np.maximum(np.diag(self.cov), 1e-30))
        elif self.sigma is not None:
            self.sigma = np.ascontiguousarray(self.sigma, dtype=np.float64).ravel()
            if np.any(self.sigma <= 0):
                pos = self.sigma[self.sigma > 0]
                fill = float(np.median(pos)) if pos.size else 1.0
                self.sigma = np.where(self.sigma > 0, self.sigma, fill)

    @property
    def n_pts(self) -> int:
        return int(self.y.size)

    @property
    def n_vars(self) -> int:
        return int(self.X.shape[0])


def compute_cholesky_whitener(cov: np.ndarray) -> np.ndarray:
    """Compute lower-triangular W = L^{-1} such that C = L L^T and W C W^T = I."""
    cov_c = np.ascontiguousarray(cov, dtype=np.float64)
    n = cov_c.shape[0]
    lib = load_native_dll()
    if lib is not None:
        out = np.empty((n, n), dtype=np.float64)
        st = lib.sr_cholesky_whitener(
            n,
            cov_c.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            out.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        )
        if st == 0:
            return out
    # Fallback via SciPy / NumPy Cholesky
    from scipy.linalg import cholesky, solve_triangular
    L = cholesky(cov_c, lower=True, check_finite=False)
    W = solve_triangular(L, np.eye(n, dtype=np.float64), lower=True, check_finite=False)
    return np.ascontiguousarray(W, dtype=np.float64)


@dataclass
class FitOutcome:
    success: bool
    chi2: float
    params: np.ndarray
    param_se: np.ndarray
    probe_chi2: List[float]
    n_iters: int
    n_evals: int
    nuisance_H0: float
    nuisance_rd: float
    nuisance_M: float
    nuisance_bao_scale: float
    backend: str


def _make_c_prog(prog: CompiledRPN) -> _CSrProgram:
    return _CSrProgram(
        ops=prog.ops.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
        args=prog.args.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
        lits=prog.lits.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        n_ops=int(prog.ops.size),
        n_params=int(prog.n_params),
        n_vars=int(prog.n_vars),
    )


def _make_c_probe(p: ProbeData) -> _CSrProbe:
    null_d = ctypes.POINTER(ctypes.c_double)()
    null_i = ctypes.POINTER(ctypes.c_int32)()
    return _CSrProbe(
        n_pts=p.n_pts,
        n_vars=p.n_vars,
        X=p.X.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        y=p.y.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        sigma=p.sigma.ctypes.data_as(ctypes.POINTER(ctypes.c_double)) if p.sigma is not None else null_d,
        L_inv=p.L_inv.ctypes.data_as(ctypes.POINTER(ctypes.c_double)) if p.L_inv is not None else null_d,
        obs_types=p.obs_types.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)) if p.obs_types is not None else null_i,
        marginalize_offset=1 if p.marginalize_offset else 0,
        marginalize_scale=1 if p.marginalize_scale else 0,
    )


def fit_expression(
    node: ExprNode,
    probes: Sequence[ProbeData],
    model_mode: int = MODE_DIRECT,
    constraints: int = CONSTR_NONE,
    fit_H0: bool = False,
    fit_rd: bool = False,
    init_H0: float = 70.0,
    init_rd: float = 147.09,
    init_params: Optional[Sequence[float]] = None,
    max_iters: int = 45,
    backend: str = "auto",  # 'auto', 'cpp_gsl', 'python_scipy'
) -> FitOutcome:
    """Optimize constants of an expression AST against 1..8 probes with full covariance."""
    n_vars = max(p.n_vars for p in probes) if probes else 1
    prog, indexed = compile_rpn(node, n_vars=n_vars)

    use_cpp = (backend == "cpp_gsl") or (backend == "auto" and native_available())
    if use_cpp:
        lib = load_native_dll()
        if lib is not None:
            return _fit_cpp(
                lib, prog, probes, model_mode, constraints,
                fit_H0, fit_rd, init_H0, init_rd, init_params, max_iters,
            )

    return _fit_python(
        indexed, prog.n_params, probes, model_mode, constraints,
        fit_H0, fit_rd, init_H0, init_rd, init_params, max_iters,
    )


def _fit_cpp(
    lib: ctypes.CDLL,
    prog: CompiledRPN,
    probes: Sequence[ProbeData],
    model_mode: int,
    constraints: int,
    fit_H0: bool,
    fit_rd: bool,
    init_H0: float,
    init_rd: float,
    init_params: Optional[Sequence[float]],
    max_iters: int,
) -> FitOutcome:
    c_prog = _make_c_prog(prog)
    n_probes = len(probes)
    c_probes = (_CSrProbe * n_probes)(*[_make_c_probe(p) for p in probes])

    p_arr = np.ones(max(1, prog.n_params), dtype=np.float64) * 0.5
    if init_params is not None and prog.n_params > 0:
        for i in range(min(prog.n_params, len(init_params))):
            p_arr[i] = float(init_params[i])
    se_arr = np.zeros(max(1, prog.n_params), dtype=np.float64)
    res = _CSrFitResult()

    st = lib.sr_fit_joint_lm(
        ctypes.byref(c_prog),
        int(model_mode),
        int(constraints),
        int(n_probes),
        c_probes,
        1 if fit_H0 else 0,
        1 if fit_rd else 0,
        float(init_H0),
        float(init_rd),
        int(max_iters),
        p_arr.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        se_arr.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        ctypes.byref(res),
    )

    return FitOutcome(
        success=(st == 0 and np.isfinite(res.chi2)),
        chi2=float(res.chi2) if st == 0 else float("inf"),
        params=p_arr[:prog.n_params].copy(),
        param_se=se_arr[:prog.n_params].copy(),
        probe_chi2=[float(res.probe_chi2[i]) for i in range(n_probes)],
        n_iters=int(res.n_iters),
        n_evals=int(res.n_evals),
        nuisance_H0=float(res.nuisance_H0),
        nuisance_rd=float(res.nuisance_rd),
        nuisance_M=float(res.nuisance_M),
        nuisance_bao_scale=float(res.nuisance_bao_scale),
        backend="cpp_gsl",
    )


def _eval_E_py(node: ExprNode, z: np.ndarray, params: Sequence[float], model_mode: int) -> Optional[np.ndarray]:
    val = eval_expr_numpy(node, z, params)
    if not np.all(np.isfinite(val)):
        return None
    if model_mode == MODE_E2Z:
        if np.any(val <= 1e-8):
            return None
        return np.sqrt(val)
    if np.any(val <= 1e-6):
        return None
    return val


def _integrate_comoving_py(
    node: ExprNode,
    params: Sequence[float],
    model_mode: int,
    constraints: int,
    z_max: float,
) -> Optional[Tuple[np.ndarray, np.ndarray, np.ndarray, float]]:
    """Pure-Python 128-knot 4-pt Gauss-Legendre + cubic Hermite integral table (mirrors C++)."""
    z_max = max(float(z_max), 1e-3)
    e0_arr = _eval_E_py(node, np.array([0.0]), params, model_mode)
    if e0_arr is None:
        return None
    e0_scale = float(e0_arr[0]) if (constraints & CONSTR_NORM_E0) else 1.0

    u = np.linspace(0.0, 1.0, 129)
    g = z_max * (0.5 * u + 0.5 * u * u)
    Eg = _eval_E_py(node, g, params, model_mode)
    if Eg is None:
        return None
    Eg = Eg / e0_scale
    if np.any(Eg <= 1e-6):
        return None
    dI = 1.0 / Eg

    gl_x = np.array([-0.8611363115940526, -0.3399810435848563, 0.3399810435848563, 0.8611363115940526])
    gl_w = np.array([0.3478548451374538, 0.6521451548625461, 0.6521451548625461, 0.3478548451374538])
    mid = 0.5 * (g[:-1] + g[1:])
    half = 0.5 * (g[1:] - g[:-1])
    zq = (mid[:, None] + half[:, None] * gl_x[None, :]).ravel()
    Eq = _eval_E_py(node, zq, params, model_mode)
    if Eq is None:
        return None
    Eq = (Eq / e0_scale).reshape(-1, 4)
    if np.any(Eq <= 1e-6):
        return None
    d_int = half * np.sum(gl_w[None, :] / Eq, axis=1)
    I = np.empty(129, dtype=np.float64)
    I[0] = 0.0
    I[1:] = np.cumsum(d_int)
    return g, I, dI, e0_scale


def _interp_I_py(g: np.ndarray, I: np.ndarray, dI: np.ndarray, z: np.ndarray) -> np.ndarray:
    idx = np.clip(np.searchsorted(g, z, side="right") - 1, 0, len(g) - 2)
    h = g[idx + 1] - g[idx]
    t = np.clip((z - g[idx]) / np.maximum(h, 1e-15), 0.0, 1.0)
    t2 = t * t
    t3 = t2 * t
    return (
        (2 * t3 - 3 * t2 + 1) * I[idx]
        + (t3 - 2 * t2 + t) * h * dI[idx]
        + (-2 * t3 + 3 * t2) * I[idx + 1]
        + (t3 - t2) * h * dI[idx + 1]
    )


def _whiten_py(probe: ProbeData, r: np.ndarray) -> np.ndarray:
    if probe.L_inv is not None:
        return probe.L_inv @ r
    if probe.sigma is not None:
        return r / probe.sigma
    return r


def _fit_python(
    node: ExprNode,
    n_params: int,
    probes: Sequence[ProbeData],
    model_mode: int,
    constraints: int,
    fit_H0: bool,
    fit_rd: bool,
    init_H0: float,
    init_rd: float,
    init_params: Optional[Sequence[float]],
    max_iters: int,
) -> FitOutcome:
    from scipy.optimize import least_squares

    needs_int = False
    z_max = 0.0
    x_min = float("inf")
    x_max = float("-inf")
    n_data = 0
    for p in probes:
        n_data += p.n_pts
        x_min = min(x_min, float(np.min(p.X[0])))
        x_max = max(x_max, float(np.max(p.X[0])))
        z_max = max(z_max, float(np.max(p.X[0])))
        if p.obs_types is not None and np.any(p.obs_types >= OBS_DM_RD):
            needs_int = True

    n_extra = (
        (1 if (constraints & CONSTR_E0_EQ_1) else 0)
        + (1 if (constraints & CONSTR_PASS_ORIGIN) else 0)
        + (1 if (constraints & CONSTR_POSITIVE) else 0)
        + (1 if (constraints & (CONSTR_MONO_INC | CONSTR_MONO_DEC)) else 0)
    )
    n_res = n_data + n_extra
    state = {"evals": 0, "probe_chi2": [float("inf")] * len(probes), "M": 0.0, "bao_s": 0.0}
    grid_x = np.linspace(x_min, x_max, 32)

    def residuals(vec: np.ndarray) -> np.ndarray:
        state["evals"] += 1
        params = vec[:n_params]
        idx = n_params
        H0 = float(vec[idx]) if fit_H0 else float(init_H0)
        if fit_H0:
            idx += 1
        rd = float(vec[idx]) if fit_rd else float(init_rd)
        if (fit_H0 and not (10.0 < H0 < 250.0)) or (fit_rd and not (30.0 < rd < 400.0)):
            return np.full(n_res, 1e6)

        itab = None
        e0_scale = 1.0
        if needs_int:
            itab = _integrate_comoving_py(node, params, model_mode, constraints, z_max)
            if itab is None:
                return np.full(n_res, 1e6)
            e0_scale = itab[3]
        elif constraints & CONSTR_NORM_E0:
            e0 = _eval_E_py(node, np.array([0.0]), params, model_mode)
            if e0 is None:
                return np.full(n_res, 1e6)
            e0_scale = float(e0[0])

        out_parts = []
        bao_scale = C_KM_S / (H0 * rd)
        for pi, p in enumerate(probes):
            ot = p.obs_types
            if ot is None or np.all(ot == OBS_DIRECT):
                pred = eval_expr_numpy(node, p.X, params)
                if not np.all(np.isfinite(pred)):
                    return np.full(n_res, 1e6)
            else:
                z = p.X[0]
                Ez = _eval_E_py(node, z, params, model_mode)
                if Ez is None:
                    return np.full(n_res, 1e6)
                Ez = Ez / e0_scale
                if np.any(Ez <= 1e-6):
                    return np.full(n_res, 1e6)
                Iz = _interp_I_py(itab[0], itab[1], itab[2], z) if itab is not None else None
                pred = np.empty(p.n_pts, dtype=np.float64)
                for code in np.unique(ot):
                    m = (ot == code)
                    if code == OBS_HZ:
                        pred[m] = H0 * Ez[m]
                    elif code == OBS_DM_RD:
                        pred[m] = (1.0 if p.marginalize_scale else bao_scale) * Iz[m]
                    elif code == OBS_DH_RD:
                        pred[m] = (1.0 if p.marginalize_scale else bao_scale) / Ez[m]
                    elif code == OBS_DV_RD:
                        pred[m] = (1.0 if p.marginalize_scale else bao_scale) * np.cbrt(
                            z[m] * Iz[m] * Iz[m] / Ez[m]
                        )
                    elif code == OBS_MU:
                        z_hel = p.X[1, m] if p.n_vars >= 2 else z[m]
                        dl = (1.0 + z_hel) * Iz[m]
                        if np.any(dl <= 1e-15):
                            return np.full(n_res, 1e6)
                        pred[m] = 5.0 * np.log10(dl)

            if p.marginalize_offset:
                w0 = _whiten_py(p, p.y - pred)
                u = _whiten_py(p, np.ones(p.n_pts, dtype=np.float64))
                uu = float(u @ u)
                if uu <= 1e-20:
                    return np.full(n_res, 1e6)
                M_hat = float(u @ w0) / uu
                w = w0 - M_hat * u
                state["M"] = M_hat
            elif p.marginalize_scale:
                wm = _whiten_py(p, pred)
                wy = _whiten_py(p, p.y)
                mm = float(wm @ wm)
                if mm <= 1e-20:
                    return np.full(n_res, 1e6)
                s_hat = float(wm @ wy) / mm
                if s_hat <= 0.0:
                    return np.full(n_res, 1e6)
                w = wy - s_hat * wm
                state["bao_s"] = s_hat
            else:
                w = _whiten_py(p, p.y - pred)

            if not np.all(np.isfinite(w)):
                return np.full(n_res, 1e6)
            state["probe_chi2"][pi] = float(w @ w)
            out_parts.append(w)

        extras = []
        if constraints & CONSTR_E0_EQ_1:
            e0 = _eval_E_py(node, np.array([0.0]), params, model_mode)
            if e0 is None:
                return np.full(n_res, 1e6)
            extras.append((float(e0[0]) - 1.0) * 1e3)
        if constraints & CONSTR_PASS_ORIGIN:
            y0 = eval_expr_numpy(node, np.array([0.0]), params)
            if not np.isfinite(y0[0]):
                return np.full(n_res, 1e6)
            extras.append(float(y0[0]) * 1e3)
        if constraints & (CONSTR_POSITIVE | CONSTR_MONO_INC | CONSTR_MONO_DEC):
            yg = (
                eval_expr_numpy(node, grid_x, params)
                if model_mode == MODE_DIRECT
                else _eval_E_py(node, grid_x, params, model_mode)
            )
            if yg is None or not np.all(np.isfinite(yg)):
                return np.full(n_res, 1e6)
            if constraints & CONSTR_POSITIVE:
                extras.append(float(np.sum(np.maximum(0.0, -yg + 1e-3))) * 1e2)
            if constraints & CONSTR_MONO_INC:
                extras.append(float(np.sum(np.maximum(0.0, -np.diff(yg)))) * 1e2)
            elif constraints & CONSTR_MONO_DEC:
                extras.append(float(np.sum(np.maximum(0.0, np.diff(yg)))) * 1e2)

        if extras:
            out_parts.append(np.asarray(extras, dtype=np.float64))
        return np.concatenate(out_parts)

    n_tot_p = n_params + (1 if fit_H0 else 0) + (1 if fit_rd else 0)
    if n_tot_p == 0:
        r0 = residuals(np.zeros(0))
        pen2 = float(np.sum(r0[n_data:] ** 2)) if n_extra else 0.0
        ok = np.all(np.abs(r0[:n_data]) < 5e5) and pen2 <= 1.0
        c2 = float(sum(state["probe_chi2"])) if ok else float("inf")
        return FitOutcome(
            success=ok, chi2=c2, params=np.zeros(0), param_se=np.zeros(0),
            probe_chi2=list(state["probe_chi2"]), n_iters=0, n_evals=state["evals"],
            nuisance_H0=init_H0, nuisance_rd=init_rd,
            nuisance_M=state["M"], nuisance_bao_scale=state["bao_s"],
            backend="python_scipy",
        )

    x0 = np.ones(n_tot_p, dtype=np.float64) * 0.5
    if init_params is not None:
        for i in range(min(n_params, len(init_params))):
            x0[i] = float(init_params[i])
    idx = n_params
    if fit_H0:
        x0[idx] = float(init_H0)
        idx += 1
    if fit_rd:
        x0[idx] = float(init_rd)

    try:
        sol = least_squares(residuals, x0, method="lm", max_nfev=max(20, max_iters * (n_tot_p + 2)))
        rf = residuals(sol.x)
        pen2 = float(np.sum(rf[n_data:] ** 2)) if n_extra else 0.0
        ok = np.all(np.isfinite(rf)) and np.max(np.abs(rf[:n_data])) < 5e5 and pen2 <= 2.0
        c2 = float(sum(state["probe_chi2"])) if ok else float("inf")
        se = np.zeros(n_params, dtype=np.float64)
        if ok and n_params > 0 and sol.jac is not None:
            try:
                jtj = sol.jac.T @ sol.jac
                cov = np.linalg.pinv(jtj)
                se = np.sqrt(np.maximum(np.diag(cov)[:n_params], 0.0))
            except Exception:
                pass
        idx = n_params
        out_H0 = float(sol.x[idx]) if fit_H0 else init_H0
        if fit_H0:
            idx += 1
        out_rd = float(sol.x[idx]) if fit_rd else init_rd
        return FitOutcome(
            success=ok, chi2=c2, params=sol.x[:n_params].copy(), param_se=se,
            probe_chi2=list(state["probe_chi2"]), n_iters=int(sol.nfev),
            n_evals=state["evals"], nuisance_H0=out_H0, nuisance_rd=out_rd,
            nuisance_M=state["M"], nuisance_bao_scale=state["bao_s"],
            backend="python_scipy",
        )
    except Exception:
        return FitOutcome(
            success=False, chi2=float("inf"), params=np.zeros(n_params), param_se=np.zeros(n_params),
            probe_chi2=[float("inf")] * len(probes), n_iters=0, n_evals=state["evals"],
            nuisance_H0=init_H0, nuisance_rd=init_rd, nuisance_M=0.0, nuisance_bao_scale=0.0,
            backend="python_scipy",
        )


def predict_probe(
    node: ExprNode,
    params: Sequence[float],
    probe: ProbeData,
    model_mode: int = MODE_DIRECT,
    constraints: int = CONSTR_NONE,
    H0: float = 70.0,
    rd: float = 147.09,
) -> Tuple[np.ndarray, float, float]:
    """Return (y_pred, chi2, nuisance) for a fitted expression on a probe."""
    prog, indexed = compile_rpn(node, n_vars=probe.n_vars)
    lib = load_native_dll()
    if lib is not None:
        c_prog = _make_c_prog(prog)
        c_probe = _make_c_probe(probe)
        p_arr = np.asarray(params, dtype=np.float64) if len(params) else np.zeros(1, dtype=np.float64)
        y_pred = np.empty(probe.n_pts, dtype=np.float64)
        chi2 = ctypes.c_double(0.0)
        nuis = ctypes.c_double(0.0)
        st = lib.sr_predict_probe(
            ctypes.byref(c_prog),
            p_arr.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            int(model_mode),
            int(constraints),
            ctypes.byref(c_probe),
            float(H0),
            float(rd),
            y_pred.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            ctypes.byref(chi2),
            ctypes.byref(nuis),
        )
        if st == 0:
            return y_pred, float(chi2.value), float(nuis.value)

    # Pure-Python fallback
    ot = probe.obs_types
    if ot is None or np.all(ot == OBS_DIRECT):
        pred = eval_expr_numpy(indexed, probe.X, params)
    else:
        z = probe.X[0]
        itab = _integrate_comoving_py(indexed, params, model_mode, constraints, float(np.max(z)))
        if itab is None:
            return np.full(probe.n_pts, np.nan), float("inf"), 0.0
        e0_scale = itab[3]
        Ez = _eval_E_py(indexed, z, params, model_mode) / e0_scale
        Iz = _interp_I_py(itab[0], itab[1], itab[2], z)
        bao_scale = C_KM_S / (H0 * rd)
        pred = np.empty(probe.n_pts, dtype=np.float64)
        for code in np.unique(ot):
            m = (ot == code)
            if code == OBS_HZ:
                pred[m] = H0 * Ez[m]
            elif code == OBS_DM_RD:
                pred[m] = (1.0 if probe.marginalize_scale else bao_scale) * Iz[m]
            elif code == OBS_DH_RD:
                pred[m] = (1.0 if probe.marginalize_scale else bao_scale) / Ez[m]
            elif code == OBS_DV_RD:
                pred[m] = (1.0 if probe.marginalize_scale else bao_scale) * np.cbrt(z[m] * Iz[m] ** 2 / Ez[m])
            elif code == OBS_MU:
                z_hel = probe.X[1, m] if probe.n_vars >= 2 else z[m]
                pred[m] = 5.0 * np.log10((1.0 + z_hel) * Iz[m])

    nuis_val = 0.0
    if probe.marginalize_offset:
        w0 = _whiten_py(probe, probe.y - pred)
        u = _whiten_py(probe, np.ones(probe.n_pts))
        nuis_val = float(u @ w0) / float(u @ u)
        pred = pred + nuis_val
        w = w0 - nuis_val * u
    elif probe.marginalize_scale:
        wm = _whiten_py(probe, pred)
        wy = _whiten_py(probe, probe.y)
        nuis_val = float(wm @ wy) / float(wm @ wm)
        pred = pred * nuis_val
        w = wy - nuis_val * wm
    else:
        w = _whiten_py(probe, probe.y - pred)
    return pred, float(w @ w), nuis_val


def cosmology_diagnostics(
    node: ExprNode,
    params: Sequence[float],
    z_grid: np.ndarray,
    model_mode: int = MODE_E2Z,
    constraints: int = CONSTR_NONE,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Compute (E(z), q(z), w_eff(z), Om(z)) on z_grid."""
    zg = np.ascontiguousarray(z_grid, dtype=np.float64).ravel()
    n = zg.size
    prog, indexed = compile_rpn(node, n_vars=1)
    lib = load_native_dll()
    if lib is not None:
        c_prog = _make_c_prog(prog)
        p_arr = np.asarray(params, dtype=np.float64) if len(params) else np.zeros(1, dtype=np.float64)
        E_out = np.empty(n, dtype=np.float64)
        q_out = np.empty(n, dtype=np.float64)
        w_out = np.empty(n, dtype=np.float64)
        om_out = np.empty(n, dtype=np.float64)
        st = lib.sr_cosmology_diagnostics(
            ctypes.byref(c_prog),
            p_arr.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            int(model_mode),
            int(constraints),
            n,
            zg.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            E_out.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            q_out.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            w_out.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            om_out.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        )
        if st == 0:
            return E_out, q_out, w_out, om_out

    # Fallback
    e0 = _eval_E_py(indexed, np.array([0.0]), params, model_mode)
    scale = float(e0[0]) if (e0 is not None and (constraints & CONSTR_NORM_E0)) else 1.0
    Ez = _eval_E_py(indexed, zg, params, model_mode) / scale
    h = 1e-4 * (1.0 + np.abs(zg))
    Ep = _eval_E_py(indexed, zg + h, params, model_mode) / scale
    Em = _eval_E_py(indexed, np.maximum(0.0, zg - h), params, model_mode) / scale
    dz = (zg + h) - np.maximum(0.0, zg - h)
    dEdz = (Ep - Em) / dz
    q = -1.0 + (1.0 + zg) * (dEdz / Ez)
    weff = -1.0 + (2.0 / 3.0) * (1.0 + zg) * (dEdz / Ez)
    denom = (1.0 + zg) ** 3 - 1.0
    Om = np.where(np.abs(denom) > 1e-6, (Ez * Ez - 1.0) / denom, (2.0 / 3.0) * (dEdz / Ez))
    return Ez, q, weff, Om
