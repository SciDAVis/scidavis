"""Interactive PyQt6 Physics-Informed Symbolic Regression Workbench for SciDAVis.

Provides:
- Direct binding to SciDAVis Table (X, Y, Err) and Matrix (full covariance C) windows
- Built-in Cosmology Multi-Probe workbench (DESI DR1/DR2 BAO + Cosmic Chronometers + Pantheon+)
- Physical units & dimensional-analysis pruning, boundary/shape constraints, template locking
- Background QThread execution with live Pareto front updates
- Clickable Pareto Front canvas + live Data/Residual/Cosmology (q(z), w_eff(z), Om(z)) preview
- One-click export to SciDAVis Table + Graph, reproducible `# %%` Python Note, and LaTeX table
"""

from __future__ import annotations

import __main__
import math
import os
from typing import Dict, List, Optional, Sequence, Tuple
import numpy as np
from PyQt6 import QtCore, QtGui, QtWidgets

import scidavisPlugins as sp

from .cosmology import (
    COSMO_TEMPLATES,
    CosmologyBaseline,
    build_joint_cosmology,
    default_pantheon_cache_dir,
    download_pantheon_plus,
    evaluate_cosmology_baselines,
)
from .dimensions import DIMENSIONLESS, extract_unit_from_comment, parse_units
from .engine import (
    CandidateModel,
    SearchConfig,
    SearchResult,
    SearchStats,
    run_symbolic_regression,
)
from .external import ExternalError, find_environment, python_of, run_pysr, setup_commands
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
    cosmology_diagnostics,
    native_available,
    predict_probe,
)


# ---------------------------------------------------------------------------
# Texts; the translations are in lang/*.json of the plugin
# ---------------------------------------------------------------------------
T = sp.translator(__file__)
TEXTS = {
    "title": "Physics-Informed Symbolic Regression",
    "mode": "Data source",
    "mode_table": "Project Table + Covariance Matrix",
    "mode_cosmo": "Cosmology Multi-Probe (DESI / CC / Pantheon+)",
    "table": "Table",
    "xcol": "X column",
    "ycol": "Y column",
    "ecol": "Error column",
    "covmat": "Covariance Matrix",
    "none": "(none)",
    "xunit": "X units",
    "yunit": "Y units",
    "priors": "Physics && Symbolic Priors",
    "repr": "Model form",
    "template": "Template lock",
    "dim_chk": "Dimensional analysis pruning",
    "e0_chk": "Normalize E(0) = 1",
    "pos_chk": "Positive f(x) > 0",
    "mono_chk": "Monotonic increasing",
    "orig_chk": "Pass through (0, 0)",
    "gens": "Generations",
    "pop": "Population",
    "maxc": "Max complexity",
    "crit": "Criterion",
    "backend": "Backend",
    "env": "Python environment",
    "env_auto": "automatic: .venv next to the project",
    "env_tip": "PySR runs in its own Python and sees only the packages of that environment, not the bundled ones.\n"
        "Empty: the folder .venv (or venv) next to the project file.",
    "env_missing": "No Python environment with PySR was found. Save the project, then run in a terminal:\n\n{0}\n\n"
        "or choose the folder of another environment.",
    "pysr_only": "PySR searches only for y = f(x) from a project table, without a template.",
    "pysr_run": "PySR is running: {0:.0f} s (the first run also installs and compiles Julia packages)",
    "cancelled": "Cancelled.",
    "run": "Discover Formulas",
    "stop": "Stop",
    "load_cosmo": "Import Probes to Project",
    "dl_pan": "Download Pantheon+ (~33 MB)",
    "plot_btn": "Plot in SciDAVis",
    "lock_btn": "Lock as Template (+ [SLOT])",
    "note_btn": "Export # %% Note",
    "latex_btn": "Copy LaTeX Table",
    "preset": "Preset",
    "evo": "Evolution && Optimizer",
    "preview": "Preview:",
    "direct": "Direct y(x) = f(x)",
    "native": "cpp_gsl (native DLL)",
    "no_native": "cpp_gsl (unavailable)",
    "pv_fit": "Data & Fit (Probe 1)",
    "pv_res": "Whitened Residuals",
    "pv_qw": "Cosmology: q(z) & w_eff(z)",
    "pv_om": "Cosmology: Om(z) diagnostic",
    "pareto": "Pareto Front (Complexity vs {0})",
    "no_cand": "No Pareto candidates yet",
    "pv_title": "Model Preview",
    "pv_empty": "Select a model to preview",
    "fit_of": "Fit: {0}",
    "sym_fit": "Symbolic fit",
    "h_formula": "Formula",
    "d_symb": "Symbolic",
    "d_fit": "Fitted",
    "d_metr": "Metrics",
    "d_par": "Params",
    "d_nuis": "Nuisance",
    "d_base": "Baselines",
    "ready": "Ready. Choose data and click Discover Formulas.",
}


def _tr(key: str) -> str:
    return T(TEXTS.get(key, key))


def _main_window():
    best = None
    for w in QtWidgets.QApplication.topLevelWidgets():
        if isinstance(w, QtWidgets.QMainWindow) and w.metaObject().className() == "ApplicationWindow" and w.isVisible():
            return w
        best = best or w
    return best


def _project_file() -> Optional[str]:
    """Path of the open project, None if it was never saved."""
    try:
        p = str(__main__.app.property("projectFile") or "")
    except Exception:
        return None
    return p if os.path.isfile(p) else None


def _project_windows(cls_name: str):
    try:
        return [w for w in __main__.app.windows() if type(w).__name__ == cls_name]
    except Exception:
        return []


def _read_matrix_numpy(mat) -> np.ndarray:
    nr = int(mat.numRows())
    nc = int(mat.numCols())
    arr = np.empty((nr, nc), dtype=np.float64)
    for r in range(nr):
        for c in range(nc):
            arr[r, c] = float(mat.cell(r + 1, c + 1))
    return arr


