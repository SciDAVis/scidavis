#define SCIDAVIS_SYMREG_BUILD
#include "scidavis_symreg.h"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <limits>
#include <vector>

#include <gsl/gsl_blas.h>
#include <gsl/gsl_errno.h>
#include <gsl/gsl_linalg.h>
#include <gsl/gsl_matrix.h>
#include <gsl/gsl_multifit_nlinear.h>
#include <gsl/gsl_vector.h>

namespace {

constexpr double C_KM_S = 299792.458; /* speed of light in km/s */
constexpr int MAX_STACK = 64;
constexpr int GL_KNOTS  = 128;

/* 4-point Gauss-Legendre nodes & weights on [-1, 1] */
constexpr double GL4_X[4] = {
    -0.86113631159405257522,
    -0.33998104358485626480,
     0.33998104358485626480,
     0.86113631159405257522
};
constexpr double GL4_W[4] = {
     0.34785484513745385737,
     0.65214515486254614263,
     0.65214515486254614263,
     0.34785484513745385737
};

inline bool is_ok(double v) {
    return std::isfinite(v) && std::fabs(v) < 1e100;
}

/* Validate RPN program structure, stack balance, and operand indices once at entry points */
inline bool validate_program(const SrProgram *prog, int32_t max_vars = -1)
{
    if (!prog || !prog->ops || !prog->args || !prog->lits) return false;
    if (prog->n_ops <= 0 || prog->n_params < 0 || prog->n_vars < 1) return false;
    const int32_t var_limit = (max_vars > 0 && max_vars < prog->n_vars) ? max_vars : prog->n_vars;
    int sp = 0;
    for (int pc = 0; pc < prog->n_ops; ++pc) {
        const int32_t op = prog->ops[pc];
        switch (op) {
        case SR_OP_VAR:
            if (sp >= MAX_STACK || prog->args[pc] < 0 || prog->args[pc] >= var_limit)
                return false;
            sp++;
            break;
        case SR_OP_PARAM:
            if (sp >= MAX_STACK || prog->args[pc] < 0 || prog->args[pc] >= prog->n_params)
                return false;
            sp++;
            break;
        case SR_OP_LIT:
            if (sp >= MAX_STACK) return false;
            sp++;
            break;
        case SR_OP_ADD:
        case SR_OP_SUB:
        case SR_OP_MUL:
        case SR_OP_DIV:
        case SR_OP_POW:
            if (sp < 2) return false;
            sp--;
            break;
        case SR_OP_NEG:
        case SR_OP_SQRT:
        case SR_OP_EXP:
        case SR_OP_LOG:
        case SR_OP_SIN:
        case SR_OP_COS:
        case SR_OP_TANH:
        case SR_OP_ABS:
        case SR_OP_SQ:
        case SR_OP_CUBE:
        case SR_OP_INV:
            if (sp < 1) return false;
            break;
        default:
            return false;
        }
    }
    return sp == 1;
}

/* Evaluate RPN expression for a single scalar x (1-var fast path) */
inline bool eval_rpn_scalar_1d(
    const SrProgram *prog,
    const double *params,
    double x0,
    double &out)
{
    double st[MAX_STACK];
    int sp = 0;
    const int n_ops = prog->n_ops;
    const int32_t *ops = prog->ops;
    const int32_t *args = prog->args;
    const double *lits = prog->lits;

    for (int pc = 0; pc < n_ops; ++pc) {
        const int32_t op = ops[pc];
        switch (op) {
        case SR_OP_VAR:
            if (sp >= MAX_STACK || args[pc] < 0 || args[pc] >= prog->n_vars) return false;
            st[sp++] = x0;
            break;
        case SR_OP_PARAM: {
            const int32_t pidx = args[pc];
            if (sp >= MAX_STACK || !params || pidx < 0 || pidx >= prog->n_params) return false;
            st[sp++] = params[pidx];
            break;
        }
        case SR_OP_LIT:
            if (sp >= MAX_STACK) return false;
            st[sp++] = lits[pc];
            break;
        case SR_OP_ADD: {
            if (sp < 2) return false;
            double b = st[--sp];
            st[sp - 1] += b;
            break;
        }
        case SR_OP_SUB: {
            if (sp < 2) return false;
            double b = st[--sp];
            st[sp - 1] -= b;
            break;
        }
        case SR_OP_MUL: {
            if (sp < 2) return false;
            double b = st[--sp];
            st[sp - 1] *= b;
            break;
        }
        case SR_OP_DIV: {
            if (sp < 2) return false;
            double b = st[--sp];
            if (std::fabs(b) < 1e-15) return false;
            st[sp - 1] /= b;
            break;
        }
        case SR_OP_POW: {
            if (sp < 2) return false;
            double b = st[--sp];
            double a = st[sp - 1];
            if (a < 0.0) {
                double r = std::round(b);
                if (std::fabs(b - r) > 1e-9) return false;
                b = r;
            } else if (a == 0.0 && b <= 0.0) {
                return false;
            }
            if (std::fabs(b) > 50.0) return false;
            double v = std::pow(a, b);
            if (!is_ok(v)) return false;
            st[sp - 1] = v;
            break;
        }
        case SR_OP_NEG:
            if (sp < 1) return false;
            st[sp - 1] = -st[sp - 1];
            break;
        case SR_OP_SQRT: {
            if (sp < 1) return false;
            double a = st[sp - 1];
            if (a < 0.0) return false;
            st[sp - 1] = std::sqrt(a);
            break;
        }
        case SR_OP_EXP: {
            if (sp < 1) return false;
            double a = st[sp - 1];
            if (a > 120.0 || a < -120.0) return false;
            st[sp - 1] = std::exp(a);
            break;
        }
        case SR_OP_LOG: {
            if (sp < 1) return false;
            double a = st[sp - 1];
            if (a <= 1e-15) return false;
            st[sp - 1] = std::log(a);
            break;
        }
        case SR_OP_SIN:
            if (sp < 1) return false;
            st[sp - 1] = std::sin(st[sp - 1]);
            break;
        case SR_OP_COS:
            if (sp < 1) return false;
            st[sp - 1] = std::cos(st[sp - 1]);
            break;
        case SR_OP_TANH:
            if (sp < 1) return false;
            st[sp - 1] = std::tanh(st[sp - 1]);
            break;
        case SR_OP_ABS:
            if (sp < 1) return false;
            st[sp - 1] = std::fabs(st[sp - 1]);
            break;
        case SR_OP_SQ: {
            if (sp < 1) return false;
            double a = st[sp - 1];
            st[sp - 1] = a * a;
            break;
        }
        case SR_OP_CUBE: {
            if (sp < 1) return false;
            double a = st[sp - 1];
            st[sp - 1] = a * a * a;
            break;
        }
        case SR_OP_INV: {
            if (sp < 1) return false;
            double a = st[sp - 1];
            if (std::fabs(a) < 1e-15) return false;
            st[sp - 1] = 1.0 / a;
            break;
        }
        default:
            return false;
        }
        if (!is_ok(st[sp - 1])) return false;
    }
    if (sp != 1 || !is_ok(st[0])) return false;
    out = st[0];
    return true;
}

/* Evaluate RPN expression for multi-variable point index i in row-major X (n_vars x n_pts) */
inline bool eval_rpn_point_nd(
    const SrProgram *prog,
    const double *params,
    int32_t n_pts,
    const double *X,
    int32_t idx,
    double &out)
{
    double st[MAX_STACK];
    int sp = 0;
    const int n_ops = prog->n_ops;
    const int32_t *ops = prog->ops;
    const int32_t *args = prog->args;
    const double *lits = prog->lits;

    for (int pc = 0; pc < n_ops; ++pc) {
        const int32_t op = ops[pc];
        switch (op) {
        case SR_OP_VAR: {
            if (sp >= MAX_STACK) return false;
            const int32_t v = args[pc];
            if (v < 0 || v >= prog->n_vars) return false;
            st[sp++] = X[static_cast<size_t>(v) * n_pts + idx];
            break;
        }
        case SR_OP_PARAM: {
            const int32_t pidx = args[pc];
            if (sp >= MAX_STACK || !params || pidx < 0 || pidx >= prog->n_params) return false;
            st[sp++] = params[pidx];
            break;
        }
        case SR_OP_LIT:
            if (sp >= MAX_STACK) return false;
            st[sp++] = lits[pc];
            break;
        case SR_OP_ADD: {
            if (sp < 2) return false;
            double b = st[--sp];
            st[sp - 1] += b;
            break;
        }
        case SR_OP_SUB: {
            if (sp < 2) return false;
            double b = st[--sp];
            st[sp - 1] -= b;
            break;
        }
        case SR_OP_MUL: {
            if (sp < 2) return false;
            double b = st[--sp];
            st[sp - 1] *= b;
            break;
        }
        case SR_OP_DIV: {
            if (sp < 2) return false;
            double b = st[--sp];
            if (std::fabs(b) < 1e-15) return false;
            st[sp - 1] /= b;
            break;
        }
        case SR_OP_POW: {
            if (sp < 2) return false;
            double b = st[--sp];
            double a = st[sp - 1];
            if (a < 0.0) {
                double r = std::round(b);
                if (std::fabs(b - r) > 1e-9) return false;
                b = r;
            } else if (a == 0.0 && b <= 0.0) {
                return false;
            }
            if (std::fabs(b) > 50.0) return false;
            double v = std::pow(a, b);
            if (!is_ok(v)) return false;
            st[sp - 1] = v;
            break;
        }
        case SR_OP_NEG:
            if (sp < 1) return false;
            st[sp - 1] = -st[sp - 1];
            break;
        case SR_OP_SQRT: {
            if (sp < 1) return false;
            double a = st[sp - 1];
            if (a < 0.0) return false;
            st[sp - 1] = std::sqrt(a);
            break;
        }
        case SR_OP_EXP: {
            if (sp < 1) return false;
            double a = st[sp - 1];
            if (a > 120.0 || a < -120.0) return false;
            st[sp - 1] = std::exp(a);
            break;
        }
        case SR_OP_LOG: {
            if (sp < 1) return false;
            double a = st[sp - 1];
            if (a <= 1e-15) return false;
            st[sp - 1] = std::log(a);
            break;
        }
        case SR_OP_SIN:
            if (sp < 1) return false;
            st[sp - 1] = std::sin(st[sp - 1]);
            break;
        case SR_OP_COS:
            if (sp < 1) return false;
            st[sp - 1] = std::cos(st[sp - 1]);
            break;
        case SR_OP_TANH:
            if (sp < 1) return false;
            st[sp - 1] = std::tanh(st[sp - 1]);
            break;
        case SR_OP_ABS:
            if (sp < 1) return false;
            st[sp - 1] = std::fabs(st[sp - 1]);
            break;
        case SR_OP_SQ: {
            if (sp < 1) return false;
            double a = st[sp - 1];
            st[sp - 1] = a * a;
            break;
        }
        case SR_OP_CUBE: {
            if (sp < 1) return false;
            double a = st[sp - 1];
            st[sp - 1] = a * a * a;
            break;
        }
        case SR_OP_INV: {
            if (sp < 1) return false;
            double a = st[sp - 1];
            if (std::fabs(a) < 1e-15) return false;
            st[sp - 1] = 1.0 / a;
            break;
        }
        default:
            return false;
        }
        if (!is_ok(st[sp - 1])) return false;
    }
    if (sp != 1 || !is_ok(st[0])) return false;
    out = st[0];
    return true;
}

/* Evaluate E(z) according to model_mode (EZ or E2Z) and optional normalization */
inline bool eval_E_raw(
    const SrProgram *prog,
    const double *params,
    int32_t model_mode,
    double z,
    double &E_out)
{
    double val = 0.0;
    if (!eval_rpn_scalar_1d(prog, params, z, val)) return false;
    if (model_mode == SR_MODE_E2Z) {
        if (val <= 1e-8) return false;
        E_out = std::sqrt(val);
    } else {
        if (val <= 1e-6) return false;
        E_out = val;
    }
    return is_ok(E_out);
}

/* Precomputed cumulative integral table I(z) = int_0^z dz'/E(z') using
 * stretched knots near z=0 + 4-pt Gauss-Legendre + cubic Hermite interpolation */
struct ComovingIntegralTable {
    double z_max = 0.0;
    double E0 = 1.0;
    double g[GL_KNOTS + 1];
    double I[GL_KNOTS + 1];
    double dI[GL_KNOTS + 1]; /* 1 / E(g_j) */

