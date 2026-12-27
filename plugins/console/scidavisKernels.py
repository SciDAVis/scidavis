"""Pythons for the IPython console: which ones there are, what they lack, and a kernel run by one of them.

A Python is given by its interpreter; a folder of an environment (venv, uv, conda) is accepted too.
Nothing is installed or downloaded here, and a found interpreter is started only after the user chose it.
Settings: userdata/console/kernel.json in the folder of the program.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

import zmq
from jupyter_client.channels import ZMQSocketChannel
from jupyter_client.client import KernelClient
from jupyter_client.connect import write_connection_file
from jupyter_client.launcher import launch_kernel
from PyQt6 import QtCore
import scidavisPlugins as sp
from traitlets import Type

HERE = os.path.dirname(os.path.abspath(__file__))
APP = sp.app_dir()
SCRIPT = os.path.join(HERE, "kernel", "scidavis_kernel.py")
WINDOWS = os.name == "nt"
NAMES = [".venv", "venv", "env"]
OLDEST = (3, 8)
NO_WINDOW = 0x08000000 if WINDOWS else 0


# ---- interpreters --------------------------------------------------------------------------------
def python_of(path):
    """The interpreter of an environment folder or of a path to an interpreter, "" if there is none."""
    path = (path or "").strip().strip('"')
    if not path:
        return ""
    path = os.path.abspath(os.path.expanduser(path))
    if os.path.isfile(path):
        # only an interpreter: any other program would simply be started
        m = re.fullmatch(r"python(w?)(\d[\d.]*)?(\.exe)?", os.path.basename(path), re.I)
        if not m:
            return ""
        if m[1]:                      # pythonw has no output
            other = os.path.join(os.path.dirname(path), "python.exe")
            return other if os.path.isfile(other) else ""
        return path
    for rel in (("Scripts/python.exe", "python.exe", "bin/python.exe") if WINDOWS else ("bin/python3", "bin/python")):
        p = os.path.join(path, *rel.split("/"))
        if os.path.isfile(p):
            return p
    return ""


def root_of(python):
    d = os.path.dirname(python)
    return os.path.dirname(d) if os.path.basename(d).lower() in ("scripts", "bin") else d


def read_cfg(python):
    """pyvenv.cfg of a virtual environment as a dict, {} if it is not one."""
    try:
        with open(os.path.join(root_of(python), "pyvenv.cfg"), encoding="utf-8", errors="replace") as f:
            return {k.strip().lower(): v.strip() for k, _, v in (l.partition("=") for l in f) if v}
    except OSError:
        return {}


def kind_of(python):
    cfg = read_cfg(python)
    if cfg:
        return "uv" if "uv" in cfg else "venv"
    return "conda" if os.path.isdir(os.path.join(root_of(python), "conda-meta")) else "python"


def same(a, b):
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def clean_environ(python):
    """Environment variables for another Python: without the traces of the bundled one, with its own folders in PATH."""
    app = os.path.normcase(APP)
    drop = ("VIRTUAL_ENV", "VIRTUAL_ENV_PROMPT", "CONDA_PREFIX", "CONDA_DEFAULT_ENV", "QT_API", "QT_PLUGIN_PATH", "QT_QPA_PLATFORM_PLUGIN_PATH",
            "OPENBLAS_NUM_THREADS", "MPLBACKEND")
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("PYTHON") and k.upper() not in drop}
    root = root_of(python)
    first = [os.path.dirname(python)]
    if WINDOWS:
        first.append(os.path.join(root, "Scripts"))
        if kind_of(python) == "conda":
            first += [os.path.join(root, *p) for p in (("Library", "mingw-w64", "bin"), ("Library", "usr", "bin"), ("Library", "bin"))]
    key = next((k for k in env if k.upper() == "PATH"), "PATH")
    old = [d for d in env.get(key, "").split(os.pathsep)
           if d and not (os.path.normcase(os.path.abspath(d)) + os.sep).startswith(app + os.sep)]
    env[key] = os.pathsep.join(list(dict.fromkeys(d for d in first if os.path.isdir(d))) + old)
    env["PYTHONIOENCODING"] = "utf-8"
    if kind_of(python) in ("venv", "uv"):
        env["VIRTUAL_ENV"] = root
    elif kind_of(python) == "conda":
        env["CONDA_PREFIX"] = root
    return env


_PROBE = """
import json, sys
try:
    from importlib.metadata import version
