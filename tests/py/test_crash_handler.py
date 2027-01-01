"""Crash reports. A second copy of the program is started and really crashes; this one looks at the report. Then
copies that start normally offer the report to the user, once."""
import json, os, re, subprocess, sys, time
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *
from PyQt6 import QtCore

EXE = QtCore.QCoreApplication.applicationFilePath()
HOME = os.path.dirname(EXE)
CRASH = os.path.join(HOME, "crash")
INI = os.path.join(HOME, "scidavis.ini")

READ = "import ctypes\nctypes.string_at(0)\n"
ABORT = "import ctypes\nctypes.CDLL('ucrtbase').abort()\n"
NOWHERE = "import ctypes\nctypes.CFUNCTYPE(None)(0)()\n"
TERMINATE = "import ctypes\nctypes.CDLL('libstdc++-6.dll')._ZSt9terminatev()\n"
# waits for the box, presses a button and tells what it saw
OFFER = '''
import json, os, sys, time
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *
from PyQt6 import QtCore, QtGui, QtWidgets as W
seen = {"box": 0, "urls": []}
class Links(QtCore.QObject):
    @QtCore.pyqtSlot(QtCore.QUrl)
    def go(self, url):
        seen["urls"].append(url.toString(QtCore.QUrl.ComponentFormattingOption.FullyDecoded))
links = Links()
for scheme in ("https", "file"):
    QtGui.QDesktopServices.setUrlHandler(scheme, links, "go")
def look():
    m = W.QApplication.activeModalWidget()
    if isinstance(m, W.QMessageBox):
        seen["box"] += 1
        seen["title"], seen["text"] = m.windowTitle(), m.text()
        seen["buttons"] = [b.text().replace("&", "") for b in m.buttons()]
        [b for b in m.buttons() if b.text().replace("&", "") == %r][0].click()
def work():
    W.QApplication.clipboard().setText("before")
    t = QtCore.QTimer()
    t.timeout.connect(look)
    t.start(50)
    from PyQt6 import QtTest
    end = time.time() + 2.5                         # the box comes 1.5 s after the start
    while time.time() < end and not seen["box"]:
        QtTest.QTest.qWait(50)
    QtTest.QTest.qWait(100)
    t.stop()
    seen["clipboard"] = W.QApplication.clipboard().text()
    json.dump(seen, open(%r, "w", encoding="utf-8"))
start(work, None)
'''


def files(end=".txt"):
    return sorted(f for f in (os.listdir(CRASH) if os.path.isdir(CRASH) else []) if f.endswith(end))


