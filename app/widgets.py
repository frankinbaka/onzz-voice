"""Tema visual ONZZ Labs e widgets desenhados à mão."""
import math

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QBrush, QColor, QFont, QLinearGradient, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import QLabel, QWidget

BG1, BG2 = "#081430", "#0E2350"
CARD, BORDER = "#0F1D3D", "#1D3566"
TEXT, MUTED = "#F4F0E6", "#8A9BBF"
CYAN, MINT, MINT2 = "#3FC1F5", "#63E6CF", "#7EEFD6"
DANGER = "#FF6B81"
FONT = "Poppins"

QSS = f"""
* {{ font-family: '{FONT}', 'Segoe UI'; color: {TEXT}; font-size: 13px; }}
QMainWindow, QDialog {{ background: {BG1}; }}
QToolTip {{ background: {CARD}; border: 1px solid {BORDER}; color: {TEXT}; }}
#sidebar {{ background: rgba(6, 14, 34, 0.75); border-right: 1px solid {BORDER}; }}
QPushButton#nav {{ text-align: left; padding: 11px 16px; border-radius: 12px; border: none;
    background: transparent; color: {MUTED}; font-weight: 500; font-size: 14px; }}
QPushButton#nav:hover {{ background: rgba(63,193,245,0.08); color: {TEXT}; }}
QPushButton#nav:checked {{ background: rgba(99,230,207,0.12); color: {MINT2}; font-weight: 600; }}
QPushButton#primary {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {CYAN}, stop:1 {MINT});
    color: #0A1B3A; border: none; border-radius: 14px; padding: 11px 22px; font-weight: 700; font-size: 14px; }}
QPushButton#primary:hover {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #5ccdf7, stop:1 #7ff0dc); }}
QPushButton#primary:disabled {{ background: {BORDER}; color: {MUTED}; }}
QPushButton#ghost {{ background: transparent; border: 1.5px solid {BORDER}; border-radius: 12px;
    padding: 8px 16px; font-weight: 600; }}
QPushButton#ghost:hover {{ border-color: {MINT}; color: {MINT2}; }}
QPushButton#danger {{ background: transparent; border: 1.5px solid #4a2236; border-radius: 12px;
    padding: 8px 16px; font-weight: 600; color: {DANGER}; }}
QPushButton#danger:hover {{ border-color: {DANGER}; }}
#card {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 18px; }}
QLabel#h1 {{ font-size: 34px; font-weight: 800; }}
QLabel#h2 {{ font-size: 18px; font-weight: 700; }}
QLabel#muted {{ color: {MUTED}; }}
QLabel#label {{ color: {MUTED}; font-size: 11px; font-weight: 700; letter-spacing: 2px; }}
QLabel#pill {{ border: 2px solid {MINT}; border-radius: 17px; padding: 5px 18px; color: {MINT2};
    font-weight: 800; font-size: 11px; letter-spacing: 4px; }}
QLabel#chip {{ border: 1.5px solid {MINT}; border-radius: 12px; padding: 2px 10px; color: {MINT2};
    font-weight: 600; font-size: 12px; }}
QLineEdit, QPlainTextEdit, QComboBox {{ background: #0A1733; border: 1.5px solid {BORDER};
    border-radius: 12px; padding: 8px 12px; selection-background-color: {CYAN}; }}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus {{ border-color: {MINT}; }}
QComboBox::drop-down {{ border: none; width: 26px; }}
QComboBox QAbstractItemView {{ background: {CARD}; border: 1px solid {BORDER}; selection-background-color: #173a6b; }}
QCheckBox {{ spacing: 10px; }}
QCheckBox::indicator {{ width: 20px; height: 20px; border-radius: 6px; border: 1.5px solid {BORDER}; background: #0A1733; }}
QCheckBox::indicator:checked {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 {CYAN}, stop:1 {MINT}); border: none; }}
QListWidget {{ background: transparent; border: none; }}
QListWidget::item {{ padding: 6px 4px; border-bottom: 1px solid rgba(29,53,102,0.5); }}
QScrollArea {{ background: transparent; border: none; }}
QScrollBar:vertical {{ background: transparent; width: 8px; }}
QScrollBar::handle:vertical {{ background: {BORDER}; border-radius: 4px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QProgressBar {{ background: #0A1733; border: 1px solid {BORDER}; border-radius: 8px; height: 14px; text-align: center; font-size: 10px; }}
QProgressBar::chunk {{ border-radius: 7px; background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {CYAN}, stop:1 {MINT}); }}
"""


