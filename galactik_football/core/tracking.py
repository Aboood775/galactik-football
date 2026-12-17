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


def stitch_tracks(
    people_per_frame: list[sv.Detections],
    classes: list[str],
    max_gap_frames: int,
    max_dist_heights: float,
    referee_class: str = "referee",
    team_of: dict[int, int] | None = None,
) -> dict[int, int]:
    """Join tracks that ByteTrack broke into pieces (occlusion, a missed detection run).

    A track B that starts within `max_gap_frames` after track A ended, with its first feet
    point within `max_dist_heights` box heights of A's last one (the allowed distance grows
    with the gap) and no overlap in time, continues A. Referees only join referees, and
    when `team_of` is given, only tracks of the same team are joined.
    Greedy, closest first. Returns {old_id: new_id} (new_id = the earliest piece's id).
    """
    first: dict[int, tuple[int, np.ndarray, float, bool]] = {}
    last: dict[int, tuple[int, np.ndarray, float, bool]] = {}
    for n, det in enumerate(people_per_frame):
        if len(det) == 0 or det.tracker_id is None:
            continue
        feet = det.get_anchors_coordinates(sv.Position.BOTTOM_CENTER)
        heights = det.xyxy[:, 3] - det.xyxy[:, 1]
        for i, t in enumerate(det.tracker_id.astype(int)):
            is_ref = classes[int(det.class_id[i])] == referee_class
            rec = (n, feet[i].astype(float), float(heights[i]), is_ref)
            first.setdefault(int(t), rec)
            last[int(t)] = rec

    pairs = []
    for a, (fa, pa, ha, ra) in last.items():
        for b, (fb, pb, hb, rb) in first.items():
            gap = fb - fa
            if a == b or gap <= 0 or gap > max_gap_frames or ra != rb:
                continue
            if team_of is not None and team_of.get(a, -1) != team_of.get(b, -1):
                continue
            h = max(1.0, (ha + hb) / 2)
            dist = float(np.linalg.norm(pb - pa)) / h
            if dist <= max_dist_heights * (1 + gap / max(1, max_gap_frames)):
                pairs.append((dist, a, b))

    nxt: dict[int, int] = {}
    prv: dict[int, int] = {}
    for _, a, b in sorted(pairs):
        if a in nxt or b in prv:
            continue
        nxt[a], prv[b] = b, a

    mapping: dict[int, int] = {}
    for t in first:
        root = t
        while root in prv:
            root = prv[root]
        mapping[t] = root
    return mapping


def apply_track_mapping(people_per_frame: list[sv.Detections], mapping: dict[int, int]) -> None:
    """Rewrite tracker_id in place with `mapping` (ids not in it stay as they are)."""
    for det in people_per_frame:
        if len(det) and det.tracker_id is not None:
            det.tracker_id = np.array(
                [mapping.get(int(t), int(t)) for t in det.tracker_id], dtype=int
            )
