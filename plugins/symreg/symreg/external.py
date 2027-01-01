"""PySR as an external search engine, run by the Python of a virtual environment.

The environment is a separate process: it sees only its own packages, never those bundled with
SciDAVis, and a crash there does not touch the project. By default it is looked for next to the
project file (`.venv`, then `venv`). PySR proposes the formulas; every one of them is refitted and
scored here, by the same code (chi2, BIC, number of constants) as the formulas of the built-in search.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Callable, List, Optional, Sequence, Tuple

import numpy as np

from .dimensions import DimVector
from .engine import (
    CandidateModel,
    SearchConfig,
    SearchResult,
    SearchStats,
    compute_information_criteria,
    effective_parameter_count,
    extract_pareto_front,
)
from .expr import canonical_key, parse_template, promote_literals
from .native import MODE_DIRECT, ProbeData, fit_expression, predict_probe

ENV_NAMES = (".venv", "venv")
RUNNER = Path(__file__).resolve().with_name("pysr_runner.py")
_UNARY = {"sq": "square", "cube": "cube", "sqrt": "sqrt", "exp": "exp", "log": "log",
          "sin": "sin", "cos": "cos", "tanh": "tanh", "abs": "abs"}
_BINARY = {"add": "+", "sub": "-", "mul": "*", "div": "/", "pow": "^"}


class ExternalError(RuntimeError):
    """A message for the user."""


# ---- the environment ----------------------------------------------------------------------------
def python_of(path) -> Optional[Path]:
    """The interpreter of an environment folder, or the path itself if it is an interpreter."""
    p = Path(path)
    if p.is_file():
        return p
    for rel in ("Scripts/python.exe", "bin/python.exe", "python.exe", "bin/python3", "bin/python"):
        if (p / rel).is_file():
            return p / rel
    return None


def find_environment(project_file: Optional[str]) -> Optional[Path]:
    """The virtual environment next to the project file, if there is one."""
    if not project_file:
        return None
    folder = Path(project_file).parent
    for name in ENV_NAMES:
        if (folder / name / "pyvenv.cfg").is_file() and python_of(folder / name):
            return folder / name
    return None


def clean_environ(python: Path) -> dict:
    """Environment variables for the external Python, without the traces of the bundled one."""
    apps = [os.path.normcase(str(Path(__file__).resolve().parents[3]))]  # <app>/plugins/symreg/symreg
    if sys.executable:
        apps.append(os.path.normcase(os.path.dirname(os.path.abspath(sys.executable))))
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith("PYTHON") and k.upper() not in ("VIRTUAL_ENV", "OPENBLAS_NUM_THREADS")}
    for key in list(env):
        if key.upper() == "PATH":  # the DLLs next to scidavis.exe must not be found first
            env[key] = os.pathsep.join(
                d for d in env[key].split(os.pathsep)
                if d and not any((os.path.normcase(os.path.abspath(d)) + os.sep).startswith(a + os.sep) for a in apps))
    env["PYTHONIOENCODING"] = "utf-8"
    root = python.parent.parent
    if (root / "pyvenv.cfg").is_file():
        env["VIRTUAL_ENV"] = str(root)
        # Julia packages stay inside the environment too, not in the user's home folder
        env.setdefault("JULIA_DEPOT_PATH", str(root / "julia_depot"))
    return env


def _kill(proc: subprocess.Popen):
    if proc.poll() is not None:
        return
    if os.name == "nt":  # with its children: python.exe of a venv is only a launcher
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True,
                       creationflags=subprocess.CREATE_NO_WINDOW)
    else:
        proc.kill()
    try:
        proc.wait(10)
    except subprocess.TimeoutExpired:
        pass


def run_external(python: Path, request: dict, tick: Optional[Callable[[float], bool]] = None,
                 whitener: Optional[np.ndarray] = None) -> Optional[dict]:
    """Run pysr_runner.py; tick(seconds) is called about 10 times a second, False cancels (-> None)."""
    tmp = tempfile.mkdtemp(prefix="scidavis_pysr_")
    proc = None
    try:
        if whitener is not None:
            np.save(os.path.join(tmp, "w.npy"), np.asarray(whitener, dtype=np.float64))
            request = dict(request, whitener_file=os.path.join(tmp, "w.npy"))
        fin, fout, log = (os.path.join(tmp, n) for n in ("in.json", "out.json", "log.txt"))
        with open(fin, "w", encoding="utf-8") as f:
            json.dump(request, f)
        t0 = time.perf_counter()
        with open(log, "wb") as lf:
            # -I: no PYTHON* variables, no user packages, nothing from the current folder
            proc = subprocess.Popen(
                [str(python), "-I", str(RUNNER), fin, fout], cwd=tmp, env=clean_environ(python),
                stdin=subprocess.DEVNULL, stdout=lf, stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
            while proc.poll() is None:
                if tick is not None and tick(time.perf_counter() - t0) is False:
                    return None
                time.sleep(0.03 if tick is not None else 0.1)
        if proc.returncode != 0 or not os.path.isfile(fout):
            with open(log, encoding="utf-8", errors="replace") as f:
                text = f.read().strip()
            raise ExternalError(text[-1500:] or f"exit code {proc.returncode}")
        with open(fout, encoding="utf-8") as f:
            return json.load(f)
    finally:
        if proc is not None:
            _kill(proc)
        shutil.rmtree(tmp, ignore_errors=True)


def setup_commands(folder) -> str:
    """The commands that make an environment with PySR in `folder` (for a terminal)."""
    env = Path(folder) / ENV_NAMES[0]
    py = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    return f'python -m venv "{env}"\n"{py}" -m pip install pysr'


# ---- the search ---------------------------------------------------------------------------------
def _units(d: DimVector) -> str:
    parts = []
    for name, v in zip(("kg", "m", "s", "A", "K", "mol", "cd"), (d.m, d.l, d.t, d.i, d.th, d.n, d.j)):
        if v:
            parts.append(name if v == 1 else f"{name}^({v.numerator}//{v.denominator})")
    return "*".join(parts) or "1"


def score_formula(text: str, probe: ProbeData, cfg: SearchConfig) -> Optional[CandidateModel]:
    """Parse a formula of the external engine, refit its constants and score it."""
    node, params, _ = promote_literals(parse_template(text, cfg.var_names), ())
    fit = None
    if params:
        fit = fit_expression(node, [probe], cfg.model_mode, cfg.constraints, init_params=params,
                             max_iters=200, backend=cfg.backend)
    _, chi2_0, _ = predict_probe(node, params, probe, cfg.model_mode, cfg.constraints)
    se = np.zeros(len(params))
    if fit is not None and fit.success and not (np.isfinite(chi2_0) and chi2_0 < fit.chi2):
        chi2, params, se = fit.chi2, list(fit.params), fit.param_se
    else:
        chi2 = chi2_0
    if not np.isfinite(chi2):
        return None
    k, _ = effective_parameter_count(node, params, [probe], cfg.model_mode, cfg.constraints)
    comp = node.complexity()
    n_sym = len(cfg.binary_ops) + len(cfg.unary_ops) + len(cfg.var_names) + 2
    aicc, bic, mdl = compute_information_criteria(chi2, probe.n_pts, k, comp, n_sym)
    return CandidateModel(
        expr=node, canonical=canonical_key(node), complexity=comp, n_params=len(params), n_eff_params=k,
        params=np.asarray(params, dtype=float), param_se=np.asarray(se, dtype=float), chi2=float(chi2),
        probe_chi2=[float(chi2)], aicc=aicc, bic=bic, mdl=mdl, nuisance_H0=0.0, nuisance_rd=0.0,
        nuisance_M=0.0, nuisance_bao_scale=0.0, var_names=cfg.var_names, model_mode=cfg.model_mode,
        constraints=cfg.constraints)


def run_pysr(probes: Sequence[ProbeData], cfg: SearchConfig, python: Path,
             tick: Optional[Callable[[float], bool]] = None, deterministic: bool = False) -> Optional[SearchResult]:
    """Search with PySR; None if tick() cancelled it."""
    if len(probes) != 1 or cfg.model_mode != MODE_DIRECT:
        raise ExternalError("PySR: only one table with a direct model y = f(x)")
    if cfg.template.strip() not in ("", "[SLOT]"):
        raise ExternalError("PySR: templates are not supported")
    p = probes[0]
    request = {
        "X": p.X.tolist(), "y": p.y.tolist(), "names": list(cfg.var_names),
        "sigma": None if p.sigma is None else p.sigma.tolist(),
        "niterations": cfg.generations, "population_size": max(16, cfg.population_size),
        "maxsize": max(7, cfg.max_complexity), "seed": cfg.seed, "deterministic": deterministic,
        "binary": [_BINARY[o] for o in cfg.binary_ops if o in _BINARY],
        "unary": [_UNARY[o] for o in cfg.unary_ops if o in _UNARY],
    }
    dims = list(cfg.var_dims) + [cfg.target_dim]
    if cfg.use_dimensions and cfg.target_dim is not None and not all(d.is_dimensionless() for d in dims):
        request["X_units"] = [_units(d) for d in cfg.var_dims]
        request["y_units"] = _units(cfg.target_dim)
    t0 = time.perf_counter()
    out = run_external(python, request, tick, p.L_inv)
    if out is None:
        return None
    models: List[CandidateModel] = []
    for eq in out["equations"]:
        try:
            m = score_formula(eq["equation"], p, cfg)
        except ValueError:
            m = None  # an operator that SciDAVis cannot evaluate
        if m is not None:
            models.append(m)
    if not models:
        raise ExternalError("PySR returned no formula that can be evaluated")
    models.sort(key=lambda m: m.score(cfg.criterion))
    stats = SearchStats(elapsed_sec=time.perf_counter() - t0, total_generated=len(out["equations"]),
                        evaluated=len(out["equations"]), valid_fits=len(models),
                        backend_used=f"PySR {out['pysr']}, Python {out['python']}")
    return SearchResult(pareto_front=extract_pareto_front(models), top_models=models[:25],
                        best_model=models[0], stats=stats, config=cfg)
