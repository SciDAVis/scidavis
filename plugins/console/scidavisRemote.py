"""The program's side of a console whose kernel runs in another Python (see kernel/scidavis_kernel.py).

Server.answer(text) does one request of the kernel - call a function, a method, read an attribute -
and returns the JSON answer. Objects of the program do not leave it: the kernel gets a key for them.
"""
import base64
import contextlib
import datetime
import enum
import inspect
import io
import json
import types

import __main__

MARK = "\x00scidavis\x00"
_SKIP = {"app", "In", "Out", "exit", "quit"}


def _doc(f):
    d = getattr(f, "__doc__", None)
    return d.strip()[:1500] if isinstance(d, str) else ""


def describe(cls):
    """The methods of a class, for completion and help in the kernel."""
    methods = {}
    for n in dir(cls):
        if n.startswith("_"):
            continue
        try:
            m = getattr(cls, n)
        except Exception:
            continue
        if callable(m) and not isinstance(m, type):
            methods[n] = _doc(m)
    return {"doc": _doc(cls), "methods": methods, "mro": [c.__name__ for c in cls.__mro__ if c is not object]}


def namespace():
    """What the kernel gets: the functions of the program and its classes, not numpy, scipy or helpers of Python."""
    functions, objects = {}, {}
    sc = __main__.scidavis
    for n, v in vars(__main__).items():
        if n.startswith("_") or n in _SKIP:
            continue
        if isinstance(v, type):
            if getattr(sc, n, None) is v:
                objects[n] = "<class of SciDAVis %s>" % n
        elif isinstance(v, (types.FunctionType, types.BuiltinMethodType)) or type(v).__name__ == "methoddescriptor":
            mod = getattr(v, "__module__", None) or ""
            owner = getattr(v, "__self__", None)
            if owner is sc.app or mod in ("__main__", "scidavis") or mod.startswith("scidavisUtil"):
                functions[n] = _doc(v)
    for n in ("scidavis", "app", "QtGui", "QtCore", "Qt"):
        if n == "app" or hasattr(__main__, n):
            objects[n] = "<%s of SciDAVis>" % n
    return functions, objects


def boot():
    """The text of names.json for the kernel."""
    functions, objects = namespace()
    kinds = {}
    for n in objects:
        c = getattr(__main__.scidavis, n, None)
        if isinstance(c, type):
            kinds[c.__name__] = describe(c)
    return json.dumps({"functions": functions, "objects": objects, "types": kinds})


