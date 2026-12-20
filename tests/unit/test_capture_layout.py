import pytest

from app.adapters.capture.portal import packed_rgb


def test_rgb_copy_removes_prefix_and_row_padding():
    source = b"xx" + b"abcdef" + b"00" + b"ghijkl" + b"11"
    assert packed_rgb(memoryview(source), 2, 2, 8, 2) == b"abcdefghijkl"


@pytest.mark.parametrize(
    "data,width,height,stride,offset",
    [
        (b"short", 2, 2, 8, 0),
        (b"x" * 20, 2, 2, 5, 0),
        (b"x" * 20, 2, 2, -8, 0),
        (b"x" * 20, 2, 2, 8, -1),
        (b"x" * 20, 0, 2, 8, 0),
        (b"x" * 20, 2, -1, 8, 0),
        (b"x", 10000, 10000, 30000, 0),
    ],
)
def test_incomplete_or_unsupported_capture_is_rejected(data, width, height, stride, offset):
    with pytest.raises(RuntimeError, match="layout is unsupported"):
        packed_rgb(data, width, height, stride, offset)
