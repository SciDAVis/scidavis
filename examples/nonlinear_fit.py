"""Nonlinear regression in SciDAVis with scipy.

Fits a damped oscillation  y = A * exp(-t/tau) * cos(w*t + phi) + c  to noisy data,
prints the parameters with their errors and R^2, and plots the data with the fitted curve.

How to run:
  * IPython console (Scripts > IPython Console): paste the lines below one by one, or run
        exec(open("examples/nonlinear_fit.py").read())
  * or open the file in a note (File > New > Note), then Ctrl+J
  * or start the program with it:  scidavis -x examples/nonlinear_fit.py

To fit your own data replace the "data" block by your table:  t = table("Table1");  x = t.col(1);  y = t.col(2)
and change model() and the start values p0 to your formula.
"""
import numpy as np
from scipy.optimize import curve_fit


def model(t, A, tau, w, phi, c):
    return A * np.exp(-t / tau) * np.cos(w * t + phi) + c


# ---- data: here simulated, with noise ------------------------------------------------------
rng = np.random.default_rng(1)
t = np.linspace(0, 10, 120)
y = model(t, 2.0, 3.5, 6.0, 0.5, 0.3) + rng.normal(0, 0.08, t.size)

# ---- fit: p0 are the start values, they matter for nonlinear models ------------------------
p0 = [1.5, 3.0, 5.5, 0.0, 0.0]
popt, pcov = curve_fit(model, t, y, p0=p0)
perr = np.sqrt(np.diag(pcov))                       # standard errors of the parameters
res = y - model(t, *popt)
r2 = 1 - np.sum(res ** 2) / np.sum((y - y.mean()) ** 2)

for name, v, e in zip(["A", "tau", "w", "phi", "c"], popt, perr):
    print("%-4s = %9.4f +- %.4f" % (name, v, e))
print("R^2  = %.5f" % r2)

# ---- table and graph -----------------------------------------------------------------------
tab = newTable("fit", 4, t.size)
tab.setNames(["t", "y", "fit", "residual"])
tab.setCol(1, t)
tab.setCol(2, y)
tab.setCol(3, model(t, *popt))
tab.setCol(4, res)

g = plot(tab, "fit_y", 1)                           # data as symbols
layer = g.activeLayer()
layer.insertCurve(tab, "fit_t", "fit_fit", 0)       # fitted curve as a line
layer.setAxisTitle(2, "t, s")
layer.setAxisTitle(0, "y")
layer.setTitle(r"Nonlinear fit: $y=A\,e^{-t/\tau}\cos(\omega t+\varphi)+c$")
layer.replot()
