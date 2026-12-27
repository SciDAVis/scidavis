"""Cosmology datasets, baselines, templates, and mock generators for SciDAVis-SymReg.

Bundled official public datasets (in scidavis/symreg/data/):
- DESI DR1 BAO (2024, arXiv:2404.03002; CobayaSampler/bao_data) — 12 pts + 12x12 cov
- DESI DR2 BAO (2025, arXiv:2503.14738; CobayaSampler/bao_data) — 13 pts + 13x13 cov
- Cosmic Chronometers H(z) (Moresco et al. 2012-2020; mmoresco/CCcovariance) — 15 pts + full sys+stat cov

On-demand official downloader:
- Pantheon+ SNe Ia (Brout/Scolnic et al. 2022; PantheonPlusSH0ES/DataRelease) — 1701 SNe + 1701x1701 STAT+SYS cov
"""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple
import urllib.request
import numpy as np

from .dimensions import DIMENSIONLESS
from .engine import CandidateModel, SearchConfig, compute_information_criteria
from .expr import parse_template
from .native import (
    C_KM_S,
    CONSTR_E0_EQ_1,
    CONSTR_NONE,
    CONSTR_NORM_E0,
    CONSTR_POSITIVE,
    MODE_E2Z,
    MODE_EZ,
    OBS_DH_RD,
    OBS_DM_RD,
    OBS_DV_RD,
    OBS_HZ,
    OBS_MU,
    ProbeData,
    fit_expression,
    predict_probe,
)


DATA_DIR = Path(__file__).resolve().parent / "data"

PANTHEON_DAT_URL = (
    "https://raw.githubusercontent.com/PantheonPlusSH0ES/DataRelease/main/"
    "Pantheon%2B_Data/4_DISTANCES_AND_COVAR/Pantheon%2BSH0ES.dat"
)
PANTHEON_COV_URL = (
    "https://raw.githubusercontent.com/PantheonPlusSH0ES/DataRelease/main/"
    "Pantheon%2B_Data/4_DISTANCES_AND_COVAR/Pantheon%2BSH0ES_STAT%2BSYS.cov"
)

# Cosmology template presets for Human-in-the-Loop sub-expression locking
COSMO_TEMPLATES: Dict[str, Tuple[str, int]] = {
    "Free E^2(z)": ("[SLOT]", MODE_E2Z),
    "Matter + Free DE: c0*(1+z)^3 + [SLOT]": ("c0*(1+z)^3 + [SLOT]", MODE_E2Z),
    "Matter + Curvature + DE: c0*(1+z)^3 + c1*(1+z)^2 + [SLOT]": (
        "c0*(1+z)^3 + c1*(1+z)^2 + [SLOT]", MODE_E2Z
    ),
    "Free E(z)": ("[SLOT]", MODE_EZ),
}

_BAO_CODE_MAP = {
    "DM_over_rs": OBS_DM_RD,
    "DH_over_rs": OBS_DH_RD,
    "DV_over_rs": OBS_DV_RD,
}


def load_desi_bao(release: str = "dr2", marginalize_scale: bool = True) -> ProbeData:
    """Load official DESI DR1 (2024) or DR2 (2025) BAO data + full covariance matrix."""
    rel = release.lower().strip()
    if rel not in ("dr1", "dr2"):
        raise ValueError("release must be 'dr1' or 'dr2'")
    mean_path = DATA_DIR / f"desi_{rel}_bao_mean.txt"
    cov_path = DATA_DIR / f"desi_{rel}_bao_cov.txt"
    if not mean_path.is_file() or not cov_path.is_file():
        raise FileNotFoundError(f"Missing DESI {rel.upper()} data files in {DATA_DIR}")

    zs, vals, ots = [], [], []
    with open(mean_path, "r", encoding="utf-8") as f:
        for line in f:
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            parts = s.split()
            zs.append(float(parts[0]))
            vals.append(float(parts[1]))
            ots.append(_BAO_CODE_MAP[parts[2]])

    cov = np.loadtxt(cov_path, dtype=np.float64)
    return ProbeData(
        name=f"DESI_{rel.upper()}_BAO",
        X=np.asarray(zs, dtype=np.float64),
        y=np.asarray(vals, dtype=np.float64),
        cov=cov,
        obs_types=np.asarray(ots, dtype=np.int32),
        marginalize_scale=marginalize_scale,
    )


