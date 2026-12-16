"""End-to-end pipeline: detect -> track -> teams -> pitch coordinates -> videos + tracks.json.

Two passes so frames are never all held in memory:
  1. read frames: detect + track, sample crops for teams, homography image -> pitch per frame
  2. clean the ball track, map everything to meters, re-read frames and write
     annotated.mp4 (+ tactical.mp4 when a homography source exists)
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import supervision as sv

from koora.core.annotate import FrameAnnotator, RadarRenderer, render_heatmap
from koora.core.ball import clean_ball_track, kalman_smooth, pick_ball
from koora.core.detection import Detector
from koora.core.metrics import PlayerStats, heatmap, player_stats
from koora.core.pitch import PitchMapper, to_pitch
from koora.core.possession import (
    IN_FLIGHT,
    NO_HOLDER,
    UNKNOWN_STATE,
    FrameCandidate,
    FramePeople,
    ball_speed_ruler,
    count_touches,
    find_holder,
    frame_candidate,
    possession_share,
    possession_teams,
    running_share,
    smooth_holders,
)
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
    mapper = PitchMapper(cfg["pitch"], device=cfg["detection"]["device"])

    # ---- pass 1: detection + tracking (+ crop sampling, + homography)
    t0 = time.perf_counter()
    frame_ids: list[int] = []
    people_per_frame: list[sv.Detections] = []
    ball_raw: list[np.ndarray] = []
    samples: list[CropSample] = []
    sampled_tracks: set[int] = set()
    homographies: list[np.ndarray | None] = []
    for n, (idx, frame) in enumerate(iter_frames(video_path, stride, max_frames)):
        homographies.append(mapper.frame_homography(frame) if mapper.enabled else None)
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
    max_gap = int(bcfg["max_interpolation_gap_frames"]) // stride
    if bcfg["method"] == "kalman":
        kcfg = bcfg["kalman"]
        clean, _ = kalman_smooth(
            raw,
            dt=stride / info.fps,
            process_noise=float(kcfg["process_noise"]),
            measurement_noise=float(kcfg["measurement_noise_px"]) ** 2,
            gate_sigma=float(kcfg["gate_sigma"]),
            max_gap=max_gap,
        )
    else:
        clean = clean_ball_track(
            raw, max_jump_per_frame=float(bcfg["max_jump_px_per_frame"]) * stride, max_gap=max_gap
        )

    # ---- pitch coordinates (meters); NaN when no homography / off the pitch
    margin = float(cfg["pitch"]["off_pitch_margin_m"])
    people_m: list[np.ndarray] = []
    ball_m: list[np.ndarray] = []
    for n, H in enumerate(homographies):  # noqa: N806
        people = people_per_frame[n]
        feet = (
            people.get_anchors_coordinates(sv.Position.BOTTOM_CENTER)
            if len(people)
            else np.empty((0, 2))
        )
        people_m.append(to_pitch(H, feet, mapper.spec, margin))
        ball_m.append(to_pitch(H, clean[n : n + 1], mapper.spec, margin)[0])

    # ---- possession + player metrics
    fps_eff = info.fps / stride
    analysis = _analyze_match(
        people_per_frame, people_m, clean, ball_m, team_of_track, classes, fps_eff, stride, cfg
    )

    # ---- pass 2: drawing
    annotator = FrameAnnotator(cfg["annotate"])
    radar = (
        RadarRenderer(mapper.spec, cfg["radar"], cfg["annotate"]["team_colors"])
        if mapper.enabled
        else None
    )
    out_fps = vcfg["output_fps"] or info.fps / stride
    annotated_path = out_dir / "annotated.mp4"
    tactical_path = out_dir / "tactical.mp4"
    with (
        VideoWriter(annotated_path, out_fps, (info.width, info.height)) as writer,
        VideoWriter(tactical_path, out_fps, radar.size) if radar else _NullWriter() as radar_writer,
    ):
        for n, (_, frame) in enumerate(iter_frames(video_path, stride, len(frame_ids))):
            people = people_per_frame[n]
            teams = _teams_for(people, team_of_track)
            writer.write(
                annotator.draw(
                    frame,
                    people,
                    teams,
                    clean[n],
                    labels=_labels(people, n, analysis, cfg["annotate"]["show_speed"]),
                    holder_id=analysis.holder_display[n],
                    possession=analysis.running_possession[n],
                )
            )
            if radar:
                labels = [str(t) for t in people.tracker_id] if len(people) else None
                radar_writer.write(radar.draw(people_m[n], teams, ball_m[n], labels))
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
            "pitch_source": mapper.source,
            "homography_ratio": (
                sum(h is not None for h in homographies) / len(homographies) if homographies else 0
            ),
            "tactical_path": tactical_path if radar else None,
            "possession": analysis.possession,
            "players_with_metrics": sum(p.distance_m > 0 for p in analysis.players),
        },
    )
    stats = _stats_json(
        analysis, info, video_path, frame_ids, stride, detector, mapper, homographies, result
    )
    (out_dir / "stats.json").write_text(
        json.dumps(stats, indent=2, default=_json_default), encoding="utf-8"
    )
    if radar:
        _write_heatmaps(out_dir / "heatmaps", radar, analysis, mapper.spec, cfg["metrics"])
    _write_possession(out_dir / "possession.json", frame_ids, analysis, team_of_track)
    _write_tracks(
        out_dir / "tracks.json",
        frame_ids,
        people_per_frame,
        clean,
        info.fps,
        team_of_track,
        people_m,
        ball_m,
    )
    return result


@dataclass
class MatchAnalysis:
    players: list[PlayerStats]
    track_positions: dict[int, np.ndarray]  # track id -> (n_frames, 2) meters
    speed_at: dict[int, np.ndarray]  # track id -> (n_frames,) km/h
    holders: list[int]  # robust (Phase 5.5) confirmed holder per frame
    holder_display: list[int | None]
    possession_team: np.ndarray
    running_possession: np.ndarray
    possession: dict[str, float]
    states: list[str] = field(default_factory=list)  # held / in_flight / contested / unknown
    simple_holders: list[int] = field(default_factory=list)  # Phase 5 rule, for comparison
    simple_possession_team: np.ndarray = field(default_factory=lambda: np.empty(0, int))
    ball_speed_ms: np.ndarray = field(default_factory=lambda: np.empty(0))


def _analyze_match(
    people_per_frame: list[sv.Detections],
    people_m: list[np.ndarray],
    ball_px: np.ndarray,
    ball_m: list[np.ndarray],
    team_of_track: dict[int, int],
    classes: list[str],
    fps: float,
    stride: int,
    cfg: dict[str, Any],
) -> MatchAnalysis:
    n_frames = len(people_per_frame)
    # per-track positions (meters) and majority class
    positions: dict[int, np.ndarray] = {}
    cls_votes: dict[int, dict[int, int]] = {}
    pcfg = cfg["possession"]
    max_d = float(pcfg["holder_max_distance_m"])
    use_pitch = pcfg.get("distance_mode", "pitch") == "pitch"
    box_heights = [
        (p.xyxy[:, 3] - p.xyxy[:, 1]) if len(p) else np.empty(0) for p in people_per_frame
    ]
    ball_speed = (
        _ball_speed_ms(np.array(ball_m).reshape(-1, 2), fps)
        if use_pitch
        else ball_speed_ruler(ball_px, box_heights, fps)
    )
    holders_simple: list[int] = []
    cands: list[FrameCandidate] = []
    for n, people in enumerate(people_per_frame):
        if len(people) == 0:
            holders_simple.append(NO_HOLDER)
            cands.append(FrameCandidate(UNKNOWN_STATE if np.isnan(ball_px[n]).any() else IN_FLIGHT))
            continue
        ids = people.tracker_id.astype(int)
        for i, tid in enumerate(ids):
            positions.setdefault(tid, np.full((n_frames, 2), np.nan))[n] = people_m[n][i]
            votes = cls_votes.setdefault(tid, {})
            votes[int(people.class_id[i])] = votes.get(int(people.class_id[i]), 0) + 1
        frame_people = FramePeople(
            ids=ids,
            teams=_teams_for(people, team_of_track),
            feet_px=people.get_anchors_coordinates(sv.Position.BOTTOM_CENTER),
            box_h_px=people.xyxy[:, 3] - people.xyxy[:, 1],
            feet_m=people_m[n],
        )
        holders_simple.append(find_holder(frame_people, ball_px[n], ball_m[n], max_d, use_pitch)[0])
        cands.append(frame_candidate(frame_people, ball_px[n], ball_m[n], ball_speed[n], pcfg))

    smoothed = smooth_holders(
        cands,
        min_persist=max(1, round(pcfg["min_persist_frames"] / stride)),
        gap_tolerance=round(pcfg["gap_tolerance_frames"] / stride),
    )
    holders = [h for h, _ in smoothed]
    states = [s for _, s in smoothed]

    mcfg = dict(cfg["metrics"])
    mcfg["speed_window_frames"] = max(1, round(mcfg["speed_window_frames"] / stride))
    mcfg["smoothing_window_frames"] = max(1, round(mcfg["smoothing_window_frames"] / stride))
    touches = count_touches(holders)
    players: list[PlayerStats] = []
    speed_at: dict[int, np.ndarray] = {}
    for tid, pos in positions.items():
        team = team_of_track.get(tid, UNKNOWN)
        cls = classes[max(cls_votes[tid], key=cls_votes[tid].get)]
        st = player_stats(tid, team, cls, pos, fps, mcfg)
        st.touches = touches.get(tid, 0)
        speed_at[tid] = st.speed_per_frame
        if team >= 0:
            players.append(st)
    players.sort(key=lambda p: (p.team, p.track_id))

    pos_team = possession_teams(holders, team_of_track)
    return MatchAnalysis(
        players=players,
        track_positions=positions,
        speed_at=speed_at,
        holders=holders,
        holder_display=[None if h == NO_HOLDER else h for h in holders],
        possession_team=pos_team,
        running_possession=running_share(pos_team),
        possession=possession_share(pos_team),
        states=states,
        simple_holders=holders_simple,
        simple_possession_team=possession_teams(holders_simple, team_of_track),
        ball_speed_ms=ball_speed,
    )


def _ball_speed_ms(ball_m: np.ndarray, fps: float) -> np.ndarray:
    """Central-difference ball speed in m/s (NaN where meters are unknown)."""
    n = len(ball_m)
    speed = np.full(n, np.nan)
    for i in range(n):
        a, b = max(0, i - 1), min(n - 1, i + 1)
        if b > a and not (np.isnan(ball_m[a]).any() or np.isnan(ball_m[b]).any()):
            speed[i] = np.linalg.norm(ball_m[b] - ball_m[a]) / ((b - a) / fps)
    return speed


def _write_possession(
    path: Path, frame_ids: list[int], analysis: MatchAnalysis, team_of_track: dict[int, int]
) -> None:
    """Per-frame possession, robust (Phase 5.5) next to simple (Phase 5) for evaluation."""
    frames = []
    for n, idx in enumerate(frame_ids):
        h = analysis.holders[n]
        frames.append(
            {
                "frame": idx,
                "state": analysis.states[n],
                "holder": None if h == NO_HOLDER else h,
                "holder_team": None if h == NO_HOLDER else team_of_track.get(h),
                "team": int(analysis.possession_team[n]),
                "simple_holder": (
                    None if analysis.simple_holders[n] == NO_HOLDER else analysis.simple_holders[n]
                ),
                "simple_holder_team": (
                    None
                    if analysis.simple_holders[n] == NO_HOLDER
                    else team_of_track.get(analysis.simple_holders[n])
                ),
                "simple_team": int(analysis.simple_possession_team[n]),
                "ball_speed_ms": (
                    None
                    if np.isnan(analysis.ball_speed_ms[n])
                    else round(float(analysis.ball_speed_ms[n]), 1)
                ),
            }
        )
    path.write_text(json.dumps({"frames": frames}, default=_json_default), encoding="utf-8")


def _labels(
    people: sv.Detections, n: int, analysis: MatchAnalysis, show_speed: bool
) -> list[str] | None:
    if len(people) == 0 or people.tracker_id is None:
        return None
    out = []
    for t in people.tracker_id.astype(int):
        v = analysis.speed_at.get(int(t))
        speed = v[n] if v is not None and n < len(v) else np.nan
        out.append(f"{t} {speed:.0f}km/h" if show_speed and not np.isnan(speed) else str(t))
    return out


def _stats_json(
    analysis: MatchAnalysis,
    info: Any,
    video_path: Path,
    frame_ids: list[int],
    stride: int,
    detector: Detector,
    mapper: PitchMapper,
    homographies: list[np.ndarray | None],
    result: PipelineResult,
) -> dict[str, Any]:
    """stats.json: the ONLY input of the AI report (Phase 6). Facts only, no interpretation."""
    has_meters = any(h is not None for h in homographies)
    teams: dict[str, Any] = {}
    for team in (0, 1):
        members = [p for p in analysis.players if p.team == team]
        teams[f"team_{team}"] = {
            "players_tracked": len(members),
            "possession_pct": analysis.possession[f"team_{team}"],
            "total_distance_m": round(sum(p.distance_m for p in members), 1)
            if has_meters
            else None,
            "sprints": sum(p.sprints for p in members) if has_meters else None,
            "touches": sum(p.touches for p in members),
        }
    players = []
    for p in analysis.players:
        d = p.to_json()
        if not has_meters:
            for k in ("distance_m", "top_speed_kmh", "avg_speed_kmh", "sprints"):
                d[k] = None
        players.append(d)
    return {
        "meta": {
            "video": video_path.name,
            "fps": info.fps,
            "frame_stride": stride,
            "frames_processed": len(frame_ids),
            "duration_analyzed_s": round(len(frame_ids) * stride / info.fps, 1) if info.fps else 0,
            "pitch": {
                "length_m": mapper.spec.length,
                "width_m": mapper.spec.width,
                "source": mapper.source,
                "homography_ratio": round(result.extra["homography_ratio"], 3),
            },
            "detector": detector.weights_name,
            "team_method": result.extra["team_method"],
            "ball_visible_ratio": round(result.ball_clean_ratio, 3),
            "notes": [
                "Player numbers are tracking IDs, not shirt numbers.",
                "Physical stats only cover the time each player was visible on camera.",
                "Distances/speeds need a pitch homography; they are null without one.",
                "Possession keeps the last holder's team while the ball is in flight.",
            ],
        },
        "possession": analysis.possession,
        "teams": teams,
        "players": players,
    }


def _write_heatmaps(
    out: Path,
    radar: RadarRenderer,
    analysis: MatchAnalysis,
    spec: Any,
    mcfg: dict[str, Any],
) -> None:
    out.mkdir(parents=True, exist_ok=True)
    bins = tuple(mcfg["heatmap_bins"])
    sigma = float(mcfg["heatmap_blur_sigma"])
    team_pos: dict[int, list[np.ndarray]] = {0: [], 1: []}
    for p in analysis.players:
        pos = analysis.track_positions[p.track_id]
        team_pos[p.team].append(pos)
        if p.visible_s < mcfg["min_visible_s"]:
            continue
        hm = heatmap(pos, spec.length, spec.width, bins, sigma)
        if hm.max() > 0:
            title = f"player {p.track_id} (team {p.team})"
            cv2.imwrite(str(out / f"player_{p.track_id}.png"), render_heatmap(radar, hm, title))
    for team, arrs in team_pos.items():
        if arrs:
            hm = heatmap(np.concatenate(arrs), spec.length, spec.width, bins, sigma)
            cv2.imwrite(str(out / f"team_{team}.png"), render_heatmap(radar, hm, f"team {team}"))


def _json_default(o: Any) -> Any:
    """numpy scalars/arrays and paths -> plain JSON types."""
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return None if np.isnan(o) else float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, Path):
        return str(o)
    raise TypeError(f"not JSON serializable: {type(o).__name__}")


class _NullWriter:
    def write(self, frame: np.ndarray) -> None:
        pass

    def __enter__(self) -> _NullWriter:
        return self

    def __exit__(self, *exc: object) -> None:
        pass


def _round_or_none(xy: np.ndarray, nd: int = 2) -> list[float] | None:
    return None if np.isnan(xy).any() else [round(float(v), nd) for v in xy]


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
    people_m: list[np.ndarray],
    ball_m: list[np.ndarray],
) -> None:
    """Per-frame tracks for later phases. team: 0/1, -2 referee, -1 unknown. *_m in meters."""
    frames = []
    for n, idx in enumerate(frame_ids):
        det = people[n]
        frames.append(
            {
                "frame": idx,
                "ball": _round_or_none(ball[n], 1),
                "ball_m": _round_or_none(ball_m[n]),
                "people": [
                    {
                        "id": int(det.tracker_id[i]),
                        "cls": int(det.class_id[i]),
                        "team": team_of_track.get(int(det.tracker_id[i]), UNKNOWN),
                        "xyxy": [round(float(v), 1) for v in det.xyxy[i]],
                        "xy_m": _round_or_none(people_m[n][i]),
                    }
                    for i in range(len(det))
                ],
            }
        )
    path.write_text(json.dumps({"fps": fps, "frames": frames}), encoding="utf-8")