def gradient(x1, y1, x2, y2):
    g = QLinearGradient(x1, y1, x2, y2)
    g.setColorAt(0, QColor(CYAN))
    g.setColorAt(1, QColor(MINT))
    return g


class GradientLabel(QLabel):
    """Texto com degradê azul claro → verde claro, como no carrossel."""

    def __init__(self, text, size=34, weight=QFont.ExtraBold, parent=None):
        super().__init__(text, parent)
        self.setStyleSheet(f"font-size: {size}px; font-weight: 800;")

        self.setMinimumHeight(int(size * 1.35))

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w = self.fontMetrics().horizontalAdvance(self.text())
        p.setPen(QPen(QBrush(gradient(0, 0, max(w, 1), 0)), 1))
        p.setFont(self.font())
        p.drawText(self.rect(), int(self.alignment() | Qt.AlignVCenter), self.text())


class Background(QWidget):
    """Fundo azul escuro com os círculos sutis da marca."""

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = self.rect()
        g = QLinearGradient(0, 0, r.width() * 0.4, r.height())
        g.setColorAt(0, QColor(BG1))
        g.setColorAt(1, QColor(BG2))
        p.fillRect(r, g)
        p.setPen(QPen(QColor(255, 255, 255, 10), 1.2))
        c = QPointF(r.width() * 0.78, r.height() * 0.55)
        for rad in (260, 420, 600):
            p.drawEllipse(c, rad, rad)
        glow = QRadialGradient(QPointF(r.width(), r.height()), r.width() * 0.5)
        glow.setColorAt(0, QColor(34, 195, 178, 45))
        glow.setColorAt(1, QColor(34, 195, 178, 0))
        p.fillRect(r, glow)


class Orb(QWidget):
    """O anel da logo ONZZ com barras de voz que reagem ao microfone."""

    COLORS = {"listening": MINT2, "awaiting": CYAN, "thinking": CYAN, "paused": MUTED, "off": "#3a4a6e", "loading": MUTED}

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(240, 240)
        self.state = "off"
        self.level = 0.0
        self._shown = 0.0
        self._t = 0.0
        self._timer = QTimer(self, interval=33, timeout=self._tick)
        self._timer.start()

    def set_level(self, v):
        self.level = v

    def set_state(self, s):
        self.state = s
        self.update()

    def _tick(self):
        self._t += 0.033
        self._shown += (self.level - self._shown) * 0.35
        self.level *= 0.9
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        side = min(self.width(), self.height())
        cx, cy = self.width() / 2, self.height() / 2
        R = side * 0.33
        active = self.state in ("listening", "awaiting", "thinking")
        color = QColor(self.COLORS.get(self.state, MUTED))

        if active:  # brilho pulsando
            pulse = 0.5 + 0.5 * math.sin(self._t * (6 if self.state == "awaiting" else 2.2))
            glow = QRadialGradient(QPointF(cx, cy), R * 1.7)
            c1 = QColor(color)
            c1.setAlpha(int(40 + 50 * pulse + 80 * self._shown))
            glow.setColorAt(0, c1)
            glow.setColorAt(1, QColor(0, 0, 0, 0))
            p.setBrush(glow)
            p.setPen(Qt.NoPen)
            p.drawEllipse(QPointF(cx, cy), R * 1.7, R * 1.7)

        pen = QPen(QColor("#FFFFFF") if active else QColor("#5d6f95"), R * 0.36)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        rect = QRectF(cx - R, cy - R, 2 * R, 2 * R)
        # anel de 80° (topo) indo anti-horário até 12° (direita), igual à logo
        p.drawArc(rect, int(80 * 16), int(292 * 16))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(MINT2) if active else QColor("#5d6f95"))
        a = math.radians(46)
        p.drawEllipse(QPointF(cx + R * math.cos(a), cy - R * math.sin(a)), R * 0.18, R * 0.18)

        # barras de voz
        p.setBrush(color)
        base = [0.36, 0.7, 1.0, 0.7, 0.36]
        bw, gap = R * 0.17, R * 0.27
        for i, b in enumerate(base):
            wobble = 0.5 + 0.5 * math.sin(self._t * 9 + i * 1.3)
            h = R * 0.95 * b * (0.45 + 0.55 * min(1.0, self._shown * (0.7 + 0.6 * wobble))) if active \
                else R * 0.95 * b * 0.45
            x = cx + (i - 2) * gap - bw / 2
            p.drawRoundedRect(QRectF(x, cy - h / 2, bw, h), bw / 2, bw / 2)
