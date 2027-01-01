"""Runs PySR in a separate Python (a virtual environment). SciDAVis starts it as
    <venv python> -I pysr_runner.py in.json out.json
It must not import anything of SciDAVis: only the packages of its own environment are visible here.
"""
import json
import sys


def main(fin, fout):
    with open(fin, encoding="utf-8") as f:
        d = json.load(f)
    if d.get("check"):
        from importlib.metadata import version
        out = {"python": sys.version.split()[0], "pysr": version("pysr")}
    else:
        out = search(d)
    with open(fout, "w", encoding="utf-8") as f:
        json.dump(out, f)


def search(d):
    import numpy as np
    from pysr import PySRRegressor, jl
    import pysr

    X = np.asarray(d["X"], dtype=np.float64).T
    y = np.asarray(d["y"], dtype=np.float64)
    kw = {}
    if d.get("whitener_file"):
        # chi2 with the full covariance: |W (y - f)|^2, W = L^-1, C = L L^T
        W = np.load(d["whitener_file"], allow_pickle=False)
        jl.seval("const SCIDAVIS_W = Ref{Matrix{Float64}}()")
        jl.seval("scidavis_set_w(v, n) = (SCIDAVIS_W[] = permutedims(reshape(collect(Float64, v), n, n)); nothing)")
        jl.scidavis_set_w(W.ravel(), len(y))
        kw["loss_function"] = """
        function scidavis_chi2(tree, dataset::Dataset{T,L}, options)::L where {T,L}
            pred, ok = eval_tree_array(tree, dataset.X, options)
            ok || return L(Inf)
            return L(sum(abs2, Main.SCIDAVIS_W[] * (dataset.y .- pred)) / dataset.n)
        end
        """
        weights = None
    else:
        s = d.get("sigma")
        weights = None if s is None else 1.0 / np.asarray(s, dtype=np.float64) ** 2
    if d.get("X_units"):
        kw["dimensional_constraint_penalty"] = 1e5
    model = PySRRegressor(
        niterations=int(d["niterations"]), population_size=int(d["population_size"]),
        maxsize=int(d["maxsize"]), binary_operators=d["binary"], unary_operators=d["unary"],
        random_state=int(d["seed"]), deterministic=bool(d.get("deterministic", False)),
        parallelism="serial" if d.get("deterministic") else "multithreading",
        precision=64, progress=False, verbosity=0, temp_equation_file=True,
        **kw,
    )
    model.fit(X, y, weights=weights, variable_names=d["names"],
              X_units=d.get("X_units"), y_units=d.get("y_units"))
    eqs = [{"complexity": int(r.complexity), "loss": float(r.loss), "equation": str(r.equation)}
           for r in model.equations_.itertuples()]
    return {"pysr": pysr.__version__, "python": sys.version.split()[0], "equations": eqs}


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