def load_cosmic_chronometers(include_sys_cov: bool = True) -> ProbeData:
    """Load official Moresco et al. Cosmic Chronometers H(z) + systematic+statistical covariance.

    Follows Moresco et al. (2020, ApJ 898, 82) covariance prescription combining
    diagonal statistical + metallicity errors with off-diagonal SPS model, IMF, and
    stellar-library systematic covariance interpolated from `cc_data_MM20.dat`.
    """
    hz_path = DATA_DIR / "cc_HzTable_MM_BC03.dat"
    mm_path = DATA_DIR / "cc_data_MM20.dat"
    if not hz_path.is_file():
        raise FileNotFoundError(f"Missing CC file: {hz_path}")

    zs, hzs, errs = [], [], []
    with open(hz_path, "r", encoding="utf-8") as f:
        for line in f:
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            parts = [p.strip() for p in line.split(",")]
            zs.append(float(parts[0]))
            hzs.append(float(parts[1]))
            errs.append(float(parts[2]))

    z_arr = np.asarray(zs, dtype=np.float64)
    h_arr = np.asarray(hzs, dtype=np.float64)
    e_arr = np.asarray(errs, dtype=np.float64)
    n = len(z_arr)

    cov = np.diag(e_arr ** 2)
    if include_sys_cov and mm_path.is_file():
        mm = np.loadtxt(mm_path, dtype=np.float64)
        z_mod = mm[:, 0]
        imf = np.interp(z_arr, z_mod, mm[:, 1]) / 100.0
        stlib = np.interp(z_arr, z_mod, mm[:, 2]) / 100.0
        mod_ooo = np.interp(z_arr, z_mod, mm[:, 4]) / 100.0
        # Systematic covariance: C_sys(i,j) = H_i H_j (imf_i imf_j + stlib_i stlib_j + mod_i mod_j)
        hh = np.outer(h_arr, h_arr)
        cov_sys = hh * (np.outer(imf, imf) + np.outer(stlib, stlib) + np.outer(mod_ooo, mod_ooo))
        cov = cov + cov_sys

    return ProbeData(
        name="CosmicChronometers_BC03",
        X=z_arr,
        y=h_arr,
        cov=cov,
        obs_types=np.full(n, OBS_HZ, dtype=np.int32),
    )


def default_pantheon_cache_dir() -> Path:
    """Return a writable cache directory for Pantheon+ data (~34 MB)."""
    # Prefer repo benchmarks/symreg/data if running inside the source tree
    repo_dir = Path(__file__).resolve().parent.parent.parent / "benchmarks" / "symreg" / "data"
    if repo_dir.parent.parent.is_dir():
        return repo_dir
    return Path.home() / ".cache" / "scidavis_symreg" / "pantheon_plus"


def download_pantheon_plus(cache_dir: Optional[Path] = None, progress_cb=None) -> Tuple[Path, Path]:
    """Download official Pantheon+SH0ES.dat and Pantheon+SH0ES_STAT+SYS.cov if not cached."""
    cdir = Path(cache_dir) if cache_dir is not None else default_pantheon_cache_dir()
    cdir.mkdir(parents=True, exist_ok=True)
    dat_path = cdir / "Pantheon+SH0ES.dat"
    cov_path = cdir / "Pantheon+SH0ES_STAT+SYS.cov"

    for label, path, url in [
        ("Pantheon+SH0ES.dat", dat_path, PANTHEON_DAT_URL),
        ("Pantheon+SH0ES_STAT+SYS.cov", cov_path, PANTHEON_COV_URL),
    ]:
        if not path.is_file() or path.stat().st_size < 1000:
            if progress_cb:
                progress_cb(f"Downloading {label}...")
            tmp = path.with_suffix(path.suffix + ".part")
            urllib.request.urlretrieve(url, tmp)
            os.replace(tmp, path)
    return dat_path, cov_path


