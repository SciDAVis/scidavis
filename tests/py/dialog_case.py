"""One case of test_dialogs_deleted.py in its own process: CASE=slot[=argument]+what is deleted, OUT=file of the log."""
import __main__ as M, os, sys, traceback
from PyQt6 import QtCore, QtWidgets, QtTest
W=QtWidgets; QA=W.QApplication; D=QtCore.Qt.ConnectionType.DirectConnection
slot,action=os.environ["CASE"].split("+"); out=open(os.environ["OUT"],"w",encoding="utf-8")
def log(*a): out.write(" ".join(map(str,a))+"\n"); out.flush()
def dialogs(): return [w for w in QA.topLevelWidgets() if isinstance(w,W.QDialog) and w.isVisible() and not isinstance(w,(W.QMessageBox,W.QFileDialog,W.QColorDialog,W.QFontDialog))]
def ident(d): return d.metaObject().className()
def janitor():              # closes what the buttons open: messages, colour, font and file dialogs
    m=QA.activeModalWidget()
    if m is not None and (isinstance(m,(W.QMessageBox,W.QFileDialog,W.QColorDialog,W.QFontDialog)) or ident(m)!=target[0]):
        if isinstance(m,W.QMessageBox): log("   message:",m.text()[:90].replace("\n"," "))
        m.close() if not isinstance(m,W.QDialog) else m.reject()
    p=QA.activePopupWidget()
    if p is not None: p.close()
target = [None]; jt=QtCore.QTimer(); jt.timeout.connect(janitor)
def do():
    ml=M.g
    if action=="closeGraph": ml.confirmClose(False); ml.close()
    elif action=="removeLayer": QtCore.QMetaObject.invokeMethod(ml,"removeLayer",D)
    elif action=="removeCurve": ml.activeLayer().removeCurve(0)
    elif action=="closeTable": M.t.confirmClose(False); M.t.close()
def tree(w):
    n=0
    while True:                       # the items can go away while others are chosen
        w.expandAll(); items=w.findItems("",QtCore.Qt.MatchFlag.MatchContains|QtCore.Qt.MatchFlag.MatchRecursive)
        if n>=len(items): return
        log("   item",n,items[n].text(0)); w.setCurrentItem(items[n]); QtTest.QTest.qWait(20)
        for b in w.window().findChildren(W.QPushButton):
            if b.text().replace("&","") =="Apply": b.click(); break
        n+=1
def work():
    try:
        d=dialogs()
        if not d: log("NO DIALOG"); return end()
        target[0]=ident(d[0]); log("dialog", target[0])
        jt.start(80); log("action",action); do(); QtTest.QTest.qWait(250)
        left=lambda: next((w for w in dialogs() if ident(w)==target[0]),None)
        if left() is None: log("CLOSED with it"); return end()
        log("still open")
        d=left()
        for i in range(len(d.findChildren(W.QTabWidget))):
            tw=d.findChildren(W.QTabWidget)[i]
            for k in range(tw.count()): log(" tab",k); tw.setCurrentIndex(k); QtTest.QTest.qWait(15)
        for cls,act in ((W.QTreeWidget,tree),(W.QListWidget,lambda w:[w.setCurrentRow(k) for k in range(min(3,w.count()))]),
                        (W.QComboBox,lambda w:[w.setCurrentIndex(k) for k in range(min(3,w.count()))]),(W.QCheckBox,lambda w:w.toggle()),(W.QSpinBox,lambda w:w.stepUp())):
            for i in range(len(d.findChildren(cls))):
                d=left()
                if d is None: log("closed itself"); return end()
                f=d.findChildren(cls)
                if i<len(f) and f[i].isEnabled(): log(" ",cls.__name__,i,f[i].objectName()); act(f[i]); QtTest.QTest.qWait(5)
        n=len(d.findChildren(W.QAbstractButton)); 
        texts=[b.text() for b in d.findChildren(W.QPushButton)]
        last=("ok","close","cancel")
        order=sorted(range(len(texts)),key=lambda i:texts[i].replace("&","").strip().lower() in last)
        for i in order:
            d=left()
            if d is None: break
            b=d.findChildren(W.QPushButton)
            if i<len(b) and b[i].isEnabled(): log("  button",b[i].text()); b[i].click(); QtTest.QTest.qWait(60)
        log("SURVIVED")
    except Exception: log("PYERR",traceback.format_exc())
    end()
def end():
    log("END"); out.close()
    if os.environ.get("SCIDAVIS_COVERAGE"):         # _exit() would lose the counters
        import ctypes
        ctypes.CDLL("ucrtbase").exit(0)
    os._exit(0)
def go():
    try:
        app=M.app
        t=M.t=M.newTable("Data",3,30)
        for i in range(30):
            t.setCell(1,i+1,i+1.0); t.setCell(2,i+1,5*2.718**(-(i+1)/8.)+.1*(i%3)); t.setCell(3,i+1,(i+1)**.5)
        if slot=="showPlot3dDialog":
            m=M.newMatrix("Mx",10,10); m.setFormula("i*j"); m.recalculate(); M.t=m
            m.show(); QtTest.QTest.qWait(50); QtCore.QMetaObject.invokeMethod(app,"plot3DWireframe",D)
            g=M.g=[w for w in app.windows() if w.metaObject().className()=="Graph3D"][0]
        else:
            g=M.g=M.plot(t,(2,3),2); l=g.activeLayer(); l.addFunction("sin(x)",0,30) if hasattr(l,"addFunction") else None
        g.show(); g.setFocus(); QtTest.QTest.qWait(150)
        QtCore.QTimer.singleShot(500,work)
        if slot=="fd": pass
        name,_,arg=slot.partition("=")
        ok=QtCore.QMetaObject.invokeMethod(app,name,D,*([QtCore.Q_ARG(int,int(arg)) if arg.isdigit() else QtCore.Q_ARG(str,arg)] if arg else []))
    except Exception: log("PYERR",traceback.format_exc()); end()
QtCore.QTimer.singleShot(600,go)
