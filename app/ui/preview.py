from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import QWidget

from app.core.contracts import Annotation
from app.ui.theme import TOKENS


def fixture_image() -> QImage:
    """Synthetic pixels only. No desktop read occurs in fixture mode."""
    image = QImage(1000, 560, QImage.Format.Format_RGB888)
    image.fill(QColor("#14112A"))
    painter = QPainter(image)
    painter.setPen(QColor("#C9C4E6"))
    font = painter.font()
    font.setPixelSize(22)
    painter.setFont(font)
    painter.drawText(42, 58, "Sample editor · synthetic practice screen")
    painter.fillRect(40, 100, 920, 350, QColor("#241E3F"))
    painter.drawText(70, 155, "Your project")
    painter.drawText(70, 200, "A safe place to try pointing. No screen is shared.")
    painter.setBrush(QColor(TOKENS["primary"]))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(QRectF(790, 25, 160, 50), 12, 12)
    painter.setPen(QColor("white"))
    painter.drawText(QRectF(790, 25, 160, 50), Qt.AlignmentFlag.AlignCenter, "Export")
    painter.end()
    return image


class Preview(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(480, 270)
        self.setAccessibleName("Annotated image preview")
        self.image = None
        self.annotation: Annotation | None = None

    def clear(self):
        self.image = None
        self.annotation = None
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.image is None:
            painter.setPen(QColor(TOKENS["text-muted"]))
            painter.drawText(
                self.rect(),
                Qt.AlignmentFlag.AlignCenter,
                "No screen captured\nTry the practice screen or share one frame.",
            )
            return
        size = self.image.size().scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio)
        target = QRectF(
            (self.width() - size.width()) / 2,
            (self.height() - size.height()) / 2,
            size.width(),
            size.height(),
        )
        painter.drawImage(target, self.image)
        if self.annotation:
            b = self.annotation.normalized_bbox
            rect = QRectF(
                target.x() + b.x * target.width(),
                target.y() + b.y * target.height(),
                b.width * target.width(),
                b.height * target.height(),
            )
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(TOKENS["pink"]), 4))
            painter.drawRoundedRect(rect, rect.height() / 2, rect.height() / 2)