    bool build(const SrProgram *prog, const double *params, int32_t model_mode, int32_t constraints, double zmax) {
        z_max = std::max(zmax, 1e-3);
        double e0_raw = 1.0;
        if (!eval_E_raw(prog, params, model_mode, 0.0, e0_raw)) return false;
        E0 = (constraints & SR_CONSTR_NORM_E0) ? e0_raw : 1.0;

        const double inv_E0_scale = (constraints & SR_CONSTR_NORM_E0) ? e0_raw : 1.0;
        for (int j = 0; j <= GL_KNOTS; ++j) {
            double u = static_cast<double>(j) / GL_KNOTS;
            /* Gently stretched grid for high accuracy at small z (Pantheon+ z ~ 0.001) */
            g[j] = z_max * (0.5 * u + 0.5 * u * u);
            double ej = 0.0;
            if (!eval_E_raw(prog, params, model_mode, g[j], ej)) return false;
            ej /= inv_E0_scale;
            if (ej <= 1e-6 || !is_ok(ej)) return false;
            dI[j] = 1.0 / ej;
        }
        I[0] = 0.0;
        for (int j = 0; j < GL_KNOTS; ++j) {
            double a = g[j];
            double b = g[j + 1];
            double mid = 0.5 * (a + b);
            double half = 0.5 * (b - a);
            double sum = 0.0;
            for (int q = 0; q < 4; ++q) {
                double zq = mid + half * GL4_X[q];
                double eq = 0.0;
                if (!eval_E_raw(prog, params, model_mode, zq, eq)) return false;
                eq /= inv_E0_scale;
                if (eq <= 1e-6 || !is_ok(eq)) return false;
                sum += GL4_W[q] / eq;
            }
            I[j + 1] = I[j] + half * sum;
        }
        return true;
    }

