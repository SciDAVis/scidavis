"""The IPython kernel of the SciDAVis console in another Python (a venv, uv, conda, a system Python).

SciDAVis starts it as   <python> scidavis_kernel.py connection.json names.json
Only ipykernel is needed there; numpy is used if it is installed. Python 3.8 or newer.

table("Table1"), newTable(...), plot(...) and the objects they return are stand-ins: a call goes to
the program over the stdin channel of the kernel (the one input() uses) and the answer comes back.
"""
import base64
import collections
import datetime
import json
import signal
import sys
import threading
import time
import weakref

MARK = "\x00scidavis\x00"      # what the program looks for in an input request


class SciDAVisError(RuntimeError):
    """An error in the program that has no type of its own here."""


# ---- values <-> JSON (the same rules are in scidavisRemote.py of the program) ---------------------
def _numpy():
    return sys.modules.get("numpy")


def encode(v):
    if v is None or type(v) in (bool, int, float, str):
        return v
    if isinstance(v, RemoteObject):
        return {"__ref__": v._key}
    if type(v) is tuple:
        return {"__tuple__": [encode(x) for x in v]}
    if isinstance(v, (list, range, set, frozenset)) or type(v).__name__ in ("dict_keys", "dict_values", "map", "generator", "zip"):
        return [encode(x) for x in v]
    if isinstance(v, dict):
        return {"__dict__": [[encode(k), encode(x)] for k, x in v.items()]}
    if isinstance(v, (bytes, bytearray)):
        return {"__bytes__": base64.b64encode(bytes(v)).decode("ascii")}
    if isinstance(v, complex):
        return {"__complex__": [v.real, v.imag]}
    if isinstance(v, datetime.datetime):
        return {"__datetime__": v.isoformat()}
    if hasattr(v, "__fspath__"):
        return str(v)
    np = _numpy()
    if np is not None:
        if isinstance(v, np.generic) and not isinstance(v, (np.datetime64, np.timedelta64)):
            return encode(v.item())
        if hasattr(v, "__array__"):          # ndarray, pandas, astropy Quantity (its number, without the unit)
            a = np.asarray(v)
            if a.dtype.kind in "biufc" and a.dtype.itemsize <= 16:
                a = np.ascontiguousarray(a) if a.ndim else a
                a = a.astype(a.dtype.newbyteorder("<"), copy=False)
                return {"__array__": [a.dtype.str, list(a.shape), base64.b64encode(a.tobytes()).decode("ascii")]}
            if a.dtype.kind == "M":
                return [encode(x) for x in a.astype("datetime64[us]").tolist()]
            if a.dtype.kind in "OUS":
                return [encode(x) for x in a.tolist()]
    if isinstance(v, (int, float, str)):     # a subclass, an enum with a value
        for t in (int, float, str):
            if isinstance(v, t):
                return t(v)
    if callable(v):
        raise TypeError("a function cannot be passed to SciDAVis from this Python: %r" % (v,))
    raise TypeError("a value of type %s cannot be passed to SciDAVis" % type(v).__name__)


def decode(v):
    if isinstance(v, list):
        return [decode(x) for x in v]
    if not isinstance(v, dict):
        return v
    (k, x), = v.items()
    if k == "__obj__":
        return _object(*x)
    if k == "__array__":
        raw = base64.b64decode(x[2])
        try:
            import numpy as np
            return np.frombuffer(raw, dtype=x[0]).reshape(x[1]).copy()
        except ImportError:
            return _plain_array(x[0], x[1], raw)
    if k == "__tuple__":
        return tuple(decode(y) for y in x)
    if k == "__dict__":
        return {decode(a): decode(b) for a, b in x}
    if k == "__bytes__":
        return base64.b64decode(x)
    if k == "__complex__":
        return complex(*x)
    if k == "__datetime__":
        return datetime.datetime.fromisoformat(x)
    raise SciDAVisError("unknown answer %r" % k)


