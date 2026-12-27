#!/bin/bash
# Assemble dist/ (portable): exe + Qt plugins + translations + all MinGW DLLs it needs,
# and (when WITH_PYTHON=1, default) the bundled Python in $DIST/python.
# One exe: if $DIST/python is deleted the program simply runs without Python scripting.
cd "$(dirname "$0")"
# Qt 6 branch: build-qt6/ -> dist-qt6/
BUILD=${BUILD:-build-qt6}
DIST=${DIST:-dist-qt6}
PREFIX=/ucrt64
mkdir -p "$DIST" "$DIST/translations" "$DIST/fitPlugins"
cp -ru 3rdparty/microtex/res "$DIST/"
rm -f "$DIST/res/SAMPLES.tex"
cp -f "$BUILD"/scidavis/scidavis_*.qm "$DIST/translations/" 2>/dev/null
cp -ruf "$BUILD"/scidavis/{scidavis.exe,*.dll,iconengines,imageformats,platforms,styles,generic,tls,networkinformation} "$DIST/" 2>/dev/null
# scripts without a window: QT_QPA_PLATFORM=offscreen scidavis.exe -x script.py
cp -u $PREFIX/share/qt6/plugins/platforms/qoffscreen.dll "$DIST/platforms/"
# Qt's own strings (file dialog, OK / Cancel) for the languages of the program
mkdir -p "$DIST/translations/qt"
for l in cs de es fr ja pl pt_BR ru sv uk zh_CN zh_TW; do
  cp -u $PREFIX/share/qt6/translations/qtbase_$l.qm "$DIST/translations/qt/"