def load_pantheon_plus(
    cache_dir: Optional[Path] = None,
    z_min: float = 0.01,
    exclude_calibrators: bool = True,
    download: bool = False,
    stride: int = 1,
    progress_cb=None,
) -> ProbeData:
    """Load official Pantheon+ SNe Ia (Brout/Scolnic 2022) + full STAT+SYS covariance matrix.

    Applies the standard Hubble-flow cut (zHD > z_min and IS_CALIBRATOR == 0)
    and enables exact analytical marginalization over the nuisance offset M_B.
    """
    cdir = Path(cache_dir) if cache_dir is not None else default_pantheon_cache_dir()
    dat_path = cdir / "Pantheon+SH0ES.dat"
    cov_path = cdir / "Pantheon+SH0ES_STAT+SYS.cov"
    if not (dat_path.is_file() and cov_path.is_file()):
        if not download:
            raise FileNotFoundError(
                f"Pantheon+ files not found in {cdir}. Pass download=True or click Download Pantheon+."
            )
        dat_path, cov_path = download_pantheon_plus(cdir, progress_cb=progress_cb)

    with open(dat_path, "r", encoding="utf-8") as f:
        header = f.readline().strip().split()
        col = {name: i for i, name in enumerate(header)}
        z_hd, z_hel, mu, is_cal = [], [], [], []
        for line in f:
            s = line.strip()
            if not s:
                continue
            parts = s.split()
            z_hd.append(float(parts[col["zHD"]]))
            z_hel.append(float(parts[col["zHEL"]]))
            mu.append(float(parts[col["m_b_corr"]]))
            is_cal.append(int(float(parts[col["IS_CALIBRATOR"]])))

    n_all = len(z_hd)
    z_hd_arr = np.asarray(z_hd, dtype=np.float64)
    z_hel_arr = np.asarray(z_hel, dtype=np.float64)
    mu_arr = np.asarray(mu, dtype=np.float64)
    cal_arr = np.asarray(is_cal, dtype=np.int32)

    # Read Pantheon+ covariance (first line is N=1701, followed by N*N floats)
    cov_npy = cdir / "Pantheon+SH0ES_STAT+SYS.npy"
    if cov_npy.is_file():
        cov_full = np.load(cov_npy)
    else:
        with open(cov_path, "r", encoding="utf-8") as f:
            n_cov = int(f.readline().strip())
            flat = np.fromfile(f, dtype=np.float64, sep=" ")
        if flat.size != n_cov * n_cov:
            raise ValueError(f"Expected {n_cov*n_cov} cov entries, got {flat.size}")
        cov_full = flat.reshape((n_cov, n_cov))
        try:
            np.save(cov_npy, cov_full)  # cache binary .npy for instant subsequent loads
        except OSError:
            pass

    if cov_full.shape != (n_all, n_all):
        raise ValueError(f"Pantheon+ cov shape {cov_full.shape} != ({n_all}, {n_all})")

    mask = z_hd_arr >= float(z_min)
    if exclude_calibrators:
        mask = mask & (cal_arr == 0)
    idx = np.nonzero(mask)[0]
    if stride > 1:
        idx = idx[::stride]

    X = np.vstack([z_hd_arr[idx], z_hel_arr[idx]])
    y = mu_arr[idx]
    cov_sub = np.ascontiguousarray(cov_full[np.ix_(idx, idx)], dtype=np.float64)
    return ProbeData(
        name=f"PantheonPlus_N{len(idx)}",
        X=X,
        y=y,
        cov=cov_sub,
        obs_types=np.full(len(idx), OBS_MU, dtype=np.int32),
        marginalize_offset=True,
    )


