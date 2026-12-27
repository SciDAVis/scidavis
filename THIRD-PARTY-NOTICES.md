# Licence and third-party components

## SciDAVis

SciDAVis is free software: you can redistribute it and modify it under the terms of the GNU
General Public License as published by the Free Software Foundation, either version 2 of the
License, or (at your option) any later version. It comes WITHOUT ANY WARRANTY.

- `LICENSE-GPL-2.0.txt` and `LICENSE-GPL-3.0.txt` are the texts of both versions.
- It was written by the people named in *Help > About SciDAVis* and is based on QtiPlot.

**Licence of the portable build as a whole.** The zip contains PyQt6, GNU Scientific Library
(libgsl), libimagequant and other parts that are available under the GNU GPL version 3 only (or
version 3 or later). SciDAVis allows "version 2 or any later version", so the build as a whole is
distributed under the **GNU GPL version 3**. Every component keeps its own licence, listed below.
If you build SciDAVis yourself without the optional Python part, PyQt6 is not included.

## Source code

- **SciDAVis:** the source of each release is the tag of the same name in
  <https://github.com/SciDAVis/scidavis> (each release has a tag). The built-in
  libraries in `3rdparty/` (QwtPlot3D with gl2ps, liborigin, MicroTeX) are git submodules of it; the
  `...-source.tar.gz` of each release contains the program together with them.
- **Everything else** in the zip is an unmodified build of an MSYS2 / MinGW-w64 (UCRT64) package or
  a PyPI / MSYS2 Python package. The exact package versions are in `licenses/PACKAGES.md`. Sources
  and build recipes of the MSYS2 packages are public at <https://github.com/msys2/MINGW-packages>
  (and <https://repo.msys2.org/mingw/sources/>); sources of the Python packages are on
  <https://pypi.org/>. Qt 6 sources are at <https://download.qt.io/>.
- **Written offer:** if you cannot get the source of a GPL or LGPL component from these places,
  open an issue at <https://github.com/SciDAVis/scidavis/issues> and the source of the exact
  version in this release will be provided. Qt is used as a dynamically linked library (the Qt
  DLLs next to `scidavis.exe`), so you can replace them with your own build of Qt 6 (the same minor version).

## Built-in libraries (source in `3rdparty/`)

| Component | Licence | Where |
|---|---|---|
| QScintilla (MSYS2 package qscintilla-qt6, linked; editor of notes and scripts) | GPL 3 (Riverbank Computing; also under a commercial licence) | `licenses/qscintilla-qt6` in the zip |
| Qwt 6 (MSYS2 package qwt-qt6, linked) | Qwt License 1.0 (LGPL with exceptions) | `licenses/qwt-qt6` in the zip |
| QwtPlot3D (with gl2ps) | QwtPlot3D licence (zlib-like); gl2ps: GL2PS licence or LGPL | `3rdparty/qwtplot3d/LICENSE`, `COPYING.GL2PS` |
| liborigin (Origin project import) | GPL 3 | `3rdparty/liborigin/COPYING` |
| MicroTeX (LaTeX in plots) | MIT | `3rdparty/microtex/LICENSE` |
| MicroTeX fonts and symbol sets (`res/`) | Knuth licence, SIL OFL and the others next to them | `res/fonts/licences/`, `res/*/LICENSE` |
| minigzip (zlib example code) | zlib licence | `3rdparty/minigzip/` |

## Libraries and Python packages in the zip

The complete, generated list with versions and licences is in **`licenses/PACKAGES.md`**; the
licence texts of the MSYS2 packages are in the folders of `licenses/`, those of the Python
packages in their `*.dist-info` folders under `python/lib/python3.14/site-packages/`. In short:

- **Qt 6** (LGPL 3 with the Qt GPL exception), **GCC runtime** (GPL 3 with the GCC Runtime
  Library Exception), **libzmq** (MPL 2.0), **GLib, FriBidi, libiconv, libquadmath** (LGPL 2.1+) are
  dynamically linked libraries.
- **GSL, PyQt6, QScintilla, libimagequant, libtasn1, gettext-runtime** are GPL 3 (or later) and are the reason
  why the zip as a whole is GPL 3.
- The rest are permissive licences (MIT, BSD, zlib, Apache 2.0, PSF, ICU, public domain ...).

## Names and trademarks

Origin and OriginPro are trademarks of OriginLab Corporation, QtiPlot is a product of its authors, Windows
is a trademark of Microsoft Corporation, Qt is a trademark of The Qt Company, Python is a trademark of the
Python Software Foundation. They are named only to say what SciDAVis can open, replace or run on; SciDAVis has no
connection with these companies and products.