def run(path, how=()):
    """A copy of the program with this script; its exit code, None when it does not end."""
    env = dict(os.environ, SCIDAVIS_TEST_OUT=tmpfile("child.out"))
    p = subprocess.Popen([EXE, *how, path], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        return p.wait(60)
    except subprocess.TimeoutExpired:
        p.kill()
        return None


def crash(script):
    path = tmpfile("crash.py")
    with open(path, "w", encoding="utf-8") as f:
        f.write(script)
    return run(path, ("-x",))


def offer(button):
    """A user opens a project; the script is in a note of it that runs by itself."""
    answer = tmpfile("offer.json")
    if os.path.exists(answer):
        os.remove(answer)
    n = M.newNote("offer")
    n.setText(OFFER % (button, answer))
    n.setAutoexec(True)
    M.rootFolder().save(tmpfile("offer.sciprj"))
    n.setAutoexec(False)
    n.setText("")
    code = run(tmpfile("offer.sciprj"))
    if not os.path.exists(answer):
        raise AssertionError("the program did not start after a crash, exit code %r" % code)
    with open(answer, encoding="utf-8") as f:
        return json.load(f)


def reports_on(on):
    s = QtCore.QSettings(INI, QtCore.QSettings.Format.IniFormat)
    s.setValue("/General/CrashReports", on)
    s.sync()


def tests():
    before = set(os.listdir(CRASH)) if os.path.isdir(CRASH) else None
    try:
        reports_on(True)
        crashes()
    finally:
        reports_on(True)
        for f in set(files("")) - (before or set()):            # or the next test is offered this report
            os.remove(os.path.join(CRASH, f))
        if before is None and os.path.isdir(CRASH) and not os.listdir(CRASH):
            os.rmdir(CRASH)


def crashes():
    made = []

    @case
    def reports():
        for name, script, code in (("a wrong address", READ, "0xC0000005"), ("a call of nothing", NOWHERE, "0xC0000005"), ("abort()", ABORT, "0xE0000002"), ("std::terminate()", TERMINATE, "0xE0000001")):
            old = files()
            exit_code = crash(script)
            check(name + ": the program ends, with an error", exit_code not in (0, None), exit_code)
            new = [f for f in files() if f not in old]
            check(name + ": one report", len(new) == 1, new)
            if not new:
                continue
            made.append(new[0])
            with open(os.path.join(CRASH, new[0]), encoding="utf-8", errors="replace") as f:
                text = f.read()
            head = text.split("Backtrace:")[0]
            check(name + ": what happened", "Exception: " + code in head, head)
            check(name + ": the version of the program", re.search(r"^Version: SciDAVis \d", head, re.M), head)
            check(name + ": the time is in the name", re.search(r"^Time: (.*)$", head, re.M).group(1).strip() == time.strftime("%Y-%m-%d %H:%M:%S", time.strptime(new[0], "crash-%Y%m%d-%H%M%S.txt")), (new, head))
            trace = text.split("Backtrace:")[1].split("#")[1:]
            check(name + ": the way through the program", len(trace) > 5 and any("scidavis.exe+0x" in l for l in trace), text[:1500])
            with open(os.path.join(CRASH, new[0][:-4] + ".dmp"), "rb") as f:
                dump = f.read()
            check(name + ": a memory dump for the developers", dump[:4] == b"MDMP" and len(dump) > 10000, (dump[:4], len(dump)))
            time.sleep(1.1)                                     # the reports are named by the second

    @case
    def switched_off():
        reports_on(False)
        old = files("")
        code = crash(READ)
        check("CrashReports=false: the program ends", code not in (0, None), code)
        check("and writes nothing", files("") == old, files(""))
        seen = offer("Close")
        check("nor asks at the next start", seen["box"] == 0, seen)
        s = QtCore.QSettings(INI, QtCore.QSettings.Format.IniFormat)
        s.sync()
        check("it stays switched off when the program saves its settings", s.value("/General/CrashReports") == "false", s.value("/General/CrashReports"))
        reports_on(True)

    @case
    def offered():
        newest = made[-1]
        with open(os.path.join(CRASH, newest), encoding="utf-8", newline="") as f:
            report = f.read().replace("\r\n", "\n")
        seen = offer("Report on GitHub")
        check("the next start tells about the crash", seen["box"] == 1 and "closed unexpectedly" in seen["title"], seen)
        check("where the last report is", newest in seen["text"], seen["text"])
        check("what can be done", sorted(seen["buttons"]) == ["Close", "Open the folder", "Report on GitHub"], seen["buttons"])
        check("the whole report is in the clipboard", seen["clipboard"].replace("\r\n", "\n") == report, seen["clipboard"][:300])
        url = seen["urls"][0] if seen["urls"] else ""
        check("a new issue is opened, once", len(seen["urls"]) == 1 and url.startswith("https://github.com/SciDAVis/scidavis/issues/new?"), seen["urls"])
        check("with the report in it", "Exception: 0xE0000001" in url and "What I was doing" in url, url[:600])
        seen = offer("Close")
        check("a report is offered once", seen["box"] == 0, seen)
        os.remove(os.path.join(CRASH, newest + ".shown"))
        seen = offer("Open the folder")
        check("the folder of the reports is opened", seen["box"] == 1 and len(seen["urls"]) == 1 and seen["urls"][0].lower().endswith(CRASH.replace("\\", "/").lower()), seen)
        check("the clipboard is not touched", seen["clipboard"] == "before", seen["clipboard"][:100])
        os.remove(os.path.join(CRASH, newest + ".shown"))
        seen = offer("Close")
        check("Close opens nothing", seen["box"] == 1 and seen["urls"] == [] and seen["clipboard"] == "before", seen)


start(tests, None)
