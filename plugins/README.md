# SciDAVis plugins

A plugin is a folder `<program>/plugins/<id>/` with a `plugin.json` and Python code. The program reads
only `plugin.json` at start-up; the code is imported when a menu entry of the plugin is chosen.
SciDAVis does not have to be rebuilt to add, change or remove a plugin.

*Scripting > Plugins > Manage plugins...* switches plugins on and off, installs them from a zip and
removes them. Updating the program keeps the plugins you installed. A plugin is ordinary code that runs
with your rights: install only plugins you trust.

## Layout

```
plugins/symreg/
    plugin.json
    lang/              translations: uk.json, ru.json ...
    symreg/            Python package ("module" in plugin.json)
    native/            optional C/C++ sources of a DLL: not installed, only the built DLL is
```

## plugin.json

```json
{
  "id": "hello",
  "name": "Hello",
  "version": "1.0.0",
  "scidavis": "3.5",
  "module": "hello",
  "description": "Shows the number of tables.",
  "actions": [
    {"id": "open", "menu": "analysis", "call": "show",
     "text": "&Hello...", "tooltip": "...", "shortcut": "Ctrl+Alt+H"}
  ]
}
```

- `id`: the folder name (Latin letters, digits, `_`, `-`); `scidavis`: the oldest program version it works with.
- Texts are in English; the translations are in `lang/`, see below. (An object with languages, `{"en": "Hello", "de": "Hallo"}`, works too.)
- `menu`: `analysis` (Analysis menus of tables and graphs), `plugins` (Scripting > Plugins), `view` (View menu), `graph` (Graph menu) or `submenu` (a submenu of the plugin in Scripting: `"submenu": {"text": "...", "tooltip": "..."}`; `"separator": true` draws a line above the entry).
- `checkable`, `toolbar` (`true`: a button in the Edit toolbar too), `icon` (an `.svg` of the plugin; `currentColor` follows the theme) are optional. The action is `findChild(QAction, "plugin_<id>_<action id>")` of the window.
- `call`: a function of the module without arguments; `dialog.open_dialog` is `open_dialog` in the submodule `dialog`.
- `shortcut` is optional.
- `order` (a number, 0 by default) is the place in the menu; plugins with the same one are sorted by the name.

## Code

`hello.py` for the example above:

```python
import scidavisPlugins as sp

T = sp.translator(__file__)

def show():
    sp.message(T("Tables: %d", len(sp.tables())))
```

## Events of the program

`"hooks": {"before_save": "module_function"}` tells the plugin about events. A plugin that was not used since the start
is not loaded for them, so it costs nothing. `scidavisPlugins.window()` is the window of the program where it happens
(with several projects there are several windows, for a menu entry too).

| Hook | When |
|---|---|
| `start` | after the start, if the setting named in `"start_if"` is `true`; loads the plugin |
| `before_save` | the project is going to be saved |
| `before_close` | a window is being closed; return `"cancel"` to stop it |
| `theme` | light/dark theme or font was changed |
| `unload` | the plugin was switched off or removed: close its windows |
| `run_code(run, data)`, `stop_code()`, `send_code(data)`, `choose()` | a plugin that runs the code of notes (`data` is base64 of UTF-8); answers go to the slots `noteRunOutput(int, QString)` and `noteRunFinished(int, bool)` of the window |

A sub-window of the plugin gets a line in the explorer if it has the property `explorerType` (the text of the column
"Type"); call the slot `syncPluginItems()` of the window after adding or removing it. `plugins/console` uses all of this.

## Files of the user

What a plugin writes belongs to `scidavisPlugins.data_dir("<id>")` (`<program>/userdata/<id>/`), never to the folder of
the plugin: that one is deleted when the plugin is updated or removed.

## Translations

The code and `plugin.json` hold only English texts. `lang/<language>.json` of the plugin translates them, for
example `lang/de.json`:

```json
{
 "Hello": "Hallo",
 "Tables: %d": "Tabellen: %d"
}
```

A new language is a new file; a text that is not in it stays English. A text kept in a list or a dictionary and
translated later with `T(variable)` is marked with `N = sp.mark`: `MODELS = [N("Line"), N("Parabola")]`. The
texts of the program's own Python parts are translated in the same way in `scidavis/pylib/lang/`.
`tests/py/test_translations.py` finds texts without a translation and translations that nobody uses.

The modules of the installed plugins can be imported in scripts, notes and the console: `import scidavisTools`.

`scidavisPlugins` has `lang()`, `translator()`, `main_window()` (parent for dialogs), `tables()`, `table(name)`,
`column_values(t, col)`, `add_column(t, name, values)` and `message()`. PyQt6, numpy and scipy are bundled.
Keep a reference to a dialog that is not modal, or Python deletes it at once.

## Building and packing

```
bash plugins/build-plugin.sh symreg      # -> build-plugins/symreg-1.0.0.zip
```

This builds `native/` on its own (for symreg only GSL is needed) and packs the zip. The full build of
SciDAVis also builds the bundled plugins; `-DBUILD_BUNDLED_PLUGINS=OFF` leaves their native parts out.
