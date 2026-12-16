from pathlib import Path

import pytest

from galactik_football.core.config import deep_merge, load_config, pitch_dimensions


def test_deep_merge_nested_and_does_not_mutate():
    base = {"a": {"b": 1, "c": 2}, "d": 3}
    merged = deep_merge(base, {"a": {"c": 20}, "e": 5})
    assert merged == {"a": {"b": 1, "c": 20}, "d": 3, "e": 5}
    assert base == {"a": {"b": 1, "c": 2}, "d": 3}


def test_default_config_has_core_sections():
    cfg = load_config()
    for section in ("pitch", "video", "detection", "tracking", "teams", "possession", "metrics"):
        assert section in cfg


def test_pitch_presets():
    assert pitch_dimensions(load_config()) == (105.0, 68.0)
    small = load_config(overrides={"pitch": {"preset": "five_a_side"}})
    assert pitch_dimensions(small) == (40.0, 20.0)


def test_user_config_file_overrides_default(tmp_path: Path):
    user = tmp_path / "match.yaml"
    user.write_text("metrics:\n  sprint_speed_kmh: 20.0\n", encoding="utf-8")
    cfg = load_config(user)
    assert cfg["metrics"]["sprint_speed_kmh"] == 20.0
    assert cfg["metrics"]["max_speed_kmh"] == 40.0


def test_unknown_pitch_preset_raises():
    with pytest.raises(KeyError):
        pitch_dimensions(load_config(overrides={"pitch": {"preset": "mini"}}))
