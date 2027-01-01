# SciDAVis - how to build

SciDAVis is built with CMake against **Qt 6** and **Qwt 6.3**.

## Getting the source

Three libraries in `3rdparty/` (liborigin, QwtPlot3D, MicroTeX) are git submodules:

    git clone --recurse-submodules https://github.com/SciDAVis/scidavis

In a copy cloned without them, and after a change of branch or a pull:

    git submodule update --init

The "Source code" archives that GitHub adds to a release do not contain submodules; use the
`...-source.tar.gz` of the release (made by `tools/source_archive.sh`).

## Requirements
- CMake 3.16+, a C++17 compiler (GCC / MinGW-w64, or MSVC)
- Qt 6 (Base, SVG, Tools, OpenGL widgets; Qt 6.5 or newer)
- Qwt 6.3 for Qt 6, QScintilla for Qt 6 (the editor of notes and scripts)
- GSL, muParser, tinyxml2, zlib

For the optional Python scripting (`-DSCRIPTING_PYTHON=ON`):
- Python 3, PyQt6, PyQt-builder and sip 6, numpy
- for the IPython console: IPython, ipykernel, qtconsole, pyzmq (scipy is used by several examples)

## Windows (MSYS2, the way the releases are built)
1. Install [MSYS2](https://www.msys2.org) and open the **UCRT64** shell.
2. Install the packages (all are `mingw-w64-ucrt-x86_64-*`): `cmake ninja gcc qt6-base qt6-svg qt6-tools
   qt6-translations gsl muparser tinyxml2 pkgconf python python-numpy python-scipy python-pyqt6 pyqt-builder sip
   qwt-qt6 qscintilla-qt6 python-ipython python-ipykernel python-qtconsole`
3. Build and assemble the portable folder:
   ```
   cmake -S . -B build-qt6 -G "MinGW Makefiles" -DCMAKE_BUILD_TYPE=Release -DORIGIN_IMPORT=ON \
         -DSEARCH_FOR_UPDATES=ON -DDOWNLOAD_LINKS=OFF -DSCRIPTING_PYTHON=ON
   cmake --build build-qt6 -j8
   bash dist.sh          # build-qt6/ -> dist-qt6/ (Qt, Python, licences, handbook)
   ```
   `build.cmd` does all this with one click (it expects MSYS2 in `C:\msys64`; another
   place: `set MSYS2=...` first).
4. Run the script tests on the result: `pwsh tests/run-tests.ps1 -Exe dist-qt6/scidavis.exe`
   (one program start per file in `tests/py`; the continuous integration does the same).

## Linux / macOS
The same CMake project, with the system packages of Qt 6, Qwt 6.3 (Qt 6 build), QScintilla (Qt 6), GSL, muParser:
```
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DSCRIPTING_PYTHON=ON
cmake --build build -j
```
Only the Windows build is tested regularly; the Linux and macOS ones may need small fixes (patches welcome).

## Translations
`cmake --build build-qt6 --target update_translations` extracts the strings into `scidavis/translations/*.ts`
(needs `lupdate` of Qt 6); an ordinary build only compiles them. Edit the `.ts` files with Qt Linguist.