# ---------------------------------------------------------------------------
# Lightweight HiDPI Plot Canvases (Pareto Front + Model/Diagnostics Preview)
# ---------------------------------------------------------------------------
class ParetoCanvas(QtWidgets.QWidget):
    """Clickable Complexity vs Score Pareto front plot."""
    candidateSelected = QtCore.pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(280, 175)
        self._models: List[CandidateModel] = []
        self._selected: int = -1
        self._baseline_y: Optional[float] = None
        self._baseline_label: str = ""
        self._criterion: str = "bic"
        self._pts_px: List[Tuple[float, float]] = []

    def set_data(
        self,
        models: Sequence[CandidateModel],
        selected: int = 0,
        baseline_y: Optional[float] = None,
        baseline_label: str = "",
        criterion: str = "bic",
    ):
        self._models = list(models)
        self._selected = selected if 0 <= selected < len(self._models) else -1
        self._baseline_y = baseline_y
        self._baseline_label = baseline_label
        self._criterion = criterion
        self.update()

    def mousePressEvent(self, ev: QtGui.QMouseEvent):
        if not self._pts_px:
            return
        mx, my = ev.position().x(), ev.position().y()
        best_i, best_d = -1, 1e18
        for i, (px, py) in enumerate(self._pts_px):
            d = (px - mx) ** 2 + (py - my) ** 2
            if d < best_d:
                best_d = d
                best_i = i
        if best_i >= 0 and best_d <= 22.0 ** 2:
            self._selected = best_i
            self.update()
            self.candidateSelected.emit(best_i)

    def paintEvent(self, _ev):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        pal = self.palette()
        bg = pal.color(QtGui.QPalette.ColorRole.Base)
        fg = pal.color(QtGui.QPalette.ColorRole.Text)
        p.fillRect(0, 0, w, h, bg)

        ml, mr, mt, mb = 56, 16, 22, 32
        pw, ph = max(10, w - ml - mr), max(10, h - mt - mb)

        p.setPen(QtGui.QPen(fg, 1))
        font = p.font()
        font.setPointSizeF(8.5)
        p.setFont(font)
        p.drawText(ml, 15, _tr("pareto").format(self._criterion.upper()))

        grid_c = QtGui.QColor(fg)
        grid_c.setAlpha(45)
        p.setPen(QtGui.QPen(grid_c, 1))
        p.drawRect(ml, mt, pw, ph)

        self._pts_px = []
        if not self._models:
            p.setPen(fg)
            p.drawText(QtCore.QRect(ml, mt, pw, ph), QtCore.Qt.AlignmentFlag.AlignCenter, _tr("no_cand"))
            return

        xs = np.array([m.complexity for m in self._models], dtype=float)
        ys = np.array([m.score(self._criterion) for m in self._models], dtype=float)
        xmin, xmax = float(np.min(xs)) - 0.5, float(np.max(xs)) + 0.5
        if xmax <= xmin:
            xmax = xmin + 1.0
        y_all = list(ys)
        if self._baseline_y is not None and math.isfinite(self._baseline_y):
            y_all.append(self._baseline_y)
        ymin, ymax = float(np.min(y_all)), float(np.max(y_all))
        pad = 0.12 * max(1.0, ymax - ymin)
        ymin -= pad
        ymax += pad

        def to_px(xv: float, yv: float) -> Tuple[float, float]:
            px = ml + (xv - xmin) / (xmax - xmin) * pw
            py = mt + ph - (yv - ymin) / (ymax - ymin) * ph
            return px, py

        # Reference baseline horizontal line (e.g. Flat LCDM)
        if self._baseline_y is not None and math.isfinite(self._baseline_y):
            _, by = to_px(xmin, self._baseline_y)
            pen_b = QtGui.QPen(QtGui.QColor("#2e7d32"), 1.3, QtCore.Qt.PenStyle.DashLine)
            p.setPen(pen_b)
            p.drawLine(int(ml), int(by), int(ml + pw), int(by))
            p.drawText(ml + pw - 210, max(mt + 12, int(by) - 5), self._baseline_label)

        # Pareto connecting line
        pts = [to_px(float(x), float(y)) for x, y in zip(xs, ys)]
        self._pts_px = pts
        p.setPen(QtGui.QPen(QtGui.QColor("#1976d2"), 1.6))
        for i in range(len(pts) - 1):
            p.drawLine(QtCore.QPointF(*pts[i]), QtCore.QPointF(*pts[i + 1]))

        # Points
        for i, (px, py) in enumerate(pts):
            is_sel = (i == self._selected)
            r = 6.0 if is_sel else 4.2
            p.setBrush(QtGui.QColor("#e53935") if is_sel else QtGui.QColor("#1976d2"))
            p.setPen(QtGui.QPen(bg, 1.2))
            p.drawEllipse(QtCore.QPointF(px, py), r, r)

        # Axis labels
        p.setPen(fg)
        p.drawText(4, mt + 10, f"{ymax:.1f}")
        p.drawText(4, mt + ph, f"{ymin:.1f}")
        p.drawText(ml, h - 6, f"C={int(np.min(xs))}")
        p.drawText(ml + pw - 36, h - 6, f"C={int(np.max(xs))}")


