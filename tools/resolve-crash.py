#!/usr/bin/env python3
"""Put function names into a SciDAVis crash report.

  python tools/resolve-crash.py crash-20261223-020834.txt scidavis.exe [nm.exe]

scidavis.exe must be the very file of the version that crashed (the release zip has it; it keeps its
symbol table). The report has lines like "#11 scidavis.exe+0x2B44F3"; they get the function name.
"""
import bisect, re, shutil, struct, subprocess, sys


def image_base(path):
    with open(path, "rb") as f:
        d = f.read(4096)
    pe = struct.unpack_from("<I", d, 0x3C)[0]
    return struct.unpack_from("<Q", d, pe + 24 + 24)[0]  # optional header (PE32+): ImageBase


def symbols(exe, nm):
    out = subprocess.run([nm, "-C", "-n", exe], capture_output=True, text=True).stdout
    addrs, names = [], []
    for line in out.splitlines():
        m = re.match(r"([0-9a-fA-F]{8,16}) [TtWw] (.*)", line)
        if m:
            addrs.append(int(m.group(1), 16))
            names.append(m.group(2))
    return addrs, names


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 1
    report, exe = sys.argv[1], sys.argv[2]
    nm = sys.argv[3] if len(sys.argv) > 3 else shutil.which("nm") or "nm"
    base = image_base(exe)
    addrs, names = symbols(exe, nm)
    for line in open(report, encoding="utf-8", errors="replace"):
        line = line.rstrip("\r\n")
        m = re.match(r"(#\d+\s+scidavis\.exe\+0x([0-9A-Fa-f]+))\s*$", line)
        if m and addrs:
            a = base + int(m.group(2), 16)
            i = bisect.bisect_right(addrs, a) - 1
            if i >= 0:
                line = f"{m.group(1)} {names[i]}+0x{a - addrs[i]:X}"
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
