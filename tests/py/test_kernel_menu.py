"""The menu item "Python of the console" opens the console and the dialog; the dialog changes the kernel."""
import os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *
from ext_kernel import *
from PyQt6 import QtWidgets
def tests():
    import re
    def find_act(part):
        for a in M.app.findChildren(QtWidgets.QMenu):
            for x in a.actions():
                if part in x.text().replace("&",""): return x
    x = find_act("Python of the console")
    check("menu item", x is not None); x.trigger(); QtTest.QTest.qWait(1500)
    d=[w for w in QtWidgets.QApplication.topLevelWidgets() if type(w).__name__=="KernelDialog"]
    check("dialog", len(d)==1 and d[0].isVisible()); d=d[0]
    w=S._window; check("console is open", w is not None and w.isVisible(), "")
    names=[d.tree.topLevelItem(i).data(0,0x100) for i in range(d.tree.topLevelItemCount())]
    py=find()
    if not py:
        return
    d.tree.setCurrentItem(d.tree.topLevelItem([K.same(p,py) if p else False for p in names].index(True)))
    d.b["use"].click(); check("used", ready())
    QtTest.QTest.qWait(300); d.grab().save(os.path.join(os.environ.get("SCIDAVIS_SHOTS", TMP),"kdialog.png"))
    S._window.grab().save(os.path.join(os.environ.get("SCIDAVIS_SHOTS", TMP),"kconsole.png")); d.close(); S.use_python("")
start(tests, lang="Python")