def build_joint_cosmology(
    include_cc: bool = True,
    desi_release: Optional[str] = "dr2",
    include_pantheon: bool = False,
    pantheon_stride: int = 1,
    download_pantheon: bool = False,
    template: str = "[SLOT]",
    model_mode: int = MODE_E2Z,
    backend: str = "auto",
) -> Tuple[List[ProbeData], SearchConfig]:
    """Assemble multi-probe cosmological probes + physics-informed SearchConfig."""
    probes: List[ProbeData] = []
    if include_cc:
        probes.append(load_cosmic_chronometers(include_sys_cov=True))
    if desi_release:
        # When CC is present, fit shared (H0, r_d); when BAO-only (or BAO+SNe), marginalize BAO scale analytically
        probes.append(load_desi_bao(release=desi_release, marginalize_scale=(not include_cc)))
    if include_pantheon:
        probes.append(
            load_pantheon_plus(
                download=download_pantheon,
                stride=pantheon_stride,
            )
        )
    if not probes:
        raise ValueError("Select at least one cosmological probe")

    fit_H0 = include_cc
    fit_rd = bool(include_cc and desi_release)
    cfg = SearchConfig(
        model_mode=model_mode,
        constraints=CONSTR_NORM_E0 | CONSTR_POSITIVE,
        var_names=("z",),
        var_dims=(DIMENSIONLESS,),
        target_dim=DIMENSIONLESS,
        use_dimensions=True,
        binary_ops=("add", "sub", "mul", "div", "pow"),
        unary_ops=("sq", "cube", "sqrt", "exp", "log", "tanh"),
        literals=(1.0, 2.0, 3.0),
        template=template,
        fit_H0=fit_H0,
        fit_rd=fit_rd,
        init_H0=68.5,
        init_rd=147.09,
        max_complexity=16,
        max_depth=5,
        max_params=4,
        population_size=64,
        generations=20,
        backend=backend,
        criterion="bic",
        cosmology_basis=True,
    )
    return probes, cfg


@dataclass
class CosmologyBaseline:
    name: str
    formula: str
    chi2: float
    probe_chi2: List[float]
    aicc: float
    bic: float
    mdl: float
    params: np.ndarray
    param_se: np.ndarray
    H0: float
    rd: float
    M_nuis: float
    bao_scale: float
    k_eff: int


def evaluate_cosmology_baselines(
    probes: Sequence[ProbeData],
    fit_H0: bool = False,
    fit_rd: bool = False,
    backend: str = "auto",
) -> Dict[str, CosmologyBaseline]:
    """Fit canonical Flat ΛCDM, wCDM, and CPL (w0-wa) baselines on the exact same probes."""
    n_obs = sum(p.n_pts for p in probes)
    n_nuis = (
        (1 if fit_H0 else 0)
        + (1 if fit_rd else 0)
        + sum(1 for p in probes if p.marginalize_offset or p.marginalize_scale)
    )

    specs = [
        # With CONSTR_NORM_E0, E^2(z) is divided by E^2(0) = c0 + 1, so Omega_m = c0 / (c0 + 1):
        # 1 physical parameter (Omega_m)
        ("Flat LCDM", "c0*(1+z)^3 + 1", [0.43], 1, 7),
        # 2 physical params: Omega_m = c0/(c0+1), w = c1/3 - 1
        ("Flat wCDM", "c0*(1+z)^3 + (1+z)^c1", [0.43, 0.0], 2, 10),
        # 3 physical params: Omega_m = c0/(c0+1), wa = -c2/3, w0 = c1/3 - 1 - wa
        ("Flat CPL (w0wa)", "c0*(1+z)^3 + (1+z)^c1 * exp(c2*z/(1+z))", [0.43, -0.3, 0.5], 3, 14),
    ]
    out: Dict[str, CosmologyBaseline] = {}
    for label, expr_str, init_p, k_phys, comp in specs:
        node = parse_template(expr_str, ("z",))
        res = fit_expression(
            node,
            probes,
            model_mode=MODE_E2Z,
            constraints=CONSTR_NORM_E0 | CONSTR_POSITIVE,
            fit_H0=fit_H0,
            fit_rd=fit_rd,
            init_H0=68.5,
            init_rd=147.09,
            init_params=init_p,
            max_iters=80,
            backend=backend,
        )
        k_eff = k_phys + n_nuis
        aicc, bic, mdl = compute_information_criteria(res.chi2, n_obs, k_eff, comp, 12)
        out[label] = CosmologyBaseline(
            name=label,
            formula=expr_str,
            chi2=res.chi2,
            probe_chi2=res.probe_chi2,
            aicc=aicc,
            bic=bic,
            mdl=mdl,
            params=res.params,
            param_se=res.param_se,
            H0=res.nuisance_H0,
            rd=res.nuisance_rd,
            M_nuis=res.nuisance_M,
            bao_scale=res.nuisance_bao_scale,
            k_eff=k_eff,
        )
    return out


