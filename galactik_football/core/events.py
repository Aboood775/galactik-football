"""Rule-based events: shots and saves (Phase 5.6; an action-recognition model can replace this).

Shot: right after a holder's spell ends, the ball travels fast (> `shot_speed_ms`) towards the
goal the holder's team attacks, starting within `max_shot_distance_m` of that goal, and its
direction points between the posts (+/- `post_margin_m`).
Save: within `save_window_s` after a shot, the opponent goalkeeper becomes the holder.
These are heuristics with low confidence; stats.json marks them as such.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

from galactik_football.core.passes import spells

GOAL_WIDTH_M = 7.32


@dataclass
class Shot:
    shooter: int
    team: int
    frame: int  # processed-frame index of the release
    speed_ms: float
    distance_m: float
    saved_by: int | None = None

    def to_json(self, frame_ids: list[int] | None = None) -> dict:
        d = asdict(self)
        if frame_ids is not None:
            d["frame"] = frame_ids[self.frame]
        d["speed_ms"] = round(self.speed_ms, 1)
        d["distance_m"] = round(self.distance_m, 1)
        return d


def detect_shots(
    holders: list[int],
    team_of_track: dict[int, int],
    goalkeepers: set[int],
    ball_m: np.ndarray,
    ball_speed_ms: np.ndarray,
    attack_dir: dict[int, int],
    length: float,
    width: float,
    fps: float,
    cfg: dict,
) -> list[Shot]:
    ball_m = np.asarray(ball_m, float).reshape(-1, 2)
    look = max(2, int(round(cfg["shot_lookahead_s"] * fps)))
    save_window = int(round(cfg["save_window_s"] * fps))
    sp = spells(holders)
    shots: list[Shot] = []
    for k, (player, _, end) in enumerate(sp):
        team = team_of_track.get(player, -1)
        if team not in attack_dir:
            continue
        goal_x = length if attack_dir[team] > 0 else 0.0
        seg = range(end + 1, min(len(ball_m), end + 1 + look))
        fast = [
            i
            for i in seg
            if not np.isnan(ball_speed_ms[i]) and ball_speed_ms[i] > cfg["shot_speed_ms"]
        ]
        if not fast or np.isnan(ball_m[end]).any():
            continue
        start = ball_m[end]
        dist = abs(goal_x - start[0])
        if dist > cfg["max_shot_distance_m"]:
            continue
        later = next(
            (ball_m[i] for i in reversed(list(seg)) if not np.isnan(ball_m[i]).any()), None
        )
        if later is None:
            continue
        vel = later - start
        towards = vel[0] * attack_dir[team] > 0
        if not towards:
            continue
        # extrapolate to the goal line, check it lands between the posts
        t = (goal_x - start[0]) / vel[0] if vel[0] != 0 else np.inf
        y_at_goal = start[1] + t * vel[1]
        half = GOAL_WIDTH_M / 2 + cfg["post_margin_m"]
        if not (width / 2 - half <= y_at_goal <= width / 2 + half):
            continue
        shot = Shot(player, team, end, float(max(ball_speed_ms[i] for i in fast)), float(dist))
        # save: next holder is the opponent goalkeeper, soon enough
        if k + 1 < len(sp):
            nxt, nxt_start, _ = sp[k + 1]
            opponent_gk = nxt in goalkeepers and team_of_track.get(nxt, -1) not in (-1, team)
            if opponent_gk and nxt_start - end <= save_window:
                shot.saved_by = nxt
        shots.append(shot)
    return shots
