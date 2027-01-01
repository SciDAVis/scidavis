"""Plugins: <app>/plugins/<id>/plugin.json -> menu entries; Scripting > Plugins > Manage plugins...
(switch on/off, install from zip, remove). The bundled plugin symreg must be found and run."""
import os, sys, shutil, zipfile
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from harness import *
from PyQt6 import QtCore, QtGui, QtWidgets

import scidavisPlugins as SP
PDIR = SP.plugins_dir()
TEST_ID = "zz_test_plugin"
MARK = tmpfile("plugin-ran.txt")


def actions():
    return {a.objectName(): a for a in M.app.findChildren(QtGui.QAction) if a.objectName().startswith("plugin_")}


def analysis_menus_have(name):
    """Does an Analysis menu of the main window contain the action?"""
    found = False
    for m in M.app.findChildren(QtWidgets.QMenu):
        for a in m.actions():
            if a.objectName() == name:
                found = True
    return found


def make_zip(path):
    src = {
        "plugin.json": ('{"id": "%s", "name": {"en": "Test plugin", "de": "Testplugin"}, "version": "0.1",'
                        ' "author": "Test Author", "scidavis": "3.5", "module": "zzmod", "actions": [{"id": "run", "menu": "analysis",'
                        ' "call": "go", "text": {"en": "Run test plugin", "de": "Test"}},'
                        ' {"id": "other", "menu": "plugins", "call": "sub.go2", "text": "Second entry"}]}') % TEST_ID,
        "lang/en.json": '{"Second entry": "Second entry from lang"}',
        "data..bak": "dots in filename are allowed",
        "zzmod/__init__.py": "def go():\n    open(%r, 'w').write('ran')\n" % MARK,
        "zzmod/sub.py": "def go2():\n    open(%r, 'w').write('ran2')\n" % MARK,
    }
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in src.items():
            z.writestr(TEST_ID + "/" + name, text)


def with_dialog(fn):
    """Open Scripting > Plugins > Manage plugins..., run fn(dialog) inside it, close it."""
    res = {}

    def inside():
        d = [w for w in QtWidgets.QApplication.topLevelWidgets() if w.objectName() == "PluginDialog" and w.isVisible()]
        if not d:
            res["err"] = "dialog not shown"
            return
        try:
            fn(d[0])
        except Exception:
            import traceback
            res["err"] = traceback.format_exc()
        d[0].accept()
    QtCore.QTimer.singleShot(300, inside)
    QtCore.QMetaObject.invokeMethod(M.app, "showPluginDialog", QtCore.Qt.ConnectionType.DirectConnection)
    return res.get("err")


def items(d):
    tw = d.findChild(QtWidgets.QTreeWidget, "pluginList")
    return {tw.topLevelItem(i).data(0, QtCore.Qt.ItemDataRole.UserRole): tw.topLevelItem(i)
            for i in range(tw.topLevelItemCount())}


