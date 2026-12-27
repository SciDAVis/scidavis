"""The main window: files dropped on it, recent projects, compressed and damaged files, saving of a folder, properties, cascade."""
import gzip, os, re, shutil, sys, tempfile
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from table_case import *

Q = QtTest.QTest
TMP = tempfile.mkdtemp(prefix="scidavis-main-").replace("\\", "/")
path = lambda *p: "/".join((TMP,) + p)


def drop(*files):
    md = QtCore.QMimeData()
    md.setUrls([QtCore.QUrl.fromLocalFile(f) for f in files])
    a = (QtCore.Qt.DropAction.CopyAction, md, QtCore.Qt.MouseButton.LeftButton, QtCore.Qt.KeyboardModifier.NoModifier)
    enter, e = QtGui.QDragEnterEvent(QtCore.QPoint(5, 5), *a), QtGui.QDropEvent(QtCore.QPointF(5, 5), *a)
    W.QApplication.sendEvent(M.app, enter)
    W.QApplication.sendEvent(M.app, e)


def mains():
    return [w for w in W.QApplication.topLevelWidgets() if w.metaObject().className() == "ApplicationWindow" and w.isVisible()]


def another(opener, *works):
    """The new main windows after opener()."""
    before = mains()
    drive(lambda: (opener(), Q.qWait(400)), *works)
    return [w for w in mains() if w not in before]


MAIN = dict(vars(M))


def shut(*ws):
    for w in ws:
        QtCore.QMetaObject.invokeMethod(w, "savedProject", QtCore.Qt.ConnectionType.DirectConnection)
        w.close()
    Q.qWait(50)
    vars(M).update(MAIN)                                                # the newest window had taken its place


