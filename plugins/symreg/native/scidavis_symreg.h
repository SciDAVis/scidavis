#ifndef SCIDAVIS_SYMREG_H
#define SCIDAVIS_SYMREG_H

#include <stdint.h>

#ifdef _WIN32
#  ifdef SCIDAVIS_SYMREG_BUILD
#    define SR_API __declspec(dllexport)
#  else
#    define SR_API __declspec(dllimport)
#  endif
#else
#  define SR_API __attribute__((visibility("default")))
#endif

#ifdef __cplusplus
extern "C" {
#endif

/* RPN bytecode opcodes */
enum SrOpcode {
    SR_OP_VAR   = 0,  /* arg = variable index (0..n_vars-1) */
    SR_OP_PARAM = 1,  /* arg = optimizable parameter index (0..n_params-1) */
    SR_OP_LIT   = 2,  /* literal double in lits[pc] */

    /* Binary operators */
    SR_OP_ADD   = 10,
    SR_OP_SUB   = 11,
    SR_OP_MUL   = 12,
    SR_OP_DIV   = 13,
    SR_OP_POW   = 14,

    /* Unary operators */
    SR_OP_NEG   = 20,
    SR_OP_SQRT  = 21,
    SR_OP_EXP   = 22,
    SR_OP_LOG   = 23,
    SR_OP_SIN   = 24,
    SR_OP_COS   = 25,
    SR_OP_TANH  = 26,
    SR_OP_ABS   = 27,
    SR_OP_SQ    = 28,
    SR_OP_CUBE  = 29,
    SR_OP_INV   = 30
};

/* Model interpretation mode */
enum SrModelMode {
    SR_MODE_DIRECT   = 0, /* y_hat(x) = f(x; theta) */
    SR_MODE_EZ       = 1, /* f(z; theta) represents E(z) = H(z)/H0 */
    SR_MODE_E2Z      = 2  /* f(z; theta) represents E^2(z), E(z) = sqrt(f) */
};

/* Observable type per data point */
enum SrObsType {
    SR_OBS_DIRECT = 0, /* Direct function y(x) */
    SR_OBS_HZ     = 1, /* H(z) = H0 * E(z) */
    SR_OBS_DM_RD  = 2, /* D_M(z)/r_d = (c / (H0 * r_d)) * I(z) */
    SR_OBS_DH_RD  = 3, /* D_H(z)/r_d = (c / (H0 * r_d)) / E(z) */
    SR_OBS_DV_RD  = 4, /* D_V(z)/r_d = (c / (H0 * r_d)) * (z * I(z)^2 / E(z))^(1/3) */
    SR_OBS_MU     = 5  /* mu(z) = 5 log10((1 + z_hel) * I(z)) + M_nuis */
};

/* Constraint bitflags */
enum SrConstraintFlags {
    SR_CONSTR_NONE          = 0,
    SR_CONSTR_POSITIVE      = 1 << 0, /* f(x) > 0 on domain grid */
    SR_CONSTR_MONO_INC      = 1 << 1, /* f'(x) >= 0 on domain grid */
    SR_CONSTR_MONO_DEC      = 1 << 2, /* f'(x) <= 0 on domain grid */
    SR_CONSTR_E0_EQ_1       = 1 << 3, /* soft/LM-enforced E(0) = 1 */
    SR_CONSTR_NORM_E0       = 1 << 4, /* hard structural E(z) /= E(0) */
    SR_CONSTR_PASS_ORIGIN   = 1 << 5  /* f(0) = 0 penalty */
};

typedef struct SrProgram {
    const int32_t *ops;
    const int32_t *args;
    const double  *lits;
    int32_t        n_ops;
    int32_t        n_params;
    int32_t        n_vars;
} SrProgram;

typedef struct SrProbe {
    int32_t        n_pts;
    int32_t        n_vars;     /* >= 1; for cosmology var 0 is z (HD), optional var 1 is z_hel */
    const double  *X;          /* row-major (n_vars, n_pts) */
    const double  *y;          /* length n_pts */
    const double  *sigma;      /* length n_pts (used when L_inv == NULL); may be NULL for unweighted */
    const double  *L_inv;      /* lower-triangular (n_pts x n_pts) Cholesky inverse of C; may be NULL */
    const int32_t *obs_types;  /* length n_pts; if NULL, all SR_OBS_DIRECT */
    int32_t        marginalize_offset; /* 1 for SNe Ia analytical M_nuis marginalization */
    int32_t        marginalize_scale;  /* 1 for BAO-only analytical scale s = c/(H0*r_d) */
} SrProbe;

typedef struct SrFitResult {
    int32_t status;            /* 0 = success, non-zero = failed/invalid */
    int32_t n_iters;
    int32_t n_evals;
    double  chi2;
    double  probe_chi2[8];
    double  nuisance_H0;       /* fitted H0 if applicable (km/s/Mpc) */
    double  nuisance_rd;       /* fitted r_d if applicable (Mpc) */
    double  nuisance_M;        /* analytically marginalized SNe Ia offset */
    double  nuisance_bao_scale;/* analytically marginalized BAO scale c/(H0*r_d) */
} SrFitResult;

/* Compute lower-triangular Cholesky inverse W = L^{-1} from symmetric PD matrix cov (n x n).
 * Returns 0 on success, non-zero on failure. */
SR_API int32_t sr_cholesky_whitener(int32_t n, const double *cov, double *L_inv_out);

/* Evaluate an RPN program on X (shape n_vars x n_pts, row-major).
 * Returns 0 if all outputs are finite, non-zero otherwise. */
SR_API int32_t sr_eval_rpn(
    const SrProgram *prog,
    const double    *params,
    int32_t          n_pts,
    const double    *X,
    double          *y_out);

/* Predict observables for a single probe given program, parameters, and cosmology settings.
 * Returns 0 on success, non-zero on domain error / NaN. */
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
    double          *nuisance_out);

/* Fit an RPN program against 1..8 probes jointly using GSL Levenberg-Marquardt
 * with full Cholesky covariance whitening and optional cosmology/physics constraints.
 *
 * fit_H0: 1 to optimize H0 jointly (used when HZ or joint BAO+CC probes are present)
 * fit_rd: 1 to optimize r_d jointly (used when BAO + CC are present)
 * init_H0, init_rd: initial guesses (e.g. 70.0, 147.09)
 * params_io: length prog->n_params (in: initial guess, out: optimized parameters)
 * param_se_out: optional length prog->n_params (out: 1-sigma standard errors from covariance)
 */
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
    SrFitResult     *result_out);

/* Compute cosmological derived diagnostics q(z), w_eff(z), Om(z), E(z) on a z-grid. */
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
    double          *Om_out);

#ifdef __cplusplus
}
#endif

#endif /* SCIDAVIS_SYMREG_H */
