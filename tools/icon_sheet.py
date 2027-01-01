"""Contact sheet of the SVG icons (light and dark), for looking at them: python tools/icon_sheet.py out.png
Needs PyQt6 (QtSvg)."""
import os, sys
from PyQt6.QtCore import QByteArray, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QGuiApplication, QImage, QPainter
from PyQt6.QtSvg import QSvgRenderer

d = os.path.join(os.path.dirname(__file__), "..", "scidavis", "icons", "svg")
names = sorted(f[:-4] for f in os.listdir(d) if f.endswith(".svg"))
app = QGuiApplication([])
cell, cols = 96, 14
rows = (len(names) + cols - 1) // cols
img = QImage(cols * cell * 2, rows * cell, QImage.Format.Format_ARGB32)
p = QPainter(img)
for half, (bg, ink) in enumerate((("#f4f4f4", "#222222"), ("#2b2b2e", "#e4e4e4"))):
    p.fillRect(half * cols * cell, 0, cols * cell, rows * cell, QColor(bg))
    for i, n in enumerate(names):
        svg = open(os.path.join(d, n + ".svg"), encoding="utf-8").read().replace("currentColor", ink)
        r = QSvgRenderer(QByteArray(svg.encode()))
        x, y = half * cols * cell + (i % cols) * cell, (i // cols) * cell
        r.render(p, QRectF(x + 24, y + 10, 48, 48))
        r.render(p, QRectF(x + 4, y + 62, 22, 22))
        r.render(p, QRectF(x + 30, y + 66, 16, 16))
        p.setPen(QColor(ink)); p.setFont(QFont("Segoe UI", 6))
        p.drawText(QRectF(x, y + 82, cell, 14), Qt.AlignmentFlag.AlignCenter, n)
p.end()
img.save(sys.argv[1] if len(sys.argv) > 1 else "icons.png")
print(len(names), "icons")