def tests():
    t = table("Data", [1, 2, 3], [1, 4, 9])
    g = M.plot(t, ("2",), 2); g.show(); g.activeLayer().setTitle("The graph")
    n = M.newNote("Words"); n.setText("some text")
    m = M.newMatrix("Mat", 3, 3)
    call("modifiedProject")
    project = path("whole.sciprj")
    M.rootFolder().save(project)
    text = open(project, encoding="utf-8").read()
    names = lambda ws: sorted(w.metaObject().className() for w in ws)
    everything = names(M.app.windows())

    @case
    def dropped_texts():
        f = path("run.1.csv")
        open(f, "w").write("a,b\n1,2\n3,4\n")
        new = new_windows(lambda: drive(lambda: (drop(f), Q.qWait(500)), lambda d: d.accept()), "Table")
        check("a text with a dot in its name", len(new) == 1 and [new[0].cell(1, r) for r in (1, 2)] == [1, 3], new)

    @case
    def dropped_picture():
        f = path("photo.2026.png")
        img = QtGui.QImage(40, 30, QtGui.QImage.Format.Format_RGB32); img.fill(0xff0000); img.save(f)
        new = new_windows(lambda: drop(f), "MultiLayer")
        check("a picture with a dot in its name becomes a graph", len(new) == 1 and new[0].windowLabel() == f, [x.windowLabel() for x in new])

    @case
    def dropped_project():
        f = path("version.2.sciprj")
        shutil.copy(project, f)
        call("modifiedProject")                                 # a window without work would be closed
        new = another(lambda: drop(f))
        check("a project with a dot in its name opens in a window", len(new) == 1 and new[0].property("projectFile") == f, new)
        shut(*new)

    @case
    def compressed():
        f = path("packed.sciprj.gz")
        gzip.open(f, "wb").write(text.encode("utf-8"))
        new = new_windows(lambda: M.app.appendProject(f))
        check("a compressed project is added", names(new) == everything, names(new))
        M.app.setActiveFolder(M.rootFolder())
        bad = path("bad.sciprj.gz")
        open(bad, "wb").write(open(f, "rb").read()[:200])
        new = new_windows(lambda: drive(lambda: M.app.appendProject(bad)))
        check("a broken one: a message, nothing is added", len(boxes) == 1 and not new, (boxes, new))

    @case
    def not_projects():
        for name, content in (("empty.sciprj", ""), ("other.sciprj", "Hello"), ("one.sciprj", "SciDAVis"), ("word.txt", "x"), ("none.sciprj", None)):
            f = path(name)
            if content is not None:
                open(f, "w").write(content)
            folders = len(M.rootFolder().folders())
            drive(lambda: M.app.appendProject(f))
            check(name + ": a message, no new folder", len(boxes) == 1 and len(M.rootFolder().folders()) == folders, boxes)

    @case
    def folder_like_origin():
        os.makedirs(path("data.org"), exist_ok=True)
        f = path("data.org", "a.sciprj")
        shutil.copy(project, f)
        new = new_windows(lambda: drive(lambda: M.app.appendProject(f)))
        check("a project in the folder data.org is not a file of Origin", names(new) == everything and not boxes, (names(new), boxes))
        M.app.setActiveFolder(M.rootFolder())

    @case
    def cut_files():
        """The file ends at any place, as after a power cut: no hang, no crash, the complete windows are there."""
        lines = text.split("\n")
        f = path("cut.sciprj")
        keys = [i for i, l in enumerate(lines) if re.match(r"</?(table|matrix|note|multiLayer|graph|SurfacePlot|folder|log)>", l)]
        places = sorted({0, 1, 2, 3} | {k + d for k in keys for d in (0, 1, 2, 3)} | set(range(4, len(lines), 25)))
        bad = []
        for k in [p for p in places if 1 < p < len(lines)]:
            part = "\n".join(lines[:k])
            for end in ("", "\n" + lines[k][:len(lines[k]) // 2]):
                open(f, "w", encoding="utf-8", newline="\n").write(part + end)
                new = new_windows(lambda: drive(lambda: M.app.appendProject(f)))
                whole = sum(part.count("\n</%s>" % x) for x in ("table", "matrix", "note", "multiLayer"))
                if len(new) != whole:
                    bad.append((k, end[:20], whole, names(new), list(boxes)))
                for w in new:
                    w.confirmClose(False); w.close()
                M.app.setActiveFolder(M.rootFolder())
        check("every complete window is opened, nothing else", not bad, bad[:4])
        open(f, "w", encoding="utf-8", newline="\n").write("\n".join(lines[:keys[-1] - 3]))
        new = another(lambda: M.app.open(f))
        check("open: a message says that the end is missing", len(new) == 1 and len(boxes) == 1 and "missing" in boxes[0], boxes)
        shut(*new)

    @case
    def save_a_folder():
        M.app.setActiveFolder(M.rootFolder())
        f = path("part")
        drive(lambda: call("saveAsProject"), choose_files(f))
        check("saved with the ending", os.path.isfile(f + ".sciprj") and not boxes, (os.listdir(TMP), boxes))
        drive(lambda: call("saveAsProject"), choose_files(f, filter="Compressed SciDAVis project (*.sciprj.gz)"))
        check("compressed", os.path.isfile(f + ".sciprj.gz") and gzip.open(f + ".sciprj.gz").read(8) == b"SciDAVis", os.listdir(TMP))

    recent = lambda: [a for x in M.app.findChildren(W.QMenu) for a in x.actions() if re.match(r"&\d \S", a.text()) and ".sciprj" in a.text()]

    @case
    def recent_projects():
        f = path("recent & old.sciprj")
        shutil.copy(project, f)
        M.app.appendProject(f)
        Q.qWait(20)
        check("the last one is the first in the list", recent() and recent()[0].text() == "&1 " + f.replace("&", "&&"), [a.text() for a in recent()][:3])
        n = len(recent())
        os.remove(f)
        drive(lambda: recent()[0].trigger())
        Q.qWait(20)
        check("a file that is gone: a message, not in the list any more", len(boxes) == 1 and len(recent()) in (n, n - 1) and all("recent && old" not in a.text() for a in recent()), boxes)
        M.app.setActiveFolder(M.rootFolder())

    def message(command):
        before = M.app.findChildren(W.QMessageBox)
        command(); Q.qWait(20)
        new = [b for b in M.app.findChildren(W.QMessageBox) if b not in before]
        texts = [b.text() for b in new]
        [b.accept() for b in new]
        Q.qWait(20)
        check("the window of properties is deleted", len(M.app.findChildren(W.QMessageBox)) == len(before))
        return texts[0] if texts else ""

    @case
    def properties():
        root = M.rootFolder()
        a = M.app.activeFolder()
        call("addFolder")
        W.QApplication.focusWidget()
        sub = root.folders()[-1]
        M.app.setActiveFolder(sub)
        call("addFolder")
        M.app.setActiveFolder(sub)
        count = lambda x: len(x.folders()) + sum(count(y) for y in x.folders())
        s = message(lambda: call("projectProperties"))
        check("properties are those of the project, not of the open folder", s.startswith(root.name() + "\n") and "%d windows, %d folders" % (len(M.app.windows()), count(root)) in s, (s, count(root)))
        M.app.setActiveFolder(root)

    @case
    def cascade():
        root = M.rootFolder()
        M.app.setActiveFolder(root)
        sub = root.folders()[-1]
        M.app.setActiveFolder(sub)
        inside = table("Inside", [1])
        M.app.setActiveFolder(root)
        call("applyTabbedWindows", QtCore.Q_ARG(bool, False))   # tabs have no cascade
        t.showNormal(); g.showNormal()
        Q.qWait(20)
        hidden = [w for w in M.app.windows() if w.isHidden()]
        check("a window of another folder is not on the screen", inside in hidden)
        call("cascade"); Q.qWait(20)
        check("cascade does not show windows of other folders", all(w.isHidden() for w in hidden), [w.name() for w in hidden if not w.isHidden()])
        area = [w for w in M.app.findChild(W.QMdiArea).subWindowList() if not w.isHidden()]
        spots = {(w.x(), w.y()) for w in area}
        check("the windows are one after another", len(spots) == len(area) and (0, 0) in spots and all(x * 20 == y * 13 for x, y in spots), [(w.name(), w.x(), w.y(), w.isVisible(), w.folder().name()) for w in area])

    shutil.rmtree(TMP, ignore_errors=True)


start(tests, lang="en")
