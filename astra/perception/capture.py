"""Screen + frame capture for AstraBot perception (M1).

Two paths:
- :func:`grab_screen` -- live grab of a Windows screen region (mss / GDI).
- :func:`load_frame`  -- load a saved image (offline + tests).

Both return a BGR ``numpy.ndarray`` (OpenCV's native layout).
"""
from __future__ import annotations

import cv2
import numpy as np

try:  # mss is only required for *live* capture; offline tests run without it
    from mss import MSS as _mss
except ImportError:  # pragma: no cover
    _mss = None


def grab_screen(region: dict | None = None) -> np.ndarray:
    """Grab a live screen region, returned as a BGR array.

    ``region`` is an mss monitor dict ``{"left","top","width","height"}``;
    ``None`` grabs the primary monitor. Requires a display session.
    """
    if _mss is None:
        raise RuntimeError("mss not installed -- use load_frame() for offline use")
    with _mss() as sct:
        mon = region if region is not None else sct.monitors[0]
        shot = sct.grab(mon)
        # shot.rgb is raw RGB bytes for the whole grabbed rectangle.
        rgb = np.frombuffer(shot.rgb, dtype=np.uint8).reshape(shot.height, shot.width, 3)
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)


def load_frame(path: str) -> np.ndarray:
    """Load an image from disk as a BGR array (offline / test helper)."""
    frame = cv2.imread(path, cv2.IMREAD_COLOR)
    if frame is None:
        raise FileNotFoundError(f"could not read frame: {path}")
    return frame
