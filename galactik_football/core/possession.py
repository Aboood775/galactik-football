"""Ball holder and team possession (Phase 5: simple rules; Phase 5.5 makes it robust).

Rules (DESIGN.md):
- Ball holder = the player whose feet (bottom-centre of the box) are closest to the ball, within
  `holder_max_distance_m` meters.
- Distances are in meters from the homography when available. Without it, a player's box height
  is used as a ruler (a player is ~1.8 m tall), which is rough but works on any camera.
- Referees and players without a team can never hold the ball.
- Keep the last holder while the ball is in flight: frames without a holder keep the previous
  holder's team.
- Possession % = frames attributed to a team / frames attributed to any team.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

NO_HOLDER = -1
PERSON_HEIGHT_M = 1.8


@dataclass
class FramePeople:
    """Everything possession needs about one frame."""

    ids: np.ndarray  # (N,) track ids
    teams: np.ndarray  # (N,) 0/1, negative = referee/unknown
    feet_px: np.ndarray  # (N, 2)
    box_h_px: np.ndarray  # (N,)
    feet_m: np.ndarray  # (N, 2), NaN where unknown


def find_holder(
    people: FramePeople,
    ball_px: np.ndarray,
    ball_m: np.ndarray,
    max_dist_m: float,
    use_pitch: bool = True,
) -> tuple[int, float]:
    """(holder track id or NO_HOLDER, distance in meters).

    use_pitch=False always uses the box-height ruler: local to the frame, so it is immune to
    homography errors (better while the pitch model is imprecise).
    """
    if len(people.ids) == 0 or np.isnan(ball_px).any():
        return NO_HOLDER, float("nan")
    eligible = people.teams >= 0
    dist = np.full(len(people.ids), np.inf)
    use_m = ~np.isnan(people.feet_m).any(axis=1) & ~np.isnan(ball_m).any() & use_pitch
    if use_m.any():
        dist[use_m] = np.linalg.norm(people.feet_m[use_m] - ball_m, axis=1)
    px = ~use_m & (people.box_h_px > 0)
    if px.any():
        m_per_px = PERSON_HEIGHT_M / people.box_h_px[px]
        dist[px] = np.linalg.norm(people.feet_px[px] - ball_px, axis=1) * m_per_px
    dist[~eligible] = np.inf
    best = int(np.argmin(dist))
    if not np.isfinite(dist[best]) or dist[best] > max_dist_m:
        return NO_HOLDER, float("nan")
    return int(people.ids[best]), float(dist[best])


def possession_teams(holders: list[int], team_of_track: dict[int, int]) -> np.ndarray:
    """Team in possession per frame with last-holder carry-over; -1 before the first holder."""
    out = np.full(len(holders), -1, dtype=int)
    current = -1
    for i, h in enumerate(holders):
        if h != NO_HOLDER:
            team = team_of_track.get(h, -1)
            if team >= 0:
                current = team
        out[i] = current
    return out


def possession_share(teams_per_frame: np.ndarray) -> dict[str, float]:
    """Percent per team over frames attributed to a team (0..100); zeros if none."""
    known = teams_per_frame[teams_per_frame >= 0]
    if len(known) == 0:
        return {"team_0": 0.0, "team_1": 0.0}
    return {
        "team_0": round(100 * float((known == 0).mean()), 1),
        "team_1": round(100 * float((known == 1).mean()), 1),
    }


def running_share(teams_per_frame: np.ndarray) -> np.ndarray:
    """(N, 2) cumulative possession % of team 0 / team 1 up to each frame (for the live bar)."""
    t0 = np.cumsum(teams_per_frame == 0)
    t1 = np.cumsum(teams_per_frame == 1)
    total = np.maximum(t0 + t1, 1)
    out = np.stack([100 * t0 / total, 100 * t1 / total], axis=1)
    out[(t0 + t1) == 0] = np.nan
    return out


def count_touches(holders: list[int]) -> dict[int, int]:
    """Number of possession spells per player (a new spell starts when the holder changes)."""
    touches: dict[int, int] = {}
    prev = NO_HOLDER
    for h in holders:
        if h != NO_HOLDER and h != prev:
            touches[h] = touches.get(h, 0) + 1
        if h != NO_HOLDER:
            prev = h
    return touches


# ----------------------------------------------------------------------------- robust (Phase 5.5)

HELD, IN_FLIGHT, CONTESTED, UNKNOWN_STATE = "held", "in_flight", "contested", "unknown"


@dataclass
class FrameCandidate:
    """Raw per-frame reading before temporal smoothing."""

    state: str  # held | in_flight | contested | unknown
    player: int = NO_HOLDER
    team: int = -1


def frame_candidate(
    people: FramePeople,
    ball_px: np.ndarray,
    ball_m: np.ndarray,
    ball_speed_ms: float,
    cfg: dict,
) -> FrameCandidate:
    """Who *could* hold the ball in this frame, or why nobody does."""
    if np.isnan(ball_px).any():
        return FrameCandidate(UNKNOWN_STATE)
    if not np.isnan(ball_speed_ms) and ball_speed_ms > cfg["flight_speed_ms"]:
        return FrameCandidate(IN_FLIGHT)  # a fast ball passing a player is not "held"
    max_d = cfg["holder_max_distance_m"]
    use_pitch = cfg.get("distance_mode", "pitch") == "pitch"
    best, dist = find_holder(people, ball_px, ball_m, max_d, use_pitch)
    if best == NO_HOLDER:
        return FrameCandidate(IN_FLIGHT)
    i = int(np.flatnonzero(people.ids == best)[0])
    team = int(people.teams[i])
    # closest opponent: contested if also close and nearly as close
    opp = (people.teams >= 0) & (people.teams != team)
    if opp.any():
        others = FramePeople(
            ids=people.ids[opp],
            teams=people.teams[opp],
            feet_px=people.feet_px[opp],
            box_h_px=people.box_h_px[opp],
            feet_m=people.feet_m[opp],
        )
        o_id, o_dist = find_holder(others, ball_px, ball_m, max_d, use_pitch)
        if o_id != NO_HOLDER and o_dist - dist < cfg["contest_margin_m"]:
            return FrameCandidate(CONTESTED)
    return FrameCandidate(HELD, best, team)


def smooth_holders(
    cands: list[FrameCandidate], min_persist: int, gap_tolerance: int = 0
) -> list[tuple[int, str]]:
    """Temporal smoothing: a new holder is confirmed only after `min_persist` consecutive frames.

    Returns per frame (confirmed holder or NO_HOLDER, state). During in_flight / contested /
    unknown frames there is no holder; the possession team is carried by possession_teams().
    The first frames of a confirmed spell are back-filled (the player really had the ball).
    Gaps of <= `gap_tolerance` non-held frames between two frames held by the SAME player
    (a missed detection while dribbling) are bridged.
    """
    players = [c.player if c.state == HELD else NO_HOLDER for c in cands]
    if gap_tolerance > 0:
        held_idx = [i for i, p in enumerate(players) if p != NO_HOLDER]
        for a, b in zip(held_idx[:-1], held_idx[1:], strict=True):
            if 1 < b - a <= gap_tolerance + 1 and players[a] == players[b]:
                for j in range(a + 1, b):
                    players[j] = players[a]
    out: list[tuple[int, str]] = [(NO_HOLDER, c.state) for c in cands]
    run_player, run_start = NO_HOLDER, 0
    for i, player in enumerate([*players, NO_HOLDER]):
        if player != run_player:
            if run_player != NO_HOLDER and i - run_start >= min_persist:
                for j in range(run_start, i):
                    out[j] = (run_player, HELD)
            elif run_player != NO_HOLDER:  # too short: a player brushing past the ball
                for j in range(run_start, i):
                    out[j] = (NO_HOLDER, IN_FLIGHT)
            run_player, run_start = player, i
    return out


def ball_speed_ruler(ball_px: np.ndarray, box_h_px: list[np.ndarray], fps: float) -> np.ndarray:
    """Ball speed in m/s from pixel motion, scaled by the median player height in each frame.

    Independent of the homography: a jittery pitch model cannot create fake fast balls.
    """
    ball_px = np.asarray(ball_px, dtype=float).reshape(-1, 2)
    n = len(ball_px)
    speed = np.full(n, np.nan)
    for i in range(n):
        a, b = max(0, i - 1), min(n - 1, i + 1)
        if b <= a or np.isnan(ball_px[a]).any() or np.isnan(ball_px[b]).any():
            continue
        h = np.concatenate([box_h_px[k] for k in range(a, b + 1)]) if box_h_px else np.empty(0)
        h = h[h > 0]
        if len(h) == 0:
            continue
        m_per_px = PERSON_HEIGHT_M / float(np.median(h))
        speed[i] = np.linalg.norm(ball_px[b] - ball_px[a]) * m_per_px / ((b - a) / fps)
    return speed
