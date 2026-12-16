import numpy as np

from galactik_football.core.metrics import (
    count_sprints,
    distance_m,
    heatmap,
    player_stats,
    smooth_positions,
    speeds_kmh,
)

FPS = 25.0
CFG = {
    "speed_window_frames": 5,
    "smoothing_window_frames": 5,
    "max_speed_kmh": 40.0,
    "sprint_speed_kmh": 24.0,
    "sprint_min_seconds": 1.0,
}


def _line(speed_ms: float, frames: int) -> np.ndarray:
    x = np.arange(frames) * speed_ms / FPS
    return np.stack([x, np.full(frames, 30.0)], axis=1)


def test_constant_speed_is_measured():
    pos = _line(5.0, 100)  # 5 m/s = 18 km/h
    v = speeds_kmh(pos, FPS, 5, 40)
    np.testing.assert_allclose(np.nanmedian(v), 18.0, atol=0.01)


def test_distance_of_straight_run():
    pos = _line(5.0, 101)  # 100 steps of 0.2 m
    assert abs(distance_m(pos, FPS, 40) - 20.0) < 1e-6


def test_gaps_add_no_distance_and_glitches_are_dropped():
    pos = _line(5.0, 51)
    pos[20:30] = np.nan  # off screen: nothing invented
    d = distance_m(pos, FPS, 40)
    assert abs(d - (19 + 20) * 0.2) < 1e-6
    jump = _line(5.0, 11)
    jump[5] += [30, 0]  # 30 m in one frame = impossible
    assert distance_m(jump, FPS, 40) < 2.0
    assert np.nanmax(speeds_kmh(jump, FPS, 2, 40)) <= 40


def test_smoothing_keeps_nan_and_straight_lines():
    pos = _line(5.0, 20)
    pos[7] = np.nan
    s = smooth_positions(pos, 5)
    assert np.isnan(s[7]).all()
    np.testing.assert_allclose(s[10:15], pos[10:15], atol=1e-9)


def test_sprint_needs_one_second_above_threshold():
    fast = np.r_[np.full(10, 10.0), np.full(30, 28.0), np.full(10, 10.0), np.full(20, 30.0)]
    assert count_sprints(fast, 24.0, 25) == 1  # only the 30-frame burst lasts >= 25 frames
    assert count_sprints(np.full(5, np.nan), 24.0, 25) == 0


def test_player_stats_end_to_end():
    pos = np.r_[_line(3.0, 50), _line(7.5, 60) + [3.0 * 50 / FPS, 0]]  # jog then sprint 27 km/h
    s = player_stats(7, 1, "player", pos, FPS, CFG)
    assert s.sprints == 1
    assert 26 < s.top_speed_kmh <= 28
    assert abs(s.visible_s - 110 / FPS) < 1e-9
    assert abs(s.distance_m - (49 * 0.12 + 0.12 + 59 * 0.3)) < 0.5
    assert s.to_json()["id"] == 7


def test_player_never_seen():
    s = player_stats(1, 0, "player", np.full((10, 2), np.nan), FPS, CFG)
    assert s.distance_m == 0 and s.top_speed_kmh is None and s.avg_speed_kmh is None


def test_heatmap_peaks_where_the_player_stands():
    pos = np.tile([[80.0, 10.0]], (50, 1))
    h = heatmap(pos, 105, 68, bins=(21, 14), sigma=1.0)
    assert h.shape == (14, 21) and h.max() == 1.0
    y, x = np.unravel_index(np.argmax(h), h.shape)
    assert x == 16 and y == 2  # 80/105*21 -> 16, 10/68*14 -> 2
    assert heatmap(np.full((3, 2), np.nan), 105, 68, (21, 14), 1.0).sum() == 0
