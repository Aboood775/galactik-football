import numpy as np

from galactik_football.core.pipeline import _ball_trail
from galactik_football.core.possession import HELD, IN_FLIGHT

ACFG = {"trail_max_seconds": 1.6, "trail_fade_seconds": 0.4}
FPS = 10.0


def _setup(n_held=3, n_fly=6, n_after=6, step_m=2.0):
    states = [HELD] * n_held + [IN_FLIGHT] * n_fly + [HELD] * n_after
    n = len(states)
    ball_m = [np.array([10.0 + step_m * max(0, i - n_held + 1), 30.0]) for i in range(n)]
    for i in range(n_held + n_fly, n):  # ball stops at the receiver
        ball_m[i] = ball_m[n_held + n_fly - 1].copy()
    ball_px = np.array([b * 10 for b in ball_m])
    H = [np.diag([0.1, 0.1, 1.0])] * n  # px -> m (meters = px / 10)
    return states, ball_m, ball_px, H


def test_trail_follows_flight_from_passer_and_projects_with_homography():
    states, ball_m, ball_px, H = _setup()
    px, m, alpha, start = _ball_trail(6, states, ball_m, ball_px, H, FPS, ACFG)
    assert alpha == 1.0 and start == 2
    np.testing.assert_allclose(m[0], ball_m[2])  # anchored at the passer's last touch
    np.testing.assert_allclose(m[-1], ball_m[6])
    np.testing.assert_allclose(px, np.array(m) * 10, atol=1e-6)


def test_trail_fades_after_reception_then_disappears():
    states, ball_m, ball_px, H = _setup()
    _, _, a1, _ = _ball_trail(10, states, ball_m, ball_px, H, FPS, ACFG)  # 2 frames after
    assert 0 < a1 < 1
    px, _, a2, _ = _ball_trail(14, states, ball_m, ball_px, H, FPS, ACFG)  # past the fade window
    assert px is None and a2 == 0.0


def test_no_trail_for_a_ball_wobbling_at_someones_feet():
    states, ball_m, ball_px, H = _setup(step_m=0.2)
    px, _, _, _ = _ball_trail(6, states, ball_m, ball_px, [None] * len(states), FPS, ACFG)
    assert px is None


def test_passer_team_and_smoothing():
    from galactik_football.core.annotate import smooth_path
    from galactik_football.core.pipeline import _passer_team

    assert _passer_team(3, [7, 7, 7, -1, -1], {7: 1}) == 1
    assert _passer_team(3, [-1, -1, -1, -1], {}) is None
    zig = np.array([[0, 0], [10, 10], [20, 0], [30, 10]], float)
    s = smooth_path(zig)
    np.testing.assert_allclose(s[0], zig[0])
    np.testing.assert_allclose(s[-1], zig[-1])
    assert np.ptp(s[1:-1, 1]) < np.ptp(zig[:, 1])  # corners are cut


def test_draw_trail_changes_only_near_the_path():
    import numpy as np

    from galactik_football.core.annotate import draw_trail

    img = np.zeros((300, 300, 3), np.uint8)
    draw_trail(
        img, np.array([[50.0, 150], [150, 150], [250, 150]]), (255, 255, 255), 1.0, 7, (0, 200, 255)
    )
    assert img[150, 200].max() > 200  # on the path
    assert img[10, 10].max() == 0  # far away untouched
