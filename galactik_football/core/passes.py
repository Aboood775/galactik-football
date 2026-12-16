"""Pass detection from holder changes + passing network per team.

A pass is read from the robust holder sequence (possession.smooth_holders):
  holder spell of A ends -> next confirmed holder spell starts with B, within `max_gap_s`.
  - same team, A != B  -> completed pass A -> B
  - other team         -> pass lost (intercepted / tackled / misplaced)
Spells of the same player separated by a gap (he lost and regained it) are not passes.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass

import numpy as np

NO_HOLDER = -1


@dataclass
class Pass:
    passer: int
    receiver: int
    team: int  # passer's team
    start_frame: int  # processed-frame index where the passer's spell ended
    end_frame: int  # processed-frame index where the receiver's spell started
    completed: bool
    length_m: float | None = None

    def to_json(self, frame_ids: list[int] | None = None) -> dict:
        d = asdict(self)
        if frame_ids is not None:
            d["start_frame"] = frame_ids[self.start_frame]
            d["end_frame"] = frame_ids[self.end_frame]
        if d["length_m"] is not None:
            d["length_m"] = round(float(d["length_m"]), 1)
        return d


def spells(holders: list[int]) -> list[tuple[int, int, int]]:
    """(player, first_frame, last_frame) for each run of the same confirmed holder."""
    out: list[tuple[int, int, int]] = []
    start, cur = 0, NO_HOLDER
    for i, h in enumerate([*holders, NO_HOLDER]):
        if h != cur:
            if cur != NO_HOLDER:
                out.append((cur, start, i - 1))
            cur, start = h, i
    return out


def detect_passes(
    holders: list[int],
    team_of_track: dict[int, int],
    fps: float,
    max_gap_s: float,
    positions_m: dict[int, np.ndarray] | None = None,
) -> list[Pass]:
    """Passes between consecutive holder spells (see module doc)."""
    sp = spells(holders)
    passes: list[Pass] = []
    max_gap = max_gap_s * fps
    for (a, _, a_end), (b, b_start, _) in zip(sp[:-1], sp[1:], strict=True):
        if a == b or b_start - a_end > max_gap:
            continue
        ta, tb = team_of_track.get(a, -1), team_of_track.get(b, -1)
        if ta < 0 or tb < 0:
            continue
        length = None
        if positions_m is not None and a in positions_m and b in positions_m:
            pa, pb = positions_m[a][a_end], positions_m[b][b_start]
            if not (np.isnan(pa).any() or np.isnan(pb).any()):
                length = float(np.linalg.norm(pb - pa))
        passes.append(Pass(a, b, ta, a_end, b_start, completed=(ta == tb), length_m=length))
    return passes


def pass_stats(passes: list[Pass]) -> dict[str, dict]:
    """Per team and per player counts."""
    teams: dict[str, dict] = {}
    for team in (0, 1):
        mine = [p for p in passes if p.team == team]
        done = [p for p in mine if p.completed]
        lengths = [p.length_m for p in done if p.length_m is not None]
        teams[f"team_{team}"] = {
            "attempted": len(mine),
            "completed": len(done),
            "accuracy_pct": round(100 * len(done) / len(mine), 1) if mine else None,
            "avg_length_m": round(float(np.mean(lengths)), 1) if lengths else None,
        }
    made = Counter(p.passer for p in passes if p.completed)
    tried = Counter(p.passer for p in passes)
    received = Counter(p.receiver for p in passes if p.completed)
    players = {
        pid: {
            "passes_attempted": tried.get(pid, 0),
            "passes_completed": made.get(pid, 0),
            "passes_received": received.get(pid, 0),
        }
        for pid in set(tried) | set(received)
    }
    return {"teams": teams, "players": players}


def passing_network(passes: list[Pass], team: int) -> dict[tuple[int, int], int]:
    """Completed pass counts per (passer, receiver) pair for one team."""
    return dict(Counter((p.passer, p.receiver) for p in passes if p.completed and p.team == team))