    inline double eval_I(double z) const {
        if (z <= 0.0) return 0.0;
        if (z >= z_max) return I[GL_KNOTS];
        /* Invert g(u) = z_max * (0.5*u + 0.5*u^2) => u = (-0.5 + sqrt(0.25 + 2*z/z_max)) */
        double u = -0.5 + std::sqrt(0.25 + 2.0 * (z / z_max));
        int j = static_cast<int>(u * GL_KNOTS);
        if (j < 0) j = 0;
        if (j >= GL_KNOTS) j = GL_KNOTS - 1;
        while (j > 0 && z < g[j]) --j;
        while (j < GL_KNOTS - 1 && z > g[j + 1]) ++j;

        double h = g[j + 1] - g[j];
        if (h <= 0.0) return I[j];
        double t = (z - g[j]) / h;
        double t2 = t * t;
        double t3 = t2 * t;
        double h00 =  2.0 * t3 - 3.0 * t2 + 1.0;
        double h10 =        t3 - 2.0 * t2 + t;
        double h01 = -2.0 * t3 + 3.0 * t2;
        double h11 =        t3 -       t2;
        return h00 * I[j] + h10 * h * dI[j] + h01 * I[j + 1] + h11 * h * dI[j + 1];
    }
};

/* Apply whitening: w = L_inv * r (L_inv is lower-triangular row-major n x n),
 * or w_i = r_i / sigma_i if L_inv == nullptr. */
void whiten_residuals(int32_t n, const double *L_inv, const double *sigma, const double *r, double *w) {
    if (L_inv != nullptr) {
        std::memcpy(w, r, static_cast<size_t>(n) * sizeof(double));
        gsl_matrix_const_view Lview = gsl_matrix_const_view_array(L_inv, n, n);
        gsl_vector_view wview = gsl_vector_view_array(w, n);
        gsl_blas_dtrmv(CblasLower, CblasNoTrans, CblasNonUnit, &Lview.matrix, &wview.vector);
    } else if (sigma != nullptr) {
        for (int32_t i = 0; i < n; ++i) {
            w[i] = r[i] / sigma[i];
        }
    } else {
        std::memcpy(w, r, static_cast<size_t>(n) * sizeof(double));
    }
}

/* Predict a probe and compute its whitened residuals w_out (length probe.n_pts).
 * Optionally accepts precomputed u_pre = L_inv * 1 (and uu_pre = u.u) to avoid
 * recomputing a large triangular matvec on every LM iteration. */
bool eval_probe_whitened(
    const SrProgram *prog,
    const double *params,
    int32_t model_mode,
    int32_t constraints,
    const SrProbe &probe,
    const ComovingIntegralTable *itab,
    double H0,
    double rd,
    std::vector<double> &r_buf,
    std::vector<double> &w_buf,
    std::vector<double> &u_buf,
    const std::vector<double> *u_pre,
    double uu_pre,
    double *y_pred_out,
    double *nuisance_out)
{
    const int32_t n = probe.n_pts;
    r_buf.resize(n);
    w_buf.resize(n);

    double E0_scale = 1.0;
    if (constraints & SR_CONSTR_NORM_E0) {
        if (itab != nullptr) {
            E0_scale = itab->E0;
        } else {
            double e0_raw = 1.0;
            if (!eval_E_raw(prog, params, model_mode, 0.0, e0_raw)) return false;
            E0_scale = e0_raw;
        }
    }
    const double bao_scale_fixed = C_KM_S / (H0 * rd);

    bool is_pure_sne = (probe.marginalize_offset != 0);
    bool is_pure_bao = (probe.marginalize_scale != 0);

    for (int32_t i = 0; i < n; ++i) {
        const int32_t ot = probe.obs_types ? probe.obs_types[i] : SR_OBS_DIRECT;
        double pred = 0.0;

        if (ot == SR_OBS_DIRECT) {
            if (prog->n_vars == 1) {
                if (!eval_rpn_scalar_1d(prog, params, probe.X[i], pred)) return false;
            } else {
                if (!eval_rpn_point_nd(prog, params, n, probe.X, i, pred)) return false;
            }
        } else {
            double z = probe.X[i];
            double Ez = 0.0;
            if (!eval_E_raw(prog, params, model_mode, z, Ez)) return false;
            Ez /= E0_scale;
            if (Ez <= 1e-6 || !is_ok(Ez)) return false;

            if (ot == SR_OBS_HZ) {
                pred = H0 * Ez;
            } else {
                if (!itab) return false;
                double Iz = itab->eval_I(z);
                if (Iz <= 0.0 || !is_ok(Iz)) return false;
                if (ot == SR_OBS_DM_RD) {
                    pred = (is_pure_bao ? 1.0 : bao_scale_fixed) * Iz;
                } else if (ot == SR_OBS_DH_RD) {
                    pred = (is_pure_bao ? 1.0 : bao_scale_fixed) / Ez;
                } else if (ot == SR_OBS_DV_RD) {
                    double dv = std::cbrt(z * Iz * Iz / Ez);
                    pred = (is_pure_bao ? 1.0 : bao_scale_fixed) * dv;
                } else if (ot == SR_OBS_MU) {
                    double z_hel = (probe.n_vars >= 2) ? probe.X[static_cast<size_t>(n) + i] : z;
                    double dl_dimless = (1.0 + z_hel) * Iz;
                    if (dl_dimless <= 1e-15) return false;
                    pred = 5.0 * std::log10(dl_dimless);
                } else {
                    return false;
                }
            }
        }

        if (!is_ok(pred)) return false;
        r_buf[i] = pred; /* temporarily store pred */
    }

    if (is_pure_sne) {
        /* Analytical marginalization over additive offset M_nuis:
         * r0 = y - mu0; w0 = W * r0; u = W * 1; M_hat = (u . w0) / (u . u);
         * w = w0 - M_hat * u */
        for (int32_t i = 0; i < n; ++i) {
            r_buf[i] = probe.y[i] - r_buf[i];
        }
        whiten_residuals(n, probe.L_inv, probe.sigma, r_buf.data(), w_buf.data());
        const double *u_ptr = nullptr;
        double uu = 0.0;
        if (u_pre && static_cast<int32_t>(u_pre->size()) == n && uu_pre > 1e-20) {
            u_ptr = u_pre->data();
            uu = uu_pre;
        } else {
            u_buf.assign(n, 1.0);
            std::vector<double> ones(n, 1.0);
            whiten_residuals(n, probe.L_inv, probe.sigma, ones.data(), u_buf.data());
            u_ptr = u_buf.data();
            for (int32_t i = 0; i < n; ++i) uu += u_ptr[i] * u_ptr[i];
        }
        double uw = 0.0;
        for (int32_t i = 0; i < n; ++i) {
            uw += u_ptr[i] * w_buf[i];
        }
        if (uu <= 1e-20 || !is_ok(uw)) return false;
        double M_hat = uw / uu;
        for (int32_t i = 0; i < n; ++i) {
            w_buf[i] = w_buf[i] - M_hat * u_ptr[i];
        }
        if (y_pred_out) {
            for (int32_t i = 0; i < n; ++i) {
                y_pred_out[i] = (probe.y[i] - r_buf[i]) + M_hat;
            }
        }
        if (nuisance_out) *nuisance_out = M_hat;
    } else if (is_pure_bao) {
        /* Analytical scale s = c / (H0 * r_d):
         * m = unscaled predictions (in r_buf); wm = W * m; wy = W * y;
         * s_hat = (wm . wy) / (wm . wm); w = wy - s_hat * wm */
        std::vector<double> wm(n);
        whiten_residuals(n, probe.L_inv, probe.sigma, r_buf.data(), wm.data());
        whiten_residuals(n, probe.L_inv, probe.sigma, probe.y, w_buf.data());
        double mm = 0.0, my = 0.0;
        for (int32_t i = 0; i < n; ++i) {
            mm += wm[i] * wm[i];
            my += wm[i] * w_buf[i];
        }
        if (mm <= 1e-20 || !is_ok(my)) return false;
        double s_hat = my / mm;
        if (s_hat <= 0.0) return false;
        for (int32_t i = 0; i < n; ++i) {
            w_buf[i] = w_buf[i] - s_hat * wm[i];
        }
        if (y_pred_out) {
            for (int32_t i = 0; i < n; ++i) {
                y_pred_out[i] = s_hat * r_buf[i];
            }
        }
        if (nuisance_out) *nuisance_out = s_hat;
    } else {
        if (y_pred_out) {
            std::memcpy(y_pred_out, r_buf.data(), static_cast<size_t>(n) * sizeof(double));
        }
        for (int32_t i = 0; i < n; ++i) {
            r_buf[i] = probe.y[i] - r_buf[i];
        }
        whiten_residuals(n, probe.L_inv, probe.sigma, r_buf.data(), w_buf.data());
    }

    return true;
}

struct LmContext {
    const SrProgram *prog;
    int32_t          model_mode;
    int32_t          constraints;
    int32_t          n_probes;
    const SrProbe   *probes;
    int32_t          fit_H0;
    int32_t          fit_rd;
    double           init_H0;
    double           init_rd;
    bool             needs_integral;
    double           z_max;
    double           x_min;
    double           x_max;
    int32_t          n_data_residuals;
    int32_t          n_extra_residuals;
    int32_t          n_evals;

