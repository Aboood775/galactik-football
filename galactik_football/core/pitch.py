"""Pitch geometry in meters, homography (image px -> pitch m), temporal smoothing.

Pitch coordinates: x along the length (0 = left goal line), y along the width (0 = top touchline).

Two ways to get the homography of a frame:
  1. keypoint model (YOLO pose, 32 landmarks, broadcast/full pitch): one homography per frame,
     smoothed over time; frames with too few landmarks reuse the last good one.
  2. manual calibration file (fixed camera, e.g. 5-a-side filmed from a balcony): one static
     homography from >= 4 clicked points (scripts/calibrate_pitch.py).
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from galactik_football.core.config import PROJECT_ROOT

log = logging.getLogger(__name__)

N_VERTICES = 32


@dataclass(frozen=True)
class PitchSpec:
    length: float
    width: float
    penalty_box_length: float | None = None
    penalty_box_width: float | None = None
    goal_box_length: float | None = None
    goal_box_width: float | None = None
    centre_circle_radius: float | None = None
    penalty_spot_distance: float | None = None

    @property
    def has_markings(self) -> bool:
        return self.penalty_box_length is not None

    @classmethod
    def from_config(cls, cfg: dict[str, Any]) -> PitchSpec:
        p = cfg["presets"][cfg["preset"]]

        def opt(key: str) -> float | None:
            return float(p[key]) if p.get(key) is not None else None

        return cls(
            length=float(p["length_m"]),
            width=float(p["width_m"]),
            penalty_box_length=opt("penalty_box_length_m"),
            penalty_box_width=opt("penalty_box_width_m"),
            goal_box_length=opt("goal_box_length_m"),
            goal_box_width=opt("goal_box_width_m"),
            centre_circle_radius=opt("centre_circle_radius_m"),
            penalty_spot_distance=opt("penalty_spot_distance_m"),
        )


def pitch_vertices(spec: PitchSpec) -> np.ndarray:
    """The 32 landmarks in meters, in the keypoint model's order (Roboflow `sports` layout)."""
    if not spec.has_markings:
        raise ValueError("this pitch preset has no standard markings: use manual calibration")
    L, W = spec.length, spec.width  # noqa: N806
    pbl, pbw = spec.penalty_box_length, spec.penalty_box_width
    gbl, gbw = spec.goal_box_length, spec.goal_box_width
    r, psd = spec.centre_circle_radius, spec.penalty_spot_distance
    assert None not in (pbl, pbw, gbl, gbw, r, psd)
    pb0, pb1 = (W - pbw) / 2, (W + pbw) / 2
    gb0, gb1 = (W - gbw) / 2, (W + gbw) / 2
    v = [
        (0, 0), (0, pb0), (0, gb0), (0, gb1), (0, pb1), (0, W),  # 1-6 left goal line
        (gbl, gb0), (gbl, gb1),  # 7-8 left goal box
        (psd, W / 2),  # 9 left penalty spot
        (pbl, pb0), (pbl, gb0), (pbl, gb1), (pbl, pb1),  # 10-13 left penalty box line
        (L / 2, 0), (L / 2, W / 2 - r), (L / 2, W / 2 + r), (L / 2, W),  # 14-17 halfway line
        (L - pbl, pb0), (L - pbl, gb0), (L - pbl, gb1), (L - pbl, pb1),  # 18-21
        (L - psd, W / 2),  # 22 right penalty spot
        (L - gbl, gb0), (L - gbl, gb1),  # 23-24 right goal box
        (L, 0), (L, pb0), (L, gb0), (L, gb1), (L, pb1), (L, W),  # 25-30 right goal line
        (L / 2 - r, W / 2), (L / 2 + r, W / 2),  # 31-32 centre circle on the centre axis
    ]  # fmt: skip
    return np.array(v, dtype=float)


# ----------------------------------------------------------------------------- homography math


def homography_from_points(
    src: np.ndarray, dst: np.ndarray, ransac_reproj: float = 10.0
) -> np.ndarray | None:
    """Homography mapping src -> dst (>= 4 non-degenerate pairs), normalised so H[2,2] = 1."""
    src = np.asarray(src, dtype=np.float64).reshape(-1, 2)
    dst = np.asarray(dst, dtype=np.float64).reshape(-1, 2)
    if len(src) < 4 or len(src) != len(dst):
        return None
    method = cv2.RANSAC if len(src) > 4 else 0
    H, _ = cv2.findHomography(src, dst, method, ransac_reproj)  # noqa: N806
    if H is None or not np.isfinite(H).all() or abs(H[2, 2]) < 1e-12:
        return None
    return H / H[2, 2]


def apply_homography(H: np.ndarray, points: np.ndarray) -> np.ndarray:  # noqa: N803
    """Map (N, 2) points with H. Empty in -> empty out."""
    pts = np.asarray(points, dtype=np.float64).reshape(-1, 2)
    if len(pts) == 0:
        return np.empty((0, 2))
    return cv2.perspectiveTransform(pts[None], H)[0]


