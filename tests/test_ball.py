import numpy as np

from galactik_football.core.ball import (
    clean_ball_track,
    interpolate_gaps,
    pick_ball,
    reject_outliers,
)

NAN = [np.nan, np.nan]


def test_pick_ball_highest_confidence_or_nan():
    centers = np.array([[10.0, 10.0], [50.0, 60.0]])
    assert pick_ball(centers, np.array([0.2, 0.9])).tolist() == [50.0, 60.0]
    assert np.isnan(pick_ball(np.empty((0, 2)), np.empty(0))).all()


def test_interpolate_fills_short_gap_linearly():
    pos = np.array([[0, 0], NAN, NAN, [3, 6]], dtype=float)
    out = interpolate_gaps(pos, max_gap=5)
    np.testing.assert_allclose(out, [[0, 0], [1, 2], [2, 4], [3, 6]])


def test_interpolate_leaves_long_gap_and_edges():
    pos = np.array([NAN, [0, 0], NAN, NAN, NAN, [4, 4], NAN], dtype=float)
    out = interpolate_gaps(pos, max_gap=2)
    assert np.isnan(out[0]).all() and np.isnan(out[-1]).all()  # edges never invented
    assert np.isnan(out[2:5]).all()  # gap of 3 > max_gap 2


def test_interpolate_does_not_mutate_input():
    pos = np.array([[0, 0], NAN, [2, 2]], dtype=float)
    interpolate_gaps(pos, max_gap=5)
    assert np.isnan(pos[1]).all()


def test_reject_outliers_drops_single_jump():
    pos = np.array([[0, 0], [1, 0], [500, 500], [3, 0], [4, 0]], dtype=float)
    out = reject_outliers(pos, max_jump_per_frame=10)
    assert np.isnan(out[2]).all()
    np.testing.assert_allclose(out[[0, 1, 3, 4]], pos[[0, 1, 3, 4]])


def test_reject_outliers_allows_bigger_jump_after_gap():
    pos = np.array([[0, 0], NAN, NAN, NAN, [35, 0]], dtype=float)
    out = reject_outliers(pos, max_jump_per_frame=10)  # 4 frames * 10 = 40 >= 35
    np.testing.assert_allclose(out[4], [35, 0])


def test_clean_ball_track_rejects_then_interpolates():
    pos = np.array([[0, 0], [1, 0], [900, 900], [3, 0]], dtype=float)
    out = clean_ball_track(pos, max_jump_per_frame=10, max_gap=3)
    np.testing.assert_allclose(out[2], [2, 0])


def test_empty_track():
    empty = np.empty((0, 2))
    assert clean_ball_track(empty, 10, 3).shape == (0, 2)
