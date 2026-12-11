"""Gera assets/icon.ico e assets/logo.png a partir de assets/logo.svg."""
import io
import os
import sys

from PIL import Image
from PySide6.QtCore import QBuffer, Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
assets = os.path.join(root, "assets")
app = QGuiApplication(sys.argv)
r = QSvgRenderer(os.path.join(assets, "logo.svg"))
img = QImage(1024, 1024, QImage.Format_ARGB32)
img.fill(Qt.transparent)
p = QPainter(img)
p.setRenderHint(QPainter.Antialiasing)
r.render(p)
p.end()
buf = QBuffer()
buf.open(QBuffer.ReadWrite)
img.save(buf, "PNG")
big = Image.open(io.BytesIO(bytes(buf.data())))
big.save(os.path.join(assets, "logo.png"))
big.save(os.path.join(assets, "icon.ico"), sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])
print("ok")