def _plain_array(dtype, shape, raw):
    """Lists instead of an array when this Python has no numpy."""
    import struct
    code = {"f8": "d", "f4": "f", "i8": "q", "i4": "i", "i2": "h", "i1": "b", "u8": "Q", "u4": "I", "u2": "H",
            "u1": "B", "b1": "?"}[dtype[1:]]
    flat = list(struct.unpack("<%d%s" % (len(raw) // struct.calcsize("<" + code), code), raw))
    for n in reversed(shape[1:]):
        flat = [flat[i:i + n] for i in range(0, len(flat), n)] if n else [[] for _ in range(shape[0])]
    return flat


# ---- the connection -------------------------------------------------------------------------------
_count = 0
_free = collections.deque()        # objects that are not used here any more: told with the next request
_kernel = None


class _whole:
    """An interrupt (Ctrl+C) in the middle of a message would leave half of it in the connection, and both sides
    would wait for ever. Here it waits for the answer of the program; the second one does not wait."""
    active = False
    pending = False

    def __enter__(self):
        _whole.active, _whole.pending = True, False

    def __exit__(self, *a):
        _whole.active = False
        if _whole.pending:
            _whole.pending = False
            raise KeyboardInterrupt


def _on_interrupt(signum, frame):
    if _whole.active and not _whole.pending:
        _whole.pending = True
        return
    raise KeyboardInterrupt


def _own_interrupt(kernel):
    """ipykernel sets the handler of interrupts before each command: set ours after it."""
    before = kernel.pre_handler_hook

    def hook():
        before()
        signal.signal(signal.SIGINT, _on_interrupt)
    kernel.pre_handler_hook = hook


def _sure_requests(kernel):
    """A question to the program (input() too) is dropped without a word when its stdin connection is not there
    yet, as just after a restart, and the kernel would wait for the answer for ever. Here it is asked again."""
    import zmq
    kernel.stdin_socket.setsockopt(zmq.ROUTER_MANDATORY, 1)      # an error instead of a lost message
    ask = kernel._input_request

    def sure(*args, **kwargs):
        end = time.monotonic() + 10
        while True:
            try:
                return ask(*args, **kwargs)
            except zmq.ZMQError as e:
                if e.errno != zmq.EHOSTUNREACH or time.monotonic() > end:
                    raise
            time.sleep(0.05)
    kernel._input_request = sure


def request(op, obj=None, name=None, args=(), kwargs=None):
    if _kernel is None:
        raise SciDAVisError("the console of SciDAVis is not connected")
    if threading.current_thread() is not threading.main_thread():
        raise SciDAVisError("the project of SciDAVis can only be used from the main thread")
    with _whole():
        r = _exchange(op, obj, name, args, kwargs)
    if r.get("out"):
        sys.stdout.write(r["out"])
    if "error" in r:
        _raise(*r["error"])
    return decode(r["value"])


def _exchange(op, obj, name, args, kwargs):
    global _count
    _count += 1
    me = _count
    q = {"id": me, "op": op, "obj": obj, "name": name, "args": [encode(a) for a in args],
         "kwargs": {k: encode(v) for k, v in (kwargs or {}).items()}, "free": []}
    while _free:
        q["free"].append(_free.popleft())
    text = json.dumps(q)
    for _ in range(20):
        try:
            answer = _kernel.raw_input(MARK + text)
        except Exception as e:
            if type(e).__name__ == "StdinNotImplementedError":
                raise SciDAVisError("the project of SciDAVis can only be used while a command of the console runs") from None
            raise
        try:
            r = json.loads(answer)
            if r["id"] == me:
                break
        except (ValueError, KeyError, TypeError):
            pass
        text = json.dumps({"id": me, "op": "again"})      # the answer to an interrupted request came first
    else:
        raise SciDAVisError("no answer from SciDAVis")
    return r


def _raise(kind, text):
    import builtins
    t = getattr(builtins, kind, None)
    if not (isinstance(t, type) and issubclass(t, Exception)) or issubclass(t, (UnicodeError, StopIteration, StopAsyncIteration)):
        t, text = SciDAVisError, "%s: %s" % (kind, text)
    if t is KeyError:
        text = text.strip("'\"")
    raise t(text)


# ---- stand-ins ------------------------------------------------------------------------------------
_types = {}        # name of a type of the program -> class here
_info = {}         # its description from the program
_alive = weakref.WeakValueDictionary()


class RemoteObject(object):
    """An object that lives in SciDAVis."""
    __slots__ = ("_key", "_text", "__weakref__")
    _mro = ()
    __iter__ = None

    def __repr__(self):
        return self._text

    def __del__(self):
        try:
            _free.append(self._key)
        except Exception:
            pass

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        return request("get", self._key, name)

    def __setattr__(self, name, value):
        if name in ("_key", "_text"):
            return object.__setattr__(self, name, value)
        raise AttributeError("%s lives in SciDAVis: it has no attribute to set, call its methods" % type(self).__name__)

    def __call__(self, *args, **kwargs):
        return request("call", self._key, None, args, kwargs)

    def __getitem__(self, i):
        return request("item", self._key, None, (i,))

    def __setitem__(self, i, v):
        request("setitem", self._key, None, (i, v))

    def __eq__(self, other):
        if not isinstance(other, RemoteObject):
            return NotImplemented
        return self._key == other._key or request("eq", self._key, None, (other,))

    def __ne__(self, other):
        r = self.__eq__(other)
        return r if r is NotImplemented else not r

    def __hash__(self):
        return hash(self._key)

    def __reduce__(self):
        raise TypeError("%s lives in SciDAVis and cannot be copied or saved" % type(self).__name__)

    def __instancecheck__(self, other):        # isinstance(t, Table)
        return isinstance(other, RemoteObject) and self._text.split()[-1].rstrip(">") in type(other)._mro


def _method(name, doc):
    def f(self, *args, **kwargs):
        return request("call", self._key, name, args, kwargs)
    f.__name__ = f.__qualname__ = name
    f.__doc__ = doc or "A method of SciDAVis"
    return f


def _type(name):
    if name not in _types:
        info = _info.get(name) or {}
        body = {n: _method(n, d) for n, d in info.get("methods", {}).items()}
        body.update(__slots__=(), _mro=tuple(info.get("mro", (name,))), __doc__=info.get("doc") or name + " of SciDAVis")
        _types[name] = type(str(name), (RemoteObject,), body)
    return _types[name]


def _object(key, kind, text, info=None):
    if info is not None:
        _info[kind] = info
    o = _alive.get(key)
    if o is None:
        o = object.__new__(_type(kind))
        o._key, o._text = key, text
        while key in _free:          # it was let go here while the program was answering
            _free.remove(key)
        _alive[key] = o
    return o


def _function(name, doc):
    def f(*args, **kwargs):
        return request("call", "@", name, args, kwargs)
    f.__name__ = f.__qualname__ = name
    f.__doc__ = doc or "A function of SciDAVis"
    return f


class _Lazy(RemoteObject):
    """A class or a module of the program: it is only asked for when it is used."""
    __slots__ = ("_name",)

    def __del__(self):
        pass


def _names(boot):
    ns = {}
    for name, doc in boot["functions"].items():
        ns[name] = _function(name, doc)
    for name, text in boot["objects"].items():
        o = object.__new__(_Lazy)
        o._key, o._text = "@" + name, text
        ns[name] = o
    return ns


def variables(limit=300):
    """For the side panel: [[name, type, value], ...] as JSON text."""
    import types
    rows = []
    ns = _kernel.shell.user_ns
    skip = {"In", "Out", "get_ipython", "exit", "quit", "open"}
    for k, v in list(ns.items()):
        if (k.startswith("_") or k in skip or _first.get(k) is v
                or isinstance(v, (types.ModuleType, types.FunctionType, types.BuiltinFunctionType, type))):
            continue
        try:
            if isinstance(v, RemoteObject):
                val = v._text
            elif hasattr(v, "shape"):
                val = "%s %s" % (getattr(v, "dtype", ""), tuple(v.shape))
            elif isinstance(v, (list, tuple, dict, set, str)):
                val = "len %d" % len(v)
            else:
                val = repr(v)
        except Exception:
            val = "<unprintable>"
        rows.append([k, type(v).__name__, val[:80]])
        if len(rows) >= limit:
            break
    return json.dumps(sorted(rows))


_first = {}


def _short_errors(shell):
    """An error of the program is shown at the line of the user, without the frames of this file."""
    get = getattr(shell, "_get_exc_info", None)
    if get is None:
        return

    def trimmed(*args, **kwargs):
        kind, value, tb = get(*args, **kwargs)
        last, t = None, tb
        while t is not None and t.tb_frame.f_code.co_filename != __file__:
            last, t = t, t.tb_next
        if t is not None and last is not None:
            last.tb_next = None
        return kind, value, tb
    shell._get_exc_info = trimmed


def main():
    global _kernel, _first
    connection, boot_file = sys.argv[1:3]
    sys.modules["scidavis_kernel"] = sys.modules["__main__"]     # __main__ becomes the module of the user
    del sys.path[0]                   # the folder of this file
    from ipykernel.kernelapp import IPKernelApp
    with open(boot_file, encoding="utf-8") as f:
        boot = json.load(f)
    _info.update(boot["types"])
    app = IPKernelApp.instance()
    sys.argv = [""]
    app.initialize(["-f", connection])
    _kernel = app.kernel
    ns = _names(boot)
    try:
        import numpy
        ns["np"] = numpy
    except Exception:                 # also a broken numpy: the console still works
        pass
    _own_interrupt(_kernel)
    _sure_requests(_kernel)
    _short_errors(app.shell)
    app.shell.user_ns.update(ns)
    app.shell.user_ns_hidden.update(ns)
    _first = dict(app.shell.user_ns)
    if "" not in sys.path:
        sys.path.insert(0, "")        # modules next to the project, as in any console
    app.start()


if __name__ == "__main__":
    main()
