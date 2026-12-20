"""Lightweight native surfaces inspired by the reference's quiet dotted workspace."""

from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QWidget


class Workspace(QWidget):
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#F6F5F2"))
        painter.setPen(QColor("#DAD8D2"))
        for x in range(12, self.width(), 24):
            for y in range(12, self.height(), 24):
                painter.drawPoint(x, y)
