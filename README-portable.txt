SciDAVis 3.1 - portable build for Windows 10/11 (64 bit)
=========================================================

Run scidavis.exe. There is no installer: unpack this folder anywhere (a USB stick works too)
and delete it to remove the program. Nothing is written to the registry or to AppData.

Settings and recent files are kept in scidavis.ini next to scidavis.exe (it is created at the
first start). To move to a new computer copy the whole folder.

Folders
  python\    the bundled Python 3.14 with numpy, scipy, IPython and matplotlib. Delete it and the
             program works without Python scripting.
  pylib\     the Python files of the program itself
  plugins\   plugins: Scripting > Plugins > Manage plugins
  userdata\  what the plugins keep: history and settings of the IPython console
  manual\    the handbook (Help > Manual opens manual\index.html)
  res\       fonts for LaTeX formulas in plots
  translations\  languages (Preferences > Language)

Updates
  Help > Search for Updates looks at https://github.com/SciDAVis/scidavis/releases when you
  choose it (it does not check by itself). If a newer version exists it can download it,
  replace the program files after the program has quit and start it again. scidavis.ini is
  never touched. If something goes wrong, see update\update.log; or simply download the zip
  from the Releases page and unpack it over the folder.

Windows may show "Windows protected your PC" (SmartScreen) for a program that is new and not
signed: choose "More info" and "Run anyway". The zip can be checked with the SHA-256 sum
published with each release.

Source code, bug reports and wishes: https://github.com/SciDAVis/scidavis
Licence: GNU GPL version 2 or later (see LICENSE-GPL-2.0.txt and LICENSE-GPL-3.0.txt); third-party components:
THIRD-PARTY-NOTICES.md.