    /* Scratch buffers */
    std::vector<double> r_buf;
    std::vector<double> w_buf;
    std::vector<double> u_buf;
    std::vector<double> pre_u[8];
    double              pre_uu[8] = {0};
    ComovingIntegralTable itab;

    /* Last successful nuisance values */
    double last_M = 0.0;
    double last_bao_scale = 0.0;
    double last_probe_chi2[8] = {0};
};

int lm_residual_cb(const gsl_vector *x, void *vctx, gsl_vector *f) {
    auto *ctx = static_cast<LmContext *>(vctx);
    ctx->n_evals++;

    const int n_p = ctx->prog->n_params;
    const double *params = x->data;

    double H0 = ctx->init_H0;
    double rd = ctx->init_rd;
    int idx_nuis = n_p;
    if (ctx->fit_H0) H0 = gsl_vector_get(x, idx_nuis++);
    if (ctx->fit_rd) rd = gsl_vector_get(x, idx_nuis++);

    /* Physical guard on cosmological nuisance parameters */
    if (ctx->fit_H0 && (H0 <= 10.0 || H0 >= 250.0)) return GSL_EDOM;
    if (ctx->fit_rd && (rd <= 30.0 || rd >= 400.0)) return GSL_EDOM;

    const ComovingIntegralTable *itab_ptr = nullptr;
    if (ctx->needs_integral) {
        if (!ctx->itab.build(ctx->prog, params, ctx->model_mode, ctx->constraints, ctx->z_max)) {
            return GSL_EDOM;
        }
        itab_ptr = &ctx->itab;
    }

    int32_t offset = 0;
    for (int32_t p = 0; p < ctx->n_probes; ++p) {
        double nuis = 0.0;
        if (!eval_probe_whitened(
                ctx->prog, params, ctx->model_mode, ctx->constraints,
                ctx->probes[p], itab_ptr, H0, rd,
                ctx->r_buf, ctx->w_buf, ctx->u_buf,
                &ctx->pre_u[p], ctx->pre_uu[p], nullptr, &nuis)) {
            return GSL_EDOM;
        }
        double pchi2 = 0.0;
        for (int32_t i = 0; i < ctx->probes[p].n_pts; ++i) {
            double wi = ctx->w_buf[i];
            if (!is_ok(wi)) return GSL_EDOM;
            gsl_vector_set(f, offset + i, wi);
            pchi2 += wi * wi;
        }
        ctx->last_probe_chi2[p] = pchi2;
        if (ctx->probes[p].marginalize_offset) ctx->last_M = nuis;
        if (ctx->probes[p].marginalize_scale)  ctx->last_bao_scale = nuis;
        offset += ctx->probes[p].n_pts;
    }

    /* Soft/LM-enforced boundary & shape constraints */
    if (ctx->constraints & SR_CONSTR_E0_EQ_1) {
        double e0 = 0.0;
        if (!eval_E_raw(ctx->prog, params, ctx->model_mode, 0.0, e0)) return GSL_EDOM;
        gsl_vector_set(f, offset++, (e0 - 1.0) * 1e3);
    }
    if (ctx->constraints & SR_CONSTR_PASS_ORIGIN) {
        double y0 = 0.0;
        if (!eval_rpn_scalar_1d(ctx->prog, params, 0.0, y0)) return GSL_EDOM;
        gsl_vector_set(f, offset++, y0 * 1e3);
    }
    if (ctx->constraints & (SR_CONSTR_POSITIVE | SR_CONSTR_MONO_INC | SR_CONSTR_MONO_DEC)) {
        constexpr int G = 32;
        double prev = 0.0;
        double pen_pos = 0.0;
        double pen_mono = 0.0;
        for (int k = 0; k < G; ++k) {
            double xk = ctx->x_min + (ctx->x_max - ctx->x_min) * (static_cast<double>(k) / (G - 1));
            double yk = 0.0;
            if (ctx->model_mode == SR_MODE_DIRECT) {
                if (!eval_rpn_scalar_1d(ctx->prog, params, xk, yk)) return GSL_EDOM;
            } else {
                if (!eval_E_raw(ctx->prog, params, ctx->model_mode, xk, yk)) return GSL_EDOM;
            }
            if ((ctx->constraints & SR_CONSTR_POSITIVE) && yk <= 0.0) {
                pen_pos += (-yk + 1e-3);
            }
            if (k > 0) {
                double diff = yk - prev;
                if ((ctx->constraints & SR_CONSTR_MONO_INC) && diff < 0.0) {
                    pen_mono += (-diff);
                }
                if ((ctx->constraints & SR_CONSTR_MONO_DEC) && diff > 0.0) {
                    pen_mono += diff;
                }
            }
            prev = yk;
        }
        if (ctx->constraints & SR_CONSTR_POSITIVE) {
            gsl_vector_set(f, offset++, pen_pos * 1e2);
        }
        if (ctx->constraints & (SR_CONSTR_MONO_INC | SR_CONSTR_MONO_DEC)) {
            gsl_vector_set(f, offset++, pen_mono * 1e2);
        }
    }

    return GSL_SUCCESS;
}

} /* anonymous namespace */

