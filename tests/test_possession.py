import numpy as np

from galactik_football.core.possession import (
    NO_HOLDER,
    FramePeople,
    count_touches,
    find_holder,
    possession_share,
    possession_teams,
    running_share,
)

NAN2 = np.array([np.nan, np.nan])


def _people(feet_m, teams, ids=None, feet_px=None, box_h=None) -> FramePeople:
    n = len(teams)
    return FramePeople(
        ids=np.array(ids if ids is not None else list(range(1, n + 1))),
        teams=np.array(teams),
        feet_px=np.array(feet_px if feet_px is not None else np.zeros((n, 2)), float),
        box_h_px=np.array(box_h if box_h is not None else np.full(n, 90.0), float),
        feet_m=np.array(feet_m, float),
    )


def test_closest_player_within_threshold_in_meters():
    p = _people([[10, 10], [10.8, 10], [30, 30]], [0, 1, 0])
    assert find_holder(p, np.array([0, 0.0]), np.array([11.0, 10.0]), 1.5)[0] == 2


def test_no_holder_when_ball_too_far_or_missing():
    p = _people([[10, 10]], [0])
    assert find_holder(p, np.array([0, 0.0]), np.array([20.0, 20.0]), 1.5)[0] == NO_HOLDER
    assert find_holder(p, NAN2, NAN2, 1.5)[0] == NO_HOLDER


def test_referee_never_holds():
    p = _people([[10, 10], [12, 10]], [-2, 1])  # referee right on the ball
    assert find_holder(p, np.array([0, 0.0]), np.array([10.0, 10.0]), 3.0)[0] == 2


def test_pixel_fallback_uses_box_height_as_ruler():
    # no homography: 90 px tall player = 1.8 m -> 0.02 m/px; ball 40 px away = 0.8 m
    p = _people([NAN2, NAN2], [0, 1], feet_px=[[500, 500], [900, 500]], box_h=[90, 90])
    holder, dist = find_holder(p, np.array([540.0, 500.0]), NAN2, 1.5)
    assert holder == 1 and abs(dist - 0.8) < 1e-9
    assert find_holder(p, np.array([700.0, 500.0]), NAN2, 1.5)[0] == NO_HOLDER  # 4 m away


def test_last_holder_is_kept_while_ball_in_flight():
    holders = [NO_HOLDER, 5, NO_HOLDER, NO_HOLDER, 9, NO_HOLDER]
    teams = possession_teams(holders, {5: 0, 9: 1})
    assert teams.tolist() == [-1, 0, 0, 0, 1, 1]


def test_holder_without_team_does_not_change_possession():
    assert possession_teams([5, 7, NO_HOLDER], {5: 1, 7: -2}).tolist() == [1, 1, 1]


def test_possession_share_and_running_bar():
    teams = np.array([-1, 0, 0, 0, 1])
    assert possession_share(teams) == {"team_0": 75.0, "team_1": 25.0}
    assert possession_share(np.array([-1, -1])) == {"team_0": 0.0, "team_1": 0.0}
    bar = running_share(teams)
    assert np.isnan(bar[0]).all()
    np.testing.assert_allclose(bar[-1], [75.0, 25.0])


def test_touches_count_spells_not_frames():
    holders = [3, 3, NO_HOLDER, 3, 4, 4, NO_HOLDER, 3]
    # 3 keeps it through the flight (one spell), then 4, then 3 again
    assert count_touches(holders) == {3: 2, 4: 1}
