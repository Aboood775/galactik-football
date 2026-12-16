import numpy as np

from galactik_football.core.ball import kalman_smooth
from galactik_football.core.possession import (
    CONTESTED,
    HELD,
    IN_FLIGHT,
    NO_HOLDER,
    UNKNOWN_STATE,
    FrameCandidate,
    FramePeople,
    frame_candidate,
    smooth_holders,
)

NAN2 = np.array([np.nan, np.nan])
DT = 1 / 25
KCFG = dict(dt=DT, process_noise=50.0, measurement_noise=4.0, gate_sigma=4.0, max_gap=10)
PCFG = {"holder_max_distance_m": 1.5, "contest_margin_m": 0.5, "flight_speed_ms": 12.0}


def _flight(n: int = 50, vx: float = 300.0, vy: float = -100.0) -> np.ndarray:
    t = np.arange(n) * DT
    return np.stack([100 + vx * t, 500 + vy * t], axis=1)


# ---------------------------------------------------------------- Kalman


def test_kalman_reduces_noise_and_estimates_velocity():
    truth = _flight()
    rng = np.random.default_rng(0)
    noisy = truth + rng.normal(0, 2.0, truth.shape)
    pos, vel = kalman_smooth(noisy, **KCFG)
    assert np.abs(pos - truth).mean() < np.abs(noisy - truth).mean()
    np.testing.assert_allclose(np.median(vel, axis=0), [300, -100], atol=15)


def test_kalman_fills_gap_along_the_flight_path():
    truth = _flight()
    z = truth.copy()
    z[20:27] = np.nan  # ball hidden for 7 frames mid-flight
    pos, _ = kalman_smooth(z, **KCFG)
    np.testing.assert_allclose(pos[20:27], truth[20:27], atol=1.0)


def test_kalman_rejects_outlier_and_keeps_edges_and_long_gaps_nan():
    truth = _flight(60)
    z = truth.copy()
    z[10] += [400, 300]  # false detection far away
    z[:3] = np.nan
    z[30:50] = np.nan  # 20-frame gap > max_gap 10
    pos, _ = kalman_smooth(z, **KCFG)
    np.testing.assert_allclose(pos[10], truth[10], atol=2.0)
    assert np.isnan(pos[:3]).all()
    assert np.isnan(pos[30:50]).all()
    assert not np.isnan(pos[25]).any() and not np.isnan(pos[55]).any()


def test_kalman_empty():
    pos, vel = kalman_smooth(np.full((5, 2), np.nan), **KCFG)
    assert np.isnan(pos).all() and np.isnan(vel).all()


# ---------------------------------------------------------------- frame candidate


def _people(feet_m, teams) -> FramePeople:
    n = len(teams)
    return FramePeople(
        ids=np.arange(1, n + 1),
        teams=np.array(teams),
        feet_px=np.zeros((n, 2)),
        box_h_px=np.full(n, 90.0),
        feet_m=np.array(feet_m, float),
    )


def test_candidate_states():
    ball_px = np.array([0.0, 0.0])
    p = _people([[10, 10], [14, 10]], [0, 1])
    c = frame_candidate(p, ball_px, np.array([10.5, 10.0]), 2.0, PCFG)
    assert (c.state, c.player, c.team) == (HELD, 1, 0)
    # fast ball next to a player = pass going by, not possession
    assert frame_candidate(p, ball_px, np.array([10.5, 10.0]), 20.0, PCFG).state == IN_FLIGHT
    # nobody close
    assert frame_candidate(p, ball_px, np.array([12.0, 15.0]), 2.0, PCFG).state == IN_FLIGHT
    # two opponents almost equally close
    duel = _people([[10, 10], [11.2, 10]], [0, 1])
    assert frame_candidate(duel, ball_px, np.array([10.6, 10.0]), 2.0, PCFG).state == CONTESTED
    # teammates close together is not a duel
    mates = _people([[10, 10], [11.2, 10]], [0, 0])
    assert frame_candidate(mates, ball_px, np.array([10.4, 10.0]), 2.0, PCFG).state == HELD
    assert frame_candidate(p, NAN2, NAN2, np.nan, PCFG).state == UNKNOWN_STATE


# ---------------------------------------------------------------- temporal smoothing


def _held(player: int) -> FrameCandidate:
    return FrameCandidate(HELD, player, 0)


FLY = FrameCandidate(IN_FLIGHT)


