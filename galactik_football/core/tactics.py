"""Tactical layer (all in pitch meters): attack direction, formation, team shape, space control
(Voronoi), best-pass suggestion, offside line.

Pitch coordinates: x along the length (0 = left goal line), y along the width.
"direction" = +1 if a team attacks towards x = length, -1 if towards x = 0.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

# ----------------------------------------------------------------------------- direction


def attack_directions(
    mean_x: dict[int, float], gk_x: dict[int, float] | None = None
) -> dict[int, int]:
    """Which way each team attacks. Goalkeepers decide when known, else the deeper team's mean x.

    mean_x: team -> mean x of its outfield players; gk_x: team -> mean x of its goalkeeper.
    """
    if gk_x and len(gk_x) == 2:
        left = min(gk_x, key=gk_x.get)  # goalkeeper nearer x=0 defends the left goal
    elif gk_x and len(gk_x) == 1 and (1 - next(iter(gk_x))) in mean_x:
        team, x = next(iter(gk_x.items()))
        # a lone goalkeeper behind the other team's players defends the left goal
        left = team if x < mean_x[1 - team] else 1 - team
    elif len(mean_x) == 2:
        left = min(mean_x, key=mean_x.get)
    else:
        left = 0
    return {left: +1, 1 - left: -1}


# ----------------------------------------------------------------------------- formation + shape


@dataclass
class Formation:
    label: str  # e.g. "4-3-3"
    lines_m: list[float]  # mean distance of each line from own goal (back to front)
    players: int

    def to_json(self) -> dict:
        return {
            "label": self.label,
            "lines_m": [round(v, 1) for v in self.lines_m],
            "players": self.players,
        }


def _best_split(depth: np.ndarray, n_lines: int, min_sizes: list[int]) -> tuple[float, list[int]]:
    """Cut sorted depths into `n_lines` contiguous lines with the least within-line spread."""
    n = len(depth)
    best: tuple[float, list[int]] = (float("inf"), [])

    def sse(a: int, b: int) -> float:
        seg = depth[a:b]
        return float(((seg - seg.mean()) ** 2).sum())

    def walk(start: int, line: int, cuts: list[int], acc: float) -> None:
        nonlocal best
        if acc >= best[0]:
            return
        if line == n_lines - 1:
            if n - start >= min_sizes[line]:
                total = acc + sse(start, n)
                if total < best[0]:
                    best = (total, cuts)
            return
        rest = sum(min_sizes[line + 1 :])
        for end in range(start + min_sizes[line], n - rest + 1):
            walk(end, line + 1, [*cuts, end], acc + sse(start, end))

    walk(0, 0, [], 0.0)
    return best


def formation(
    outfield_xy: np.ndarray,
    direction: int,
    length: float,
    min_players: int = 7,
    four_line_gain: float = 0.45,
) -> Formation | None:
    """Formation label from AVERAGE outfield positions (goalkeeper excluded).

    Players are sorted by distance from their own goal and cut into the lines with the least
    spread inside each line (natural breaks), so one player standing apart does not become a line
    of his own. The back line has at least 3 players (2 in small teams); 4 lines are used only
    when they cut the spread by `four_line_gain` versus 3 (e.g. 4-2-3-1).
    """
    pts = np.asarray(outfield_xy, dtype=float).reshape(-1, 2)
    pts = pts[~np.isnan(pts).any(axis=1)]
    n = len(pts)
    if n < max(min_players, 3):
        return None
    depth = np.sort(pts[:, 0] if direction > 0 else length - pts[:, 0])
    back = 3 if n >= 8 else 2 if n >= 5 else 1
    # shortcut: 4 or fewer outfield players always give 2 lines (2-2, 1-3); add 1-2-1 if asked
    options = [(2, [back, 1])] if n < 5 else [(3, [back, 1, 1])]
    if n >= 8:
        options.append((4, [back, 1, 1, 1]))
    results = {k: _best_split(depth, k, sizes) for k, sizes in options if sum(sizes) <= n}
    k = max(results)
    if k == 4 and results[4][0] > (1 - four_line_gain) * results[3][0]:
        k = 3
    lines = np.split(depth, results[k][1])
    return Formation(
        label="-".join(str(len(line)) for line in lines),
        lines_m=[float(line.mean()) for line in lines],
        players=n,
    )


def team_shape(outfield_xy: np.ndarray) -> dict[str, float] | None:
    """Width (y spread), depth (x spread), compactness (mean distance to the centroid), meters."""
    pts = np.asarray(outfield_xy, dtype=float).reshape(-1, 2)
    pts = pts[~np.isnan(pts).any(axis=1)]
    if len(pts) < 3:
        return None
    centroid = pts.mean(axis=0)
    return {
        "width_m": round(float(np.ptp(pts[:, 1])), 1),
        "depth_m": round(float(np.ptp(pts[:, 0])), 1),
        "compactness_m": round(float(np.linalg.norm(pts - centroid, axis=1).mean()), 1),
        "centroid_x_m": round(float(centroid[0]), 1),
    }


# ----------------------------------------------------------------------------- space control


def voronoi_control(
    xy: np.ndarray, teams: np.ndarray, length: float, width: float, cell_m: float = 1.0
) -> tuple[np.ndarray, dict[str, float]]:
    """Nearest-player ownership of every pitch cell.

    Returns (grid (rows=width, cols=length) of team ids, -1 if nobody), share % per team.
    """
    xy = np.asarray(xy, dtype=float).reshape(-1, 2)
    teams = np.asarray(teams)
    ok = ~np.isnan(xy).any(axis=1) & (teams >= 0)
    nx, ny = max(1, int(round(length / cell_m))), max(1, int(round(width / cell_m)))
    grid = np.full((ny, nx), -1, dtype=int)
    if not ok.any():
        return grid, {"team_0": 0.0, "team_1": 0.0}
    gx = (np.arange(nx) + 0.5) * length / nx
    gy = (np.arange(ny) + 0.5) * width / ny
    cx, cy = np.meshgrid(gx, gy)
    cells = np.stack([cx.ravel(), cy.ravel()], axis=1)
    d = np.linalg.norm(cells[:, None, :] - xy[ok][None, :, :], axis=2)
    grid = teams[ok][np.argmin(d, axis=1)].reshape(ny, nx)
    return grid, {
        "team_0": round(100 * float((grid == 0).mean()), 1),
        "team_1": round(100 * float((grid == 1).mean()), 1),
    }


# ----------------------------------------------------------------------------- best pass


def _point_segment_distance(p: np.ndarray, a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Distance of points p (N, 2) to segment a-b."""
    ab = b - a
    denom = float(ab @ ab)
    t = np.zeros(len(p)) if denom == 0 else np.clip(((p - a) @ ab) / denom, 0, 1)
    return np.linalg.norm(p - (a + t[:, None] * ab), axis=1)


