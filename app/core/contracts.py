"""Small, strict contracts. Coordinates always describe the captured image."""

import math
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)


class Rect(Contract):
    x: float
    y: float
    width: float = Field(gt=0)
    height: float = Field(gt=0)


class Box(Contract):
    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)
    width: float = Field(gt=0, le=1)
    height: float = Field(gt=0, le=1)

    @model_validator(mode="after")
    def fits(self):
        if self.x + self.width > 1.000001 or self.y + self.height > 1.000001:
            raise ValueError("Box extends outside the captured image")
        return self


class Frame(Contract):
    frame_id: str
    ts_monotonic: float = Field(ge=0)
    source_id: str
    monitor_id: str | None = None
    pixel_size: tuple[int, int]
    logical_rect: Rect | None = None
    crop: Box = Box(x=0, y=0, width=1, height=1)
    rotation: Literal[0, 90, 180, 270] = 0

    @model_validator(mode="after")
    def valid_size(self):
        if min(self.pixel_size) <= 0 or not all(math.isfinite(v) for v in self.pixel_size):
            raise ValueError("Invalid frame size")
        return self


class Annotation(Contract):
    frame_id: str
    kind: Literal["ring", "box", "arrow"] = "ring"
    normalized_bbox: Box
    text: str = Field(max_length=500)
    expires_at: float = Field(ge=0)