# Ground-truth models for synthetic correlated cosmology benchmark
# (Under CONSTR_NORM_E0, E^2(z) is normalized by E^2(0) = c0 + 1, so Omega_m = c0/(c0+1))
MOCK_MODELS: Dict[str, Tuple[str, List[float], int]] = {
    "Flat_LCDM": ("c0*(1+z)^3 + 1", [0.315 / 0.685], MODE_E2Z),
    "wCDM": ("c0*(1+z)^3 + (1+z)^c1", [0.30 / 0.70, 0.30], MODE_E2Z),
    "Cardassian": ("c0*(1+z)^3 + (1+z)^1.5", [0.30 / 0.70], MODE_E2Z),
    "Log_DE": ("c0*(1+z)^3 + 1 + c1*log(1+z)", [0.31 / 0.69, 0.35], MODE_E2Z),
    "Linear_DE": ("c0*(1+z)^3 + 1 + c1*z", [0.31 / 0.69, 0.30], MODE_E2Z),
    "Exp_DE": ("c0*(1+z)^3 + exp(c1*z/(1+z))", [0.30 / 0.70, 0.45], MODE_E2Z),
}


def generate_mock_cosmology(
    model_name: str,
    noise_scale: float = 1.0,
    seed: int = 123,
    include_cc: bool = True,
    desi_release: str = "dr2",
    true_H0: float = 68.0,
    true_rd: float = 147.09,
) -> Tuple[List[ProbeData], str, List[float]]:
    """Generate correlated mock cosmological data using real DESI + CC covariance matrices."""
    if model_name not in MOCK_MODELS:
        raise ValueError(f"Unknown mock model {model_name}; choose from {list(MOCK_MODELS)}")
    expr_str, true_params, mode = MOCK_MODELS[model_name]
    node = parse_template(expr_str, ("z",))
    rng = np.random.default_rng(seed)

    base_probes: List[ProbeData] = []
    if include_cc:
        base_probes.append(load_cosmic_chronometers(include_sys_cov=True))
    if desi_release:
        base_probes.append(load_desi_bao(release=desi_release, marginalize_scale=(not include_cc)))

    mock_probes: List[ProbeData] = []
    for p in base_probes:
        y_true, _, _ = predict_probe(
            node, true_params, p,
            model_mode=mode,
            constraints=CONSTR_NORM_E0 | CONSTR_POSITIVE,
            H0=true_H0,
            rd=true_rd,
        )
        # Re-scale BAO if marginalize_scale was True in base_probe
        if p.marginalize_scale:
            p_fixed = ProbeData(
                name=p.name, X=p.X, y=p.y, cov=p.cov,
                obs_types=p.obs_types, marginalize_scale=False,
            )
            y_true, _, _ = predict_probe(
                node, true_params, p_fixed,
                model_mode=mode,
                constraints=CONSTR_NORM_E0 | CONSTR_POSITIVE,
                H0=true_H0,
                rd=true_rd,
            )
        L = np.linalg.cholesky(p.cov)
        noise = noise_scale * (L @ rng.standard_normal(p.n_pts))
        mock_probes.append(
            ProbeData(
                name=f"Mock_{p.name}",
                X=p.X.copy(),
                y=y_true + noise,
                cov=p.cov.copy(),
                obs_types=p.obs_types.copy() if p.obs_types is not None else None,
                marginalize_offset=p.marginalize_offset,
                marginalize_scale=p.marginalize_scale,
            )
        )
    return mock_probes, expr_str, true_params