done
for plug in "$BUILD"/fitPlugins/*/*.dll; do
  [ -f "$plug" ] && cp -f "$plug" "$DIST/fitPlugins/"
done
mkdir -p "$DIST/examples" && cp -u examples/*.py "$DIST/examples/"
# Python part of the program: start file, helpers of the plugins, their translations
rm -rf "$DIST/pylib" && mkdir -p "$DIST/pylib"
cp -f scidavis/scidavisrc.py scidavis/scidavisUtil.py scidavis/pylib/*.py "$DIST/pylib/"
cp -r scidavis/pylib/lang "$DIST/pylib/"
# up to 3.6 all of it lay next to the program
rm -f "$DIST"/scidavis{rc,Util,Tools,Plugins,PluginUi,PluginMath,IPython,Panel,Kernels,KernelDialog,Remote}.py "$DIST/scidavisrc.pyc"
rm -rf "$DIST/kernel" "$DIST/translations/py" "$DIST/__pycache__"
# plugins shipped with the program: plugins/<id>/ without its native/ sources, plus the DLL
# built from native/ (the old layout had symreg/ and its DLL at the top of the folder)
rm -rf "$DIST/symreg" "$DIST/scidavis_symreg.dll"
mkdir -p "$DIST/plugins"
for pdir in plugins/*/; do
  id=$(basename "$pdir")
  [ -f "$pdir/plugin.json" ] || continue
  rm -rf "$DIST/plugins/$id"
  tar -C plugins --exclude='__pycache__' --exclude="$id/native" -cf - "$id" | tar -C "$DIST/plugins" -xf -
  for dll in "$BUILD/plugins/$id/native"/*.dll; do
    [ -f "$dll" ] && cp -f "$dll" "$DIST/plugins/$id/"
  done
done
cp -f THIRD-PARTY-NOTICES.md README-portable.txt "$DIST/"

if [ "${WITH_PYTHON:-1}" = 1 ] && ldd $DIST/scidavis.exe | grep -qi libpython; then
  PYV=$(ls $PREFIX/lib | grep -E '^python3\.[0-9]+$' | sort -V | tail -1)
  echo "bundling $PYV"
  mkdir -p $DIST/python/lib/$PYV/site-packages
  tar -C $PREFIX/lib/$PYV --exclude='__pycache__' --exclude='test' --exclude='tests' \
      --exclude='idlelib' --exclude='tkinter' --exclude='turtledemo' --exclude='ensurepip' \
      --exclude='site-packages' --exclude='lib2to3' -cf - . | tar -C $DIST/python/lib/$PYV -xf -
  SP=$PREFIX/lib/$PYV/site-packages
  # IPython console (WITH_IPYTHON=0 leaves it out); debugpy / pywin32 are not needed
  IPK=""
  if [ "${WITH_IPYTHON:-1}" = 1 ]; then
    IPK="IPython ipython-* ipython_pygments_lexers* ipykernel ipykernel-* jupyter_client* jupyter_core* qtconsole* qtpy* traitlets* zmq pyzmq-* tornado* pygments* prompt_toolkit* wcwidth* asttokens* executing* pure_eval* stack_data* jedi* parso* decorator* comm* matplotlib_inline* nest_asyncio* psutil* dateutil python_dateutil* six* colorama* platformdirs* packaging* typing_extensions*"
  fi
  # matplotlib is optional (about 60 MB more): WITH_MATPLOTLIB=1 bash dist.sh
  # (pacman -S mingw-w64-ucrt-x86_64-python-matplotlib first)
  if [ "${WITH_MATPLOTLIB:-0}" = 1 ]; then
    IPK="$IPK matplotlib matplotlib-* mpl_toolkits PIL pillow-* kiwisolver* contourpy* fonttools* fontTools cycler* pyparsing*"
  fi
  # PyQt6: only the modules the program and qtconsole need (the rest would pull in Qt Quick, Multimedia ...)
  PYQT_SKIP=""
  for m in QAxContainer QtBluetooth QtDBus QtDesigner QtHelp QtMultimedia QtMultimediaWidgets QtNfc \
           QtPositioning QtQml QtQuick QtQuick3D QtQuickControls2 QtQuickWidgets QtRemoteObjects \
           QtSensors QtSerialPort QtSpatialAudio QtSql QtStateMachine QtTextToSpeech QtWebChannel QtWebSockets; do
    PYQT_SKIP="$PYQT_SKIP --exclude=PyQt6/$m.pyd"
  done
  for pkg in PyQt6 numpy scipy PyQt6_sip* numpy-* scipy-* $IPK; do
    for d in $SP/$pkg; do
      [ -e "$d" ] && tar -C $SP --exclude='__pycache__' --exclude='tests' --exclude='test' \
          --exclude='*.pyi' --exclude='PyQt6/bindings' --exclude='PyQt6/lupdate' --exclude='PyQt6/uic' \
          $PYQT_SKIP -cf - "$(basename $d)" | tar -C $DIST/python/lib/$PYV/site-packages -xf -
    done
  done
fi

# the handbook (Help > Manual): one HTML page and its pictures, built from doc/
python doc/build-manual.py $DIST/manual > /dev/null 2>&1 || echo "warning: handbook not built"

cd $DIST
# copy every MinGW DLL that an exe / dll / .pyd needs (objdump also works on .pyd, ldd does not)
for i in 1 2 3 4; do
  for f in *.exe *.dll fitPlugins/*.dll plugins/*/*.dll platforms/*.dll styles/*.dll tls/*.dll imageformats/*.dll iconengines/*.dll generic/*.dll networkinformation/*.dll $(find python \( -name '*.pyd' -o -name '*.dll' \) 2>/dev/null); do
    [ -f "$f" ] || continue
    objdump -p "$f" 2>/dev/null | awk '/DLL Name:/ {print $3}'
  done | sort -u | while read n; do
    [ -f "$n" ] || { [ -f "$PREFIX/bin/$n" ] && cp "$PREFIX/bin/$n" . ; }
  done
done
(cd .. && DIST=$DIST bash tools/collect-licenses.sh)
echo "dist ready: $(ls | wc -l) entries, $(du -sh . | cut -f1)"
