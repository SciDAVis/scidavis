"""SciDAVis Physics-Informed, Covariance-Aware Symbolic Regression package.

Hybrid architecture combining:
- C++/GSL native accelerator (scidavis_symreg.dll) for RPN evaluation,
  4-pt Gauss-Legendre comoving distance integration, Cholesky whitening,
  and Levenberg-Marquardt nonlinear optimization;
- Python dimensional-analysis pruning, template sub-expression locking,
  evolutionary search, cosmology multi-probe datasets, and PyQt6 Pareto Explorer.
"""

from .dimensions import DIMENSIONLESS, DimVector, extract_unit_from_comment, parse_units
from .engine import (
    CandidateModel,
    SearchConfig,
    SearchResult,
    SearchStats,
    SymbolicRegressionEngine,
    effective_parameter_count,
    run_symbolic_regression,
)
from .expr import (
    ExprNode,
    canonical_key,
    compile_rpn,
    format_expr,
    parse_template,
    simplify,
)
from .native import (
    CONSTR_E0_EQ_1,
    CONSTR_MONO_DEC,
    CONSTR_MONO_INC,
    CONSTR_NONE,
    CONSTR_NORM_E0,
    CONSTR_PASS_ORIGIN,
    CONSTR_POSITIVE,
    MODE_DIRECT,
    MODE_E2Z,
    MODE_EZ,
    OBS_DH_RD,
    OBS_DIRECT,
    OBS_DM_RD,
    OBS_DV_RD,
    OBS_HZ,
    OBS_MU,
    ProbeData,
    compute_cholesky_whitener,
    cosmology_diagnostics,
    fit_expression,
    native_available,
    predict_probe,
)

__all__ = [
    "DIMENSIONLESS", "DimVector", "parse_units", "extract_unit_from_comment",
    "ExprNode", "parse_template", "format_expr", "simplify", "canonical_key", "compile_rpn",
    "ProbeData", "compute_cholesky_whitener", "fit_expression", "predict_probe",
    "cosmology_diagnostics", "native_available",
    "MODE_DIRECT", "MODE_EZ", "MODE_E2Z",
    "OBS_DIRECT", "OBS_HZ", "OBS_DM_RD", "OBS_DH_RD", "OBS_DV_RD", "OBS_MU",
    "CONSTR_NONE", "CONSTR_POSITIVE", "CONSTR_MONO_INC", "CONSTR_MONO_DEC",
    "CONSTR_E0_EQ_1", "CONSTR_NORM_E0", "CONSTR_PASS_ORIGIN",
    "SearchConfig", "CandidateModel", "SearchStats", "SearchResult",
    "SymbolicRegressionEngine", "run_symbolic_regression", "effective_parameter_count",
]
