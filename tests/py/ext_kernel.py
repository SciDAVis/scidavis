"""Shared by the tests of the console with a kernel in another Python: which Python, waiting, running commands.
SCIDAVIS_TEST_PYTHON names the interpreter; otherwise the first one of this computer that has ipykernel."""
import os, subprocess, tempfile, time
import __main__
from PyQt6 import QtTest
from harness import check

TMP = tempfile.mkdtemp(prefix="scidavis Їжак ")
os.environ["SCIDAVIS_KERNEL_SETTINGS"] = os.path.join(TMP, "settings.json")
os.environ["SCIDAVIS_IPYTHON_HISTORY"] = os.path.join(TMP, "history.py")
import scidavisIPython as S
import scidavisKernels as K


def find():
    p = os.environ.get("SCIDAVIS_TEST_PYTHON")
    for p in [p] if p else K.installed():
        if not K.problem(K.probe(p)):
            return p
    print("no Python with ipykernel here: set SCIDAVIS_TEST_PYTHON")
    return ""


def until(f, s=30):
    end = time.monotonic() + s
    while time.monotonic() < end:
        if f():
            return True
        QtTest.QTest.qWait(20)
    return False


def text():
    return S._window._control.toPlainText()


def prompt():
    """An empty prompt waits for a command."""
    w = S._window
    return not w._executing and not w._prompt_requested and not w._starting and text().rstrip().endswith("]:")


def ready():
    w = S._window
    return until(lambda: w.remote is not None and w.remote.is_ready and prompt())


def begin(code):
    """Type a command; returns the list that gets its reply."""
    got = []
    w = S._window
    def f(m):
        got.append(m["content"])
        w.executed.disconnect(f)
    w.executed.connect(f)
    w.execute(code)
    return got


def run(code, s=30):
    """(status, the command and what was printed after it)"""
    got = begin(code)
    ok = until(lambda: got, s)
    QtTest.QTest.qWait(30)
    return got[0]["status"] if ok else "TIMEOUT", "In [".join(text().rsplit("In [", 2)[-2:])      # the console drops old lines


def alive(pid):
    out = subprocess.run(["tasklist", "/FI", "PID eq %d" % pid, "/NH"], capture_output=True, text=True, creationflags=0x08000000).stdout
    return str(pid) in out
