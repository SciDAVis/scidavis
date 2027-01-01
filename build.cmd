@echo off
rem One-click build (Qt 6, MSYS2 UCRT64): configures build-qt6\ on the first run, compiles, and refreshes dist-qt6\
rem (the self-contained portable folder). dist-qt6\python is the bundled Python; delete it and the program runs without scripting.
set MSYSTEM=UCRT64
if not defined MSYS2 set MSYS2=C:\msys64
"%MSYS2%\usr\bin\bash.exe" -lc "cd '%~dp0' && { [ -f build-qt6/CMakeCache.txt ] || cmake -S . -B build-qt6 -G 'MinGW Makefiles' -DCMAKE_BUILD_TYPE=Release -DORIGIN_IMPORT=ON -DSEARCH_FOR_UPDATES=ON -DDOWNLOAD_LINKS=OFF -DSCRIPTING_PYTHON=ON; } && cmake --build build-qt6 -j8 && bash dist.sh"
