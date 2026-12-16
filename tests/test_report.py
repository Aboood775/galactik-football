import json
from pathlib import Path

import pytest

from galactik_football.core.config import load_config
from galactik_football.core.report import (
    build_facts,
    generate_report,
    invented_numbers,
    numbers_in,
    template_report,
)

CFG = load_config()["report"]


def _stats() -> dict:
    team = {
        "players_tracked": 52,
        "possession_pct": 77.1,
        "total_distance_m": 1035.7,
        "sprints": 1,
        "touches": 11,
        "passes": {"attempted": 10, "completed": 8, "accuracy_pct": 80.0, "avg_length_m": 14.6},
        "formation": {"label": "1-6-3"},
        "shape_avg": {"width_m": 47.1, "depth_m": 50.7},
        "attacks_towards": "left",
        "shots": 0,
    }
    other = dict(team, possession_pct=22.9, total_distance_m=884.2, sprints=3)
    return {
        "meta": {"duration_analyzed_s": 30.0, "pitch": {"source": "keypoints"}},
        "teams": {"team_0": team, "team_1": other},
        "players": [
            {
                "id": 14,
                "team": 0,
                "visible_s": 25.0,
                "distance_m": 120.4,
                "top_speed_kmh": 24.6,
                "touches": 4,
                "passes_completed": 3,
            },
            {
                "id": 7,
                "team": 1,
                "visible_s": 2.0,
                "distance_m": 999.0,
                "top_speed_kmh": 39.0,
                "touches": 0,
                "passes_completed": 0,
            },
        ],  # fmt: skip
        "space_control_pct": {"team_0": 56.3, "team_1": 43.7},
    }


def test_numbers_in_handles_arabic_digits_and_ignores_list_markers():
    text = "1. الاستحواذ ٧٧٫١% و 8 تمريرات\n2. المسافة 1035.7 متر"
    assert numbers_in(text) == [77.1, 8.0, 1035.7]


def test_facts_drop_track_counts_formation_and_briefly_seen_players():
    facts = build_facts(_stats(), min_visible_s=5)
    flat = json.dumps(facts)
    assert "players_tracked" not in flat and "1-6-3" not in flat
    assert [p["id"] for p in facts["top_distance"]] == [14]  # player 7 seen only 2 s


def test_invented_numbers_detects_made_up_values_and_accepts_rounding():
    facts = build_facts(_stats())
    assert invented_numbers("possession 77% and 1035.7 m", facts) == []
    assert invented_numbers("they ran 1200 m in 9 sprints", facts, {0, 1}) == [9.0, 1200.0]


@pytest.mark.parametrize("lang", ["ar", "en"])
def test_template_report_has_all_sections_and_only_real_numbers(lang):
    facts = build_facts(_stats(), team_names=("A", "B"))
    text = template_report(facts, lang)
    assert text.count("## ") == 6
    assert "|" in text  # key numbers table
    assert invented_numbers(text, facts, {0, 1, 2, 3}) == []


def test_ai_report_retries_then_accepts_a_clean_answer():
    answers = iter(["99% possession and 4 goals.", "77% possession, 8 passes."])
    calls = []

    def fake_chat(messages):
        calls.append(messages)
        return next(answers)

    text, info = generate_report(_stats(), "en", dict(CFG, provider="groq"), chat=fake_chat)
    assert text.startswith("77% possession")
    assert info == {"provider": "groq", "attempts": 2}
    feedback = calls[1][-1]["content"]
    assert "99" in feedback and "goals" in feedback  # told what was invented


def test_ai_report_falls_back_to_template_when_it_keeps_inventing():
    text, info = generate_report(
        _stats(), "en", dict(CFG, provider="groq", max_retries=1), chat=lambda m: "99 goals!"
    )
    assert info["provider"] == "template" and "## Summary" in text


def test_provider_error_falls_back_to_template():
    def boom(messages):
        raise ConnectionError("no internet")

    text, info = generate_report(_stats(), "ar", dict(CFG, provider="groq"), chat=boom)
    assert info["provider"] == "template" and "## ملخص الماتش" in text


def test_missing_api_key_uses_template(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    text, info = generate_report(_stats(), "en", dict(CFG, provider="groq"))
    assert info["provider"] == "template"


def test_cli_report_writes_both_languages(tmp_path: Path):
    from typer.testing import CliRunner

    from cli import app

    (tmp_path / "stats.json").write_text(json.dumps(_stats()), encoding="utf-8")
    result = CliRunner().invoke(app, ["report", str(tmp_path), "--provider", "template"])
    assert result.exit_code == 0, result.output
    assert (tmp_path / "report_ar.md").read_text(encoding="utf-8").startswith("## ملخص الماتش")
    assert (tmp_path / "report_en.md").exists()


def test_forbidden_claims_catch_goals_and_cards_but_not_goalkeeper():
    from galactik_football.core.report import forbidden_claims

    assert forbidden_claims("The goalkeeper kept the ball.") == []
    assert forbidden_claims("They scored two goals; one yellow card.") == [
        "goals",
        "scored",
        "yellow card",
    ]
    assert forbidden_claims("الفريق سجّل هدف") == ["سجّل", "هدف"]
    assert forbidden_claims("الحارس مسك الكورة") == []
