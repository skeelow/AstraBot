"""M1 -- perception pipeline tests.

The matching tests need no live game; ``test_live_screen_grab_shape``
additionally proves the live Windows capture path works (needs a display).
"""
import numpy as np
import pytest

from astra.perception import capture, match


def _screen(h: int, w: int) -> np.ndarray:
    """A smooth 2D gradient 'screen' -- realistic-ish, non-flat, deterministic."""
    x = np.arange(w, dtype=np.uint16)
    y = np.arange(h, dtype=np.uint16)
    frame = np.zeros((h, w, 3), dtype=np.uint8)
    frame[..., 0] = x[None, :] % 256
    frame[..., 1] = y[:, None] % 256
    frame[..., 2] = (x[None, :] + y[:, None]) % 256
    return frame


def test_template_match_locates_known_element():
    frame = _screen(480, 640)
    icon = np.zeros((32, 32, 3), dtype=np.uint8)
    icon[:] = (200, 240, 120)
    icon[4:-4, 4:-4] = (90, 90, 220)
    y0, x0 = 120, 400
    frame[y0:y0 + 32, x0:x0 + 32] = icon

    conf, box = match.template_match(frame, icon)
    assert conf > 0.95, f"low confidence: {conf}"
    assert box == (x0, y0, 32, 32), f"wrong box: {box}"


def test_find_in_window_threshold_gate():
    frame = _screen(240, 320)
    needle = np.zeros((16, 24, 3), dtype=np.uint8)
    needle[:] = (40, 120, 40)
    needle[2:6, 3:9] = (200, 30, 30)
    needle[8:13, 13:21] = (20, 20, 210)
    y0, x0 = 40, 200
    frame[y0:y0 + 16, x0:x0 + 24] = needle

    found, conf, box = match.find_in_window(frame, needle, threshold=0.9)
    assert found is True and conf > 0.9
    assert box[0] == x0 and box[1] == y0


def test_constant_template_raises():
    frame = _screen(60, 60)
    flat = np.full((16, 16, 3), (100, 100, 100), dtype=np.uint8)
    with pytest.raises(ValueError):
        match.template_match(frame, flat)


def test_template_larger_than_frame_raises():
    frame = _screen(40, 40)
    big = np.zeros((60, 60, 3), dtype=np.uint8)
    with pytest.raises(ValueError):
        match.template_match(frame, big)


def test_live_screen_grab_shape():
    frame = capture.grab_screen()
    assert frame.ndim == 3 and frame.shape[2] == 3
    assert frame.shape[0] > 0 and frame.shape[1] > 0