class HomographySmoother:
    """Exponential smoothing of H over time; reuses the last good H for up to `max_reuse` frames."""

    def __init__(self, alpha: float, max_reuse: int) -> None:
        self.alpha = alpha
        self.max_reuse = max_reuse
        self._H: np.ndarray | None = None  # noqa: N815
        self._age = 0

    def update(self, H: np.ndarray | None) -> np.ndarray | None:  # noqa: N803
        if H is not None:
            H = H / H[2, 2]  # noqa: N806
            self._H = H.copy() if self._H is None else (1 - self.alpha) * self._H + self.alpha * H
            self._age = 0
        elif self._H is not None:
            self._age += 1
            if self._age > self.max_reuse:
                self._H = None
        return None if self._H is None else self._H.copy()


# ----------------------------------------------------------------------------- sources


def load_calibration(path: str | Path) -> np.ndarray:
    """Static homography from a calibration JSON.

    Format: {"image_points": [[x, y], ...], "pitch_points": [[x_m, y_m], ...]} (>= 4 pairs).
    """
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    H = homography_from_points(np.array(data["image_points"]), np.array(data["pitch_points"]))  # noqa: N806
    if H is None:
        raise ValueError(f"calibration {path}: need >= 4 valid point pairs")
    return H


class PitchKeypointDetector:
    """YOLO pose model -> 32 landmark positions + confidences for one frame."""

    def __init__(self, weights: str | Path, cfg: dict[str, Any], device: str) -> None:
        from ultralytics import YOLO

        self.model = YOLO(str(weights))
        self.cfg = cfg
        self.device = device

    def detect(self, frame: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        # The "whole pitch" box is often only partly visible, so its confidence is low even
        # when the landmarks are certain: keep any box and filter per keypoint instead.
        res = self.model.predict(
            frame,
            imgsz=self.cfg["img_size"],
            conf=self.cfg["box_conf"],
            device=self.device,
            verbose=False,
        )[0]
        if res.keypoints is None or len(res.keypoints) == 0:
            return np.zeros((N_VERTICES, 2)), np.zeros(N_VERTICES)
        best = int(np.argmax(res.boxes.conf.cpu().numpy())) if len(res.boxes) else 0
        xy = res.keypoints.xy[best].cpu().numpy()
        conf = res.keypoints.conf
        c = conf[best].cpu().numpy() if conf is not None else np.ones(len(xy))
        return xy, c


class PitchMapper:
    """Per-frame homography image -> pitch meters, from calibration or keypoints (or nothing)."""

    def __init__(self, cfg: dict[str, Any], device: str = "cpu") -> None:
        self.cfg = cfg
        self.spec = PitchSpec.from_config(cfg)
        self.static_H: np.ndarray | None = None  # noqa: N815
        self.detector: PitchKeypointDetector | None = None
        self.source = "none"
        kcfg = cfg["keypoints"]
        if cfg.get("calibration"):
            self.static_H = load_calibration(PROJECT_ROOT / cfg["calibration"])
            self.source = "calibration"
        elif self.spec.has_markings and (PROJECT_ROOT / kcfg["weights"]).exists():
            self.detector = PitchKeypointDetector(PROJECT_ROOT / kcfg["weights"], kcfg, device)
            self.vertices = pitch_vertices(self.spec)
            self.source = "keypoints"
        else:
            log.warning(
                "no pitch keypoint model (%s) and no calibration: tactical view disabled",
                kcfg["weights"],
            )
        self.smoother = HomographySmoother(cfg["smoothing_alpha"], cfg["max_reuse_frames"])
        self.last_points_used = 0
        self._frame_no = 0

    @property
    def enabled(self) -> bool:
        return self.source != "none"

    def frame_homography(self, frame: np.ndarray) -> np.ndarray | None:
        if self.static_H is not None:
            return self.static_H
        if self.detector is None:
            return None
        self._frame_no += 1
        kcfg = self.cfg["keypoints"]
        every = max(1, int(kcfg.get("every_n_frames", 1)))
        if (self._frame_no - 1) % every:
            return (
                self.smoother.update(None) if self.smoother._H is None else self.smoother._H.copy()
            )
        xy, conf = self.detector.detect(frame)
        h, w = frame.shape[:2]
        inside = (xy[:, 0] >= 0) & (xy[:, 0] < w) & (xy[:, 1] >= 0) & (xy[:, 1] < h)
        keep = (conf >= kcfg["conf"]) & inside  # pose models also "guess" off-screen points
        self.last_points_used = int(keep.sum())
        H = None  # noqa: N806
        if keep.sum() >= kcfg["min_points"]:
            H = homography_from_points(xy[keep], self.vertices[keep], kcfg["ransac_reproj_px"])  # noqa: N806
        return self.smoother.update(H)


def to_pitch(
    H: np.ndarray | None, points_px: np.ndarray, spec: PitchSpec, margin: float
) -> np.ndarray:  # noqa: N803
    """Pixel points -> meters; NaN when there is no homography or the point is far off the pitch."""
    pts = np.asarray(points_px, dtype=float).reshape(-1, 2)
    out = np.full_like(pts, np.nan)
    if H is None or len(pts) == 0:
        return out
    valid = ~np.isnan(pts).any(axis=1)
    if valid.any():
        out[valid] = apply_homography(H, pts[valid])
    inside = (
        (out[:, 0] >= -margin)
        & (out[:, 0] <= spec.length + margin)
        & (out[:, 1] >= -margin)
        & (out[:, 1] <= spec.width + margin)
    )
    out[~inside] = np.nan
    return out
