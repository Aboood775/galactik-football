"""Ball track cleaning: pick one ball per frame, reject outliers, interpolate short gaps.

Positions are an (N, 2) float array, one row per processed frame, NaN where the ball is missing.
Units are whatever the caller uses (pixels now, meters once the homography exists).
"""

from __future__ import annotations

import numpy as np


def pick_ball(centers: np.ndarray, confidences: np.ndarray) -> np.ndarray:
    """Return the most confident ball center (2,) or [nan, nan] if there is none."""
    if len(centers) == 0:
        return np.array([np.nan, np.nan])
    return np.asarray(centers[int(np.argmax(confidences))], dtype=float)


def reject_outliers(positions: np.ndarray, max_jump_per_frame: float) -> np.ndarray:
    """Drop points that jump further than `max_jump_per_frame * frames_since_last_good`.

    Walks forward from the first valid point; the allowed distance grows with the gap so the
    ball can reappear after being hidden for a while.
    """
    pos = np.array(positions, dtype=float, copy=True)
    last_idx: int | None = None
    for i in range(len(pos)):
        if np.isnan(pos[i]).any():
            continue
        if last_idx is None:
            last_idx = i
            continue
        gap = i - last_idx
        if np.linalg.norm(pos[i] - pos[last_idx]) > max_jump_per_frame * gap:
            pos[i] = np.nan
        else:
            last_idx = i
    return pos


def interpolate_gaps(positions: np.ndarray, max_gap: int) -> np.ndarray:
    """Linearly fill NaN runs of length <= `max_gap` that have valid points on both sides."""
    pos = np.array(positions, dtype=float, copy=True)
    valid = ~np.isnan(pos).any(axis=1)
    idx = np.flatnonzero(valid)
    for a, b in zip(idx[:-1], idx[1:], strict=True):
        gap = b - a - 1
        if 0 < gap <= max_gap:
            t = np.arange(1, gap + 1)[:, None] / (gap + 1)
            pos[a + 1 : b] = pos[a] + t * (pos[b] - pos[a])
    return pos


def clean_ball_track(positions: np.ndarray, max_jump_per_frame: float, max_gap: int) -> np.ndarray:
    """Outlier rejection followed by gap interpolation."""
    return interpolate_gaps(reject_outliers(positions, max_jump_per_frame), max_gap)
