"""Custom widgets: circular progress, drop zone."""

from PySide6.QtWidgets import QWidget, QFrame, QVBoxLayout, QHBoxLayout, QLabel, QSizePolicy
from PySide6.QtCore import Qt, QRectF, QPropertyAnimation, QEasingCurve, Property, Signal
from PySide6.QtGui import QPainter, QPen, QColor, QBrush, QConicalGradient, QFont

from .constants import C
from .utils import fmt_size, file_icon


class CircularProgress(QWidget):
    def __init__(self, size=180, line=12, parent=None):
        super().__init__(parent)
        self._sz = size
        self._lw = line
        self._val = 0.0
        self.setFixedSize(size, size)
        self._anim = QPropertyAnimation(self, b"val")
        self._anim.setDuration(350)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)

    def _gv(self):
        return self._val

    def _sv(self, v):
        self._val = max(0.0, min(100.0, v))
        self.update()

    val = Property(float, _gv, _sv)

    def set_progress(self, target):
        target = max(0.0, min(100.0, target))
        self._anim.stop()
        self._anim.setStartValue(self._val)
        self._anim.setEndValue(target)
        self._anim.start()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        pad = self._lw + 6
        r = QRectF(pad, pad, self._sz - 2 * pad, self._sz - 2 * pad)
        cx, cy = self._sz / 2, self._sz / 2

        p.setPen(QPen(QColor(C["border"]), self._lw, cap=Qt.RoundCap))
        p.drawArc(r, 0, 360 * 16)

        if self._val > 0:
            span = -int(self._val * 3.6 * 16)
            p.setPen(QPen(QColor(99, 102, 241, 45), self._lw + 10, cap=Qt.RoundCap))
            p.drawArc(r, 90 * 16, span)
            g = QConicalGradient(cx, cy, 90)
            g.setColorAt(0.0, QColor(C["accent"]))
            g.setColorAt(0.5, QColor(C["green"]))
            g.setColorAt(1.0, QColor(C["accent"]))
            p.setPen(QPen(QBrush(g), self._lw, cap=Qt.RoundCap))
            p.drawArc(r, 90 * 16, span)

        p.setPen(QColor(C["text"]))
        p.setFont(QFont("Segoe UI", 24, QFont.Bold))
        p.drawText(self.rect(), Qt.AlignCenter, f"{self._val:.0f}%")


class DropZone(QFrame):
    files_dropped = Signal(list)

    _NORMAL = f"""
        QFrame {{
            background:{C['surface']}; border:2px dashed {C['border']};
            border-radius:14px;
        }}
    """
    _HOVER = f"""
        QFrame {{
            background:{C['surface2']}; border:2px dashed {C['accent']};
            border-radius:14px;
        }}
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setMinimumHeight(130)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        self.setStyleSheet(self._NORMAL)

        lay = QVBoxLayout(self)
        lay.setAlignment(Qt.AlignCenter)
        ico = QLabel("📂")
        ico.setFont(QFont("Segoe UI", 36))
        ico.setAlignment(Qt.AlignCenter)
        ico.setStyleSheet("border:none; background:transparent;")
        lay.addWidget(ico)
        t1 = QLabel("Drag & drop files here")
        t1.setFont(QFont("Segoe UI", 13, QFont.DemiBold))
        t1.setStyleSheet(f"color:{C['text2']}; border:none; background:transparent;")
        t1.setAlignment(Qt.AlignCenter)
        lay.addWidget(t1)
        t2 = QLabel("or use the buttons below")
        t2.setFont(QFont("Segoe UI", 10))
        t2.setStyleSheet(f"color:{C['muted']}; border:none; background:transparent;")
        t2.setAlignment(Qt.AlignCenter)
        lay.addWidget(t2)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()
            self.setStyleSheet(self._HOVER)

    def dragLeaveEvent(self, _):
        self.setStyleSheet(self._NORMAL)

    def dropEvent(self, e):
        self.setStyleSheet(self._NORMAL)
        paths = [u.toLocalFile() for u in e.mimeData().urls() if u.toLocalFile()]
        if paths:
            self.files_dropped.emit(paths)
