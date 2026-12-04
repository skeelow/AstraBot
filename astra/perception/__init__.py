"""Perception layer: turn pixels into facts.

MVP baseline is OpenCV normalized template matching on a fixed-resolution
client (D-PERC-1, docs/PLAN-MVP.md §6). A learned model is a *deferred*
precision upgrade, not an MVP requirement.
"""
from . import capture, match

__all__ = ["capture", "match"]
