"""Speed outliers, goalkeeper vote, stable team order, track stitching."""

from collections import Counter

import numpy as np
import supervision as sv

from galactik_football.core.metrics import player_stats, reject_outliers
from galactik_football.core.teams import order_by_brightness, resolve_class
from galactik_football.core.tracking import apply_track_mapping, stitch_tracks

CFG = {
    "smoothing_window_frames": 10,
    "speed_window_frames": 10,
    "max_speed_kmh": 40.0,
    "sprint_speed_kmh": 24.0,
    "sprint_min_seconds": 1.0,
    "outlier_window_frames": 7,
    "outlier_max_dev_m": 1.5,
}


def test_single_frame_jump_is_dropped_and_speed_stays_realistic():
    fps = 12.5
    t = np.arange(100) / fps
    pos = np.stack([t * 2.0, np.zeros_like(t)], axis=1)  # jogging 2 m/s = 7.2 km/h
    noisy = pos.copy()
    noisy[50] += [4.0, 3.0]  # homography glitch
    assert np.isnan(reject_outliers(noisy, 7, 1.5)[50]).all()
    st = player_stats(1, 0, "player", noisy, fps, CFG)
    assert st.top_speed_kmh is not None and st.top_speed_kmh < 10


def test_goalkeeper_wins_with_a_quarter_of_votes():
    assert resolve_class(Counter(player=70, goalkeeper=26), 0.25, 3) == "goalkeeper"
    assert resolve_class(Counter(player=96, goalkeeper=2), 0.25, 3) == "player"
    assert resolve_class(Counter(goalkeeper=1), 0.25, 3) == "player"  # too few votes
    assert resolve_class(Counter(referee=9, player=1), 0.25, 3) == "referee"


def test_lighter_kit_is_always_team_zero():
    white = np.full((60, 30, 3), 235, np.uint8)
    dark = np.full((60, 30, 3), 40, np.uint8)
    labels = np.array([1, 1, 0, 0])
    out = order_by_brightness(labels, [white, white, dark, dark])
    assert list(out) == [0, 0, 1, 1]
    assert list(order_by_brightness(out, [white, white, dark, dark])) == [0, 0, 1, 1]


def _det(boxes, ids, cls=2):
    return sv.Detections(
        xyxy=np.array(boxes, float), tracker_id=np.array(ids), class_id=np.full(len(ids), cls)
    )


def test_broken_track_is_joined_only_within_the_same_team():
    frames = [
        _det([[100, 100, 120, 160], [400, 100, 420, 160]], [1, 2]),
        _det([[102, 100, 122, 160], [402, 100, 422, 160]], [1, 2]),
        sv.Detections.empty(),  # both lost for a frame
        _det([[110, 100, 130, 160], [410, 100, 430, 160]], [7, 8]),
    ]
    m = stitch_tracks(frames, ["ball", "goalkeeper", "player", "referee"], 5, 1.0,
                      team_of={1: 0, 2: 1, 7: 0, 8: 0})  # fmt: skip
    assert m[7] == 1  # same team, close: same player
    assert m[8] == 8  # 8 is team 0 but 2 was team 1: not joined
    apply_track_mapping(frames, m)
    assert list(frames[3].tracker_id) == [1, 8]
