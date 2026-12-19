"""Recompute team formations in already analyzed matches with the current algorithm.

Reads each job's tracks.json (pitch positions) and stats.json, rewrites teams.*.formation.
Usage: uv run python scripts/refresh_formations.py [data/jobs]
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from galactik_football.core.config import load_config
from galactik_football.core.tactics import formation


def refresh(out: Path, min_visible_s: float) -> dict[str, str | None] | None:
    tracks_p, stats_p = out / "tracks.json", out / "stats.json"
    if not (tracks_p.exists() and stats_p.exists()):
        return None
    tracks = json.loads(tracks_p.read_text(encoding="utf-8"))
    stats = json.loads(stats_p.read_text(encoding="utf-8"))
    pos: dict[int, list[list[float]]] = defaultdict(list)
    for fr in tracks["frames"]:
        for p in fr.get("people", []):
            if p.get("xy_m"):
                pos[p["id"]].append(p["xy_m"])
    length = float(stats["meta"]["pitch"]["length_m"])
    labels: dict[str, str | None] = {}
    for key, team in stats["teams"].items():
        t = int(key.split("_")[1])
        outfield = sorted(
            (
                p
                for p in stats["players"]
                if p["team"] == t
                and p["class"] == "player"
                and p["visible_s"] >= min_visible_s
                and pos.get(p["id"])
            ),
            key=lambda p: -p["visible_s"],
        )[:10]
        side = team.get("attacks_towards")
        if not outfield or side is None:
            continue
        avg = np.array([np.mean(pos[p["id"]], axis=0) for p in outfield])
        f = formation(avg, +1 if side == "right" else -1, length, 7 if length > 60 else 3)
        team["formation"] = f.to_json() if f else None
        labels[key] = f.label if f else None
    stats_p.write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    return labels


if __name__ == "__main__":
    root = Path(sys.argv[1] if len(sys.argv) > 1 else "data/jobs")
    min_s = float(load_config()["tactics"]["min_visible_s"])
    for out in sorted(root.glob("*/output")):
        print(out.parent.name, refresh(out, min_s))