class CurvePreviewCanvas(QtWidgets.QWidget):
    """Preview plot for Data+Fit, Whitened Residuals, or Cosmology Diagnostics."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(280, 175)
        self._title = _tr("pv_title")
        self._series: List[Tuple[str, np.ndarray, np.ndarray, Optional[np.ndarray], str, bool]] = []
        self._hline: Optional[float] = None

    def set_series(
        self,
        title: str,
        series: List[Tuple[str, np.ndarray, np.ndarray, Optional[np.ndarray], str, bool]],
        hline: Optional[float] = None,
    ):
        """Each item: (label, x, y, yerr_or_None, color_hex, is_line)."""
        self._title = title
        self._series = series
        self._hline = hline
        self.update()

    def paintEvent(self, _ev):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        pal = self.palette()
        bg = pal.color(QtGui.QPalette.ColorRole.Base)
        fg = pal.color(QtGui.QPalette.ColorRole.Text)
        p.fillRect(0, 0, w, h, bg)

        ml, mr, mt, mb = 56, 16, 22, 32
        pw, ph = max(10, w - ml - mr), max(10, h - mt - mb)
        font = p.font()
        font.setPointSizeF(8.5)
        p.setFont(font)

        p.setPen(fg)
        p.drawText(ml, 15, self._title)

        grid_c = QtGui.QColor(fg)
        grid_c.setAlpha(45)
        p.setPen(QtGui.QPen(grid_c, 1))
        p.drawRect(ml, mt, pw, ph)

        xs_all, ys_all = [], []
        for _, x, y, ye, _, _ in self._series:
            m = np.isfinite(x) & np.isfinite(y)
            if np.any(m):
                xs_all.append(x[m])
                ys_all.append(y[m])
                if ye is not None:
                    ys_all.append(y[m] - ye[m])
                    ys_all.append(y[m] + ye[m])
        if not xs_all:
            p.setPen(fg)
            p.drawText(QtCore.QRect(ml, mt, pw, ph), QtCore.Qt.AlignmentFlag.AlignCenter, _tr("pv_empty"))
            return

        xcat = np.concatenate(xs_all)
        ycat = np.concatenate(ys_all)
        xmin, xmax = float(np.min(xcat)), float(np.max(xcat))
        ymin, ymax = float(np.min(ycat)), float(np.max(ycat))
        if self._hline is not None:
            ymin = min(ymin, self._hline)
            ymax = max(ymax, self._hline)
        if xmax <= xmin:
            xmax = xmin + 1.0
        if ymax <= ymin:
            ymax = ymin + 1.0
        ypad = 0.08 * (ymax - ymin)
        ymin -= ypad
        ymax += ypad

        def to_px(xv: float, yv: float) -> Tuple[float, float]:
            px = ml + (xv - xmin) / (xmax - xmin) * pw
            py = mt + ph - (yv - ymin) / (ymax - ymin) * ph
            return px, py

        if self._hline is not None:
            _, hy = to_px(xmin, self._hline)
            p.setPen(QtGui.QPen(grid_c, 1.1, QtCore.Qt.PenStyle.DashLine))
            p.drawLine(int(ml), int(hy), int(ml + pw), int(hy))

        leg_y = mt + 14
        for label, x, y, ye, color_hex, is_line in self._series:
            m = np.isfinite(x) & np.isfinite(y)
            xv, yv = x[m], y[m]
            col = QtGui.QColor(color_hex)
            if is_line:
                order = np.argsort(xv)
                xv, yv = xv[order], yv[order]
                p.setPen(QtGui.QPen(col, 1.9))
                poly = QtGui.QPolygonF([QtCore.QPointF(*to_px(float(a), float(b))) for a, b in zip(xv, yv)])
                p.drawPolyline(poly)
            else:
                p.setPen(QtGui.QPen(col, 1.1))
                p.setBrush(col)
                step = max(1, len(xv) // 250)  # cap drawn markers for smooth preview on 1700+ SNe
                for idx in range(0, len(xv), step):
                    px, py = to_px(float(xv[idx]), float(yv[idx]))
                    if ye is not None and np.isfinite(ye[m][idx]):
                        _, py1 = to_px(float(xv[idx]), float(yv[idx] - ye[m][idx]))
                        _, py2 = to_px(float(xv[idx]), float(yv[idx] + ye[m][idx]))
                        p.drawLine(QtCore.QPointF(px, py1), QtCore.QPointF(px, py2))
                    p.drawEllipse(QtCore.QPointF(px, py), 2.8, 2.8)
            p.setPen(col)
            p.drawText(ml + 6, leg_y, label)
            leg_y += 13

        p.setPen(fg)
        p.drawText(4, mt + 10, f"{ymax:.3g}")
        p.drawText(4, mt + ph, f"{ymin:.3g}")
        p.drawText(ml, h - 6, f"{xmin:.3g}")
        p.drawText(ml + pw - 36, h - 6, f"{xmax:.3g}")


# ---------------------------------------------------------------------------
# Main Workbench Dialog
# ---------------------------------------------------------------------------
class SymRegDialog(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_tr("title"))
        self.resize(1220, 780)

        self._running: bool = False
        self._cancelled: bool = False
        self._probes: List[ProbeData] = []
        self._result: Optional[SearchResult] = None
        self._baselines: Dict[str, CosmologyBaseline] = {}
        self._displayed_models: List[CandidateModel] = []
        self._selected_model: Optional[CandidateModel] = None

        self._build_ui()
        self.cb_repr.currentIndexChanged.connect(self._sync_cosmo_widgets)
        self._refresh_project_lists()
        self._on_mode_changed()

    def _build_ui(self):
        root = QtWidgets.QHBoxLayout(self)
        splitter = QtWidgets.QSplitter(QtCore.Qt.Orientation.Horizontal)
        root.addWidget(splitter)

        # ---- LEFT: Data & Priors ----
        left_scroll = QtWidgets.QScrollArea()
        left_scroll.setWidgetResizable(True)
        left_scroll.setMinimumWidth(425)
        left_scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        left_w = QtWidgets.QWidget()
        left = QtWidgets.QVBoxLayout(left_w)
        left_scroll.setWidget(left_w)
        splitter.addWidget(left_scroll)

        # Data source selector
        src_box = QtWidgets.QGroupBox(_tr("mode"))
        src_l = QtWidgets.QVBoxLayout(src_box)
        self.cb_mode = QtWidgets.QComboBox()
        self.cb_mode.addItems([_tr("mode_cosmo"), _tr("mode_table")])
        self.cb_mode.currentIndexChanged.connect(self._on_mode_changed)
        src_l.addWidget(self.cb_mode)

        # Sub-panel A: Cosmology Multi-Probe
        self.cosmo_panel = QtWidgets.QWidget()
        cp_l = QtWidgets.QVBoxLayout(self.cosmo_panel)
        cp_l.setContentsMargins(0, 4, 0, 0)
        self.ck_desi_dr2 = QtWidgets.QCheckBox("DESI DR2 BAO (2025, 13 pts + full cov)")
        self.ck_desi_dr2.setChecked(True)
        self.ck_desi_dr1 = QtWidgets.QCheckBox("DESI DR1 BAO (2024, 12 pts + full cov)")
        self.ck_desi_dr2.toggled.connect(lambda v: self.ck_desi_dr1.setChecked(False) if v else None)
        self.ck_desi_dr1.toggled.connect(lambda v: self.ck_desi_dr2.setChecked(False) if v else None)
        self.ck_cc = QtWidgets.QCheckBox("Cosmic Chronometers H(z) (Moresco + sys cov)")
        self.ck_cc.setChecked(True)
        self.ck_pan = QtWidgets.QCheckBox("Pantheon+ SNe Ia (1590 SNe + STAT+SYS cov)")
        self.ck_pan.setChecked(False)
        cp_l.addWidget(self.ck_desi_dr2)
        cp_l.addWidget(self.ck_desi_dr1)
        cp_l.addWidget(self.ck_cc)
        cp_l.addWidget(self.ck_pan)

        pan_row = QtWidgets.QHBoxLayout()
        self.btn_dl_pan = QtWidgets.QPushButton(_tr("dl_pan"))
        self.btn_dl_pan.clicked.connect(self._download_pantheon)
        self.btn_import_cosmo = QtWidgets.QPushButton(_tr("load_cosmo"))
        self.btn_import_cosmo.clicked.connect(self._import_cosmo_to_project)
        pan_row.addWidget(self.btn_dl_pan)
        pan_row.addWidget(self.btn_import_cosmo)
        cp_l.addLayout(pan_row)
        src_l.addWidget(self.cosmo_panel)

        # Sub-panel B: Project Table + Covariance Matrix
        self.table_panel = QtWidgets.QWidget()
        tp_f = QtWidgets.QFormLayout(self.table_panel)
        tp_f.setContentsMargins(0, 4, 0, 0)
        self.cb_table = QtWidgets.QComboBox()
        self.cb_table.currentIndexChanged.connect(self._populate_columns)
        self.cb_x = QtWidgets.QComboBox()
        self.cb_y = QtWidgets.QComboBox()
        self.cb_e = QtWidgets.QComboBox()
        self.cb_cov = QtWidgets.QComboBox()
        self.cb_x.currentIndexChanged.connect(self._sync_units_from_comments)
        self.cb_y.currentIndexChanged.connect(self._sync_units_from_comments)
        self.ed_xunit = QtWidgets.QLineEdit("1")
        self.ed_yunit = QtWidgets.QLineEdit("1")
        btn_ref = QtWidgets.QPushButton("↻")
        btn_ref.setFixedWidth(28)
        btn_ref.clicked.connect(self._refresh_project_lists)
        trow = QtWidgets.QHBoxLayout()
        trow.addWidget(self.cb_table, 1)
        trow.addWidget(btn_ref)
        tp_f.addRow(_tr("table"), trow)
        tp_f.addRow(_tr("xcol"), self.cb_x)
        tp_f.addRow(_tr("ycol"), self.cb_y)
        tp_f.addRow(_tr("ecol"), self.cb_e)
        tp_f.addRow(_tr("covmat"), self.cb_cov)
        tp_f.addRow(_tr("xunit"), self.ed_xunit)
        tp_f.addRow(_tr("yunit"), self.ed_yunit)
        src_l.addWidget(self.table_panel)
        left.addWidget(src_box)

        # Physics & Symbolic Priors
        pr_box = QtWidgets.QGroupBox(_tr("priors"))
        pr_f = QtWidgets.QFormLayout(pr_box)
        self.cb_repr = QtWidgets.QComboBox()
        self.cb_repr.addItems(["E²(z) = f(z)", "E(z) = f(z)", _tr("direct")])
        self.cb_tmpl_preset = QtWidgets.QComboBox()
        self.cb_tmpl_preset.addItems(list(COSMO_TEMPLATES.keys()))
        self.cb_tmpl_preset.currentTextChanged.connect(self._on_template_preset)
        self.ed_template = QtWidgets.QLineEdit("[SLOT]")
        self.ck_dim = QtWidgets.QCheckBox(_tr("dim_chk"))
        self.ck_dim.setChecked(True)
        self.ck_e0 = QtWidgets.QCheckBox(_tr("e0_chk"))
        self.ck_e0.setChecked(True)
        self.ck_pos = QtWidgets.QCheckBox(_tr("pos_chk"))
        self.ck_pos.setChecked(True)
        self.ck_mono = QtWidgets.QCheckBox(_tr("mono_chk"))
        self.ck_orig = QtWidgets.QCheckBox(_tr("orig_chk"))

        pr_f.addRow(_tr("repr"), self.cb_repr)
        self.lbl_preset = QtWidgets.QLabel(_tr("preset"))
        pr_f.addRow(self.lbl_preset, self.cb_tmpl_preset)
        pr_f.addRow(_tr("template"), self.ed_template)
        pr_f.addRow(self.ck_dim)
        pr_f.addRow(self.ck_e0)
        pr_f.addRow(self.ck_pos)
        pr_f.addRow(self.ck_mono)
        pr_f.addRow(self.ck_orig)
        left.addWidget(pr_box)

        # Search Budget
        sb_box = QtWidgets.QGroupBox(_tr("evo"))
        sb_f = QtWidgets.QFormLayout(sb_box)
        self.sp_gens = QtWidgets.QSpinBox()
        self.sp_gens.setRange(1, 200)
        self.sp_gens.setValue(22)
        self.sp_pop = QtWidgets.QSpinBox()
        self.sp_pop.setRange(16, 400)
        self.sp_pop.setValue(64)
        self.sp_maxc = QtWidgets.QSpinBox()
        self.sp_maxc.setRange(5, 30)
        self.sp_maxc.setValue(16)
        self.cb_crit = QtWidgets.QComboBox()
        self.cb_crit.addItems(["bic", "aicc", "mdl", "chi2"])
        self.cb_backend = QtWidgets.QComboBox()
        has_cpp = native_available()
        self.cb_backend.addItems(
            [_tr("native") if has_cpp else _tr("no_native"), "python_scipy", "PySR (.venv)"]
        )
        self.ed_env = QtWidgets.QLineEdit()
        self.ed_env.setPlaceholderText(_tr("env_auto"))
        self.ed_env.setToolTip(_tr("env_tip"))
        self.btn_env = QtWidgets.QPushButton("...")
        self.btn_env.setFixedWidth(30)
        self.btn_env.clicked.connect(self._choose_env)
        self.env_row = QtWidgets.QWidget()
        env_l = QtWidgets.QHBoxLayout(self.env_row)
        env_l.setContentsMargins(0, 0, 0, 0)
        env_l.addWidget(self.ed_env, 1)
        env_l.addWidget(self.btn_env)
        sb_f.addRow(_tr("gens"), self.sp_gens)
        sb_f.addRow(_tr("pop"), self.sp_pop)
        sb_f.addRow(_tr("maxc"), self.sp_maxc)
        sb_f.addRow(_tr("crit"), self.cb_crit)
        sb_f.addRow(_tr("backend"), self.cb_backend)
        self.lbl_env = QtWidgets.QLabel(_tr("env"))
        sb_f.addRow(self.lbl_env, self.env_row)
        self.cb_backend.currentIndexChanged.connect(self._on_backend_changed)
        self._on_backend_changed()
        left.addWidget(sb_box)

        # Run / Stop & progress
        run_row = QtWidgets.QHBoxLayout()
        self.btn_run = QtWidgets.QPushButton(_tr("run"))
        self.btn_run.setMinimumHeight(32)
        self.btn_run.clicked.connect(self._start_search)
        self.btn_stop = QtWidgets.QPushButton(_tr("stop"))
        self.btn_stop.setEnabled(False)
        self.btn_stop.clicked.connect(self._stop_search)
        run_row.addWidget(self.btn_run, 2)
        run_row.addWidget(self.btn_stop, 1)
        left.addLayout(run_row)

        self.prog_bar = QtWidgets.QProgressBar()
        self.prog_bar.setRange(0, 100)
        self.prog_bar.setValue(0)
        left.addWidget(self.prog_bar)

        self.lbl_status = QtWidgets.QLabel(_tr("ready"))
        self.lbl_status.setWordWrap(True)
        left.addWidget(self.lbl_status)
        left.addStretch(1)

        # ---- RIGHT: Interactive Pareto Explorer ----
        right_w = QtWidgets.QWidget()
        right = QtWidgets.QVBoxLayout(right_w)
        splitter.addWidget(right_w)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        # the panel has no horizontal scroll bar, so its content must fit
        need = left_scroll.widget().minimumSizeHint().width() + left_scroll.verticalScrollBar().sizeHint().width() + 4
        left_scroll.setMinimumWidth(max(425, need))
        splitter.setSizes([max(430, need), 790])

        # Top canvases
        plots_row = QtWidgets.QHBoxLayout()
        self.pareto_canvas = ParetoCanvas()
        self.pareto_canvas.candidateSelected.connect(self._select_row)
        plots_row.addWidget(self.pareto_canvas, 1)

        prev_col = QtWidgets.QVBoxLayout()
        prev_ctrl = QtWidgets.QHBoxLayout()
        self.cb_preview_mode = QtWidgets.QComboBox()
        self.cb_preview_mode.addItems([
            _tr("pv_fit"),
            _tr("pv_res"),
            _tr("pv_qw"),
            _tr("pv_om"),
        ])
        self.cb_preview_mode.currentIndexChanged.connect(self._refresh_preview)
        prev_ctrl.addWidget(QtWidgets.QLabel(_tr("preview")))
        prev_ctrl.addWidget(self.cb_preview_mode, 1)
        prev_col.addLayout(prev_ctrl)
        self.preview_canvas = CurvePreviewCanvas()
        prev_col.addWidget(self.preview_canvas, 1)
        plots_row.addLayout(prev_col, 1)
        right.addLayout(plots_row, 2)

        # Pareto table
        self.tbl_pareto = QtWidgets.QTableWidget(0, 7)
        self.tbl_pareto.setHorizontalHeaderLabels(["C", "k", _tr("h_formula"), "χ²", "ΔBIC", "AICc", "MDL"])
        self.tbl_pareto.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.tbl_pareto.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
        self.tbl_pareto.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        hdr = self.tbl_pareto.horizontalHeader()
        hdr.setSectionResizeMode(2, QtWidgets.QHeaderView.ResizeMode.Stretch)
        for col_i in (0, 1, 3, 4, 5, 6):
            hdr.setSectionResizeMode(col_i, QtWidgets.QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_pareto.currentCellChanged.connect(lambda row, *_: self._on_table_row(row))
        right.addWidget(self.tbl_pareto, 2)

        # Selected model details
        self.txt_details = QtWidgets.QPlainTextEdit()
        self.txt_details.setReadOnly(True)
        self.txt_details.setMaximumHeight(115)
        right.addWidget(self.txt_details)

        # Action bar
        act_row = QtWidgets.QHBoxLayout()
        self.btn_plot = QtWidgets.QPushButton(_tr("plot_btn"))
        self.btn_lock = QtWidgets.QPushButton(_tr("lock_btn"))
        self.btn_note = QtWidgets.QPushButton(_tr("note_btn"))
        self.btn_latex = QtWidgets.QPushButton(_tr("latex_btn"))
        for b in (self.btn_plot, self.btn_lock, self.btn_note, self.btn_latex):
            b.setEnabled(False)
            act_row.addWidget(b)
        self.btn_plot.clicked.connect(self._plot_in_scidavis)
        self.btn_lock.clicked.connect(self._lock_selected_as_template)
        self.btn_note.clicked.connect(self._export_to_note)
        self.btn_latex.clicked.connect(self._copy_latex_table)
        right.addLayout(act_row)

    # ---- UI state helpers ----
    def _is_cosmo_mode(self) -> bool:
        return self.cb_mode.currentIndex() == 0

    def _use_pysr(self) -> bool:
        return self.cb_backend.currentIndex() == 2

    def _on_backend_changed(self, _i: int = 0):
        self.env_row.setVisible(self._use_pysr())
        self.lbl_env.setVisible(self._use_pysr())
        if self._use_pysr():
            env = find_environment(_project_file())
            self.ed_env.setPlaceholderText(str(env) if env else _tr("env_auto"))

    def _choose_env(self):
        start = self.ed_env.text().strip() or os.path.dirname(_project_file() or "")
        d = QtWidgets.QFileDialog.getExistingDirectory(self, _tr("env"), start)
        if d:
            self.ed_env.setText(QtCore.QDir.toNativeSeparators(d))

    def _run_pysr(self, probes: List[ProbeData], cfg: SearchConfig) -> Optional[SearchResult]:
        """Search in the external Python; None after Stop."""
        project = _project_file()
        chosen = self.ed_env.text().strip()
        env = chosen or find_environment(project)
        python = python_of(env) if env else None
        if python is None:
            folder = os.path.dirname(project) if project else "<project folder>"
            raise ExternalError(_tr("env_missing").format(setup_commands(folder)))
        self.prog_bar.setRange(0, 0)  # busy: PySR does not report its progress

        def tick(sec: float) -> bool:
            self.lbl_status.setText(_tr("pysr_run").format(sec))
            QtWidgets.QApplication.processEvents()
            return not self._cancelled

        try:
            return run_pysr(probes, cfg, python, tick)
        finally:
            self.prog_bar.setRange(0, 100)

    def _on_mode_changed(self):
        cosmo = self._is_cosmo_mode()
        self.cosmo_panel.setVisible(cosmo)
        self.table_panel.setVisible(not cosmo)
        if cosmo:
            self.cb_repr.setCurrentIndex(0)  # E^2(z)
            self.ck_e0.setChecked(True)
            self.ck_pos.setChecked(True)
        else:
            self.cb_repr.setCurrentIndex(2)  # Direct y(x)
            self.ck_e0.setChecked(False)
            self.ck_pos.setChecked(False)
            self.ed_template.setText("[SLOT]")
        self._sync_cosmo_widgets()

    def _sync_cosmo_widgets(self, _i: int = 0):
        """The ready templates and the two last previews are about E(z): hidden / off for y = f(x)."""
        ez = self.cb_repr.currentIndex() != 2
        self.lbl_preset.setVisible(ez)
        self.cb_tmpl_preset.setVisible(ez)
        for i in (2, 3):
            self.cb_preview_mode.model().item(i).setEnabled(ez)
        if not ez and self.cb_preview_mode.currentIndex() > 1:
            self.cb_preview_mode.setCurrentIndex(0)

    def _on_template_preset(self, name: str):
        if name in COSMO_TEMPLATES:
            tmpl, mode = COSMO_TEMPLATES[name]
            self.ed_template.setText(tmpl)
            self.cb_repr.setCurrentIndex(0 if mode == MODE_E2Z else 1)

    def _refresh_project_lists(self):
        self._tables = _project_windows("Table")
        self._matrices = _project_windows("Matrix")
        self.cb_table.blockSignals(True)
        self.cb_table.clear()
        for t in self._tables:
            self.cb_table.addItem(t.name())
        self.cb_table.blockSignals(False)

        self.cb_cov.clear()
        self.cb_cov.addItem(_tr("none"))
        for m in self._matrices:
            self.cb_cov.addItem(f"{m.name()} ({m.numRows()}×{m.numCols()})")
        self._populate_columns()

    def _populate_columns(self):
        for cb in (self.cb_x, self.cb_y, self.cb_e):
            cb.blockSignals(True)
            cb.clear()
        self.cb_e.addItem(_tr("none"))
        idx = self.cb_table.currentIndex()
        if 0 <= idx < len(self._tables):
            t = self._tables[idx]
            try:
                names = list(t.names())
            except Exception:
                names = [t.colName(i + 1) for i in range(t.numCols())]
            for n in names:
                self.cb_x.addItem(n)
                self.cb_y.addItem(n)
                self.cb_e.addItem(n)
            if len(names) >= 2:
                self.cb_y.setCurrentIndex(1)
            if len(names) >= 3:
                self.cb_e.setCurrentIndex(3)
        for cb in (self.cb_x, self.cb_y, self.cb_e):
            cb.blockSignals(False)
        self._sync_units_from_comments()

    def _sync_units_from_comments(self):
        idx = self.cb_table.currentIndex()
        if not (0 <= idx < len(self._tables)):
            return
        t = self._tables[idx]
        for cb, ed in ((self.cb_x, self.ed_xunit), (self.cb_y, self.ed_yunit)):
            ci = cb.currentIndex()
            if ci >= 0:
                try:
                    c = t.column(ci).comment()
                    ed.setText(extract_unit_from_comment(c))
                except Exception:
                    pass

    def _download_pantheon(self):
        self.lbl_status.setText("Downloading Pantheon+SH0ES.dat & STAT+SYS.cov (~33 MB)...")
        QtWidgets.QApplication.processEvents()
        try:
            dat, cov = download_pantheon_plus()
            self.ck_pan.setChecked(True)
            self.lbl_status.setText(f"Pantheon+ cached in {dat.parent}")
        except Exception as e:
            QtWidgets.QMessageBox.warning(self, "Pantheon+", str(e))

    def _import_cosmo_to_project(self):
        """Load selected cosmology probes into native SciDAVis Table & Matrix windows."""
        try:
            probes, _ = self._build_probes_and_config()
        except Exception as e:
            QtWidgets.QMessageBox.warning(self, "SciDAVis", str(e))
            return
        created = []
        for p in probes:
            n = p.n_pts
            t = __main__.newTable(p.name, 4, n)
            t.setNames(["z", "value", "sigma", "obs_type"])
            t.setCol(1, [float(v) for v in p.X[0]])
            t.setCol(2, [float(v) for v in p.y])
            sig = p.sigma if p.sigma is not None else np.ones(n)
            t.setCol(3, [float(v) for v in sig])
            ot = p.obs_types if p.obs_types is not None else np.zeros(n)
            t.setCol(4, [float(v) for v in ot])
            created.append(t.name())
            if p.cov is not None and n <= 80:
                m = __main__.newMatrix(p.name + "_Cov", n, n)
                for r in range(n):
                    for c in range(n):
                        m.setCell(r + 1, c + 1, float(p.cov[r, c]))
                created.append(m.name())
        self._refresh_project_lists()
        self.lbl_status.setText("Imported into project: " + ", ".join(created))

    def _build_probes_and_config(self) -> Tuple[List[ProbeData], SearchConfig]:
        # PySR only proposes the formulas; they are refitted by the native code if it is there
        backend = {0: "cpp_gsl", 1: "python_scipy"}.get(self.cb_backend.currentIndex(), "auto")
        repr_idx = self.cb_repr.currentIndex()
        model_mode = MODE_E2Z if repr_idx == 0 else (MODE_EZ if repr_idx == 1 else MODE_DIRECT)

        constrs = CONSTR_NONE
        if self.ck_e0.isChecked() and model_mode in (MODE_EZ, MODE_E2Z):
            constrs |= CONSTR_NORM_E0
        if self.ck_pos.isChecked():
            constrs |= CONSTR_POSITIVE
        if self.ck_mono.isChecked():
            constrs |= CONSTR_MONO_INC
        if self.ck_orig.isChecked():
            constrs |= CONSTR_PASS_ORIGIN

        if self._is_cosmo_mode():
            desi_rel = "dr2" if self.ck_desi_dr2.isChecked() else ("dr1" if self.ck_desi_dr1.isChecked() else None)
            inc_cc = self.ck_cc.isChecked()
            inc_pan = self.ck_pan.isChecked()
            if inc_pan and not (default_pantheon_cache_dir() / "Pantheon+SH0ES.dat").is_file():
                raise FileNotFoundError("Pantheon+ is not downloaded yet. Click 'Download Pantheon+' first.")
            probes, cfg = build_joint_cosmology(
                include_cc=inc_cc,
                desi_release=desi_rel,
                include_pantheon=inc_pan,
                template=self.ed_template.text().strip() or "[SLOT]",
                model_mode=model_mode,
                backend=backend,
            )
            cfg.constraints = constrs
            cfg.use_dimensions = self.ck_dim.isChecked()
            cfg.generations = self.sp_gens.value()
            cfg.population_size = self.sp_pop.value()
            cfg.max_complexity = self.sp_maxc.value()
            cfg.criterion = self.cb_crit.currentText()
            return probes, cfg

        # Table + Matrix mode
        t_idx = self.cb_table.currentIndex()
        if not (0 <= t_idx < len(self._tables)):
            raise ValueError("No project table selected.")
        t = self._tables[t_idx]
        x = np.asarray(t.col(self.cb_x.currentIndex() + 1), dtype=np.float64)
        y = np.asarray(t.col(self.cb_y.currentIndex() + 1), dtype=np.float64)
        valid = np.isfinite(x) & np.isfinite(y)
        e_idx = self.cb_e.currentIndex()
        sigma = None
        if e_idx > 0:
            s_raw = np.asarray(t.col(e_idx), dtype=np.float64)
            valid = valid & np.isfinite(s_raw) & (s_raw > 0)
            sigma = s_raw[valid]
        x = x[valid]
        y = y[valid]
        if len(x) < 4:
            raise ValueError("Selected table columns have fewer than 4 valid numeric rows.")

        cov = None
        m_idx = self.cb_cov.currentIndex()
        if m_idx > 0 and (m_idx - 1) < len(self._matrices):
            mat = self._matrices[m_idx - 1]
            c_arr = _read_matrix_numpy(mat)
            if c_arr.shape != (len(x), len(x)):
                raise ValueError(f"Covariance matrix shape {c_arr.shape} != ({len(x)}, {len(x)})")
            cov = c_arr

        obs_t = np.full(len(x), OBS_DIRECT if model_mode == MODE_DIRECT else OBS_HZ, dtype=np.int32)
        probe = ProbeData(name=t.name(), X=x, y=y, sigma=sigma, cov=cov, obs_types=obs_t)

        x_dim = parse_units(self.ed_xunit.text()) or DIMENSIONLESS
        y_dim = parse_units(self.ed_yunit.text()) or DIMENSIONLESS
        vname = "z" if model_mode in (MODE_EZ, MODE_E2Z) else "x"
        cfg = SearchConfig(
            model_mode=model_mode,
            constraints=constrs,
            var_names=(vname,),
            var_dims=(x_dim,),
            target_dim=y_dim if model_mode == MODE_DIRECT else DIMENSIONLESS,
            use_dimensions=self.ck_dim.isChecked(),
            template=self.ed_template.text().strip() or "[SLOT]",
            fit_H0=(model_mode in (MODE_EZ, MODE_E2Z)),
            fit_rd=False,
            generations=self.sp_gens.value(),
            population_size=self.sp_pop.value(),
            max_complexity=self.sp_maxc.value(),
            criterion=self.cb_crit.currentText(),
            backend=backend,
            cosmology_basis=(model_mode in (MODE_EZ, MODE_E2Z)),
        )
        return [probe], cfg

    # ---- Execution (GIL-safe cooperative loop via QApplication.processEvents) ----
    def _start_search(self):
        if self._running:
            return
        try:
            probes, cfg = self._build_probes_and_config()
            if self._use_pysr() and (
                self._is_cosmo_mode() or cfg.model_mode != MODE_DIRECT or cfg.template != "[SLOT]"
            ):
                raise ValueError(_tr("pysr_only"))
        except Exception as e:
            QtWidgets.QMessageBox.warning(self, _tr("title"), str(e))
            return

        self._probes = probes
        self._result = None
        self._baselines = {}
        self._running = True
        self._cancelled = False
        self.btn_run.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self.prog_bar.setValue(0)
        self.lbl_status.setText("Running physics-informed symbolic search...")
        QtWidgets.QApplication.processEvents()

        try:
            baselines: Dict[str, CosmologyBaseline] = {}
            if self._is_cosmo_mode():
                baselines = evaluate_cosmology_baselines(
                    probes,
                    fit_H0=cfg.fit_H0,
                    fit_rd=cfg.fit_rd,
                    backend=cfg.backend,
                )

            def cb(gen: int, total: int, front: List[CandidateModel], stats: SearchStats) -> bool:
                self._on_progress(gen, total, front, stats)
                QtWidgets.QApplication.processEvents()
                return not self._cancelled

            if self._use_pysr():
                res = self._run_pysr(probes, cfg)
                if res is None:
                    self.prog_bar.setValue(0)
                    self.lbl_status.setText(_tr("cancelled"))
                    return
            else:
                res = run_symbolic_regression(probes, cfg, progress_cb=cb)
            if "Flat LCDM" in baselines:
                lcdm = baselines["Flat LCDM"]
                res.baseline_chi2 = lcdm.chi2
                res.baseline_bic = lcdm.bic
                res.baseline_aicc = lcdm.aicc
                res.baseline_label = f"Flat ΛCDM (BIC={lcdm.bic:.2f}, χ²={lcdm.chi2:.2f})"
            self._on_finished(res, baselines)
        except Exception as exc:
            self._on_failed(str(exc))
        finally:
            self._running = False
            self.btn_run.setEnabled(True)
            self.btn_stop.setEnabled(False)

    def _stop_search(self):
        if self._running:
            self._cancelled = True
            self.lbl_status.setText("Stopping after current generation...")

    def _on_progress(self, gen: int, total: int, front: List[CandidateModel], stats: SearchStats):
        pct = int(100 * gen / max(1, total))
        self.prog_bar.setValue(pct)
        self.lbl_status.setText(
            f"Gen {gen}/{total} | {stats.elapsed_sec:.2f}s | {stats.backend_used} | "
            f"gen={stats.total_generated}, dim-pruned={stats.pruned_by_dimensions}, "
            f"eval={stats.evaluated}, valid={stats.valid_fits}"
        )
        if front:
            self._populate_results(front, None, {})

    def _on_finished(self, res: SearchResult, baselines: Dict[str, CosmologyBaseline]):
        self.btn_run.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self.prog_bar.setValue(100)
        self._result = res
        self._baselines = baselines
        st = res.stats
        self.lbl_status.setText(
            f"Done in {st.elapsed_sec:.2f}s ({st.backend_used}) — "
            f"{st.total_generated} generated, {st.pruned_by_dimensions} dim-pruned, "
            f"{st.deduplicated} dedup, {st.evaluated} LM-fitted, {len(res.pareto_front)} Pareto."
        )
        self._populate_results(res.pareto_front, res, baselines)
        has_any = bool(res.pareto_front)
        for b in (self.btn_plot, self.btn_lock, self.btn_note, self.btn_latex):
            b.setEnabled(has_any)

    def _on_failed(self, msg: str):
        self.btn_run.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self.lbl_status.setText("Error: " + msg)
        QtWidgets.QMessageBox.critical(self, _tr("title"), msg)

    # ---- Results & Preview ----
    def _populate_results(
        self,
        models: List[CandidateModel],
        res: Optional[SearchResult],
        baselines: Dict[str, CosmologyBaseline],
    ):
        self._displayed_models = list(models)
        base_bic = res.baseline_bic if res is not None else None
        crit = self.cb_crit.currentText()

        self.tbl_pareto.blockSignals(True)
        self.tbl_pareto.setRowCount(len(models))
        best_idx = 0
        best_sc = float("inf")
        for i, m in enumerate(models):
            sc = m.score(crit)
            if sc < best_sc:
                best_sc = sc
                best_idx = i
            dbic = (m.bic - base_bic) if base_bic is not None else float("nan")
            vals = [
                str(m.complexity),
                str(m.n_eff_params),
                m.formula_math(True),
                f"{m.chi2:.3f}",
                f"{dbic:+.2f}" if math.isfinite(dbic) else "—",
                f"{m.aicc:.2f}",
                f"{m.mdl:.2f}",
            ]
            for c, txt in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(txt)
                if c != 2:
                    it.setTextAlignment(QtCore.Qt.AlignmentFlag.AlignRight | QtCore.Qt.AlignmentFlag.AlignVCenter)
                self.tbl_pareto.setItem(i, c, it)
        self.tbl_pareto.blockSignals(False)

        base_y = None
        if res is not None:
            if crit == "bic": base_y = res.baseline_bic
            elif crit == "aicc": base_y = res.baseline_aicc
            elif crit == "chi2": base_y = res.baseline_chi2
        self.pareto_canvas.set_data(
            models,
            selected=best_idx,
            baseline_y=base_y,
            baseline_label=res.baseline_label if res else "",
            criterion=crit,
        )
        if models:
            self._select_row(best_idx)

    def _select_row(self, row: int):
        if 0 <= row < len(self._displayed_models):
            self.tbl_pareto.selectRow(row)
            self._on_table_row(row)

    def _on_table_row(self, row: int):
        if not (0 <= row < len(self._displayed_models)):
            return
        m = self._displayed_models[row]
        self._selected_model = m
        self.pareto_canvas._selected = row
        self.pareto_canvas.update()

        lines = [
            f"{_tr('d_symb')}: {m.formula_math(False)}",
            f"{_tr('d_fit')}: {m.formula_math(True)}",
            f"LaTeX: ${m.formula_latex(False)}$",
            f"{_tr('d_metr')}: χ² = {m.chi2:.4f} | AICc = {m.aicc:.3f} | BIC = {m.bic:.3f} | MDL = {m.mdl:.3f}",
        ]
        if len(m.params):
            pstr = ", ".join(
                f"c{i} = {v:.5g} ± {se:.2g}" for i, (v, se) in enumerate(zip(m.params, m.param_se))
            )
            lines.append(f"{_tr('d_par')}: {pstr}")
        if self._is_cosmo_mode():
            lines.append(
                f"{_tr('d_nuis')}: H0 = {m.nuisance_H0:.2f} km/s/Mpc, r_d = {m.nuisance_rd:.2f} Mpc"
                + (f", M_B = {m.nuisance_M:.3f}" if m.nuisance_M != 0 else "")
            )
            if self._baselines:
                btxt = " | ".join(f"{k}: χ²={b.chi2:.2f}, BIC={b.bic:.2f}" for k, b in self._baselines.items())
                lines.append(f"{_tr('d_base')}: {btxt}")
        self.txt_details.setPlainText("\n".join(lines))
        self._refresh_preview()

    def _refresh_preview(self):
        m = self._selected_model
        if m is None or not self._probes:
            return
        mode = self.cb_preview_mode.currentIndex()
        p0 = self._probes[0]

        if mode == 0:
            # Data + smooth fitted curve for Probe 0
            y_pred, _, _ = predict_probe(
                m.expr, m.params, p0,
                model_mode=m.model_mode, constraints=m.constraints,
                H0=m.nuisance_H0, rd=m.nuisance_rd,
            )
            series = [(p0.name, p0.X[0], p0.y, p0.sigma, "#37474f", False)]
            # For smooth curves (Direct or single-observable probes), evaluate on a dense grid
            if p0.obs_types is None or len(np.unique(p0.obs_types)) == 1:
                xg = np.linspace(float(np.min(p0.X[0])), float(np.max(p0.X[0])), 200)
                ot_val = int(p0.obs_types[0]) if p0.obs_types is not None else OBS_DIRECT
                p_grid = ProbeData(
                    name="grid", X=xg, y=np.zeros_like(xg),
                    obs_types=np.full(len(xg), ot_val, dtype=np.int32),
                )
                yg, _, _ = predict_probe(
                    m.expr, m.params, p_grid,
                    model_mode=m.model_mode, constraints=m.constraints,
                    H0=m.nuisance_H0, rd=m.nuisance_rd,
                )
                if p0.marginalize_offset:
                    yg = yg + m.nuisance_M
                elif p0.marginalize_scale:
                    yg = yg * m.nuisance_bao_scale
                series.append((_tr("sym_fit"), xg, yg, None, "#e53935", True))
            else:
                series.append((_tr("sym_fit"), p0.X[0], y_pred, None, "#e53935", False))
            self.preview_canvas.set_series(_tr("fit_of").format(p0.name), series)
        elif mode == 1:
            y_pred, _, _ = predict_probe(
                m.expr, m.params, p0,
                model_mode=m.model_mode, constraints=m.constraints,
                H0=m.nuisance_H0, rd=m.nuisance_rd,
            )
            r = p0.y - y_pred
            w = (p0.L_inv @ r) if p0.L_inv is not None else (r / p0.sigma if p0.sigma is not None else r)
            self.preview_canvas.set_series(
                f"{_tr('pv_res')} ({p0.name})",
                [("L⁻¹(y - ŷ)", p0.X[0], w, None, "#1976d2", False)],
                hline=0.0,
            )
        elif mode == 2 and m.model_mode in (MODE_EZ, MODE_E2Z):
            zmax = max(float(np.max(p.X[0])) for p in self._probes)
            zg = np.linspace(0.0, zmax, 160)
            _, q, weff, _ = cosmology_diagnostics(m.expr, m.params, zg, m.model_mode, m.constraints)
            self.preview_canvas.set_series(
                _tr("pv_qw"),
                [
                    ("q(z) deceleration", zg, q, None, "#e53935", True),
                    ("w_eff(z)", zg, weff, None, "#1976d2", True),
                ],
                hline=0.0,
            )
        elif mode == 3 and m.model_mode in (MODE_EZ, MODE_E2Z):
            zmax = max(float(np.max(p.X[0])) for p in self._probes)
            zg = np.linspace(0.02, zmax, 160)
            _, _, _, om = cosmology_diagnostics(m.expr, m.params, zg, m.model_mode, m.constraints)
            self.preview_canvas.set_series(
                "Om(z) = (E²(z) - 1)/((1+z)³ - 1)",
                [("Om(z) (flat ΛCDM = const)", zg, om, None, "#2e7d32", True)],
                hline=0.30,
            )

    # ---- Export & Human-in-the-Loop actions ----
    def _lock_selected_as_template(self):
        if self._selected_model is None:
            return
        expr_s = self._selected_model.formula_math(substitute_params=False)
        self.ed_template.setText(f"({expr_s}) + [SLOT]")
        self.lbl_status.setText("Locked selected formula as template prefix; adjust generations and re-run.")

    def _plot_in_scidavis(self):
        m = self._selected_model
        if m is None or not self._probes:
            return
        try:
            p0 = self._probes[0]
            y_pred, _, _ = predict_probe(
                m.expr, m.params, p0,
                model_mode=m.model_mode, constraints=m.constraints,
                H0=m.nuisance_H0, rd=m.nuisance_rd,
            )
            r = p0.y - y_pred
            w = (p0.L_inv @ r) if p0.L_inv is not None else (r / p0.sigma if p0.sigma is not None else r)

            t = __main__.newTable("SymReg_Fit", 5, p0.n_pts)
            t.setNames(["x", "y_obs", "y_err", "y_fit", "w_resid"])
            t.setCol(1, [float(v) for v in p0.X[0]])
            t.setCol(2, [float(v) for v in p0.y])
            sig = p0.sigma if p0.sigma is not None else np.zeros(p0.n_pts)
            t.setCol(3, [float(v) for v in sig])
            t.setCol(4, [float(v) for v in y_pred])
            t.setCol(5, [float(v) for v in w])

            g = __main__.plot(t, t.name() + "_y_obs", 2)  # scatter
            layer = g.activeLayer()
            layer.insertCurve(t, t.name() + "_y_fit", 0)    # line
            layer.setTitle(f"${m.formula_latex(True)}$  ($\\chi^2={m.chi2:.2f}$)")

            if m.model_mode in (MODE_EZ, MODE_E2Z):
                zmax = max(float(np.max(p.X[0])) for p in self._probes)
                zg = np.linspace(0.0, zmax, 200)
                Ez, qz, wz, omz = cosmology_diagnostics(m.expr, m.params, zg, m.model_mode, m.constraints)
                td = __main__.newTable("SymReg_CosmoDiagnostics", 5, len(zg))
                td.setNames(["z", "E_z", "q_z", "w_eff", "Om_z"])
                td.setCol(1, [float(v) for v in zg])
                td.setCol(2, [float(v) for v in Ez])
                td.setCol(3, [float(v) for v in qz])
                td.setCol(4, [float(v) for v in wz])
                td.setCol(5, [float(v) for v in omz])
            self.lbl_status.setText("Plotted fit & diagnostics into SciDAVis project.")
        except Exception as e:
            QtWidgets.QMessageBox.warning(self, _tr("title"), str(e))

    def _export_to_note(self):
        m = self._selected_model
        if m is None or self._result is None:
            return
        cfg = self._result.config
        cosmo = m.model_mode in (MODE_EZ, MODE_E2Z)
        lines = [
            "# %% SciDAVis Physics-Informed Symbolic Regression — Reproducible Recipe",
            "import numpy as np",
            "import symreg",
            "",
            f"# Discovered formula : {m.formula_math(False)}",
            f"# Fitted parameters  : {m.params.tolist()}",
            f"# Metrics            : chi2={m.chi2:.4f}, AICc={m.aicc:.3f}, BIC={m.bic:.3f}, MDL={m.mdl:.3f}",
            f"# Template lock      : {cfg.template!r}",
            f"# Seed / Backend     : seed={cfg.seed}, backend={self._result.stats.backend_used!r}",
            "",
            "expr = symreg.parse_template(%r, %r)" % (m.formula_math(False), cfg.var_names),
            "params = np.array(%r, dtype=float)" % (m.params.tolist(),),
            "print('LaTeX:', symreg.format_expr(expr, %r, params, style='latex'))" % (cfg.var_names,),
        ]
        if cosmo:
            lines += [
                "",
                "# %% Evaluate cosmology diagnostics (E(z), q(z), w_eff(z), Om(z))",
                "z = np.linspace(0.0, 2.5, 200)",
                f"Ez, qz, weff, omz = symreg.cosmology_diagnostics(expr, params, z, model_mode={m.model_mode}, constraints={m.constraints})",
                "print('q(0) =', round(float(qz[0]), 4), 'w_eff(0) =', round(float(weff[0]), 4))",
            ]
        elif self._probes:
            x = self._probes[0].X[0]
            lines += [
                "",
                "# %% Evaluate the formula on the range of the data",
                f"x = np.linspace({float(np.min(x))!r}, {float(np.max(x))!r}, 200)",
                "probe = symreg.ProbeData(name='curve', X=x, y=np.zeros_like(x))",
                f"y = symreg.predict_probe(expr, params, probe, model_mode={m.model_mode}, constraints={m.constraints})[0]",
                "print('y(%g) = %g, y(%g) = %g' % (x[0], y[0], x[-1], y[-1]))",
            ]
        script = "\n".join(lines)
        try:
            note = __main__.newNote("SymReg_Recipe.py")
            note.setText(script)
            self.lbl_status.setText("Exported reproducible script to note 'SymReg_Recipe.py'.")
        except Exception as e:
            QtWidgets.QMessageBox.warning(self, _tr("title"), str(e))

    def _copy_latex_table(self):
        if not self._displayed_models:
            return
        base_bic = self._result.baseline_bic if self._result else None
        rows = [
            r"\begin{table}[t]",
            r"\centering",
            r"\caption{Pareto front discovered by SciDAVis-SymReg.}",
            r"\begin{tabular}{r r l r r r}",
            r"\toprule",
            r"$C$ & $k$ & Expression & $\chi^2$ & $\Delta\mathrm{BIC}$ & $\mathrm{MDL}$ \\",
            r"\midrule",
        ]
        for m in self._displayed_models:
            dbic = f"{m.bic - base_bic:+.2f}" if base_bic is not None else "--"
            rows.append(
                f"{m.complexity} & {m.n_eff_params} & ${m.formula_latex(False)}$ & "
                f"{m.chi2:.2f} & {dbic} & {m.mdl:.2f} \\\\"
            )
        rows.extend([r"\bottomrule", r"\end{tabular}", r"\end{table}"])
        QtWidgets.QApplication.clipboard().setText("\n".join(rows))
        self.lbl_status.setText("Copied LaTeX booktabs table to clipboard.")


_OPEN_DIALOG: Optional[SymRegDialog] = None


def open_dialog():
    """Show or raise the Physics-Informed Symbolic Regression workbench inside SciDAVis."""
    global _OPEN_DIALOG
    if _OPEN_DIALOG is not None:
        try:
            _OPEN_DIALOG.show()
            _OPEN_DIALOG.raise_()
            _OPEN_DIALOG.activateWindow()
            return _OPEN_DIALOG
        except RuntimeError:
            _OPEN_DIALOG = None
    _OPEN_DIALOG = SymRegDialog(_main_window())
    _OPEN_DIALOG.show()
    return _OPEN_DIALOG
