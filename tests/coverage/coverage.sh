#!/bin/bash
# How much of the program the tests reach. In the MSYS2 UCRT64 shell:   bash tests/coverage/coverage.sh [test names]
# Builds with counters in build-cov/ (dist-qt6/ must be there: the bundled Python is taken from it), runs the tests
# in four copies at the same time (3D needs OpenGL: those tests run on the screen, one by one) and writes build-cov/coverage.txt. gcov comes with the compiler, nothing to install.
cd "$(dirname "$0")/../.." || exit 1
ROOT=$PWD; B=$ROOT/build-cov; RUN=$B/run
[ -f "$B/CMakeCache.txt" ] || cmake -S . -B build-cov -G 'MinGW Makefiles' -DCMAKE_BUILD_TYPE=None \
    -DCMAKE_CXX_FLAGS="-O1 --coverage -fprofile-update=atomic -DSCIDAVIS_COVERAGE" -DCMAKE_C_FLAGS="-O1" -DCMAKE_EXE_LINKER_FLAGS="--coverage" \
    -DORIGIN_IMPORT=ON -DSEARCH_FOR_UPDATES=ON -DDOWNLOAD_LINKS=OFF -DSCRIPTING_PYTHON=ON > "$B.log" 2>&1 || { tail "$B.log"; exit 1; }
cmake --build build-cov --target scidavis -j6 > "$B/build.log" 2>&1 || { grep -E " error|Error " "$B/build.log" | head; exit 1; }
[ "$1" = build ] && exit 0

rm -rf "$RUN"; find "$B" -name '*.gcda' -delete
all=${*:-$(ls tests/py/test_*.py | sed 's/.*test_//;s/\.py//')}
part() {    # part number, platform of Qt, tests
    local d=$RUN/$1 platform=$2; shift 2
    mkdir -p "$d/tmp" "$d/gcda" "$d/py"; cp -r dist-qt6 "$d/app"; cp build-cov/scidavis/scidavis.exe "$d/app/"
    rm -rf "$d/app/userdata" "$d/app/crash" "$d/app/scidavis.ini"
    for t in "$@"; do
        # the PATH from before the MSYS2 login: the tests look for other Pythons as the program of a user does
        env -u MSYSTEM -u MINGW_PREFIX PATH="${ORIGINAL_PATH:-$PATH}" HOME="$(cygpath -u "$USERPROFILE")" TEMP="$(cygpath -w "$d/tmp")" TMP="$(cygpath -w "$d/tmp")" QT_QPA_PLATFORM=$platform \
            GCOV_PREFIX="$(cygpath -m "$d/gcda")" SCIDAVIS_COVERAGE="$(cygpath -m "$d/py")" \
            pwsh -NoProfile -File tests/run-tests.ps1 -Exe "$(cygpath -w "$d/app/scidavis.exe")" -Filter "$t" -TimeoutSec 240 | grep -v ^TOTAL
    done > "$d/result.txt" 2>&1
}
screen=; rest=
for t in $all; do case $t in 3d*|plot_wizard|main_menu|menu_commands_graphs) screen="$screen $t";; *) rest="$rest $t";; esac; done
i=0; for t in $rest; do n=$((i % 3)); eval "p$n=\"\$p$n $t\""; i=$((i + 1)); done
part 0 offscreen $p0 & part 1 offscreen $p1 & part 2 offscreen $p2 & part 3 windows $screen & wait
cat "$RUN"/?/result.txt | grep -E "TIMEOUT|NO RESULT|[1-9][0-9]* failed|^  "
echo "tests with a result: $(cat "$RUN"/?/result.txt | grep -c SUMMARY) of $(echo $all | wc -w)"
python tests/coverage/report.py "$(cygpath -m "$ROOT")" "$(cygpath -m "$RUN")" > "$B/coverage.txt"; head -${LINES_SHOWN:-12} "$B/coverage.txt"
