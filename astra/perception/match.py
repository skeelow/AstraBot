"""Template matching -- the MVP perception baseline (D-PERC-1).

For a fixed-resolution client, normalized template matching is the simple,
proven, deterministic tool: no model, no training. It scales cleanly to the
specific UI elements the bot actually reads (HP orb, skill slots, target,
minimap). A learned model is a deferred precision upgrade.
"""
from __future__ import annotations

import cv2
import numpy as np

Box = tuple[int, int, int, int]


def template_match(frame: np.ndarray, template: np.ndarray) -> tuple[float, Box]:
    """Find ``template`` within ``frame``.

    Returns ``(confidence, (x, y, w, h))`` where ``confidence`` is in [0, 1]
    (higher = better) and the box is the best-match top-left + template size.
    Both inputs must be BGR uint8 with the same channel count.
    """
    if template.shape[0] > frame.shape[0] or template.shape[1] > frame.shape[1]:
        raise ValueError(
            f"template {template.shape[:2]} is larger than frame {frame.shape[:2]}"
        )
    if float(np.std(template.astype(np.float64))) < 1e-3:
        raise ValueError(
            "template has near-zero variance; "
            "TM_CCOEFF_NORMED is undefined for a flat template"
        )
    method = cv2.TM_CCOEFF_NORMED
    res = cv2.matchTemplate(frame, template, method)
    _min_val, max_val, _min_loc, max_loc = cv2.minMaxLoc(res)
    x, y = int(max_loc[0]), int(max_loc[1])
    w, h = int(template.shape[1]), int(template.shape[0])
    return float(max_val), (x, y, w, h)


def find_in_window(
    frame: np.ndarray, template: np.ndarray, threshold: float = 0.9
) -> tuple[bool, float, Box]:
    """Template match with a confidence gate.

    Returns ``(found, confidence, box)``; ``found`` is ``confidence >= threshold``.
    """
    conf, box = template_match(frame, template)
    return conf >= threshold, conf, box
