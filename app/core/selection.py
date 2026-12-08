"""Crop first, then replace every pixel outside the user's closed lasso with black."""

import math
from dataclasses import dataclass

from PySide6.QtCore import QBuffer, QIODevice, QPointF, QRect, QRectF
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath


@dataclass(frozen=True)
class SelectedRegion:
    frame_id: str
    png: bytes
    width: int
    height: int


def image_rect(view_width, view_height, image_width, image_height):
    scale = min(view_width / image_width, view_height / image_height)
    w, h = image_width * scale, image_height * scale
    return QRectF((view_width - w) / 2, (view_height - h) / 2, w, h)


def image_point(point, target, image):
    if not target.contains(point):
        return None
    return QPointF(
        (point.x() - target.x()) * image.width() / target.width(),
        (point.y() - target.y()) * image.height() / target.height(),
    )


def mask_selection(image: QImage, points: list[QPointF], frame_id: str) -> SelectedRegion:
    if image.isNull() or len(points) < 4 or len(points) > 10000:
        raise ValueError("Draw a closed circle around the object.")
    if any(
        not math.isfinite(p.x())
        or not math.isfinite(p.y())
        or p.x() < 0
        or p.y() < 0
        or p.x() > image.width()
        or p.y() > image.height()
        for p in points
    ):
        raise ValueError("Keep the selection inside the shared image.")
    # Close only an intentional loop, never a stroke across a whole desktop.
    distance = math.hypot(points[0].x() - points[-1].x(), points[0].y() - points[-1].y())
    xs, ys = [p.x() for p in points], [p.y() for p in points]
    if distance > max(8, min(max(xs) - min(xs), max(ys) - min(ys)) * 0.2):
        raise ValueError("Close the circle before lifting the pointer.")
    area = (
        abs(sum(a.x() * b.y() - b.x() * a.y() for a, b in zip(points, points[1:] + points[:1]))) / 2
    )
    if area < 64:
        raise ValueError("Circle a larger area.")
    bounds = QRect(
        math.floor(min(xs)),
        math.floor(min(ys)),
        math.ceil(max(xs)) - math.floor(min(xs)),
        math.ceil(max(ys)) - math.floor(min(ys)),
    )
    bounds = bounds.intersected(image.rect())
    if bounds.isEmpty() or bounds.width() * bounds.height() > 40_000_000:
        raise ValueError("Selection dimensions are unsupported.")
    path = QPainterPath()
    path.moveTo(points[0] - QPointF(bounds.x(), bounds.y()))
    for point in points[1:]:
        path.lineTo(point - QPointF(bounds.x(), bounds.y()))
    path.closeSubpath()
    masked = QImage(bounds.size(), QImage.Format.Format_RGB888)
    masked.fill(QColor("black"))
    painter = QPainter(masked)
    # Binary clipping deliberately avoids exposing edge pixels through alpha blending.
    painter.setClipPath(path)
    painter.drawImage(QPointF(0, 0), image.copy(bounds))
    painter.end()
    if max(masked.width(), masked.height()) > 1600:
        from PySide6.QtCore import Qt

        masked = masked.scaled(
            1600,
            1600,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    if not masked.save(buffer, "PNG"):
        raise ValueError("Could not prepare the selected region.")
    return SelectedRegion(frame_id, bytes(buffer.data()), masked.width(), masked.height())
