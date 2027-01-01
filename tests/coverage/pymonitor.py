"""Which lines of the Python parts were executed: harness.py starts it when SCIDAVIS_COVERAGE names a folder."""
import json, os, sys


def start(folder):
    mon, tool, seen = sys.monitoring, sys.monitoring.COVERAGE_ID, {}

    def line(code, n):
        f = code.co_filename.replace("\\", "/")
        if "/pylib/" in f or "/plugins/" in f:
            seen.setdefault(f, set()).add(n)
        return mon.DISABLE              # once is enough: almost no loss of speed

    def save():
        with open(os.path.join(folder, "%d.json" % os.getpid()), "w", encoding="utf-8") as f:
            json.dump({k: sorted(v) for k, v in seen.items()}, f)
    mon.use_tool_id(tool, "scidavis")
    mon.register_callback(tool, mon.events.LINE, line)
    mon.set_events(tool, mon.events.LINE)
    return save