class Server:
    def __init__(self):
        self.objects = {}        # key -> object
        self.keys = {}           # id(object) -> key; the object is held above, so the id stays its own
        self.alive = {}          # key -> [bool], see _token
        self.owner = None        # the token of the object whose method is being called
        self.count = 0
        self.told = set()        # types that the kernel knows
        self.last = (None, None)

    def _key(self, o):
        k = self.keys.get(id(o))
        if k is None:
            self.count += 1
            k = self.count
            self.objects[k], self.keys[id(o)] = o, k
            self.alive[k] = self._token(o)
        return k

    def _token(self, o):
        """[True], [False] once the window is deleted: its Python object does not know that, and a call would
        crash the program. What is not a QObject (a curve, a column) lives as long as the object it came from."""
        try:
            token = [True]
            o.destroyed.connect(lambda *_: token.__setitem__(0, False))
            return token
        except (AttributeError, TypeError, RuntimeError):
            return self.owner or [True]

    def _free(self, k):
        o = self.objects.pop(k, None)
        self.alive.pop(k, None)
        if o is not None:
            self.keys.pop(id(o), None)

    def _get(self, k):
        if isinstance(k, str) and k.startswith("@"):
            n = k[1:]
            return __main__.scidavis.app if n == "app" else getattr(__main__, n)
        if k not in self.objects:
            raise RuntimeError("this object is not known to the program any more, get it again")
        if not self.alive[k][0]:
            raise RuntimeError("this window (or what it belongs to) has been deleted in SciDAVis")
        return self.objects[k]

    # ---- values
    def encode(self, v):
        if v is None or type(v) in (bool, int, float, str):
            return v
        if type(v) is list:
            return [self.encode(x) for x in v]
        if type(v) is tuple:
            return {"__tuple__": [self.encode(x) for x in v]}
        if type(v) is dict:
            return {"__dict__": [[self.encode(k), self.encode(x)] for k, x in v.items()]}
        if isinstance(v, (bytes, bytearray)):
            return {"__bytes__": base64.b64encode(bytes(v)).decode("ascii")}
        if type(v) is complex:
            return {"__complex__": [v.real, v.imag]}
        if isinstance(v, datetime.datetime):
            return {"__datetime__": v.isoformat()}
        if type(v).__name__ == "QDateTime" and v.isValid():
            return {"__datetime__": v.toPyDateTime().isoformat()}
        try:
            import numpy as np
        except ImportError:
            np = None
        if np is not None:
            if isinstance(v, np.generic):
                return self.encode(v.item())
            if isinstance(v, np.ndarray):
                if v.dtype.kind in "biufc" and v.dtype.itemsize <= 16:
                    a = np.ascontiguousarray(v) if v.ndim else v
                    return {"__array__": [a.dtype.str, list(a.shape), base64.b64encode(a.tobytes()).decode("ascii")]}
                return self.encode(v.tolist())
        return self._reference(v)

    def _reference(self, v):
        kind = type(v).__name__
        text = None
        if isinstance(v, type):
            text = "<class of SciDAVis %s>" % v.__name__
        elif isinstance(v, enum.Enum):
            text = str(v)
        elif hasattr(v, "name") and callable(v.name):
            try:
                text = "<%s %s of SciDAVis>" % (kind, v.name())
            except Exception:
                pass
        ref = [self._key(v), kind, text or "<%s of SciDAVis>" % kind]
        if kind not in self.told:
            self.told.add(kind)
            ref.append(describe(type(v)))
        return {"__obj__": ref}

    def decode(self, v):
        if isinstance(v, list):
            return [self.decode(x) for x in v]
        if not isinstance(v, dict):
            return v
        (k, x), = v.items()
        if k == "__ref__":
            return self._get(x)
        if k == "__array__":
            import numpy as np
            return np.frombuffer(base64.b64decode(x[2]), dtype=x[0]).reshape(x[1]).copy()
        if k == "__tuple__":
            return tuple(self.decode(y) for y in x)
        if k == "__dict__":
            return {self.decode(a): self.decode(b) for a, b in x}
        if k == "__bytes__":
            return base64.b64decode(x)
        if k == "__complex__":
            return complex(*x)
        if k == "__datetime__":
            return datetime.datetime.fromisoformat(x)
        raise ValueError("unknown value %r" % k)

    # ---- requests
    def _call(self, f, args, kwargs):
        try:
            return f(*args, **kwargs)
        except TypeError:
            # "#ff0000" where a colour is wanted. Only for the functions of the program itself: they
            # check the types of all arguments before they do anything
            if not inspect.isbuiltin(f) and type(f).__name__ != "wrappertype":
                raise
            from PyQt6 import QtGui
            new = [QtGui.QColor(a) if isinstance(a, str) and QtGui.QColor(a).isValid() else a for a in args]
            if all(a is b for a, b in zip(new, args)):
                raise
            try:
                return f(*new, **kwargs)
            except TypeError:
                pass
            raise

    def _do(self, q):
        op = q["op"]
        for k in q.get("free", ()):
            self._free(k)
        self.owner = self.alive.get(q["obj"]) if not isinstance(q["obj"], str) else None
        if op == "call" and q["obj"] == "@":
            f = getattr(__main__, q["name"])
        else:
            f = self._get(q["obj"])
            if q.get("name"):
                if q["name"].startswith("_"):
                    raise AttributeError(q["name"])
                f = getattr(f, q["name"])
        if op == "get":
            return f
        args = [self.decode(a) for a in q.get("args", ())]
        if op == "call":
            return self._call(f, args, {k: self.decode(v) for k, v in q.get("kwargs", {}).items()})
        if op == "item":
            return f[args[0]]
        if op == "setitem":
            f[args[0]] = args[1]
            return None
        if op == "eq":
            return bool(f == args[0])
        raise ValueError("unknown request %r" % op)

    def answer(self, text):
        q = {}
        out = io.StringIO()
        try:
            q = json.loads(text)
            if q["op"] == "again":
                if self.last[0] == q["id"]:
                    return self.last[1]
                raise RuntimeError("the answer was lost, repeat the command")
            with contextlib.redirect_stdout(out):
                r = {"value": self.encode(self._do(q))}
        except Exception as e:
            r = {"error": [type(e).__name__, str(e)]}
        r["id"] = q.get("id") if isinstance(q, dict) else None
        if out.getvalue():
            r["out"] = out.getvalue()
        a = json.dumps(r)
        self.last = (r["id"], a)
        return a
