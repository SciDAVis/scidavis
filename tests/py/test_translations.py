"""Texts of the Python parts: English in the code, translations in pylib/lang/*.json and plugins/<id>/lang/*.json."""
import ast, glob, json, os, re, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *
import scidavisPlugins as sp

ROOT = os.path.normpath(os.path.join(os.environ["SCIDAVIS_TESTS_DIR"], "..", ".."))
COMPLETE = ("uk", "ru")         # other languages may be unfinished


def literal(n):
    return isinstance(n, ast.Constant) and isinstance(n.value, str)


def texts(path):
    """What is written as T("..."), N("...") and in the dictionaries TEXTS = {...}."""
    out = set()
    for n in ast.walk(ast.parse(open(path, encoding="utf-8").read())):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("T", "N") and n.args and literal(n.args[0]):
            out.add(n.args[0].value)
        elif isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "TEXTS":
            out |= {v.value for v in n.value.values}
    return out


def manifest(path):
    o = json.load(open(path, encoding="utf-8"))
    return {o["name"], o["description"]} | {a[k] for a in o["actions"] + [o.get("submenu", {})] for k in ("text", "tooltip") if a.get(k)}


def places(s):
    return sorted(re.findall(r"%[-+.\d]*[a-zA-Z%]|\{[^}]*\}", s))


def tests():
    parts = [("program", glob.glob(ROOT + "/scidavis/pylib/*.py"), ROOT + "/scidavis/pylib/lang", None)]
    for m in glob.glob(ROOT + "/plugins/*/plugin.json"):
        d = os.path.dirname(m)
        parts.append((os.path.basename(d), glob.glob(d + "/**/*.py", recursive=True), d + "/lang", m))
    check("the program and its plugins are found", len(parts) >= 9, parts)
    for name, files, folder, m in parts:
        used = set().union(*map(texts, files)) | (manifest(m) if m else set())
        check(name + ": has texts", len(used) > (5 if m else 0), len(used))
        check(name + ": complete languages", all(os.path.exists("%s/%s.json" % (folder, c)) for c in COMPLETE))
        for f in glob.glob(folder + "/*.json"):
            code = os.path.basename(f)[:-5]
            have = json.load(open(f, encoding="utf-8"))
            if code in COMPLETE:
                missing = sorted(s for s in used if not have.get(s))
                check("%s, %s: everything is translated" % (name, code), not missing, missing)
            check("%s, %s: nothing left over" % (name, code), not set(have) - used, sorted(set(have) - used))
            bad = [s for s, t in have.items() if places(s) != places(t)]
            check("%s, %s: the same %%s and {0}" % (name, code), not bad, bad)
        cyr = [(os.path.basename(f), i) for f in files for i, l in enumerate(open(f, encoding="utf-8"), 1) if re.search("[\u0400-\u04ff]", l)]
        check(name + ": no translations in the code", not cyr, cyr)

    @case
    def translator():
        d = tmpfile("plug")
        os.makedirs(d + "/lang", exist_ok=True)
        put = lambda c, s: open("%s/lang/%s.json" % (d, c), "w", encoding="utf-8").write(s)
        put("de", '{"Table %s": "Tabelle %s", "empty": ""}')
        put("pt", '{"a": "pt a", "b": "pt b"}')
        put("pt-br", '{"b": "br b"}')
        put("fr", '{"a": ')
        old = sp.lang
        T = sp.translator(d + "/x.py")
        try:
            got = {}
            for c in ("en", "de", "pt-br", "pt", "fr", "ja"):
                sp.lang = lambda: c
                got[c] = [T("Table %s", 5), T("empty"), T("a"), T("b"), T("100%")]
        finally:
            sp.lang = old
        en = ["Table 5", "empty", "a", "b", "100%"]
        check("English", got["en"] == en, got["en"])
        check("a language", got["de"] == ["Tabelle 5", "empty", "a", "b", "100%"], got["de"])
        check("a variant adds to its language", got["pt-br"][2:4] == ["pt a", "br b"] and got["pt"][2:4] == ["pt a", "pt b"], got)
        check("a broken or missing file leaves English", got["fr"] == en and got["ja"] == en, got)

    @case
    def real_dialogs():
        import scidavisTools, scidavisPanel, scidavisIPython
        old = sp.lang
        try:
            seen = {}
            for c in ("en",) + COMPLETE:
                sp.lang = lambda: c
                seen[c] = (scidavisTools._t("close"), scidavisPanel._tr("vars"), scidavisIPython._t("restart"), scidavisIPython._t("missing", "X"))
        finally:
            sp.lang = old
        check("three languages from the files", len(set(seen.values())) == 3 and seen["en"][0] == "Close" and all("X" in v[3] for v in seen.values()), seen)


start(tests, lang="Python")
