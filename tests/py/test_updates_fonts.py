"""Search for updates with a server of the test instead of GitHub (nothing is installed), and the fonts of the
preferences."""
import http.server, json, os, re, sys, threading, time
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from context_menu import *
from PyQt6 import QtGui

ANSWER = {"code": 200, "body": b""}
asked = []


class Server(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        asked.append((self.path, self.headers.get("User-Agent")))
        if self.path.startswith("/slow"):
            self.send_response(200); self.send_header("Content-Length", str(1 << 22)); self.end_headers()
            try:
                for _ in range(40):
                    self.wfile.write(b"x" * 1024); self.wfile.flush(); time.sleep(.1)
            except OSError:
                pass
            return
        if self.path.startswith("/big"):
            body = b"Z" * ((1 << 20) + 64)
            self.send_response(200); self.send_header("Content-Length", str(len(body))); self.end_headers()
            self.wfile.write(body)
            return
        code, body = (ANSWER["code"], ANSWER["body"]) if self.path == "/latest" else (200, b"too small") if self.path.startswith("/small") else (404, b"")
        self.send_response(code); self.send_header("Content-Length", str(len(body))); self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Server)
threading.Thread(target=server.serve_forever, daemon=True).start()
HERE = "http://127.0.0.1:%d" % server.server_port
os.environ["SCIDAVIS_UPDATE_TEST_API"] = HERE + "/latest"
os.environ["SCIDAVIS_UPDATE_TEST_VERSION"] = "3.6.0"
FOLDER = os.path.join(QtCore.QCoreApplication.applicationDirPath(), "update")


DUMMY_SHA = "0" * 64


def release(tag, asset="/small.zip", notes="", asset_name=None, url=None, sha256=DUMMY_SHA):
    ver = tag[1:] if tag.startswith("v") else tag
    name = asset_name if asset_name is not None else ("SciDAVis-%s-win64-portable.zip" % ver)
    dl = url if url is not None else (HERE + asset)
    body = notes
    if sha256:
        body = (body + ("\n" if body else "") + "SHA-256: " + sha256)
    ANSWER.update(code=200, body=json.dumps({"tag_name": tag, "body": body, "assets": [
        {"name": "notes.txt", "browser_download_url": HERE + "/notes"},
        {"name": name, "browser_download_url": dl}]}).encode())


def wait_for(ms):
    """At least 0.3 s, and until a message has come."""
    end = time.time() + ms / 1000
    Q.qWait(300)
    while time.time() < end and (not boxes or ms > 1000 and boxes and len(boxes) < 2 and "newer version" in boxes[0]):
        Q.qWait(50)


def search(*buttons, ms=600, works=()):
    """Texts of the messages that come."""
    asked.clear()
    answers[:] = buttons
    try:
        drive(lambda: (call("searchForUpdates"), wait_for(ms)), *works, limit=20000)
    except AssertionError as x:                                 # the progress may be too short to be seen
        if "did not open" not in str(x):
            raise
    finally:
        answers.clear()
    return list(boxes)


