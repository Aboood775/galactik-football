"""ByteTrack (Ultralytics implementation) on `supervision.Detections`, with small display IDs."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import numpy as np
import supervision as sv
from ultralytics.trackers.byte_tracker import BYTETracker


class _Boxes:
    """Minimal numpy container with the attributes BYTETracker reads (conf, cls, xywh, xyxy)."""

    def __init__(self, xyxy: np.ndarray, conf: np.ndarray, cls: np.ndarray) -> None:
        self.xyxy = np.asarray(xyxy, dtype=np.float32).reshape(-1, 4)
        self.conf = np.asarray(conf, dtype=np.float32)
        self.cls = np.asarray(cls, dtype=np.float32)
        xy = (self.xyxy[:, :2] + self.xyxy[:, 2:]) / 2
        wh = self.xyxy[:, 2:] - self.xyxy[:, :2]
        self.xywh = np.concatenate([xy, wh], axis=1)

    def __len__(self) -> int:
        return len(self.conf)

    def __getitem__(self, idx: Any) -> _Boxes:
        return _Boxes(self.xyxy[idx], self.conf[idx], self.cls[idx])


class Tracker:
    """Tracks people (everything except the ball).

    Display IDs are 1, 2, 3... in order of appearance.
    """

    def __init__(self, cfg: dict[str, Any], conf_threshold: float) -> None:
        args = SimpleNamespace(
            track_high_thresh=max(conf_threshold, 0.25),
            track_low_thresh=0.1,
            new_track_thresh=max(conf_threshold, 0.25),
            track_buffer=cfg["track_buffer_frames"],
            match_thresh=cfg["match_threshold"],
            fuse_score=True,
        )
        self._tracker = BYTETracker(args)
        self._display_ids: dict[int, int] = {}

    def display_id(self, raw_id: int) -> int:
        if raw_id not in self._display_ids:
            self._display_ids[raw_id] = len(self._display_ids) + 1
        return self._display_ids[raw_id]

    def update(self, detections: sv.Detections) -> sv.Detections:
        """Return tracked detections (subset of input) with `tracker_id` set to display IDs."""
        if len(detections) == 0:
            boxes = _Boxes(np.empty((0, 4)), np.empty(0), np.empty(0))
        else:
            conf = (
                detections.confidence
                if detections.confidence is not None
                else np.ones(len(detections))
            )
            boxes = _Boxes(detections.xyxy, conf, detections.class_id)
        out = self._tracker.update(boxes)
        if len(out) == 0:
            return sv.Detections.empty()
        idx = out[:, 7].astype(int)
        tracked = detections[idx]
        tracked.xyxy = out[:, :4].astype(float)
        tracked.tracker_id = np.array([self.display_id(int(t)) for t in out[:, 4]], dtype=int)
        return tracked
