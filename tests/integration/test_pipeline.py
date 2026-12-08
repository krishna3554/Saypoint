"""Exercise the real GStreamer buffer/stride reader without a desktop stream."""

import pytest

from app.adapters.capture.portal import read_frame
from app.core.session import Turn


def test_real_gstreamer_rgb_padding_and_cleanup(monkeypatch):
    gi = pytest.importorskip("gi")
    try:
        for namespace in ("Gst", "GstApp", "GstVideo"):
            gi.require_version(namespace, "1.0")
    except ValueError:
        pytest.skip("System GStreamer base typelibs are not installed")
    from gi.repository import Gst

    Gst.init(None)
    if not Gst.ElementFactory.find("videotestsrc"):
        pytest.skip("GStreamer test-source plugin is unavailable")
    parse = Gst.parse_launch
    pipelines = []

    def fixture_pipeline(_):
        pipeline = parse(
            "videotestsrc num-buffers=1 ! video/x-raw,format=RGB,width=7,height=5 ! "
            "appsink name=frame max-buffers=1 drop=true sync=false"
        )
        pipelines.append(pipeline)
        return pipeline

    monkeypatch.setattr(Gst, "parse_launch", fixture_pipeline)
    pixels = read_frame(-1, 123, Turn("test", consented=True))
    assert (pixels.width, pixels.height) == (7, 5)
    assert len(pixels.rgb) == 7 * 5 * 3
    assert pipelines[0].get_state(Gst.SECOND).state == Gst.State.NULL
