import numpy as np

from galactik_football.core.events import detect_shots
from galactik_football.core.passes import (
    NO_HOLDER,
    detect_passes,
    pass_stats,
    passing_network,
    spells,
)
from galactik_football.core.tactics import (
    attack_directions,
    formation,
    offside_line,
    offside_players,
    pass_options,
    team_shape,
    voronoi_control,
)

N = NO_HOLDER
L, W = 105.0, 68.0
TEAMS = {1: 0, 2: 0, 3: 0, 7: 1, 8: 1, 99: 1}


# ---------------------------------------------------------------- passes


def test_spells():
    assert spells([N, 1, 1, N, 2, 2, 2, N]) == [(1, 1, 2), (2, 4, 6)]


def test_passes_completed_lost_and_same_player_ignored():
    holders = [1, 1, N, N, 2, 2, N, 2, 2, N, 7, 7, N, 3]
    passes = detect_passes(holders, TEAMS, fps=12.5, max_gap_s=2.0)
    got = [(p.passer, p.receiver, p.completed) for p in passes]
    # 1->2 completed, 2 regained (not a pass), 2->7 lost, 7->3 lost (team 1 passer)
    assert got == [(1, 2, True), (2, 7, False), (7, 3, False)]
    st = pass_stats(passes)
    assert st["teams"]["team_0"] == {
        "attempted": 2,
        "completed": 1,
        "accuracy_pct": 50.0,
        "avg_length_m": None,
    }
    assert st["players"][2]["passes_received"] == 1


def test_long_gap_is_not_a_pass_and_length_in_meters():
    holders = [1] + [N] * 40 + [2]
    assert detect_passes(holders, TEAMS, fps=10, max_gap_s=2.0) == []
    pos = {1: np.array([[10.0, 10.0], [0, 0]]), 2: np.array([[0, 0], [30.0, 10.0]])}
    p = detect_passes([1, 2], TEAMS, fps=10, max_gap_s=2.0, positions_m=pos)[0]
    assert p.length_m == 20.0


def test_passing_network_counts_pairs():
    holders = [1, N, 2, N, 1, N, 2, N, 3]
    net = passing_network(detect_passes(holders, TEAMS, 10, 2.0), team=0)
    assert net == {(1, 2): 2, (2, 1): 1, (2, 3): 1}


# ---------------------------------------------------------------- tactics


def _lines(*xs_and_counts: tuple[float, int]) -> np.ndarray:
    pts = []
    for x, n in xs_and_counts:
        for k in range(n):
            pts.append([x + (k % 2) * 1.5, 10 + k * (48 / max(n - 1, 1))])
    return np.array(pts)


def test_formation_433_and_4231_in_both_directions():
    f433 = _lines((15, 4), (35, 3), (55, 3))
    assert formation(f433, +1, L).label == "4-3-3"
    mirrored = f433.copy()
    mirrored[:, 0] = L - mirrored[:, 0]
    assert formation(mirrored, -1, L).label == "4-3-3"
    f4231 = _lines((15, 4), (30, 2), (42, 3), (55, 1))
    assert formation(f4231, +1, L).label == "4-2-3-1"
    assert formation(f433[:5], +1, L) is None  # too few players


def test_formation_ignores_a_lone_deep_player_and_small_sided():
    # a centre-back sitting deeper than the rest must not become a "1-..." line
    pts = _lines((12, 1), (18, 3), (36, 4), (55, 2))
    assert formation(pts, +1, L).label == "4-4-2"
    # 5-a-side: 4 outfield players
    small = _lines((8, 2), (25, 2))
    assert formation(small, +1, 40, min_players=3).label == "2-2"


def test_shape_and_direction():
    s = team_shape(np.array([[10, 10], [30, 50], [20, 30]]))
    assert s["width_m"] == 40 and s["depth_m"] == 20
    assert attack_directions({0: 70.0, 1: 30.0}) == {1: +1, 0: -1}
    assert attack_directions({0: 70.0, 1: 30.0}, gk_x={0: 3.0, 1: 100.0}) == {0: +1, 1: -1}
    assert attack_directions({0: 40.0, 1: 60.0}, gk_x={1: 101.0}) == {0: +1, 1: -1}


def test_voronoi_is_split_by_halves():
    grid, share = voronoi_control(np.array([[26.25, 34], [78.75, 34]]), np.array([0, 1]), L, W, 1.0)
    assert grid.shape == (68, 105)
    assert abs(share["team_0"] - 50) < 1.5 and abs(share["team_1"] - 50) < 1.5
    assert grid[34, 10] == 0 and grid[34, 100] == 1


def test_best_pass_prefers_open_mate_with_clear_lane():
    holder = np.array([50.0, 34.0])
    mates_ids = np.array([2, 3])
    mates = np.array([[70.0, 34.0], [60.0, 10.0]])
    opps = np.array([[60.0, 34.3], [62.0, 50.0]])  # opponent sits in the lane to mate 2
    opts = pass_options(holder, mates_ids, mates, opps)
    assert opts[0].receiver == 3 and opts[0].lane_clear
    assert not next(o for o in opts if o.receiver == 2).lane_clear


def test_offside_line_and_players():
    defenders = np.array([100.0, 90.0, 80.0, 70.0])  # gk at 100
    line = offside_line(defenders, +1, ball_x=60.0, length=L)
    assert line == 90.0
    assert offside_players(np.array([9, 10, 11]), np.array([92.0, 88.0, 40.0]), line, +1, L) == [9]
    assert offside_line(L - defenders, -1, ball_x=L - 60, length=L) == L - 90
    assert offside_line(np.array([50.0]), +1, None, L) is None


# ---------------------------------------------------------------- events

EV_CFG = {
    "shot_speed_ms": 15.0,
    "max_shot_distance_m": 30.0,
    "post_margin_m": 2.0,
    "shot_lookahead_s": 0.5,
    "save_window_s": 2.0,
}


def test_shot_and_save():
    fps = 10.0
    # player 1 (team 0, attacks +x) shoots from (85, 34) at 25 m/s straight at goal, gk 99 saves
    holders = [1, 1, N, N, N, N, 99]
    ball = np.array(
        [[84, 34], [85, 34], [87.5, 34], [90, 34], [92.5, 34.2], [95, 34.3], [99, 34]], float
    )
    speed = np.array([3, 3, 25, 25, 25, 25, 1], float)
    shots = detect_shots(holders, TEAMS, {99}, ball, speed, {0: +1, 1: -1}, L, W, fps, EV_CFG)
    assert len(shots) == 1
    s = shots[0]
    assert (s.shooter, s.team, s.saved_by) == (1, 0, 99)
    assert abs(s.distance_m - 20) < 1e-9


def test_wide_or_backward_ball_is_not_a_shot():
    fps = 10.0
    holders = [1, 1, N, N, N]
    sideways = np.array([[84, 34], [85, 34], [86, 40], [87, 46], [88, 52]], float)
    backward = np.array([[84, 34], [85, 34], [82, 34], [79, 34], [76, 34]], float)
    speed = np.array([3, 3, 25, 25, 25], float)
    for ball in (sideways, backward):
        assert (
            detect_shots(holders, TEAMS, set(), ball, speed, {0: 1, 1: -1}, L, W, fps, EV_CFG) == []
        )
