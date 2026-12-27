"""Pythons for the console: finding, checking, settings, the dialog. No kernel is started."""
import json, os, shutil, subprocess, sys, tempfile
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *
from PyQt6 import QtCore, QtTest, QtWidgets

TMP = tempfile.mkdtemp(prefix="scidavis env Їжак ")
os.environ["SCIDAVIS_KERNEL_SETTINGS"] = os.path.join(TMP, "settings.json")
os.environ["SCIDAVIS_IPYTHON_HISTORY"] = os.path.join(TMP, "history.py")
SHOTS = os.environ.get("SCIDAVIS_SHOTS")
join = os.path.join


def fake(folder, cfg=None, sub="Scripts", exe="python.exe"):
    """An environment that is never started."""
    d = os.path.normpath(join(TMP, folder))
    os.makedirs(join(d, sub), exist_ok=True)
    open(join(d, sub, exe), "wb").write(b"MZ")
    if cfg is not None:
        open(join(d, "pyvenv.cfg"), "w").write(cfg)
    return d


def tests():
    import scidavisKernels as K

    @case
    def interpreter_of_a_path():
        v = fake("a/.venv", "home = C:\\x\nversion_info = 3.12.4.final.0\n")
        exe = join(v, "Scripts", "python.exe")
        check("folder of a venv", K.python_of(v) == exe, K.python_of(v))
        check("the interpreter itself, in quotes", K.python_of('"%s"' % exe) == exe)
        check("a plain installation", K.python_of(fake("plain", sub=".")).endswith("python.exe"))
        open(join(v, "Scripts", "pythonw.exe"), "wb").write(b"MZ")
        check("pythonw -> python", K.python_of(join(v, "Scripts", "pythonw.exe")) == exe)
        open(join(TMP, "notepad.exe"), "wb").write(b"MZ")
        for bad in ("", None, "  ", TMP, join(TMP, "none"), join(TMP, "notepad.exe"), join(v, "pyvenv.cfg"), "C:\\\x01", "?*"):
            check("not a Python: %.20r" % (bad,), K.python_of(bad) == "", K.python_of(bad))
        check("kind", K.kind_of(exe) == "venv" and K.kind_of(K.python_of(fake("u/.venv", "uv = 0.13.9\nversion_info = 3.13.1\n"))) == "uv")
        c = fake("envs/astro", sub=".")
        os.makedirs(join(c, "conda-meta"), exist_ok=True)
        check("conda", K.kind_of(K.python_of(c)) == "conda")
        check("version from pyvenv.cfg", K.version_text(exe) == "3.12.4", K.version_text(exe))
        check("label: the project of .venv, the name of the rest", K.label(exe) == "a" and K.label(K.python_of(c)) == "astro", (K.label(exe), K.label(K.python_of(c))))

    @case
    def install_commands():
        info = {"pip": "24.0"}
        v = K.python_of(join(TMP, "a/.venv"))
        check("pip in a path with spaces", K.install_command(v, info) == '& "%s" -m pip install ipykernel' % v, K.install_command(v, info))
        check("no pip: uv", K.install_command(v, {"pip": ""}).startswith("uv pip install --python"))
        u = K.python_of(join(TMP, "u/.venv"))
        check("uv", K.install_command(u, info) == 'uv pip install --python "%s" ipykernel' % u)
        open(join(TMP, "u", "pyproject.toml"), "w").close()
        check("a uv project", K.install_command(u, info).startswith("uv add --dev ipykernel --project"), K.install_command(u, info))
        check("conda", K.install_command(K.python_of(join(TMP, "envs/astro")), info).startswith("conda install -p"))

    @case
    def environment_variables():
        v = K.python_of(join(TMP, "a/.venv"))
        saved = dict(os.environ)
        try:
            os.environ.update(PYTHONHOME="bad", PYTHONPATH="bad", VIRTUAL_ENV="old", QT_API="pyqt6", MPLBACKEND="x", KEEP_ME="1",
                              PATH=os.pathsep.join([K.APP, join(K.APP, "python"), K.APP + "-other", saved["PATH"]]))
            e = K.clean_environ(v)
        finally:
            os.environ.clear()
            os.environ.update(saved)
        path = next(x for k, x in e.items() if k.upper() == "PATH").split(os.pathsep)
        check("nothing of the bundled Python", not [k for k in e if k.startswith("PYTHON") and k != "PYTHONIOENCODING"] and "QT_API" not in e, sorted(e))
        check("the rest stays", e.get("KEEP_ME") == "1" and "SYSTEMROOT" in {k.upper() for k in e})
        check("folders: of the environment first, not of the program", path[0] == os.path.dirname(v) and K.APP not in path
              and join(K.APP, "python") not in path and K.APP + "-other" in path, path[:4])
        check("VIRTUAL_ENV", e["VIRTUAL_ENV"] == join(TMP, "a", ".venv").replace("/", os.sep), e["VIRTUAL_ENV"])

    @case
    def next_to_the_project():
        p = join(TMP, "a", "work.sciprj")
        check("found", [K.kind_of(x) for x in K.near_project(p, [".venv", "venv"])] == ["venv"])
        os.makedirs(join(TMP, "a", "data"), exist_ok=True)
        check("one folder above", len(K.near_project(join(TMP, "a", "data", "w.sciprj"), [".venv"])) == 1)
        check("own names only", K.near_project(p, ["other"]) == [] and K.near_project(p, []) == [] and K.near_project(p, [""]) == [])
        check("no project", K.near_project("", [".venv"]) == [])
        fake("b/env")       # no pyvenv.cfg
        check("a folder that is not an environment", K.near_project(join(TMP, "b", "w"), ["env"]) == [])

    @case
    def on_this_computer():
        real = subprocess.run, subprocess.Popen
        started = []
        subprocess.run = subprocess.Popen = lambda *a, **k: started.append(a)
        try:
            found = K.installed()
        finally:
            subprocess.run, subprocess.Popen = real
        check("nothing is started while searching", not started, started)
        check("no doubles, no empty Store links", len({os.path.normcase(os.path.realpath(p)) for p in found}) == len(found)
              and all(os.path.getsize(p) for p in found), found)

    @case
    def settings():
        d = K.load()
        check("defaults", d == {"projects": {}, "own": [], "near": True, "names": [".venv", "venv", "env"]}, d)
        K.save(projects={"p": "x"}, names=["мій env"])
        check("saved", K.load()["projects"] == {"p": "x"} and K.load()["names"] == ["мій env"])
        K.save(names=[])
        check("no names is a choice", K.load()["names"] == [])
        for text in ("", "{", "[]", "null", '{"projects": 5, "own": "a", "near": "x", "names": [1, null, "ok", ""]}', "\x00"):
            open(K.settings_file(), "w").write(text)
            d = K.load()
            check("damaged settings %.12r" % text, d["projects"] == {} and d["own"] == [] and d["near"] is True and all(isinstance(n, str) and n for n in d["names"]), d)
        keep = os.environ["SCIDAVIS_KERNEL_SETTINGS"]
        os.environ["SCIDAVIS_KERNEL_SETTINGS"] = join(TMP, "no", "such", "f.json")
        K.save(projects={"p": "y"})
        os.environ["SCIDAVIS_KERNEL_SETTINGS"] = keep
        check("a folder that cannot be written is no error", True)
        os.remove(keep)

    @case
    def python_of_a_project():
        a, b = join(TMP, "one.sciprj"), join(TMP, "two.sciprj")
        open(K.settings_file(), "w").write('{"current": "old.exe"}')
        check("the last used one of older versions is not taken", K.python_for("") == K.python_for(a) == "")
        K.remember("", "x")
        check("a project without a file is not remembered", K.load()["projects"] == {})
        K.remember(a, "x")
        check("only for its project", (K.python_for(a), K.python_for(b), K.python_for("")) == ("x", "", ""))
        K.remember(a, "")
        check("the built-in one again", K.load()["projects"] == {})
        for i in range(205):
            K.remember(join(TMP, "%d.sciprj" % i), "x")
        check("the list does not grow for ever", len(K.load()["projects"]) == 200 and K.python_for(join(TMP, "204.sciprj")) == "x")
        os.remove(K.settings_file())

    @case
    def check_of_a_python():
        i = K.probe(K.python_of(join(TMP, "a/.venv")))
        check("a damaged python.exe", K.problem(i) == "error" and i["error"], i)
        i = K.probe(join(TMP, "none.exe"))
        check("no file", K.problem(i) == "error")
        check("too old", K.problem({"version": [3, 7, 9], "ipykernel": "6"}) == "old")
        check("no ipykernel", K.problem({"version": [3, 12, 0], "ipykernel": ""}) == "ipykernel")
        check("good", K.problem({"version": [3, 8, 0], "ipykernel": "6"}) == "")

    @case
    def dialog():
        started = []
        real = K.probe
        answers = {"a": {"version": [3, 12, 4], "ipykernel": "", "pip": "24", "numpy": "", "why": ""}}
        K.probe = lambda p, **k: started.append(p) or answers.get(K.label(p), {"error": "broken"})
        try:
            import scidavisKernelDialog as D
            import scidavisIPython as S
            M.rootFolder().save(join(TMP, "a", "work.sciprj"))
            D.project_file = lambda: join(TMP, "a", "work.sciprj")
            d = D.show()
            col = lambda c: [d.tree.topLevelItem(i).text(c) for i in range(d.tree.topLevelItemCount())]
            check("built-in first, the one of the project is offered", col(4)[0] == "" and "a" in col(0), col(0))
            check("nothing was started by opening the dialog", not started, started)
            check("built-in is chosen", d.path() == "" and not d.b["check"].isEnabled() and not d.b["remove"].isEnabled())
            n = col(0).index("a")
            d.tree.setCurrentItem(d.tree.topLevelItem(n))
            check("told that it was not checked", "«" in d.msg.toPlainText() or '"' in d.msg.toPlainText(), d.msg.toPlainText())
            d.b["use"].click()
            check("no ipykernel: the command is shown, the console stays", "-m pip install ipykernel" in d.msg.toPlainText() and S.current_python() == "", d.msg.toPlainText())
            check("the choice is not remembered", K.load()["projects"] == {})
            d.near.setChecked(False)
            check("no search near the project", "a" not in col(0) and K.load()["near"] is False, col(0))
            d.near.setChecked(True)
            d.names.setText(" foo , .venv,, ")
            d.names.editingFinished.emit()
            check("own names of folders", K.load()["names"] == ["foo", ".venv"] and "a" in col(0))
            d.add(join(TMP, "envs", "astro"))
            check("added to the list and chosen", len(K.load()["own"]) == 1 and K.label(d.path()) == "astro" and d.b["remove"].isEnabled())
            d.add(join(TMP, "envs", "astro", "python.exe"))
            check("not added twice", len(K.load()["own"]) == 1)
            d.b["check"].click()
            check("an error is shown", "broken" in d.msg.toPlainText(), d.msg.toPlainText())
            d.add(TMP)
            check("a folder without Python", TMP in d.msg.toPlainText() and len(K.load()["own"]) == 1)
            shutil.rmtree(join(TMP, "envs", "astro"))
            d.fill()
            check("a vanished one stays in the list as not found", "astro" in " ".join(col(4)) and not K.python_of(K.load()["own"][0]), col(2))
            n = next(i for i, p in enumerate(col(4)) if "astro" in p)
            d.tree.setCurrentItem(d.tree.topLevelItem(n))
            d.b["use"].click()
            check("using it is refused", S.current_python() == "")
            d.b["remove"].click()
            check("removed", K.load()["own"] == [] and not any("astro" in p for p in col(4)))
            QtTest.QTest.qWait(200)
            if SHOTS:
                d.grab().save(join(SHOTS, "kernel-dialog.png"))
            d.close()
        finally:
            K.probe = real

    shutil.rmtree(TMP, ignore_errors=True)


start(tests, lang="Python")
