"""Physical metrics from pitch positions (meters): speed, distance, sprints, heatmaps.

Rules (DESIGN.md):
- Speed: displacement over a window of ~5 frames -> km/h, capped at 40 km/h (glitches dropped),
  then smoothed.
- Distance: sum of per-frame displacements of the smoothed track (only between consecutive
  visible frames: nothing is invented while a player is off screen).
- Sprints: speed > 24 km/h for >= 1 s.
- Heatmap: 2D histogram of positions, gaussian blur.
All numbers only cover the time the player was visible; stats.json says so.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.ndimage import gaussian_filter

KMH_PER_MS = 3.6


def smooth_positions(pos: np.ndarray, window: int) -> np.ndarray:
    """Centered moving average over valid points; NaN stays NaN (no filling of gaps)."""
    pos = np.asarray(pos, dtype=float)
    if window <= 1 or len(pos) == 0:
        return pos.copy()
    valid = ~np.isnan(pos).any(axis=1)
    filled = np.where(valid[:, None], pos, 0.0)
    kernel = np.ones(window)
    sums = np.stack([np.convolve(filled[:, k], kernel, mode="same") for k in range(2)], axis=1)
    counts = np.convolve(valid.astype(float), kernel, mode="same")
    out = sums / np.maximum(counts, 1)[:, None]
    out[~valid] = np.nan
    return out


def reject_outliers(pos: np.ndarray, window: int, max_dev_m: float) -> np.ndarray:
    """Hampel-style filter: a point further than `max_dev_m` from the median of its
    neighbours (centered window, valid points only) becomes NaN. Removes the single-frame
    jumps that homography jitter puts into a track, which otherwise read as sprints."""
    pos = np.asarray(pos, dtype=float).copy()
    n = len(pos)
    if window < 3 or n < 3:
        return pos
    half = window // 2
    valid = ~np.isnan(pos).any(axis=1)
    out = pos.copy()
    for i in np.flatnonzero(valid):
        a, b = max(0, i - half), min(n, i + half + 1)
        nb = pos[a:b][valid[a:b]]
        if len(nb) < 3:
            continue
        if np.linalg.norm(pos[i] - np.median(nb, axis=0)) > max_dev_m:
            out[i] = np.nan
    return out


def speeds_kmh(pos: np.ndarray, fps: float, window: int, max_kmh: float) -> np.ndarray:
    """Speed per frame (km/h) from displacement over `window` frames; NaN if unknown or > max."""
    pos = np.asarray(pos, dtype=float)
    n = len(pos)
    out = np.full(n, np.nan)
    if n == 0 or fps <= 0:
        return out
    w = max(1, min(window, n - 1)) if n > 1 else 1
    for i in range(n):
        a, b = max(0, i - w // 2), min(n - 1, i + (w - w // 2))
        if b <= a or np.isnan(pos[a]).any() or np.isnan(pos[b]).any():
            continue
        v = np.linalg.norm(pos[b] - pos[a]) / ((b - a) / fps) * KMH_PER_MS
        if v <= max_kmh:
            out[i] = v
    # light smoothing of the speed curve itself
    return smooth_positions(np.stack([out, out], axis=1), 3)[:, 0]


def distance_m(pos: np.ndarray, fps: float, max_kmh: float) -> float:
    """Sum of steps between consecutive visible frames; steps faster than max_kmh are dropped."""
    pos = np.asarray(pos, dtype=float)
    if len(pos) < 2:
        return 0.0
    steps = np.linalg.norm(np.diff(pos, axis=0), axis=1)
    max_step = max_kmh / KMH_PER_MS / fps
    ok = np.isfinite(steps) & (steps <= max_step)
    return float(steps[ok].sum())


def count_sprints(speed: np.ndarray, threshold_kmh: float, min_frames: int) -> int:
    """Runs of consecutive frames above the threshold lasting at least `min_frames`."""
    above = np.nan_to_num(speed, nan=0.0) > threshold_kmh
    count, run = 0, 0
    for a in above:
        run = run + 1 if a else 0
        if run == min_frames:
            count += 1
    return count


def heatmap(
    pos: np.ndarray, length: float, width: float, bins: tuple[int, int], sigma: float
) -> np.ndarray:
    """(bins_y, bins_x) density over the pitch, blurred, normalised to max 1 (zeros if empty)."""
    pos = np.asarray(pos, dtype=float).reshape(-1, 2)
    pos = pos[~np.isnan(pos).any(axis=1)]
    bx, by = bins
    if len(pos) == 0:
        return np.zeros((by, bx))
    h, _, _ = np.histogram2d(pos[:, 1], pos[:, 0], bins=[by, bx], range=[[0, width], [0, length]])
    h = gaussian_filter(h, sigma=sigma)
    return h / h.max() if h.max() > 0 else h


@dataclass
class PlayerStats:
    track_id: int
    team: int
    cls: str
    visible_s: float
    distance_m: float
    top_speed_kmh: float | None
    avg_speed_kmh: float | None
    sprints: int
    touches: int = 0
    speed_per_frame: np.ndarray = field(default_factory=lambda: np.empty(0), repr=False)

    def to_json(self) -> dict:
        def r(v: float | None) -> float | None:
            return None if v is None else round(float(v), 1)

        return {
            "id": int(self.track_id),
            "team": int(self.team),
            "class": self.cls,
            "visible_s": r(self.visible_s),
            "distance_m": r(self.distance_m),
            "top_speed_kmh": r(self.top_speed_kmh),
            "avg_speed_kmh": r(self.avg_speed_kmh),
            "sprints": int(self.sprints),
            "touches": int(self.touches),
        }


def player_stats(
    track_id: int,
    team: int,
    cls: str,
    pos_m: np.ndarray,
    fps: float,
    cfg: dict,
) -> PlayerStats:
    """All metrics for one track. `pos_m` has one row per processed frame (NaN when unseen)."""
    clean = reject_outliers(
        pos_m, int(cfg.get("outlier_window_frames", 1)), float(cfg.get("outlier_max_dev_m", 1e9))
    )
    smooth = smooth_positions(clean, cfg["smoothing_window_frames"])
    window = max(1, round(cfg["speed_window_frames"]))
    speed = speeds_kmh(smooth, fps, window, cfg["max_speed_kmh"])
    visible = ~np.isnan(pos_m).any(axis=1)
    has_speed = ~np.isnan(speed)
    dist = distance_m(smooth, fps, cfg["max_speed_kmh"])
    visible_s = float(visible.sum() / fps) if fps else 0.0
    return PlayerStats(
        track_id=track_id,
        team=team,
        cls=cls,
        visible_s=visible_s,
        distance_m=dist,
        top_speed_kmh=float(np.nanmax(speed)) if has_speed.any() else None,
        avg_speed_kmh=(dist / visible_s * KMH_PER_MS) if visible_s > 0 else None,
        sprints=count_sprints(
            speed, cfg["sprint_speed_kmh"], max(1, round(cfg["sprint_min_seconds"] * fps))
        ),
        speed_per_frame=speed,
    )