def tests():
    @case
    def newer_or_not():
        for tag, newer in (("v3.6.0", False), ("v3.5.9", False), ("3.6", False), ("v3.6.1", True), ("v3.10.0", True), ("4.0", True)):
            release(tag)
            got = search("Cancel")
            check("%s is %s" % (tag, "newer" if newer else "not newer"), len(got) == 1 and ("newer version of SciDAVis is available: " + tag in got[0]) == newer
                  and ("No updates" in got[0]) != newer, got)
        check("the request tells no more than the program", all(a == "SciDAVis-updater" for _, a in asked), asked)

    @case
    def notes_of_the_release():
        release("v9.0", notes="## News\r\n\r\n- **bold** and `code`\r\n* a [link](https://example.org/x)\r\n\r\n\r\n---\r\nPortable zip: x\r\nSHA-256: 123\r\n### More\r\nplain " + "long " * 400)
        got = search("Cancel")[0]
        check("notes without Markdown", "News:\n\u2022 bold and code\n\u2022 a link" in re.sub("\n+", "\n", got), repr(got[:300]))
        check("without the lines about the file", "SHA" not in got and "Portable zip" not in got and "---" not in got, got[:300])
        check("a long text is cut", got.endswith(" ...") and len(got) < 1400, len(got))

    @case
    def bad_answers():
        for what, code, body, text in (("no JSON", 200, b"<html>", "could not be understood"), ("no release", 200, b"{}", "could not be understood"),
                                       ("unsafe tag traversal", 200, json.dumps({"tag_name": "../../evil", "assets": []}).encode(), "could not be understood"),
                                       ("an error of the server", 500, b"", "Could not reach GitHub"), ("not found", 404, b"", "Could not reach GitHub")):
            ANSWER.update(code=code, body=body)
            got = search()
            check(what + ": a message", len(got) == 1 and text in got[0], got)
        os.environ["SCIDAVIS_UPDATE_TEST_API"] = "http://127.0.0.1:9/latest"
        got = search(ms=15000)
        check("no connection: a message", len(got) == 1 and "Could not reach GitHub" in got[0], got)
        os.environ["SCIDAVIS_UPDATE_TEST_API"] = HERE + "/latest"

    @case
    def downloads():
        files = lambda: sorted(os.listdir(FOLDER)) if os.path.isdir(FOLDER) else []
        before = files()
        for what, asset, extra in (
            ("a file that is not there", "/gone.zip", ""),
            ("a file that is too small", "/small.zip", ""),
            ("wrong SHA-256 checksum", "/big.zip", "SHA-256"),
        ):
            release("v9.1", asset)
            got = search("Download and install", ms=5000, works=[lambda d: None]) if os.name == "nt" else None
            if got is None:
                return
            check(what + ": a message, nothing is installed",
                  len(got) == 2 and "Downloading failed" in got[1] and (not extra or extra in got[1]), got)
            check(what + ": nothing is left", files() == before, (before, files()))
        # Missing SHA-256, untrusted host, or wrong asset name must not offer "Download and install"
        for label, kw in (
            ("no SHA-256", {"sha256": ""}),
            ("untrusted host", {"url": "https://evil.example.com/SciDAVis-9.1-win64-portable.zip"}),
            ("wrong asset name", {"asset_name": "source-code.zip"}),
        ):
            release("v9.1", "/big.zip", **kw)
            got = search("Download and install", ms=1200)
            check(label + ": Download button disabled (no download requested)",
                  len(got) == 1 and all(p == "/latest" for p, _ in asked), (got, asked))
        release("v9.1", "/slow.zip")
        asked.clear(); answers[:] = ["Download and install"]

        def cancel(d):
            check("the progress is shown", isinstance(d, W.QProgressDialog) and "v9.1" in d.labelText(), d)
            Q.qWait(200)
            [b for b in d.findChildren(W.QPushButton)][0].click()
        drive(lambda: (call("searchForUpdates"), Q.qWait(1500)), cancel)
        check("Cancel stops it without a message", len(boxes) == 1, boxes)
        check("Cancel: nothing is left", files() == before, (before, files()))
        check("the program is not closed", M.app.isVisible())

    @case
    def fonts():
        ordinary = QtGui.QFontInfo(QtGui.QFont("MS Shell Dlg 2")).family()
        want_family = lambda kind: families[-1] if families[-1] != QtGui.QFontDatabase.families()[0] else ordinary
        names = ("Text Font", "Labels Font", "Axes Labels", "Axes Numbers", "Legend", "Title", "Choose font", "Numbers")

        families = []

        def pick(d, size, bold, ok=True):
            shown = d.currentFont()
            families.append(shown.family())
            f = QtGui.QFont(shown); f.setPointSize(size); f.setBold(bold); f.setStyleName("")
            d.setCurrentFont(f)
            d.accept() if ok else d.reject()
            return shown.pointSize(), shown.bold()

        def buttons(d):
            script = [b for b in d.findChildren(W.QPushButton) if re_size.search(b.text())]
            colours = [b for g in d.findChildren(W.QGroupBox) if "Color" in plain(g.title()) for b in g.findChildren(W.QPushButton)]
            return [(plain(b.text()), b) for b in d.findChildren(W.QPushButton) if plain(b.text()) in names and b not in colours] + [("script", b) for b in script]
        re_size = re.compile(r", \d+$")
        found = drive(lambda: call("showPreferencesDialog"), lambda d: ([n for n, b in buttons(d)], d.reject())[0], limit=30000)[0]      # those of the 3D plots, too
        check("all buttons of the fonts are there", len(found) == 11 and set(found) >= {"Text Font", "Labels Font", "Axes Labels", "Axes Numbers", "Legend", "Title", "Choose font", "script"}, found)

        def through(k, works, press="Apply"):
            def prefs(d):
                b = buttons(d)[k][1]
                show_page(b)
                b.click()
                button(d, press).click()
                if d.isVisible():
                    d.reject()
            return drive(lambda: call("showPreferencesDialog"), prefs, *works, limit=60000)     # the list of fonts is slow at first
        for k, kind in enumerate(found):
            was = [x for x in through(k, [lambda d: pick(d, 5, False, ok=False)]) if x][0]
            new = (was[0] + 3, not was[1])
            through(k, [lambda d: pick(d, *new)])
            got = [x for x in through(k, [lambda d: pick(d, 5, False, ok=False)]) if x][0]
            check(kind + ": Cancel changes nothing, OK does", got == new, (was, new, got))
            check(kind + ": the dialog begins with the font that is used", len(set(families[-3:])) == 1 and families[-1] == want_family(kind), (families[-3:], want_family(kind)))
            if kind == "Title" and "Legend" in found[max(0, k - 2):k + 3]:
                call("applyTabbedWindows", QtCore.Q_ARG(bool, False))     # the fonts follow the size of a graph
                t = table("Of the fonts", [1, 2], [3, 4])
                g = M.plot(t, ("2",), 2); g.show(); g.activeLayer().setTitle("words")
                f = tmpfile("fonts.sciprj"); M.rootFolder().save(f)
                line = [x for x in open(f, encoding="utf-8").read().split("\n") if x.startswith("TitleFont")][0].split("\t")
                check("a new graph has the font of the title", int(line[2]) == new[0] and (int(line[3]) >= 600) == new[1], (line, new))
                g.confirmClose(False); g.close()
                call("applyTabbedWindows", QtCore.Q_ARG(bool, True))
            if kind == "Choose font":
                check("the program has its font", W.QApplication.font().pointSize() == new[0], W.QApplication.font().pointSize())
            through(k, [lambda d: pick(d, *was)])


start(tests, lang="en")
