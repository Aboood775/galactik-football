"""End-to-end pipeline. Phase 2: detect -> track -> clean ball -> annotated.mp4.

Two passes so frames are never all held in memory:
  1. read frames, detect + track, store per-frame tracks and raw ball positions
  2. clean the ball track, re-read frames, draw, write the video
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import supervision as sv

from koora.core.annotate import FrameAnnotator
from koora.core.ball import clean_ball_track, pick_ball
from koora.core.detection import Detector
from koora.core.teams import REFEREE, UNKNOWN, CropSample, assign_teams
from koora.core.tracking import Tracker
from koora.core.video import VideoWriter, iter_frames, read_video_info

log = logging.getLogger(__name__)

ProgressFn = Callable[[str, int, int], None]


@dataclass
class PipelineResult:
    out_dir: Path
    annotated_path: Path
    frames_processed: int
    seconds: float
    ball_raw_ratio: float
    ball_clean_ratio: float
    weights: str
    used_fallback_model: bool
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def fps(self) -> float:
        return self.frames_processed / self.seconds if self.seconds else 0.0


def run(
    video_path: str | Path,
    out_dir: str | Path,
    cfg: dict[str, Any],
    progress: ProgressFn | None = None,
) -> PipelineResult:
    video_path, out_dir = Path(video_path), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    info = read_video_info(video_path)
    vcfg = cfg["video"]
    stride, max_frames = int(vcfg["frame_stride"]), vcfg["max_frames"]
    total = info.total_frames // stride
    if max_frames is not None:
        total = min(total, int(max_frames))

    detector = Detector(cfg["detection"])
    tracker = Tracker(cfg["tracking"], conf_threshold=cfg["detection"]["conf"])
    ball_id = detector.ball_id
    classes: list[str] = cfg["detection"]["classes"]
    tcfg = cfg["teams"]
    sample_every = max(1, int(tcfg["sample_every_n_frames"]) // stride)

    # ---- pass 1: detection + tracking (+ crop sampling for team assignment)
    t0 = time.perf_counter()
    frame_ids: list[int] = []
    people_per_frame: list[sv.Detections] = []
    ball_raw: list[np.ndarray] = []
    samples: list[CropSample] = []
    sampled_tracks: set[int] = set()
    for n, (idx, frame) in enumerate(iter_frames(video_path, stride, max_frames)):
        det = detector.detect(frame)
        is_ball = det.class_id == ball_id if len(det) else np.zeros(0, dtype=bool)
        ball = det[is_ball]
        centers = (
            ball.get_anchors_coordinates(sv.Position.CENTER) if len(ball) else np.empty((0, 2))
        )
        conf = ball.confidence if len(ball) and ball.confidence is not None else np.ones(len(ball))
        ball_raw.append(pick_ball(centers, conf))
        people = tracker.update(det[~is_ball])
        people_per_frame.append(people)
        samples.extend(_sample_crops(frame, n, people, classes, sample_every, sampled_tracks, tcfg))
        frame_ids.append(idx)
        if progress:
            progress("detect", n + 1, total)

    # ---- team assignment (one team per track)
    fit_until = int(tcfg["fit_seconds"] * info.fps / stride)
    team_of_track = assign_teams(samples, fit_until, tcfg, device=cfg["detection"]["device"])
    seconds = time.perf_counter() - t0

    # ---- ball cleaning
    bcfg = cfg["ball"]
    raw = np.array(ball_raw) if ball_raw else np.empty((0, 2))
    clean = clean_ball_track(
        raw,
        max_jump_per_frame=float(bcfg["max_jump_px_per_frame"]) * stride,
        max_gap=int(bcfg["max_interpolation_gap_frames"]) // stride,
    )

    # ---- pass 2: drawing
    annotator = FrameAnnotator(cfg["annotate"])
    out_fps = vcfg["output_fps"] or info.fps / stride
    annotated_path = out_dir / "annotated.mp4"
    with VideoWriter(annotated_path, out_fps, (info.width, info.height)) as writer:
        for n, (_, frame) in enumerate(iter_frames(video_path, stride, len(frame_ids))):
            people = people_per_frame[n]
            teams = _teams_for(people, team_of_track)
            writer.write(annotator.draw(frame, people, teams, clean[n]))
            if progress:
                progress("draw", n + 1, len(frame_ids))

    def ratio(a: np.ndarray) -> float:
        return float((~np.isnan(a).any(axis=1)).mean()) if len(a) else 0.0

    result = PipelineResult(
        out_dir=out_dir,
        annotated_path=annotated_path,
        frames_processed=len(frame_ids),
        seconds=seconds,
        ball_raw_ratio=ratio(raw),
        ball_clean_ratio=ratio(clean),
        weights=detector.weights_name,
        used_fallback_model=detector.is_fallback,
        extra={
            "team_method": tcfg["method"],
            "team_counts": {
                name: sum(1 for t in team_of_track.values() if t == value)
                for name, value in (
                    ("team_0", 0),
                    ("team_1", 1),
                    ("referee", REFEREE),
                    ("unknown", UNKNOWN),
                )
            },
            "crops_sampled": len(samples),
        },
    )
    _write_tracks(
        out_dir / "tracks.json", frame_ids, people_per_frame, clean, info.fps, team_of_track
    )
    return result


def _sample_crops(
    frame: np.ndarray,
    n: int,
    people: sv.Detections,
    classes: list[str],
    every: int,
    sampled_tracks: set[int],
    tcfg: dict[str, Any],
) -> list[CropSample]:
    """Crop people every `every` processed frames, and always the first time a track appears."""
    if len(people) == 0 or people.tracker_id is None:
        return []
    out = []
    h, w = frame.shape[:2]
    regular = n % every == 0
    for i, track_id in enumerate(people.tracker_id):
        tid = int(track_id)
        if not regular and tid in sampled_tracks:
            continue
        x1, y1, x2, y2 = people.xyxy[i]
        x1, y1 = max(0, int(x1)), max(0, int(y1))
        x2, y2 = min(w, int(x2)), min(h, int(y2))
        if y2 - y1 < tcfg["min_crop_height"] or x2 <= x1:
            continue
        sampled_tracks.add(tid)
        out.append(
            CropSample(
                track_id=tid,
                frame=n,
                cls_name=classes[int(people.class_id[i])],
                crop=frame[y1:y2, x1:x2].copy(),
                anchor=((x1 + x2) / 2, float(y2)),
            )
        )
    return out


def _teams_for(people: sv.Detections, team_of_track: dict[int, int]) -> np.ndarray:
    if len(people) == 0 or people.tracker_id is None:
        return np.empty(0, dtype=int)
    return np.array([team_of_track.get(int(t), UNKNOWN) for t in people.tracker_id], dtype=int)


def _write_tracks(
    path: Path,
    frame_ids: list[int],
    people: list[sv.Detections],
    ball: np.ndarray,
    fps: float,
    team_of_track: dict[int, int],
) -> None:
    """Raw per-frame tracks for later phases and debugging. team: 0/1, -2 referee, -1 unknown."""
    frames = []
    for n, idx in enumerate(frame_ids):
        det = people[n]
        frames.append(
            {
                "frame": idx,
                "ball": None if np.isnan(ball[n]).any() else [round(float(v), 1) for v in ball[n]],
                "people": [
                    {
                        "id": int(det.tracker_id[i]),
                        "cls": int(det.class_id[i]),
                        "team": team_of_track.get(int(det.tracker_id[i]), UNKNOWN),
                        "xyxy": [round(float(v), 1) for v in det.xyxy[i]],
                    }
                    for i in range(len(det))
                ],
            }
        )
    path.write_text(json.dumps({"fps": fps, "frames": frames}), encoding="utf-8")
