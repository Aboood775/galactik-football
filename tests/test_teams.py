import importlib.util
import sys
from pathlib import Path

import numpy as np

from galactik_football.core.annotate import SLOT_REFEREE, SLOT_UNKNOWN, color_slots
from galactik_football.core.teams import (
    REFEREE,
    UNKNOWN,
    CropSample,
    TeamClassifier,
    assign_goalkeepers,
    assign_teams,
    color_features,
    majority_vote,
)

GREEN = (40, 140, 40)  # BGR grass
RED = (30, 30, 210)
BLUE = (210, 60, 20)
WHITE = (240, 240, 240)

COLOR_CFG = {"method": "color", "min_fit_crops": 2}


def _player(shirt: tuple[int, int, int], noise: int = 0, seed: int = 0) -> np.ndarray:
    """60x30 crop: grass background with a shirt-coloured torso block."""
    rng = np.random.default_rng(seed)
    img = np.full((60, 30, 3), GREEN, dtype=np.int16)
    img[10:35, 8:22] = shirt
    img += rng.integers(-noise, noise + 1, img.shape, dtype=np.int16)
    return np.clip(img, 0, 255).astype(np.uint8)


def test_color_features_ignore_grass():
    f_red = color_features([_player(RED)])[0]
    f_blue = color_features([_player(BLUE)])[0]
    assert np.linalg.norm(f_red - f_blue) > 50


def test_color_classifier_separates_two_kits():
    crops = [_player(RED, 10, s) for s in range(6)] + [_player(BLUE, 10, s) for s in range(6)]
    pred = TeamClassifier(COLOR_CFG).fit(crops).predict(crops)
    assert len(set(pred[:6])) == 1 and len(set(pred[6:])) == 1
    assert pred[0] != pred[6]


def test_majority_vote_and_tie_break():
    assert majority_vote([1, 1, 1, 2, 2], [0, 1, 0, 1, 0]) == {1: 0, 2: 0}
    assert majority_vote([5, 5, 5], [1, 1, 0]) == {5: 1}


def test_goalkeeper_joins_closest_team():
    teams = {0: np.array([[100.0, 500], [200, 520]]), 1: np.array([[1700.0, 500], [1800, 480]])}
    gks = {9: np.array([[1880.0, 500]]), 8: np.array([[40.0, 510]])}
    assert assign_goalkeepers(gks, teams) == {9: 1, 8: 0}


def test_assign_teams_end_to_end_color():
    samples = []
    for tid, kit, x in ((1, RED, 100), (2, RED, 150), (3, BLUE, 900), (4, BLUE, 950)):
        for f in range(3):
            samples.append(CropSample(tid, f, "player", _player(kit, 8, tid * 10 + f), (x, 500)))
    samples.append(CropSample(7, 0, "goalkeeper", _player(WHITE), (980, 500)))
    samples.append(CropSample(8, 0, "referee", _player((0, 220, 220)), (500, 500)))
    teams = assign_teams(samples, fit_until_frame=10, cfg=COLOR_CFG)
    assert teams[1] == teams[2] and teams[3] == teams[4] and teams[1] != teams[3]
    assert teams[7] == teams[3]  # goalkeeper near the blue players
    assert teams[8] == REFEREE


def test_assign_teams_without_players():
    samples = [CropSample(3, 0, "referee", _player(RED), (0, 0))]
    assert assign_teams(samples, 10, COLOR_CFG) == {3: REFEREE}
    assert assign_teams([], 10, COLOR_CFG) == {}


def test_color_slots():
    slots = color_slots(np.array([0, 1, REFEREE, UNKNOWN]))
    assert slots.tolist() == [0, 1, SLOT_REFEREE, SLOT_UNKNOWN]


def _load_eval_script():
    path = Path(__file__).resolve().parents[1] / "scripts" / "eval_teams.py"
    spec = importlib.util.spec_from_file_location("eval_teams", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["eval_teams"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_best_match_accuracy_ignores_cluster_ids():
    mod = _load_eval_script()
    truth = np.array([0, 0, 1, 1])
    assert mod.best_match_accuracy(truth, np.array([1, 1, 0, 0])) == 1.0
    assert mod.best_match_accuracy(truth, np.array([1, 0, 0, 0])) == 0.75