def tests():
    shutil.rmtree(os.path.join(PDIR, TEST_ID), ignore_errors=True)

    @case
    def bundled_symreg_found():
        a = actions()
        check("symreg action created from plugin.json", "plugin_symreg_open" in a, sorted(a))
        check("symreg entry is in the Analysis menu", analysis_menus_have("plugin_symreg_open"))
        tools = ["plugin_datatools_" + k for k in ("stats", "lowess", "baseline", "digitizer")]
        check("data tools are in the Analysis menu", all(map(analysis_menus_have, tools)))
        check("scripts can import the module of a plugin", "plugins" in __import__("scidavisTools").__file__, __import__("scidavisTools").__file__)
        def menu(title):
            return [m for m in M.app.findChildren(QtWidgets.QMenu) if m.title().replace("&", "") == title][0]
        style = a.get("plugin_figstyle_open")
        check("figure style is in the Graph menu, and only there",
              style and [m.title() for m in M.app.findChildren(QtWidgets.QMenu) if style in m.actions()] == [menu("Graph").title()])
        app = SP.app_dir()
        check("app_dir() is the folder of the program", os.path.isfile(os.path.join(app, "scidavis.exe")) or os.name != "nt", app)
        left = [f for f in os.listdir(app) if f.startswith("scidavis") and f.endswith((".py", ".pyc"))]
        check("no Python files next to the program", not left, left)

    @case
    def symreg_runs_and_finds_dll():
        SP.run("symreg", "dialog.open_dialog")
        dlg = [w for w in QtWidgets.QApplication.topLevelWidgets()
               if type(w).__name__ == "SymRegDialog" and w.isVisible()]
        check("symreg dialog opens through scidavisPlugins.run", len(dlg) == 1)
        for w in dlg:
            w.close()
        import symreg
        check("symreg native DLL is found inside plugins/symreg", symreg.native_available())

    @case
    def install_from_zip_and_run():
        z = tmpfile("plugin.zip")
        make_zip(z)
        os.environ["SCIDAVIS_TEST_PLUGIN_ZIP"] = z
        prompt_text = {}

        # Declining the trust confirmation must not install anything
        def inst_no(d):
            def click_no():
                for w in QtWidgets.QApplication.topLevelWidgets():
                    if isinstance(w, QtWidgets.QMessageBox) and w.isVisible():
                        prompt_text["text"] = w.text()
                        w.button(QtWidgets.QMessageBox.StandardButton.No).click()
            QtCore.QTimer.singleShot(250, click_no)
            d.findChild(QtWidgets.QPushButton, "installButton").click()
        err = with_dialog(inst_no)
        check("decline trust prompt ran", err is None, err)
        check("trust prompt names plugin and author",
              "Test plugin" in prompt_text.get("text", "") and "Test Author" in prompt_text.get("text", ""),
              prompt_text)
        check("declining trust prompt does not install plugin",
              not os.path.exists(os.path.join(PDIR, TEST_ID)))

        def inst_yes(d):
            def click_yes():
                for w in QtWidgets.QApplication.topLevelWidgets():
                    if isinstance(w, QtWidgets.QMessageBox) and w.isVisible():
                        w.button(QtWidgets.QMessageBox.StandardButton.Yes).click()
            QtCore.QTimer.singleShot(250, click_yes)
            d.findChild(QtWidgets.QPushButton, "installButton").click()
        err = with_dialog(inst_yes)
        check("install dialog ran", err is None, err)
        check("plugin folder created", os.path.isfile(os.path.join(PDIR, TEST_ID, "plugin.json")))
        check("filename containing '..' substring (data..bak) is allowed",
              os.path.isfile(os.path.join(PDIR, TEST_ID, "data..bak")))
        a = actions()
        check("installed plugin adds its entry at once", "plugin_%s_run" % TEST_ID in a, sorted(a))
        check("second entry (menu plugins) exists", "plugin_%s_other" % TEST_ID in a)
        check("its text comes from lang/ of the plugin", a["plugin_%s_other" % TEST_ID].text() == "Second entry from lang", a["plugin_%s_other" % TEST_ID].text())
        if os.path.exists(MARK):
            os.remove(MARK)
        a["plugin_%s_run" % TEST_ID].trigger()
        check("plugin function runs from the menu", os.path.exists(MARK) and open(MARK).read() == "ran")
        a["plugin_%s_other" % TEST_ID].trigger()
        check("submodule call sub.go2 runs", os.path.exists(MARK) and open(MARK).read() == "ran2")

    @case
    def switch_off_and_on():
        def off(d):
            items(d)[TEST_ID].setCheckState(0, QtCore.Qt.CheckState.Unchecked)
        check("dialog (off)", with_dialog(off) is None)
        check("switched-off plugin has no menu entries", "plugin_%s_run" % TEST_ID not in actions())
        check("symreg stays", "plugin_symreg_open" in actions())

        def on(d):
            items(d)[TEST_ID].setCheckState(0, QtCore.Qt.CheckState.Checked)
        check("dialog (on)", with_dialog(on) is None)
        check("switched-on plugin is back", "plugin_%s_run" % TEST_ID in actions())

    @case
    def bad_zip_is_refused():
        z = tmpfile("bad.zip")
        with zipfile.ZipFile(z, "w") as f:
            f.writestr("readme.txt", "no plugin here")
        os.environ["SCIDAVIS_TEST_PLUGIN_ZIP"] = z
        seen = {}

        def inst(d):
            def close_box():
                for w in QtWidgets.QApplication.topLevelWidgets():
                    if isinstance(w, QtWidgets.QMessageBox) and w.isVisible():
                        seen["text"] = w.text()
                        w.close()
            QtCore.QTimer.singleShot(300, close_box)
            d.findChild(QtWidgets.QPushButton, "installButton").click()
        with_dialog(inst)
        check("zip without plugin.json gives a message", "plugin.json" in seen.get("text", ""), seen)

        # Symlink entry inside zip must be refused
        zs = tmpfile("symlink.zip")
        with zipfile.ZipFile(zs, "w") as f:
            zi = zipfile.ZipInfo("p/link")
            zi.create_system = 3
            zi.external_attr = (0o120777 << 16)
            f.writestr(zi, "/etc/passwd")
        os.environ["SCIDAVIS_TEST_PLUGIN_ZIP"] = zs
        seen.clear()
        with_dialog(inst)
        check("symlink zip entry refused", "Symbolic links" in seen.get("text", ""), seen)

        # Traversal component '..' must be refused
        zt = tmpfile("trav.zip")
        with zipfile.ZipFile(zt, "w") as f:
            f.writestr("../escape.py", "bad")
        os.environ["SCIDAVIS_TEST_PLUGIN_ZIP"] = zt
        seen.clear()
        with_dialog(inst)
        check("traversal '..' zip entry refused", "Unsafe file name" in seen.get("text", ""), seen)

    @case
    def remove_plugin():
        def rm(d):
            tw = d.findChild(QtWidgets.QTreeWidget, "pluginList")
            tw.setCurrentItem(items(d)[TEST_ID])

            def yes():
                for w in QtWidgets.QApplication.topLevelWidgets():
                    if isinstance(w, QtWidgets.QMessageBox) and w.isVisible():
                        w.button(QtWidgets.QMessageBox.StandardButton.Yes).click()
            QtCore.QTimer.singleShot(300, yes)
            [b for b in d.findChildren(QtWidgets.QPushButton) if b.text().replace("&", "") == "Remove"][0].click()
        err = with_dialog(rm)
        check("remove dialog ran", err is None, err)
        check("plugin folder deleted", not os.path.exists(os.path.join(PDIR, TEST_ID)))
        check("removed plugin has no entries", "plugin_%s_run" % TEST_ID not in actions())

    os.environ.pop("SCIDAVIS_TEST_PLUGIN_ZIP", None)
    shutil.rmtree(os.path.join(PDIR, TEST_ID), ignore_errors=True)


start(tests, lang="Python")
