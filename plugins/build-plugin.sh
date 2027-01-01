#!/bin/bash
# Builds ONE plugin on its own (SciDAVis itself is not needed) and packs it into a zip for
# Scripting > Plugins > Manage plugins... > Install from zip.
#   bash plugins/build-plugin.sh symreg      ->  build-plugins/symreg-1.0.0.zip
# A plugin without native/ is only packed. Run it in an MSYS2 UCRT64 shell on Windows.
set -e
cd "$(dirname "$0")/.."
id=$1
src=plugins/$id
[ -n "$id" ] && [ -f "$src/plugin.json" ] || { echo "usage: $0 <plugin id>   (a folder of plugins/ with plugin.json)"; exit 1; }
out=build-plugins
stage=$out/stage/$id
rm -rf "$stage"
mkdir -p "$stage"
tar -C "$src" --exclude='__pycache__' --exclude='./native' -cf - . | tar -C "$stage" -xf -
if [ -f "$src/native/CMakeLists.txt" ]; then
  gen=()
  [ -n "$MSYSTEM" ] && gen=(-G "MinGW Makefiles")
  cmake -S "$src/native" -B "$out/$id" "${gen[@]}" -DCMAKE_BUILD_TYPE=Release
  cmake --build "$out/$id" -j4
  found=0
  for lib in "$out/$id"/*.dll "$out/$id"/*.so "$out/$id"/*.dylib; do
    if [ -f "$lib" ]; then cp -f "$lib" "$stage/"; found=1; fi
  done
  [ $found = 1 ] || { echo "no library was built in $out/$id"; exit 1; }
fi
PY=$(command -v python3 || command -v python)
"$PY" - "$out" "$id" <<'EOF'
import json, os, sys, zipfile
out, pid = sys.argv[1:3]
stage = os.path.join(out, "stage")
root = os.path.join(stage, pid)
meta = json.load(open(os.path.join(root, "plugin.json"), encoding="utf-8"))
if meta.get("id") != pid:
    sys.exit("plugin.json: id %r is not the folder name %r" % (meta.get("id"), pid))
name = os.path.join(out, "%s-%s.zip" % (pid, meta["version"]))
with zipfile.ZipFile(name, "w", zipfile.ZIP_DEFLATED) as z:
    for d, _, files in os.walk(root):
        for f in sorted(files):
            p = os.path.join(d, f)
            z.write(p, os.path.relpath(p, stage).replace(os.sep, "/"))
print("packed", name.replace(os.sep, "/"))
EOF