@dataclass
class PassOption:
    receiver: int
    openness_m: float  # distance from the receiver to the nearest opponent
    lane_clear: bool
    score: float


def pass_options(
    holder_xy: np.ndarray,
    mate_ids: np.ndarray,
    mate_xy: np.ndarray,
    opp_xy: np.ndarray,
    lane_width_m: float = 1.5,
    max_openness_m: float = 10.0,
    blocked_penalty: float = 0.3,
) -> list[PassOption]:
    """Teammates ranked by openness and a free passing lane (best first)."""
    opp = np.asarray(opp_xy, float).reshape(-1, 2)
    opp = opp[~np.isnan(opp).any(axis=1)]
    out = []
    for pid, m in zip(mate_ids, np.asarray(mate_xy, float).reshape(-1, 2), strict=True):
        if np.isnan(m).any() or np.isnan(holder_xy).any():
            continue
        openness = float(np.linalg.norm(opp - m, axis=1).min()) if len(opp) else max_openness_m
        lane_clear = (
            True
            if len(opp) == 0
            else bool(_point_segment_distance(opp, holder_xy, m).min() > lane_width_m)
        )
        score = min(openness, max_openness_m) * (1.0 if lane_clear else blocked_penalty)
        out.append(PassOption(int(pid), openness, lane_clear, score))
    return sorted(out, key=lambda o: -o.score)


# ----------------------------------------------------------------------------- offside


def offside_line(
    defenders_x: np.ndarray, attack_dir: int, ball_x: float | None, length: float
) -> float | None:
    """x of the offside line for a team attacking in `attack_dir`.

    = the second-last defender (goalkeeper included) nearest to the defending goal, pushed to the
    ball if the ball is further forward. Needs >= 2 visible defenders.
    """
    xs = np.asarray(defenders_x, dtype=float)
    xs = xs[~np.isnan(xs)]
    if len(xs) < 2:
        return None
    if attack_dir > 0:
        line = float(np.sort(xs)[-2])
        if ball_x is not None and not np.isnan(ball_x):
            line = max(line, float(ball_x))
        return line
    line = float(np.sort(xs)[1])
    if ball_x is not None and not np.isnan(ball_x):
        line = min(line, float(ball_x))
    return line


def offside_players(
    attacker_ids: np.ndarray,
    attackers_x: np.ndarray,
    line_x: float | None,
    attack_dir: int,
    length: float,
) -> list[int]:
    """Attackers beyond the line AND in the opponent's half (offside *position*, not an offence)."""
    if line_x is None:
        return []
    out = []
    for pid, x in zip(attacker_ids, np.asarray(attackers_x, float), strict=True):
        if np.isnan(x):
            continue
        in_opp_half = x > length / 2 if attack_dir > 0 else x < length / 2
        beyond = x > line_x if attack_dir > 0 else x < line_x
        if in_opp_half and beyond:
            out.append(int(pid))
    return out
