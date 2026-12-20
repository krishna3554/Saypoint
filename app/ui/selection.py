from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from app.core.selection import image_point, image_rect, mask_selection


class SelectionCanvas(QWidget):
    selected = Signal(object)
    invalid = Signal(str)
    drawing_started = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(320, 180)
        self.setAccessibleName("Shared image. Drag a closed circle around the object.")
        self.image = None
        self.frame_id = ""
        self.points = []
        self.history = []
        self.drawing = False

    def set_image(self, image, frame_id):
        self.clear()
        self.image = image
        self.frame_id = frame_id
        self.update()

    def clear(self):
        self.image = None
        self.frame_id = ""
        self.points = []
        self.history = []
        self.drawing = False
        self.update()

    def target(self):
        return image_rect(self.width(), self.height(), self.image.width(), self.image.height())

    def mousePressEvent(self, event):
        if self.image is None or event.button() != Qt.MouseButton.LeftButton:
            return
        point = image_point(event.position(), self.target(), self.image)
        if point is None:
            return
        self.points = [point]
        self.drawing = True
        self.drawing_started.emit()
        self.update()

    def mouseMoveEvent(self, event):
        if not self.drawing:
            return
        point = image_point(event.position(), self.target(), self.image)
        if point is None or len(self.points) >= 10000:
            self.drawing = False
            self.points = []
            self.invalid.emit("Keep the circle inside the image and try again.")
        elif (point - self.points[-1]).manhattanLength() >= 1:
            self.points.append(point)
        self.update()

    def mouseReleaseEvent(self, event):
        if not self.drawing or event.button() != Qt.MouseButton.LeftButton:
            return
        self.drawing = False
        point = image_point(event.position(), self.target(), self.image)
        if point is None:
            self.points = []
            self.invalid.emit("Keep the circle inside the image and try again.")
            self.update()
            return
        self.points.append(point)
        try:
            region = mask_selection(self.image, self.points, self.frame_id)
        except ValueError as exc:
            self.points = []
            self.invalid.emit(str(exc))
        else:
            self.history.append(list(self.points))
            self.history = self.history[-20:]
            self.selected.emit(region)
        self.update()

    def clear_selection(self):
        self.points = []
        self.history = []
        self.drawing = False
        self.drawing_started.emit()
        self.update()

    def undo_selection(self):
        self.drawing_started.emit()
        unfinished = self.drawing or self.points != (self.history[-1] if self.history else [])
        self.drawing = False
        if self.history and not unfinished:
            self.history.pop()
        self.points = list(self.history[-1]) if self.history else []
        if self.image is not None and self.points:
            self.selected.emit(mask_selection(self.image, self.points, self.frame_id))
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        if self.image is None:
            painter.setPen(QColor("#C9C4E6"))
            painter.drawText(
                self.rect(),
                Qt.AlignmentFlag.AlignCenter,
                "Share one display, then circle an object here.",
            )
            return
        target = self.target()
        painter.drawImage(target, self.image)
        if self.points:
            path = QPainterPath()

            def view(p):
                return QPointF(
                    target.x() + p.x() * target.width() / self.image.width(),
                    target.y() + p.y() * target.height() / self.image.height(),
                )

            path.moveTo(view(self.points[0]))
            for point in self.points[1:]:
                path.lineTo(view(point))
            if not self.drawing:
                path.closeSubpath()
            painter.setPen(QPen(QColor("#FF5C8A"), 3))
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.drawPath(path)
