"""A graph, a layer, a curve or the table is deleted while a dialog of the graph is open; then everything in the
dialog is pressed. Each case is a process of its own (dialog_case.py): a crash ends only that one.
A dialog without its graph must close: one that stays open may work with freed memory without a crash."""
import os, subprocess, sys, time
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *
from PyQt6 import QtCore, QtTest

MODELESS = ["showCurvesDialog", "showGeneralPlotDialog", "showCurveRangeDialog", "addFunctionCurve", "showFunctionDialog",
            "showFitPolynomDialog", "showIntegrationDialog", "showInterpolationDialog", "showExpDecayDialog"]
MODAL = ["showFitDialog", "showFFTDialog", "lowPassFilterDialog", "showSmoothSavGolDialog", "showAxisDialog",
         "showPlotAssociations=0", "showDataSetDialog=gauss"]
CASES = {s + "+" + a: "CLOSED with it" for s in MODELESS + MODAL for a in ("closeGraph", "removeLayer")}
CASES.update({s + "+" + a: "SURVIVED" for s in MODELESS for a in ("removeCurve", "closeTable")})
CASES.update({"showLayerDialog+closeGraph": "CLOSED with it", "showLayerDialog+removeLayer": "SURVIVED",
              "showPlot3dDialog+closeGraph": "CLOSED with it", "showPlotGeometryDialog+removeLayer": "SURVIVED",
              "showTitleDialog+removeLayer": "SURVIVED"})


def tests():
    exe = QtCore.QCoreApplication.applicationFilePath()
    here = os.environ["SCIDAVIS_TESTS_DIR"]
    todo, running = list(CASES), {}
    while todo or running:
        while todo and len(running) < 5:
            c = todo.pop(0)
            log = tmpfile("dialog-" + c.replace("=", "-") + ".txt")
            env = dict(os.environ, CASE=c, OUT=log, QT_QPA_PLATFORM="offscreen")
            running[c] = subprocess.Popen([exe, "-x", os.path.join(here, "dialog_case.py")], env=env, cwd=os.path.dirname(exe),
                                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL), time.monotonic(), log
        for c, (p, t, log) in list(running.items()):
            if p.poll() is None and time.monotonic() - t < 40:
                continue
            hung = p.poll() is None
            if hung:
                p.kill()
            del running[c]
            text = open(log, encoding="utf-8").read() if os.path.exists(log) else ""
            ok = not hung and p.returncode == 0 and CASES[c] in text
            check(c + (": closes" if CASES[c][0] == "C" else ": works on"), ok,
                  "%s, exit code %s, log: %s" % ("hung" if hung else "ended", p.returncode, text[-400:]))
            if os.path.exists(log):
                os.remove(log)
        QtTest.QTest.qWait(50)


start(tests, lang="Python")
