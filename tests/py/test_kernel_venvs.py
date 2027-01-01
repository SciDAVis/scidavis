"""The console in environments made here: python -m venv and uv venv, in a folder with spaces and Cyrillic letters; nothing is downloaded."""
import os, shutil, subprocess, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *
from ext_kernel import *


def make(cmd, env):
    r = subprocess.run(cmd, capture_output=True, env=env, creationflags=0x08000000, timeout=100)
    return r.returncode == 0, r.stderr.decode("utf-8", "replace")[-500:]


def tests():
    py = find()
    if not py:
        return
    env = K.clean_environ(py)
    uv = shutil.which("uv", path=next(v for k, v in env.items() if k.upper() == "PATH"))
    A, B, C = (os.path.join(TMP, n, ".venv") for n in ("проєкт з пробілом", "uv проєкт", "empty"))
    kinds = [("venv", A, [py, "-m", "venv", "--system-site-packages", "--without-pip", A])]
    if uv:
        kinds.append(("uv", B, [uv, "venv", "--offline", "--no-config", "--system-site-packages", "--python", py, B]))
    w = S.create()
    for kind, d, cmd in kinds:
        ok, err = make(cmd, env)
        check("%s: made" % kind, ok, err)
        p = K.python_of(d)
        check("%s: recognised" % kind, K.kind_of(p) == kind and K.label(p) == os.path.basename(os.path.dirname(d)), (p, K.kind_of(p), K.label(p)))
        S.use_python(d)
        check("%s: ready" % kind, ready(), text()[-800:])
        r = run("import sys, os; print(sys.prefix != sys.base_prefix, os.path.samefile(sys.prefix, r'%s'))" % d)
        check("%s: it is this environment" % kind, "True True" in r[1], r)
        r = run("t = newTable('T_%s', 1, 3); t.setCol(1, [1, 2, 3]); print(t.col(1).sum())" % kind)
        check("%s: the project" % kind, "6.0" in r[1] and M.table("T_" + kind) is not None, r)
        remote = w.remote
        pids = [remote.proc.pid] + [int(x) for x in __import__("re").findall(r"PID=(\d+)", run("print('PID=%d' % os.getpid())")[1])]
        S.use_python("")
        until(lambda: not any(map(alive, pids)), 5)
        check("%s: no process is left (a venv starts a second one)" % kind, not any(map(alive, pids)) and len(pids) >= 2, pids)

    ok, err = make([py, "-m", "venv", "--without-pip", C], env)
    check("an empty venv", ok, err)
    QtTest.QTest.qWait(200)
    n = len(text())
    S.use_python(C)
    check("without ipykernel: back to the built-in one", until(lambda: w.remote is None, 30))
    QtTest.QTest.qWait(300)
    check("with the command to install it", "uv pip install --python" in text()[n:] and "ipykernel" in text()[n:], text()[n:])
    shutil.rmtree(TMP, ignore_errors=True)


start(tests, lang="Python")
