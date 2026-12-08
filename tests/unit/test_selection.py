import math

import pytest
from PySide6.QtCore import QPointF
from PySide6.QtGui import QColor, QImage

from app.core.selection import image_point, image_rect, mask_selection


def circle(cx=50, cy=50, radius=30):
    return [
        QPointF(cx + math.cos(i * math.pi / 32) * radius, cy + math.sin(i * math.pi / 32) * radius)
        for i in range(65)
    ]


def test_mask_removes_pixels_outside_lasso_and_crops():
    image = QImage(100, 100, QImage.Format.Format_RGB888)
    image.fill(QColor("red"))
    region = mask_selection(image, circle(), "frame")
    result = QImage.fromData(region.png, "PNG")
    assert (result.width(), result.height()) == (60, 60)
    assert result.pixelColor(0, 0) == QColor("black")
    assert result.pixelColor(30, 30) == QColor("red")
    assert region.frame_id == "frame"


@pytest.mark.parametrize("size", [(800, 600), (1000, 750), (1200, 900), (600, 900)])
def test_preview_mapping_is_independent_of_dpi_and_letterboxing(size):
    image = QImage(1920, 1080, QImage.Format.Format_RGB888)
    target = image_rect(*size, 1920, 1080)
    center = image_point(target.center(), target, image)
    assert center.x() == pytest.approx(960)
    assert center.y() == pytest.approx(540)
    assert image_point(QPointF(-1, -1), target, image) is None


@pytest.mark.parametrize(
    "points",
    [
        [],
        [QPointF(1, 1)] * 4,
        [QPointF(0, 0), QPointF(90, 0), QPointF(90, 90), QPointF(0, 90)],
        [QPointF(float("nan"), 1)] * 4,
        circle(-10, -10),
    ],
)
def test_invalid_lasso_cannot_fall_back_to_whole_image(points):
    image = QImage(100, 100, QImage.Format.Format_RGB888)
    with pytest.raises(ValueError):
        mask_selection(image, points, "frame")