def test_flicker_shorter_than_min_persist_is_ignored():
    cands = [_held(3)] * 6 + [_held(9)] * 2 + [_held(3)] * 6
    out = smooth_holders(cands, min_persist=4)
    assert [h for h, _ in out] == [3] * 6 + [NO_HOLDER] * 2 + [3] * 6
    assert out[6][1] == IN_FLIGHT


def test_confirmed_spell_is_backfilled_from_its_first_frame():
    cands = [FLY] * 3 + [_held(5)] * 5
    out = smooth_holders(cands, min_persist=5)
    assert [h for h, _ in out] == [NO_HOLDER] * 3 + [5] * 5


def test_short_missed_detection_is_bridged_for_the_same_player():
    cands = [_held(7)] * 4 + [FrameCandidate(UNKNOWN_STATE)] * 2 + [_held(7)] * 4
    out = smooth_holders(cands, min_persist=5, gap_tolerance=2)
    assert all(h == 7 for h, _ in out)
    out_no_tol = smooth_holders(cands, min_persist=5, gap_tolerance=0)
    assert all(h == NO_HOLDER for h, _ in out_no_tol)  # two 4-frame spells, both too short


def _load_label_script():
    import importlib.util
    import sys
    from pathlib import Path

    path = Path(__file__).resolve().parents[1] / "scripts" / "label_possession.py"
    spec = importlib.util.spec_from_file_location("label_possession", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["label_possession"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_possession_score_uses_best_mapping_and_nearest_frame():
    mod = _load_label_script()
    labels = {0: "a", 10: "a", 20: "b", 30: "n", 40: "b"}
    pred = {0: 1, 2: 1, 10: 1, 20: 0, 42: -1}  # team ids swapped vs a/b, frame 40 -> 42 undecided
    res = mod.score_predictions(labels, pred)
    assert res["labeled"] == 4
    assert res["accuracy"] == 0.75
    assert res["decided"] == 0.75


def test_ruler_mode_ignores_bad_pitch_coordinates():
    from galactik_football.core.possession import find_holder

    # pitch coords say 20 m away (bad homography), pixels say 0.8 m (90 px player, 40 px gap)
    p = FramePeople(
        ids=np.array([4]),
        teams=np.array([1]),
        feet_px=np.array([[500.0, 500.0]]),
        box_h_px=np.array([90.0]),
        feet_m=np.array([[30.0, 30.0]]),
    )
    ball_px, ball_m = np.array([540.0, 500.0]), np.array([50.0, 30.0])
    assert find_holder(p, ball_px, ball_m, 2.0, use_pitch=True)[0] == NO_HOLDER
    assert find_holder(p, ball_px, ball_m, 2.0, use_pitch=False)[0] == 4


def test_ball_speed_ruler():
    from galactik_football.core.possession import ball_speed_ruler

    ball = np.array([[0.0, 0], [10, 0], [20, 0], [np.nan, np.nan]])
    heights = [np.array([90.0])] * 4  # 0.02 m/px
    v = ball_speed_ruler(ball, heights, fps=25)
    np.testing.assert_allclose(v[1], 10 * 0.02 * 25)  # 10 px/frame = 5 m/s
    assert np.isnan(v[3])


def test_kalman_restarts_after_consistent_rejections():
    # ball rolls slowly, then a long kick moves it far away and it keeps rolling there
    a = _flight(20, vx=50.0, vy=0.0)
    b = _flight(25, vx=60.0, vy=10.0) + [600.0, -200.0]
    z = np.vstack([a, b])
    pos, _ = kalman_smooth(z, **KCFG, reinit_after=3, reinit_max_step=40.0)
    np.testing.assert_allclose(pos[25:], z[25:], atol=2.0)  # follows the ball after the kick
    np.testing.assert_allclose(pos[:18], z[:18], atol=2.0)  # no blending back before the kick
    assert (~np.isnan(pos).any(axis=1)).mean() > 0.9


def test_single_outliers_still_rejected_with_restart_enabled():
    truth = _flight(40)
    z = truth.copy()
    z[[10, 20, 30]] += [[400, 300], [-350, 200], [300, -250]]  # scattered, not consistent
    pos, _ = kalman_smooth(z, **KCFG, reinit_after=3, reinit_max_step=40.0)
    np.testing.assert_allclose(pos[[10, 20, 30]], truth[[10, 20, 30]], atol=3.0)
