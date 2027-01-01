"""The first start: there are no settings yet. The project explorer is open; who has closed it keeps it closed."""
import os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from dialog_fields import *


def tests():
    explorer = M.app.findChild(W.QDockWidget, "explorerWindow")
    ini = QtCore.QSettings(os.path.join(os.path.dirname(W.QApplication.applicationFilePath()), "scidavis.ini"), QtCore.QSettings.Format.IniFormat)
    layout = lambda: [k for k in ini.allKeys() if k.endswith("DockWindows")]

    def start_with(*, closed):
        """What the program does with its settings when it starts."""
        explorer.setVisible(not closed)
        call("saveSettings")
        QtTest.QTest.qWait(20)

    start_with(closed=True)
    check("the layout of the windows is in the settings", len(layout()) == 1, ini.allKeys()[:10])
    explorer.show()
    call("readSettings")
    check("closed by the user: it stays closed", not explorer.isVisible())
    start_with(closed=False)
    explorer.hide()
    call("readSettings")
    check("left open: it is open", explorer.isVisible())
    explorer.hide()
    for k in layout():
        ini.remove(k)
    call("readSettings")
    check("no settings: it is open", explorer.isVisible())
    tree = explorer.findChildren(W.QTreeWidget)
    check("with the folders and the windows of the project", len(tree) == 2 and all(x.isVisible() and x.width() > 60 and x.height() > 40 for x in tree), [(x.width(), x.height()) for x in tree])
    check("and there is room for the windows", M.app.findChild(W.QMdiArea).height() > 150, M.app.findChild(W.QMdiArea).height())


start(tests, lang="en")
