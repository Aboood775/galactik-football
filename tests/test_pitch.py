import json
from pathlib import Path

import numpy as np
import pytest

from galactik_football.core.annotate import RadarRenderer
from galactik_football.core.config import load_config
from galactik_football.core.pitch import (
    HomographySmoother,
    PitchMapper,
    PitchSpec,
    apply_homography,
    homography_from_points,
    pitch_vertices,
    to_pitch,
)

CFG = load_config()
FULL = PitchSpec.from_config(CFG["pitch"])
SMALL = PitchSpec.from_config(load_config(overrides={"pitch": {"preset": "five_a_side"}})["pitch"])

# a plausible broadcast-like camera: pitch meters -> image pixels
H_TRUE = np.array([[14.0, -3.0, 200.0], [0.5, 6.0, 300.0], [0.0004, -0.004, 1.0]])


def test_vertices_layout():
    v = pitch_vertices(FULL)
    assert v.shape == (32, 2)
    np.testing.assert_allclose(v[0], [0, 0])
    np.testing.assert_allclose(v[29], [105, 68])
    np.testing.assert_allclose(v[13], [52.5, 0])  # halfway line, top touchline
    # left/right symmetry: vertex 1-6 mirror 25-30
    np.testing.assert_allclose(105 - v[0:6, 0], v[24:30, 0])
    np.testing.assert_allclose(v[0:6, 1], v[24:30, 1])
    assert (v[:, 0] >= 0).all() and (v[:, 0] <= 105).all()
    assert (v[:, 1] >= 0).all() and (v[:, 1] <= 68).all()


def test_five_a_side_has_no_vertices():
    assert not SMALL.has_markings
    with pytest.raises(ValueError):
        pitch_vertices(SMALL)


def test_homography_recovers_known_mapping():
    pitch_pts = pitch_vertices(FULL)
    image_pts = apply_homography(H_TRUE, pitch_pts)
    H = homography_from_points(image_pts, pitch_pts)  # image -> pitch
    assert H is not None
    np.testing.assert_allclose(apply_homography(H, image_pts), pitch_pts, atol=1e-6)
    np.testing.assert_allclose(H, np.linalg.inv(H_TRUE) / np.linalg.inv(H_TRUE)[2, 2], rtol=1e-6)


def test_homography_with_outlier_uses_ransac():
    pitch_pts = pitch_vertices(FULL)[:12]
    image_pts = apply_homography(H_TRUE, pitch_pts)
    image_pts[3] += [400, -250]  # one badly detected landmark
    H = homography_from_points(image_pts, pitch_pts, ransac_reproj=5)
    good = np.delete(np.arange(12), 3)
    np.testing.assert_allclose(apply_homography(H, image_pts[good]), pitch_pts[good], atol=1e-3)


def test_homography_needs_four_points():
    assert homography_from_points(np.zeros((3, 2)), np.zeros((3, 2))) is None
    assert apply_homography(np.eye(3), np.empty((0, 2))).shape == (0, 2)


def test_smoother_reuses_then_expires_and_averages():
    s = HomographySmoother(alpha=0.5, max_reuse=2)
    assert s.update(None) is None
    H1 = np.eye(3)
    np.testing.assert_allclose(s.update(H1), H1)
    np.testing.assert_allclose(s.update(None), H1)  # reuse 1
    np.testing.assert_allclose(s.update(None), H1)  # reuse 2
    assert s.update(None) is None  # too old
    s.update(H1)
    H2 = np.diag([3.0, 3.0, 1.0])
    np.testing.assert_allclose(s.update(H2), np.diag([2.0, 2.0, 1.0]))  # 0.5*1 + 0.5*3


def test_to_pitch_drops_far_off_points_and_missing_h():
    H = np.eye(3)  # pixels == meters for the test
    pts = np.array([[10, 10], [200, 10], [np.nan, np.nan], [-3, 70]])
    out = to_pitch(H, pts, FULL, margin=5)
    np.testing.assert_allclose(out[0], [10, 10])
    assert np.isnan(out[1]).all() and np.isnan(out[2]).all()
    np.testing.assert_allclose(out[3], [-3, 70])  # within the 5 m margin
    assert np.isnan(to_pitch(None, pts, FULL, 5)).all()


def test_mapper_with_calibration_file(tmp_path: Path):
    corners_m = [[0, 0], [40, 0], [40, 20], [0, 20]]
    corners_px = [[100, 600], [1800, 620], [1500, 250], [400, 240]]
    calib = tmp_path / "calib.json"
    calib.write_text(json.dumps({"image_points": corners_px, "pitch_points": corners_m}))
    cfg = load_config(overrides={"pitch": {"preset": "five_a_side", "calibration": str(calib)}})[
        "pitch"
    ]
    mapper = PitchMapper(cfg)
    assert mapper.source == "calibration" and mapper.enabled
    H = mapper.frame_homography(np.zeros((10, 10, 3), np.uint8))
    np.testing.assert_allclose(apply_homography(H, np.array(corners_px)), corners_m, atol=1e-6)


def test_mapper_without_sources_is_disabled(tmp_path: Path):
    cfg = load_config(
        overrides={"pitch": {"keypoints": {"weights": str(tmp_path / "missing.pt")}}}
    )["pitch"]
    mapper = PitchMapper(cfg)
    assert not mapper.enabled and mapper.frame_homography(np.zeros((4, 4, 3), np.uint8)) is None


def test_radar_draws_players_in_team_colours():
    radar = RadarRenderer(FULL, CFG["radar"], CFG["annotate"]["team_colors"])
    w, h = radar.size
    img = radar.draw(
        np.array([[52.5, 34.0], [np.nan, np.nan]]), np.array([0, 1]), np.array([10.0, 10.0])
    )
    assert img.shape == (h, w, 3)
    x, y = radar.px([52.5, 34.0])
    team0 = CFG["annotate"]["team_colors"]["team_0"].lstrip("#")
    expected_bgr = [int(team0[4:6], 16), int(team0[2:4], 16), int(team0[0:2], 16)]
    assert img[y, x].tolist() == expected_bgr


def test_calibration_corners():
    import importlib.util
    import sys

    path = Path(__file__).resolve().parents[1] / "scripts" / "calibrate_pitch.py"
    spec = importlib.util.spec_from_file_location("calibrate_pitch", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["calibrate_pitch"] = mod
    spec.loader.exec_module(mod)
    np.testing.assert_allclose(mod.pitch_corners(SMALL), [[0, 0], [40, 0], [40, 20], [0, 20]])
