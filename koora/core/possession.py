"""Ball holder and team possession (Phase 5: simple rules; Phase 5.5 makes it robust).

Rules (CLAUDE.md):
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
) -> tuple[int, float]:
    """(holder track id or NO_HOLDER, distance in meters)."""
    if len(people.ids) == 0 or np.isnan(ball_px).any():
        return NO_HOLDER, float("nan")
    eligible = people.teams >= 0
    dist = np.full(len(people.ids), np.inf)
    use_m = ~np.isnan(people.feet_m).any(axis=1) & ~np.isnan(ball_m).any()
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
