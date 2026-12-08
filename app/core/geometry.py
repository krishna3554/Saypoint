from app.core.contracts import Annotation, Frame, Rect


class UntrustedGeometry(ValueError):
    pass


def project(frame: Frame, mark: Annotation, current: Rect | None, now: float) -> Rect:
    """Only project a fresh image with independently verified desktop geometry.

    Rotated/mirrored or unmapped sources deliberately use the preview for this spike.
    The preview itself uses normalized image coordinates and needs no desktop mapping.
    """
    if frame.frame_id != mark.frame_id or now >= mark.expires_at:
        raise UntrustedGeometry("Annotation expired or belongs to another frame")
    if now < frame.ts_monotonic or now - frame.ts_monotonic > 20:
        raise UntrustedGeometry("Frame is stale")
    if not frame.monitor_id or current is None or current != frame.logical_rect:
        raise UntrustedGeometry("Monitor mapping is missing or changed")
    if frame.rotation:
        raise UntrustedGeometry("Rotated sources require preview")
    crop, box = frame.crop, mark.normalized_bbox
    return Rect(
        x=current.x + (crop.x + box.x * crop.width) * current.width,
        y=current.y + (crop.y + box.y * crop.height) * current.height,
        width=box.width * crop.width * current.width,
        height=box.height * crop.height * current.height,
    )
