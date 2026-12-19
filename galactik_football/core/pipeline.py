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
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import supervision as sv

from galactik_football.core.annotate import (
    FrameAnnotator,
    RadarRenderer,
    render_heatmap,
    render_network,
    render_offside,
)
from galactik_football.core.ball import clean_ball_track, kalman_smooth, pick_ball
from galactik_football.core.detection import Detector
from galactik_football.core.events import Shot, detect_shots
from galactik_football.core.metrics import PlayerStats, heatmap, player_stats
from galactik_football.core.passes import Pass, detect_passes, pass_stats, passing_network
from galactik_football.core.pitch import PitchMapper, apply_homography, to_pitch
from galactik_football.core.possession import (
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
from galactik_football.core.tactics import (
    Formation,
    attack_directions,
    formation,
    offside_line,
    offside_players,
    pass_options,
    team_shape,
    voronoi_control,
)
from galactik_football.core.teams import (
    REFEREE,
    UNKNOWN,
    CropSample,
    assign_teams,
    resolve_class,
)
from galactik_football.core.tracking import Tracker, apply_track_mapping, stitch_tracks
from galactik_football.core.video import VideoWriter, iter_frames, read_video_info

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

    # ---- join broken tracks of the same player (same team, close in space and time)
    trk = cfg["tracking"]
    if trk.get("stitch", True):
        mapping = stitch_tracks(
            people_per_frame,
            classes,
            max_gap_frames=max(1, round(float(trk["stitch_max_gap_s"]) * info.fps / stride)),
            max_dist_heights=float(trk["stitch_max_dist_heights"]),
            team_of=team_of_track,
        )
        apply_track_mapping(people_per_frame, mapping)
        team_of_track = {mapping.get(t, t): team for t, team in team_of_track.items()}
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
            reinit_after=int(kcfg["reinit_after"]),
            reinit_max_step=float(bcfg["max_jump_px_per_frame"]) * stride,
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
    tac = _tactical_layer(
        analysis, people_per_frame, people_m, ball_m, team_of_track, classes, fps_eff,
        mapper.spec, cfg["tactics"], has_meters=any(h is not None for h in homographies),
    )  # fmt: skip

    # ---- pass 2: drawing
    annotator = FrameAnnotator(cfg["annotate"])
    radar = (
        RadarRenderer(mapper.spec, cfg["radar"], cfg["annotate"]["team_colors"])
        if mapper.enabled
        else None
    )
    out_fps = vcfg["output_fps"] or info.fps / stride
    pass_counts = cumulative_pass_counts(tac.passes, len(frame_ids))
    best_targets = stable_labels(
        tac.best_pass_receiver, int(cfg["annotate"]["best_pass_stable_frames"])
    )
    annotated_path = out_dir / "annotated.mp4"
    tactical_path = out_dir / "tactical.mp4"
    with (
        VideoWriter(annotated_path, out_fps, (info.width, info.height)) as writer,
        VideoWriter(tactical_path, out_fps, radar.size) if radar else _NullWriter() as radar_writer,
    ):
        for n, (_, frame) in enumerate(iter_frames(video_path, stride, len(frame_ids))):
            people = people_per_frame[n]
            teams = _teams_for(people, team_of_track)
            trail_px, trail_m, trail_alpha, trail_start = _ball_trail(
                n, analysis.states, ball_m, clean, homographies, fps_eff, cfg["annotate"]
            )
            trail_team = _passer_team(trail_start, analysis.holders, team_of_track)
            writer.write(
                annotator.draw(
                    frame,
                    people,
                    teams,
                    clean[n],
                    labels=_labels(people, n, analysis, cfg["annotate"]["show_speed"]),
                    holder_id=analysis.holder_display[n],
                    possession=analysis.running_possession[n],
                    trail=trail_px,
                    trail_alpha=trail_alpha,
                    trail_team=trail_team,
                    pass_counts=pass_counts[n],
                    best_receiver=best_targets[n] if cfg["annotate"]["show_best_pass"] else None,
                )
            )
            if radar:
                labels = [str(t) for t in people.tracker_id] if len(people) else None
                grid = None
                if cfg["tactics"]["voronoi_on_tactical"]:
                    grid, _ = voronoi_control(
                        people_m[n], teams, mapper.spec.length, mapper.spec.width,
                        cfg["tactics"]["voronoi_cell_m"],
                    )  # fmt: skip
                radar_writer.write(
                    radar.draw(
                        people_m[n],
                        teams,
                        ball_m[n],
                        labels,
                        grid,
                        tac.best_pass_arrow[n],
                        trail_m=trail_m,
                        trail_alpha=trail_alpha,
                    )  # fmt: skip
                )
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
    _add_tactics_to_stats(stats, tac, frame_ids)
    (out_dir / "stats.json").write_text(
        json.dumps(stats, indent=2, default=_json_default), encoding="utf-8"
    )
    if radar:
        _write_heatmaps(out_dir / "heatmaps", radar, analysis, mapper.spec, cfg["metrics"])
        _write_tactical_images(
            out_dir / "tactics", radar, tac, people_m, people_per_frame, team_of_track, frame_ids,
            cfg["annotate"]["team_colors"],
        )  # fmt: skip
    result.extra["passes"] = tac.pass_stats["teams"]
    result.extra["formations"] = {t: (f.label if f else None) for t, f in tac.formations.items()}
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
        raw,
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
    # windows are set in seconds; fps here is already the processed rate (video fps / stride)
    mcfg["speed_window_frames"] = max(1, round(mcfg["speed_window_s"] * fps))
    mcfg["smoothing_window_frames"] = max(1, round(mcfg["smoothing_window_s"] * fps))
    mcfg["outlier_window_frames"] = max(1, round(mcfg["outlier_window_s"] * fps) | 1)
    touches = count_touches(holders)
    players: list[PlayerStats] = []
    speed_at: dict[int, np.ndarray] = {}
    for tid, pos in positions.items():
        team = team_of_track.get(tid, UNKNOWN)
        cls = resolve_class(
            Counter({classes[k]: v for k, v in cls_votes[tid].items()}),
            float(cfg["teams"]["goalkeeper_min_share"]),
            int(cfg["teams"]["goalkeeper_min_votes"]),
        )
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


def _ball_trail(
    n: int,
    states: list[str],
    ball_m: list[np.ndarray],
    ball_px: np.ndarray,
    homographies: list[np.ndarray | None],
    fps: float,
    acfg: dict[str, Any],
    min_travel_m: float = 3.0,
    min_travel_px: float = 40.0,
) -> tuple[np.ndarray | None, np.ndarray | None, float, int]:
    """Trail of the ball while a pass travels: (pixels in frame n, meters, alpha, start index).

    The trail runs from the passer's last touch to the ball, follows the ball during the flight
    and fades out after the receiver controls it. It is kept in pitch meters and projected with
    frame n's homography, so it stays glued to the grass while the camera pans.
    """
    max_len = max(2, int(acfg["trail_max_seconds"] * fps))
    fade = max(1, int(acfg["trail_fade_seconds"] * fps))
    # last in-flight frame at or before n, within the fade window
    e = next((k for k in range(n, max(-1, n - fade - 1), -1) if states[k] == IN_FLIGHT), None)
    if e is None:
        return None, None, 0.0, -1
    alpha = 1.0 if e == n else max(0.0, 1.0 - (n - e) / fade)
    s = e
    while s > 0 and states[s - 1] == IN_FLIGHT and e - s < max_len:
        s -= 1
    start = max(0, s - 1)  # anchor at the passer's last touch
    idx = range(start, n + 1)
    pts_m = np.array([ball_m[k] for k in idx], float).reshape(-1, 2)
    pts_px = np.asarray(ball_px[start : n + 1], float).reshape(-1, 2)
    H = homographies[n]  # noqa: N806
    if H is not None and not np.isnan(pts_m).all():
        proj = apply_homography(np.linalg.inv(H), np.nan_to_num(pts_m))
        proj[np.isnan(pts_m).any(axis=1)] = pts_px[np.isnan(pts_m).any(axis=1)]
        pts_px = proj
    ok_m = pts_m[~np.isnan(pts_m).any(axis=1)]
    ok_px = pts_px[~np.isnan(pts_px).any(axis=1)]
    travel_m = float(np.linalg.norm(ok_m[-1] - ok_m[0])) if len(ok_m) >= 2 else 0.0
    travel_px = float(np.linalg.norm(ok_px[-1] - ok_px[0])) if len(ok_px) >= 2 else 0.0
    if travel_m < min_travel_m and travel_px < min_travel_px:
        return None, None, 0.0, -1  # loose ball wobbling at someone's feet, not a pass
    return pts_px, pts_m, alpha, start


def _passer_team(start: int, holders: list[int], team_of_track: dict[int, int]) -> int | None:
    """Team of the last confirmed holder at or before the trail's start (the passer)."""
    for k in range(start, max(-1, start - 10), -1):
        if k >= 0 and holders[k] != NO_HOLDER:
            team = team_of_track.get(holders[k], -1)
            return team if team in (0, 1) else None
    return None


def speed_curve(speed: np.ndarray, fps: float, step_s: float = 1.0) -> list[float | None]:
    """Speed per `step_s` second (mean of visible frames, None while unseen) for the app's chart."""
    if fps <= 0 or len(speed) == 0:
        return []
    k = max(1, round(step_s * fps))
    out: list[float | None] = []
    for i in range(0, len(speed), k):
        chunk = speed[i : i + k]
        chunk = chunk[np.isfinite(chunk)]
        out.append(round(float(chunk.mean()), 1) if len(chunk) else None)
    return out


def cumulative_pass_counts(passes: list[Pass], n_frames: int) -> list[tuple[int, int]]:
    """Completed passes per team so far, for every processed frame. A pass counts from the
    frame the receiver takes the ball."""
    inc = np.zeros((n_frames + 1, 2), int)
    for p in passes:
        if p.completed and p.team in (0, 1) and 0 <= p.end_frame < n_frames:
            inc[p.end_frame, p.team] += 1
    run = np.cumsum(inc[:n_frames], axis=0)
    return [(int(a), int(b)) for a, b in run]


def stable_labels(seq: list[int | None], min_run: int) -> list[int | None]:
    """Keep a value only inside runs of at least `min_run` equal consecutive values, so a
    highlight does not flicker between players from one frame to the next."""
    out: list[int | None] = [None] * len(seq)
    i = 0
    while i < len(seq):
        j = i
        while j + 1 < len(seq) and seq[j + 1] == seq[i]:
            j += 1
        if seq[i] is not None and j - i + 1 >= min_run:
            out[i : j + 1] = seq[i : j + 1]
        i = j + 1
    return out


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
        else:
            d["speed_curve_kmh"] = speed_curve(p.speed_per_frame, info.fps / stride)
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


@dataclass
class TacticsResult:
    passes: list[Pass]
    pass_stats: dict[str, Any]
    directions: dict[int, int]
    formations: dict[str, Formation | None]
    shapes: dict[str, dict[str, float] | None]
    space_control: dict[str, float] | None
    avg_positions: dict[int, dict[int, np.ndarray]]  # team -> track -> mean xy (meters)
    best_pass_arrow: list[tuple[np.ndarray, np.ndarray] | None]
    best_pass_receiver: list[int | None]
    shots: list[Shot]
    offside: dict[str, Any] | None
    has_meters: bool


def _tactical_layer(
    analysis: MatchAnalysis,
    people_per_frame: list[sv.Detections],
    people_m: list[np.ndarray],
    ball_m: list[np.ndarray],
    team_of_track: dict[int, int],
    classes: list[str],
    fps: float,
    spec: Any,
    tcfg: dict[str, Any],
    has_meters: bool,
) -> TacticsResult:
    n_frames = len(people_per_frame)
    passes = detect_passes(
        analysis.holders, team_of_track, fps, tcfg["pass_max_gap_s"], analysis.track_positions
    )
    pstats = pass_stats(passes)
    empty = TacticsResult(
        passes, pstats, {}, {"team_0": None, "team_1": None}, {"team_0": None, "team_1": None},
        None, {0: {}, 1: {}}, [None] * n_frames, [None] * n_frames, [], None, has_meters,
    )  # fmt: skip
    if not has_meters:
        return empty

    # majority class per track, goalkeepers, average positions
    cls_of = {p.track_id: p.cls for p in analysis.players}
    goalkeepers = {t for t, c in cls_of.items() if c == "goalkeeper"}
    min_frames = max(1, int(tcfg["min_visible_s"] * fps))
    avg: dict[int, dict[int, np.ndarray]] = {0: {}, 1: {}}
    seen: dict[int, int] = {}
    for p in analysis.players:
        pos = analysis.track_positions[p.track_id]
        n_ok = int((~np.isnan(pos).any(axis=1)).sum())
        if n_ok >= min_frames:
            avg[p.team][p.track_id] = np.nanmean(pos, axis=0)
            seen[p.track_id] = n_ok
    mean_x = {
        t: float(np.mean([xy[0] for pid, xy in avg[t].items() if pid not in goalkeepers]))
        for t in (0, 1)
        if any(pid not in goalkeepers for pid in avg[t])
    }
    gk_x = {
        team_of_track[pid]: float(avg[team_of_track[pid]][pid][0])
        for pid in goalkeepers
        if pid in avg.get(team_of_track.get(pid, -1), {})
    }
    directions = attack_directions(mean_x, gk_x)

    formations: dict[str, Formation | None] = {}
    for t in (0, 1):
        outfield = sorted(
            (pid for pid in avg[t] if pid not in goalkeepers), key=lambda pid: -seen[pid]
        )[:10]
        formations[f"team_{t}"] = (
            formation(
                np.array([avg[t][pid] for pid in outfield]),
                directions[t],
                spec.length,
                min_players=7 if spec.length > 60 else 3,
            )
            if outfield
            else None
        )

    # per-frame shape, space control, best pass
    shapes_acc: dict[int, list[dict[str, float]]] = {0: [], 1: []}
    control_acc: list[dict[str, float]] = []
    arrows: list[tuple[np.ndarray, np.ndarray] | None] = [None] * n_frames
    receivers: list[int | None] = [None] * n_frames
    every = max(1, int(tcfg["sample_every_s"] * fps))
    for n, people in enumerate(people_per_frame):
        if len(people) == 0:
            continue
        ids = people.tracker_id.astype(int)
        teams = _teams_for(people, team_of_track)
        xy = people_m[n]
        if n % every == 0:
            for t in (0, 1):
                mask = (teams == t) & np.array([i not in goalkeepers for i in ids])
                s = team_shape(xy[mask]) if mask.sum() >= tcfg["min_players_for_shape"] else None
                if s:
                    shapes_acc[t].append(s)
            visible = (~np.isnan(xy).any(axis=1) & (teams >= 0)).sum()
            if visible >= tcfg["min_players_for_control"]:
                control_acc.append(
                    voronoi_control(xy, teams, spec.length, spec.width, tcfg["voronoi_cell_m"])[1]
                )
        holder = analysis.holders[n]
        if holder in ids:
            hi = int(np.flatnonzero(ids == holder)[0])
            ht = teams[hi]
            mates = (teams == ht) & (ids != holder)
            opps = (teams >= 0) & (teams != ht)
            opts = pass_options(xy[hi], ids[mates], xy[mates], xy[opps], tcfg["lane_width_m"])
            if opts:
                best = opts[0]
                receivers[n] = best.receiver
                arrows[n] = (xy[hi], xy[int(np.flatnonzero(ids == best.receiver)[0])])

    def mean_dict(rows: list[dict[str, float]]) -> dict[str, float] | None:
        if not rows:
            return None
        return {k: round(float(np.mean([r[k] for r in rows])), 1) for k in rows[0]}

    shots = detect_shots(
        analysis.holders, team_of_track, goalkeepers, np.array(ball_m).reshape(-1, 2),
        analysis.ball_speed_ms, directions, spec.length, spec.width, fps, tcfg["events"],
    )  # fmt: skip

    return TacticsResult(
        passes=passes,
        pass_stats=pstats,
        directions=directions,
        formations=formations,
        shapes={f"team_{t}": mean_dict(shapes_acc[t]) for t in (0, 1)},
        space_control=mean_dict(control_acc),
        avg_positions=avg,
        best_pass_arrow=arrows,
        best_pass_receiver=receivers,
        shots=shots,
        offside=_offside_snapshot(
            analysis, people_per_frame, people_m, ball_m, team_of_track, directions, spec.length
        ),
        has_meters=True,
    )


def _offside_snapshot(
    analysis: MatchAnalysis,
    people_per_frame: list[sv.Detections],
    people_m: list[np.ndarray],
    ball_m: list[np.ndarray],
    team_of_track: dict[int, int],
    directions: dict[int, int],
    length: float,
) -> dict[str, Any] | None:
    """Offside line on the frame (with a holder) where the most players are on the radar."""
    best_n, best_count = None, 0
    for n, people in enumerate(people_per_frame):
        if analysis.holders[n] == NO_HOLDER or len(people) == 0:
            continue
        count = int((~np.isnan(people_m[n]).any(axis=1)).sum())
        if count > best_count:
            best_n, best_count = n, count
    if best_n is None:
        return None
    people = people_per_frame[best_n]
    ids, teams, xy = (
        people.tracker_id.astype(int),
        _teams_for(people, team_of_track),
        people_m[best_n],
    )
    att = team_of_track.get(analysis.holders[best_n], -1)
    if att not in directions:
        return None
    d = directions[att]
    bx = ball_m[best_n][0] if not np.isnan(ball_m[best_n]).any() else None
    line = offside_line(xy[teams == 1 - att][:, 0], d, bx, length)
    flagged = offside_players(ids[teams == att], xy[teams == att][:, 0], line, d, length)
    return {
        "frame_index": best_n,
        "attacking_team": att,
        "line_x_m": None if line is None else round(line, 1),
        "players_in_offside_position": flagged,
    }


def _add_tactics_to_stats(stats: dict[str, Any], tac: TacticsResult, frame_ids: list[int]) -> None:
    for t in (0, 1):
        key = f"team_{t}"
        team = stats["teams"][key]
        team["passes"] = tac.pass_stats["teams"][key]
        f = tac.formations.get(key)
        team["formation"] = f.to_json() if f else None
        team["shape_avg"] = tac.shapes.get(key)
        team["attacks_towards"] = (
            None if t not in tac.directions else ("right" if tac.directions[t] > 0 else "left")
        )
        team["shots"] = sum(s.team == t for s in tac.shots)
    for p in stats["players"]:
        p.update(
            tac.pass_stats["players"].get(
                p["id"], {"passes_attempted": 0, "passes_completed": 0, "passes_received": 0}
            )
        )
    stats["space_control_pct"] = tac.space_control
    stats["passes"] = [p.to_json(frame_ids) for p in tac.passes]
    stats["events"] = {
        "shots": [s.to_json(frame_ids) for s in tac.shots],
        "note": "Rule-based shot/save detection: low confidence, can miss or invent events.",
    }
    off = tac.offside
    if off:  # copy: the image writer still needs frame_index
        off = {k: v for k, v in off.items() if k != "frame_index"}
        off["frame"] = frame_ids[tac.offside["frame_index"]]
    stats["offside_snapshot"] = off
    stats["meta"]["notes"].append(
        "Formation/shape/space control use average positions of visible players only."
    )


def _write_tactical_images(
    out: Path,
    radar: RadarRenderer,
    tac: TacticsResult,
    people_m: list[np.ndarray],
    people_per_frame: list[sv.Detections],
    team_of_track: dict[int, int],
    frame_ids: list[int],
    team_colors: dict[str, str],
) -> None:
    if not tac.has_meters:
        return
    out.mkdir(parents=True, exist_ok=True)
    for t in (0, 1):
        edges = passing_network(tac.passes, t)
        img = render_network(
            radar, tac.avg_positions[t], edges, team_colors[f"team_{t}"],
            f"team {t} passing network ({sum(edges.values())} completed passes)",
        )  # fmt: skip
        cv2.imwrite(str(out / f"passing_network_team_{t}.png"), img)
    off = tac.offside
    if off and off["line_x_m"] is not None:
        n = off["frame_index"]
        people = people_per_frame[n]
        ids = people.tracker_id.astype(int)
        rows = [int(np.flatnonzero(ids == pid)[0]) for pid in off["players_in_offside_position"]]
        img = render_offside(
            radar, people_m[n], _teams_for(people, team_of_track), off["line_x_m"], rows,
            f"offside line, frame {frame_ids[n]} (team {off['attacking_team']} attacking)",
        )  # fmt: skip
        cv2.imwrite(str(out / f"offside_frame_{frame_ids[n]}.png"), img)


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
    ball_raw: np.ndarray | None = None,
) -> None:
    """Per-frame tracks for later phases. team: 0/1, -2 referee, -1 unknown. *_m in meters.

    ball_raw keeps the detector's ball before cleaning, to retune ball cleaning offline.
    """
    frames = []
    for n, idx in enumerate(frame_ids):
        det = people[n]
        frames.append(
            {
                "frame": idx,
                "ball": _round_or_none(ball[n], 1),
                "ball_raw": None if ball_raw is None else _round_or_none(ball_raw[n], 1),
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