extern "C" {

SR_API int32_t sr_cholesky_whitener(int32_t n, const double *cov, double *L_inv_out) {
    if (n <= 0 || !cov || !L_inv_out) return -1;
    gsl_error_handler_t *old_handler = gsl_set_error_handler_off();

    gsl_matrix *L = gsl_matrix_alloc(n, n);
    if (!L) {
        gsl_set_error_handler(old_handler);
        return -2;
    }
    std::memcpy(L->data, cov, static_cast<size_t>(n) * n * sizeof(double));

    int status = gsl_linalg_cholesky_decomp1(L);
    if (status != GSL_SUCCESS) {
        gsl_matrix_free(L);
        gsl_set_error_handler(old_handler);
        return status;
    }

    /* Zero out upper triangle of L */
    for (int32_t i = 0; i < n; ++i) {
        for (int32_t j = i + 1; j < n; ++j) {
            gsl_matrix_set(L, i, j, 0.0);
        }
    }

    /* Solve L * W = I => W = L^{-1} */
    gsl_matrix_view W = gsl_matrix_view_array(L_inv_out, n, n);
    gsl_matrix_set_identity(&W.matrix);
    status = gsl_blas_dtrsm(CblasLeft, CblasLower, CblasNoTrans, CblasNonUnit, 1.0, L, &W.matrix);

    gsl_matrix_free(L);
    gsl_set_error_handler(old_handler);
    return status;
}

SR_API int32_t sr_eval_rpn(
    const SrProgram *prog,
    const double    *params,
    int32_t          n_pts,
    const double    *X,
    double          *y_out)
{
    if (!validate_program(prog) || !X || !y_out || n_pts <= 0) return -1;
    if (prog->n_params > 0 && !params) return -1;
    if (prog->n_vars == 1) {
        for (int32_t i = 0; i < n_pts; ++i) {
            if (!eval_rpn_scalar_1d(prog, params, X[i], y_out[i])) return -2;
        }
    } else {
        for (int32_t i = 0; i < n_pts; ++i) {
            if (!eval_rpn_point_nd(prog, params, n_pts, X, i, y_out[i])) return -2;
        }
    }
    return 0;
}

SR_API int32_t sr_predict_probe(
    const SrProgram *prog,
    const double    *params,
    int32_t          model_mode,
    int32_t          constraints,
    const SrProbe   *probe,
    double           H0,
    double           rd,
    double          *y_pred_out,
    double          *chi2_out,
    double          *nuisance_out)
{
    if (!probe || probe->n_pts <= 0 || probe->n_vars < 1 || !probe->X) return -1;
    if (!validate_program(prog, probe->n_vars)) return -1;
    if (prog->n_params > 0 && !params) return -1;
    gsl_error_handler_t *old_handler = gsl_set_error_handler_off();

    bool needs_int = false;
    double z_max = 0.0;
    for (int32_t i = 0; i < probe->n_pts; ++i) {
        int32_t ot = probe->obs_types ? probe->obs_types[i] : SR_OBS_DIRECT;
        if (ot == SR_OBS_DM_RD || ot == SR_OBS_DH_RD || ot == SR_OBS_DV_RD || ot == SR_OBS_MU) {
            needs_int = true;
        }
        if (probe->X[i] > z_max) z_max = probe->X[i];
    }

    ComovingIntegralTable itab;
    const ComovingIntegralTable *itab_ptr = nullptr;
    if (needs_int) {
        if (!itab.build(prog, params, model_mode, constraints, z_max)) {
            gsl_set_error_handler(old_handler);
            return -2;
        }
        itab_ptr = &itab;
    }

    std::vector<double> r_buf, w_buf, u_buf;
    double nuis = 0.0;
    bool ok = eval_probe_whitened(
        prog, params, model_mode, constraints, *probe, itab_ptr, H0, rd,
        r_buf, w_buf, u_buf, nullptr, 0.0, y_pred_out, &nuis);
    gsl_set_error_handler(old_handler);
    if (!ok) return -3;

    if (chi2_out) {
        double c2 = 0.0;
        for (double w : w_buf) c2 += w * w;
        *chi2_out = c2;
    }
    if (nuisance_out) *nuisance_out = nuis;
    return 0;
}

SR_API int32_t sr_fit_joint_lm(
    const SrProgram *prog,
    int32_t          model_mode,
    int32_t          constraints,
    int32_t          n_probes,
    const SrProbe   *probes,
    int32_t          fit_H0,
    int32_t          fit_rd,
    double           init_H0,
    double           init_rd,
    int32_t          max_iters,
    double          *params_io,
    double          *param_se_out,
    SrFitResult     *result_out)
{
    if (!validate_program(prog) || !probes || n_probes <= 0 || n_probes > 8 || !result_out) return -1;
    for (int32_t p = 0; p < n_probes; ++p) {
        if (probes[p].n_pts <= 0 || probes[p].n_vars < 1 || !probes[p].X
            || !validate_program(prog, probes[p].n_vars))
            return -1;
    }
    std::memset(result_out, 0, sizeof(SrFitResult));
    result_out->status = -1;
    result_out->chi2 = std::numeric_limits<double>::infinity();
    result_out->nuisance_H0 = init_H0;
    result_out->nuisance_rd = init_rd;

    gsl_error_handler_t *old_handler = gsl_set_error_handler_off();

    LmContext ctx;
    ctx.prog = prog;
    ctx.model_mode = model_mode;
    ctx.constraints = constraints;
    ctx.n_probes = n_probes;
    ctx.probes = probes;
    ctx.fit_H0 = fit_H0;
    ctx.fit_rd = fit_rd;
    ctx.init_H0 = init_H0;
    ctx.init_rd = init_rd;
    ctx.needs_integral = false;
    ctx.z_max = 0.0;
    ctx.x_min = std::numeric_limits<double>::infinity();
    ctx.x_max = -std::numeric_limits<double>::infinity();
    ctx.n_data_residuals = 0;
    ctx.n_extra_residuals = 0;
    ctx.n_evals = 0;

    for (int32_t p = 0; p < n_probes; ++p) {
        ctx.n_data_residuals += probes[p].n_pts;
        if (probes[p].marginalize_offset) {
            int32_t np = probes[p].n_pts;
            std::vector<double> ones(np, 1.0);
            ctx.pre_u[p].resize(np);
            whiten_residuals(np, probes[p].L_inv, probes[p].sigma, ones.data(), ctx.pre_u[p].data());
            double uu = 0.0;
            for (int32_t i = 0; i < np; ++i) uu += ctx.pre_u[p][i] * ctx.pre_u[p][i];
            ctx.pre_uu[p] = uu;
        }
        for (int32_t i = 0; i < probes[p].n_pts; ++i) {
            double xi = probes[p].X[i];
            if (xi < ctx.x_min) ctx.x_min = xi;
            if (xi > ctx.x_max) ctx.x_max = xi;
            if (xi > ctx.z_max) ctx.z_max = xi;
            int32_t ot = probes[p].obs_types ? probes[p].obs_types[i] : SR_OBS_DIRECT;
            if (ot == SR_OBS_DM_RD || ot == SR_OBS_DH_RD || ot == SR_OBS_DV_RD || ot == SR_OBS_MU) {
                ctx.needs_integral = true;
            }
        }
    }

    if (constraints & SR_CONSTR_E0_EQ_1) ctx.n_extra_residuals++;
    if (constraints & SR_CONSTR_PASS_ORIGIN) ctx.n_extra_residuals++;
    if (constraints & SR_CONSTR_POSITIVE) ctx.n_extra_residuals++;
    if (constraints & (SR_CONSTR_MONO_INC | SR_CONSTR_MONO_DEC)) ctx.n_extra_residuals++;

    const int32_t n_total_res = ctx.n_data_residuals + ctx.n_extra_residuals;
    const int32_t n_total_params = prog->n_params + (fit_H0 ? 1 : 0) + (fit_rd ? 1 : 0);

    /* Zero-parameter fast path: single evaluation */
    if (n_total_params == 0) {
        gsl_vector *x0 = gsl_vector_alloc(1);
        gsl_vector *f0 = gsl_vector_alloc(n_total_res);
        gsl_vector_set(x0, 0, 0.0);
        int st = lm_residual_cb(x0, &ctx, f0);
        if (st == GSL_SUCCESS) {
            double total_chi2 = 0.0;
            for (int32_t p = 0; p < n_probes; ++p) {
                result_out->probe_chi2[p] = ctx.last_probe_chi2[p];
                total_chi2 += ctx.last_probe_chi2[p];
            }
            /* Check if constraint penalty was violated */
            double pen2 = 0.0;
            for (int32_t i = ctx.n_data_residuals; i < n_total_res; ++i) {
                double v = gsl_vector_get(f0, i);
                pen2 += v * v;
            }
            result_out->status = (pen2 > 1.0) ? -4 : 0;
            result_out->chi2 = total_chi2;
            result_out->n_iters = 0;
            result_out->n_evals = ctx.n_evals;
            result_out->nuisance_M = ctx.last_M;
            result_out->nuisance_bao_scale = ctx.last_bao_scale;
        }
        gsl_vector_free(x0);
        gsl_vector_free(f0);
        gsl_set_error_handler(old_handler);
        return result_out->status;
    }

    if (n_total_res < n_total_params) {
        gsl_set_error_handler(old_handler);
        return -2;
    }

    gsl_vector *x = gsl_vector_alloc(n_total_params);
    for (int32_t i = 0; i < prog->n_params; ++i) {
        gsl_vector_set(x, i, params_io ? params_io[i] : 1.0);
    }
    int idx_n = prog->n_params;
    if (fit_H0) gsl_vector_set(x, idx_n++, init_H0);
    if (fit_rd) gsl_vector_set(x, idx_n++, init_rd);

    gsl_multifit_nlinear_fdf fdf;
    std::memset(&fdf, 0, sizeof(fdf));
    fdf.f = lm_residual_cb;
    fdf.df = nullptr; /* GSL finite-difference Jacobian */
    fdf.fvv = nullptr;
    fdf.n = static_cast<size_t>(n_total_res);
    fdf.p = static_cast<size_t>(n_total_params);
    fdf.params = &ctx;

    gsl_multifit_nlinear_parameters fdf_params = gsl_multifit_nlinear_default_parameters();
    fdf_params.trs = gsl_multifit_nlinear_trs_lm;
    fdf_params.fdtype = GSL_MULTIFIT_NLINEAR_FWDIFF;
    fdf_params.h_df = 1e-6;

    const gsl_multifit_nlinear_type *T = gsl_multifit_nlinear_trust;
    gsl_multifit_nlinear_workspace *ws = gsl_multifit_nlinear_alloc(T, &fdf_params, fdf.n, fdf.p);
    if (!ws) {
        gsl_vector_free(x);
        gsl_set_error_handler(old_handler);
        return -3;
    }

    int st = gsl_multifit_nlinear_init(x, &fdf, ws);
    if (st == GSL_SUCCESS) {
        int info = 0;
        const size_t maxit = static_cast<size_t>(max_iters > 0 ? max_iters : 45);
        st = gsl_multifit_nlinear_driver(maxit, 1e-6, 1e-6, 1e-6, nullptr, nullptr, &info, ws);

        /* Even GSL_EMAXITER produces a valid improved parameter vector */
        if (st == GSL_SUCCESS || st == GSL_EMAXITER || info > 0) {
            gsl_vector *best_x = gsl_multifit_nlinear_position(ws);
            gsl_vector *best_f = gsl_multifit_nlinear_residual(ws);

            /* Re-evaluate at best_x to refresh probe_chi2 & nuisance outputs accurately */
            int st_final = lm_residual_cb(best_x, &ctx, best_f);
            if (st_final == GSL_SUCCESS) {
                double total_chi2 = 0.0;
                for (int32_t p = 0; p < n_probes; ++p) {
                    result_out->probe_chi2[p] = ctx.last_probe_chi2[p];
                    total_chi2 += ctx.last_probe_chi2[p];
                }
                double pen2 = 0.0;
                for (int32_t i = ctx.n_data_residuals; i < n_total_res; ++i) {
                    double v = gsl_vector_get(best_f, i);
                    pen2 += v * v;
                }

                if (params_io) {
                    for (int32_t i = 0; i < prog->n_params; ++i) {
                        params_io[i] = gsl_vector_get(best_x, i);
                    }
                }
                int out_idx = prog->n_params;
                if (fit_H0) result_out->nuisance_H0 = gsl_vector_get(best_x, out_idx++);
                if (fit_rd) result_out->nuisance_rd = gsl_vector_get(best_x, out_idx++);
                result_out->nuisance_M = ctx.last_M;
                result_out->nuisance_bao_scale = ctx.last_bao_scale;

                if (param_se_out && prog->n_params > 0) {
                    gsl_matrix *J = gsl_multifit_nlinear_jac(ws);
                    gsl_matrix *covar = gsl_matrix_alloc(fdf.p, fdf.p);
                    if (covar && gsl_multifit_nlinear_covar(J, 1e-12, covar) == GSL_SUCCESS) {
                        for (int32_t i = 0; i < prog->n_params; ++i) {
                            double v = gsl_matrix_get(covar, i, i);
                            param_se_out[i] = (v > 0.0 && std::isfinite(v)) ? std::sqrt(v) : 0.0;
                        }
                    } else {
                        for (int32_t i = 0; i < prog->n_params; ++i) param_se_out[i] = 0.0;
                    }
                    if (covar) gsl_matrix_free(covar);
                }

                result_out->chi2 = total_chi2;
                result_out->n_iters = static_cast<int32_t>(gsl_multifit_nlinear_niter(ws));
                result_out->n_evals = ctx.n_evals;
                result_out->status = (pen2 > 2.0) ? -4 : 0;
            }
        }
    }

    gsl_multifit_nlinear_free(ws);
    gsl_vector_free(x);
    gsl_set_error_handler(old_handler);
    return result_out->status;
}

SR_API int32_t sr_cosmology_diagnostics(
    const SrProgram *prog,
    const double    *params,
    int32_t          model_mode,
    int32_t          constraints,
    int32_t          n_z,
    const double    *z_grid,
    double          *E_out,
    double          *q_out,
    double          *weff_out,
    double          *Om_out)
{
    if (!validate_program(prog, 1) || !z_grid || n_z <= 0) return -1;
    if (prog->n_params > 0 && !params) return -1;
    double e0 = 1.0;
    if (!eval_E_raw(prog, params, model_mode, 0.0, e0)) return -2;
    const double scale = (constraints & SR_CONSTR_NORM_E0) ? e0 : 1.0;

    for (int32_t i = 0; i < n_z; ++i) {
        double z = z_grid[i];
        double ez = 0.0;
        if (!eval_E_raw(prog, params, model_mode, z, ez)) return -3;
        ez /= scale;
        if (E_out) E_out[i] = ez;

        /* Central finite difference for dE/dz */
        double h = 1e-4 * (1.0 + std::fabs(z));
        double ep = 0.0, em = 0.0;
        double dEdz = 0.0;
        if (z - h >= 0.0 && eval_E_raw(prog, params, model_mode, z + h, ep) && eval_E_raw(prog, params, model_mode, z - h, em)) {
            dEdz = ((ep - em) / scale) / (2.0 * h);
        } else if (eval_E_raw(prog, params, model_mode, z + h, ep)) {
            dEdz = ((ep / scale) - ez) / h;
        }

        double q = -1.0 + (1.0 + z) * (dEdz / ez);
        double weff = -1.0 + (2.0 / 3.0) * (1.0 + z) * (dEdz / ez);
        double denom = std::pow(1.0 + z, 3.0) - 1.0;
        double om = (std::fabs(denom) > 1e-6) ? ((ez * ez - 1.0) / denom) : ((2.0 / 3.0) * (dEdz / ez));

        if (q_out) q_out[i] = q;
        if (weff_out) weff_out[i] = weff;
        if (Om_out) Om_out[i] = om;
    }
    return 0;
}

} /* extern "C" */