except ImportError:
    version = None
def v(n):
    try:
        return version(n)
    except Exception:
        return ""
try:
    import ipykernel
    k, why = v("ipykernel") or "?", ""
except Exception as e:
    k, why = "", "" if isinstance(e, ImportError) and getattr(e, "name", "") == "ipykernel" else "%s: %s" % (type(e).__name__, e)
print("\\n@@" + json.dumps({"version": list(sys.version_info[:3]), "bits": 64 if sys.maxsize > 2**32 else 32, "implementation": sys.implementation.name,
      "ipykernel": k, "why": why, "pip": v("pip"), "numpy": v("numpy")}))
"""


def probe(python, timeout=60):
    """What this Python is: {"version", "ipykernel", "pip", "numpy", ...} or {"error": text}. It is started for this."""
    try:
        r = subprocess.run([python, "-c", _PROBE], capture_output=True, timeout=timeout, env=clean_environ(python),
                           cwd=os.path.dirname(python), stdin=subprocess.DEVNULL, creationflags=NO_WINDOW)
    except subprocess.TimeoutExpired:
        return {"error": "no answer in %d s" % timeout}
    except OSError as e:
        return {"error": str(e)}
    out = r.stdout.decode("utf-8", "replace")
    if "\n@@" in out.replace("\r", ""):
        try:
            return json.loads(out.replace("\r", "").rsplit("\n@@", 1)[1].splitlines()[0])
        except ValueError:
            pass
    err = r.stderr.decode("utf-8", "replace").strip()
    return {"error": err[-800:] or "exit code %s" % r.returncode}


def problem(info):
    """"" if a kernel can run, else "error", "old" or "ipykernel"."""
    if "error" in info:
        return "error"
    if tuple(info["version"]) < OLDEST:
        return "old"
    return "" if info["ipykernel"] else "ipykernel"


def _q(s):
    return '"%s"' % s if re.search(r"[\s&()]", s) else s


def install_command(python, info):
    """What to type in a terminal so that a kernel can run (PowerShell needs & before a quoted program)."""
    if kind_of(python) == "conda":
        return "conda install -p %s ipykernel" % _q(root_of(python))
    if kind_of(python) == "uv" or not info.get("pip"):
        if kind_of(python) == "uv" and os.path.isfile(os.path.join(os.path.dirname(root_of(python)), "pyproject.toml")):
            return "uv add --dev ipykernel --project %s" % _q(os.path.dirname(root_of(python)))
        return "uv pip install --python %s ipykernel" % _q(python)
    p = _q(python)
    return "%s%s -m pip install ipykernel" % ("& " if WINDOWS and p[0] == '"' else "", p)


def version_text(python):
    """The version without starting the interpreter, "" if it cannot be told."""
    cfg = read_cfg(python)
    v = cfg.get("version_info") or cfg.get("version") or ""
    if v:
        return ".".join(v.split(".")[:3])
    try:
        for f in os.listdir(root_of(python)):
            m = re.fullmatch(r"python3(\d+)\.dll", f, re.I)
            if m:
                return "3." + m[1]
    except OSError:
        pass
    return ""


def _registry():
    if not WINDOWS:
        return []
    import winreg
    out = []
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
            try:
                top = winreg.OpenKey(hive, r"Software\Python", 0, winreg.KEY_READ | view)
            except OSError:
                continue
            for company in _subkeys(top):
                try:
                    c = winreg.OpenKey(top, company)
                except OSError:
                    continue
                for tag in _subkeys(c):
                    try:
                        with winreg.OpenKey(c, tag + r"\InstallPath") as k:
                            try:
                                out.append(winreg.QueryValueEx(k, "ExecutablePath")[0])
                            except OSError:
                                out.append(winreg.QueryValueEx(k, "")[0])
                    except OSError:
                        continue
    return out


def _subkeys(key):
    import winreg
    out = []
    while True:
        try:
            out.append(winreg.EnumKey(key, len(out)))
        except OSError:
            return out


def near_project(project_file, names):
    """Environments next to the project file and one folder above."""
    out = []
    if project_file:
        d = os.path.dirname(os.path.abspath(project_file))
        for folder in dict.fromkeys((d, os.path.dirname(d))):
            for n in names:
                p = python_of(os.path.join(folder, n)) if n else ""
                if p and read_cfg(p) or p and kind_of(p) == "conda":
                    out.append(p)
    return out


def installed():
    """Interpreters of this computer: PATH, the registry, uv, conda. They are not started."""
    found = [os.path.join(d.strip('"'), "python.exe" if WINDOWS else "python3")
             for d in os.environ.get("PATH", "").split(os.pathsep) if d]
    found += _registry()
    home = os.path.expanduser("~")
    uv = os.environ.get("UV_PYTHON_INSTALL_DIR") or (os.path.join(os.environ.get("APPDATA", home), "uv", "python") if WINDOWS
                                                     else os.path.join(home, ".local", "share", "uv", "python"))
    try:
        found += [os.path.join(uv, d) for d in os.listdir(uv)]
    except OSError:
        pass
    try:
        with open(os.path.join(home, ".conda", "environments.txt"), encoding="utf-8", errors="replace") as f:
            found += [l.strip() for l in f]
    except OSError:
        pass
    out, seen = [], set()
    for f in found:
        try:
            p = python_of(f) if isinstance(f, str) else ""
            # an empty python.exe in WindowsApps only opens the Microsoft Store
            if not p or WINDOWS and os.path.getsize(p) == 0:
                continue
        except (OSError, ValueError):
            continue
        key = os.path.normcase(os.path.realpath(p))
        if key not in seen and not os.path.normcase(p).startswith(os.path.normcase(APP) + os.sep):
            seen.add(key)
            out.append(p)
    return out


# ---- settings --------------------------------------------------------------------------------------
def settings_file():
    p = os.environ.get("SCIDAVIS_KERNEL_SETTINGS")       # the tests
    if p:
        return p
    from scidavisIPython import data_path
    return data_path("kernel.json")


def load():
    """{"projects": {project file: path of its Python}, "own": [paths], "near": bool, "names": [folders]}"""
    try:
        with open(settings_file(), encoding="utf-8-sig") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    if not isinstance(d, dict):
        d = {}
    text = lambda v: [x for x in v if isinstance(x, str) and x.strip()] if isinstance(v, list) else None
    names = text(d.get("names"))
    projects = d.get("projects") if isinstance(d.get("projects"), dict) else {}
    return {"projects": {k: v for k, v in projects.items() if isinstance(v, str) and v}, "own": text(d.get("own")) or [],
            "near": d.get("near") is not False, "names": NAMES[:] if names is None else names}


def save(**changes):
    d = {**load(), **changes}
    path = settings_file()
    try:
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        os.replace(path + ".tmp", path)
    except OSError:
        pass          # a read-only folder: the choice holds until the program is closed
    return d


def _project_key(project):
    return os.path.normcase(os.path.abspath(project))


def python_for(project):
    """The Python chosen for the project file, "" for the built-in one (also for a project without a file)."""
    return load()["projects"].get(_project_key(project), "") if project else ""


def remember(project, python):
    """Only this project starts with this Python; a new one starts with the built-in one."""
    if not project or python_for(project) == python:
        return
    key = _project_key(project)
    d = {k: v for k, v in load()["projects"].items() if k != key}
    if python:
        d[key] = python
    save(projects=dict(list(d.items())[-200:]))


def label(python):
    """A short name for the prompt: the project folder of .venv, else the folder of the environment or "3.13"."""
    root = root_of(python)
    if kind_of(python) == "python":
        n = version_text(python)
        return "py" + n if n else os.path.basename(root)
    n = os.path.basename(root)
    return os.path.basename(os.path.dirname(root)) or n if n.lower() in NAMES else n


# ---- the client: no threads ------------------------------------------------------------------------
# The program holds the lock of Python while it waits for events, so a thread of Python would stand still.
# The sockets are read in the event loop instead: at once when Windows tells that something came, and by a timer.
class _Channel(QtCore.QObject):
    message_received = QtCore.pyqtSignal(object)

    def __init__(self, socket, session, loop=None):
        super().__init__()
        self._ch = ZMQSocketChannel(socket, session, loop)
        self._timer = QtCore.QTimer(self)
        self._timer.timeout.connect(self.read)
        self._notify = None
        self.eager = False        # wait for the next message, see read()
        self.held = None          # a list: what is sent waits until the kernel listens (Kernel._heard)

    def start(self):
        s = self._ch.socket
        try:
            self._notify = QtCore.QSocketNotifier(s.getsockopt(zmq.FD), QtCore.QSocketNotifier.Type.Read, self)
            self._notify.activated.connect(self.read)
        except Exception:
            self._notify = None
        self._timer.start(20)

    def read(self, *_):
        """Hand over what came. One message at a time: a handler may run an event loop and come back here."""
        end = time.monotonic() + 0.05
        for n in range(200):
            s = self._ch.socket
            try:
                # after an answer the next call of a loop comes at once: wait for it a moment, that is several
                # times faster than a turn of the event loop; not longer than 0.05 s, the window must stay alive
                wait = 3 if n and self.eager and time.monotonic() < end else 0
                if s is None or not s.poll(wait, zmq.POLLIN):
                    return
                msg = self._ch._recv(flags=zmq.NOBLOCK)
            except zmq.Again:
                return
            except zmq.ZMQError:
                return
            except Exception:         # a damaged or foreign message
                continue
            self.message_received.emit(msg)

    def flush(self, timeout=1.0):
        self.read()

    def send(self, msg):
        if self.held is not None and msg["msg_type"] != "kernel_info_request":
            self.held.append(msg)
        elif self._ch.socket is not None:
            self._ch.send(msg)
            QtCore.QTimer.singleShot(0, self.read)      # the notifier may have missed an event during the send

    def release(self):
        held, self.held = self.held, None
        for m in held or ():
            self.send(m)

    def is_alive(self):
        return self._ch.is_alive()

    def closed(self):
        return not self._ch.is_alive()

    def stop(self):
        self._timer.stop()
        if self._notify is not None:
            self._notify.setEnabled(False)
            self._notify = None
        self._ch.close()

    close = stop


class _NoHeartbeat(QtCore.QObject):
    """The process itself is watched (Kernel._watch), a heartbeat is not needed."""
    kernel_died = QtCore.pyqtSignal(object)

    def __init__(self, *_):
        super().__init__()
        self.on = False

    def start(self):
        self.on = True

    def stop(self):
        self.on = False

    close = stop

    def is_alive(self):
        return self.on

    def is_beating(self):
        return True

    def pause(self):
        pass

    unpause = pause


class _Signals(QtCore.QObject):
    started_channels = QtCore.pyqtSignal()
    stopped_channels = QtCore.pyqtSignal()


class Client(KernelClient):
    shell_channel_class = Type(_Channel)
    iopub_channel_class = Type(_Channel)
    stdin_channel_class = Type(_Channel)
    control_channel_class = Type(_Channel)
    hb_channel_class = Type(_NoHeartbeat)

    def __init__(self, **kw):
        super().__init__(**kw)
        self._sig = _Signals()
        self.started_channels, self.stopped_channels = self._sig.started_channels, self._sig.stopped_channels
        self.comm_manager = None

    def start_channels(self, *a, **kw):
        super().start_channels(*a, **kw)
        self.started_channels.emit()

    def stop_channels(self):
        super().stop_channels()
        self.stopped_channels.emit()


# ---- the kernel ------------------------------------------------------------------------------------
def _sweep():
    """Folders of ended kernels: Windows may still hold the log at the end, so it is deleted at the next start."""
    top = tempfile.gettempdir()
    try:
        for n in os.listdir(top):
            d = os.path.join(top, n)
            if n.startswith("scidavis-kernel-") and os.listdir(d) == ["log.txt"]:
                shutil.rmtree(d, ignore_errors=True)
    except OSError:
        pass


def kill_tree(proc):
    """The process with all its children: python.exe of a venv only starts the real one."""
    if proc is None:
        return
    try:
        import psutil
        try:
            for c in psutil.Process(proc.pid).children(recursive=True) if proc.poll() is None else []:
                try:
                    c.kill()
                except psutil.Error:
                    pass
        except psutil.Error:
            pass
    except ImportError:
        pass
    try:
        proc.kill()
        proc.wait(5)
    except (OSError, subprocess.TimeoutExpired):
        pass


class Kernel(QtCore.QObject):
    """A kernel process, with what the console expects of a kernel manager."""
    kernel_restarted = QtCore.pyqtSignal(bool)      # died by itself?
    ready = QtCore.pyqtSignal()
    failed = QtCore.pyqtSignal(str)                 # it does not start, or dies again and again

    def __init__(self, python, cwd, names):
        super().__init__()
        self.python, self.cwd, self.names = python, cwd, names
        self.proc = self.client_ = None
        self.is_ready = False
        _sweep()
        self.dir = tempfile.mkdtemp(prefix="scidavis-kernel-")
        self.log = os.path.join(self.dir, "log.txt")
        self.deaths = []
        self._timer = QtCore.QTimer(self)
        self._timer.timeout.connect(self._watch)
        self.connection, self.cfg = write_connection_file(os.path.join(self.dir, "connection.json"), ip="127.0.0.1",
                                                          key=os.urandom(32).hex().encode())
        with open(os.path.join(self.dir, "names.json"), "w", encoding="utf-8") as f:
            f.write(names)

    def start(self):
        env = clean_environ(self.python)
        if "IPYTHONDIR" not in env:       # history and profile of IPython: with the program, not in the user's folder
            from scidavisIPython import data_path
            env["IPYTHONDIR"] = data_path()
        cwd = self.cwd if self.cwd and os.path.isdir(self.cwd) else self.dir
        with open(self.log, "ab") as log:
            self.proc = launch_kernel([self.python, SCRIPT, self.connection, os.path.join(self.dir, "names.json")],
                                      stdout=log, stderr=log, env=env, cwd=cwd, creationflags=NO_WINDOW)
        self.is_ready = False
        self._listens = set()          # "shell" and "iopub": both must work before a command is sent
        self._asked = set()
        if self.client_ is not None:
            self._hold()
        self._timer.start(300)

    def _hold(self):
        ch = self.client_.shell_channel
        if ch.held is None:
            ch.held = []
        self._asked.add(self.client_.kernel_info())

    def client(self):
        if self.client_ is None:
            c = Client()
            c.load_connection_info(self.cfg)
            c.start_channels()
            c.shell_channel.message_received.connect(lambda m: self._heard("shell", m))
            c.iopub_channel.message_received.connect(lambda m: self._heard("iopub", m))
            c.stdin_channel.eager = True
            self.client_ = c
            self._hold()
        return self.client_

    def _heard(self, channel, msg):
        if self.is_ready or msg["parent_header"].get("msg_id") not in self._asked:
            return
        self._listens.add(channel)
        if len(self._listens) == 2:
            self.is_ready = True
            self.client_.shell_channel.release()
            self.ready.emit()

    def log_text(self):
        try:
            with open(self.log, encoding="utf-8", errors="replace") as f:
                return f.read().strip()[-1500:]
        except OSError:
            return ""

    def _watch(self):
        if self.is_alive():
            if self._listens == {"shell"} and not self.is_ready:     # it answers, but its output is not heard yet
                self._asked.add(self.client_.kernel_info())
            return
        self._timer.stop()
        code = self.proc.returncode if self.proc else None
        now = time.monotonic()
        self.deaths = [t for t in self.deaths if now - t < 60] + [now]
        if not self.is_ready or len(self.deaths) > 3:
            self.failed.emit(self.log_text() or "exit code %s" % code)
            return
        try:
            self.start()
        except OSError as e:
            self.failed.emit(str(e))
            return
        self.kernel_restarted.emit(True)

    # ---- called by the console
    def is_alive(self):
        return self.proc is not None and self.proc.poll() is None

    @property
    def has_kernel(self):
        return self.proc is not None

    def interrupt_kernel(self):
        if not self.is_alive():
            return
        if WINDOWS:
            from jupyter_client.win_interrupt import send_interrupt
            send_interrupt(self.proc.win32_interrupt_event)
        else:
            import signal
            os.killpg(os.getpgid(self.proc.pid), signal.SIGINT)

    def restart_kernel(self, now=False, **kw):
        self._timer.stop()
        kill_tree(self.proc)
        self._close_event()
        try:
            self.start()
        except OSError as e:
            raise RuntimeError(str(e)) from None
        self.kernel_restarted.emit(False)

    def reset_autorestart_count(self):
        pass

    def _close_event(self):
        h = getattr(self.proc, "win32_interrupt_event", None)
        if WINDOWS and h:
            import ctypes
            ctypes.windll.kernel32.CloseHandle(h)
            self.proc.win32_interrupt_event = None

    def shutdown(self):
        """End the process and forget it; safe to call twice."""
        self._timer.stop()
        if self.client_ is not None:
            try:
                self.client_.stop_channels()
            except Exception:
                pass
        kill_tree(self.proc)
        self._close_event()
        self.proc = None
        shutil.rmtree(self.dir, ignore_errors=True)

    shutdown_kernel = lambda self, *a, **kw: self.shutdown()
