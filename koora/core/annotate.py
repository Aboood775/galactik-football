"""Drawing for annotated.mp4: ellipses + IDs under people in team colours, triangle on the ball."""

from __future__ import annotations

from typing import Any

import numpy as np
import supervision as sv

from koora.core.teams import REFEREE, UNKNOWN

# palette slots
TEAM_0, TEAM_1, SLOT_REFEREE, SLOT_UNKNOWN = 0, 1, 2, 3


def color_slots(teams: np.ndarray) -> np.ndarray:
    """Map team values (0, 1, REFEREE, UNKNOWN) to palette slots."""
    slots = np.full(len(teams), SLOT_UNKNOWN, dtype=int)
    slots[teams == 0] = TEAM_0
    slots[teams == 1] = TEAM_1
    slots[teams == REFEREE] = SLOT_REFEREE
    slots[teams == UNKNOWN] = SLOT_UNKNOWN
    return slots


class FrameAnnotator:
    def __init__(self, cfg: dict[str, Any]) -> None:
        tc = cfg["team_colors"]
        palette = sv.ColorPalette.from_hex(
            [tc["team_0"], tc["team_1"], tc["referee"], tc["unknown"]]
        )
        self.ellipse = sv.EllipseAnnotator(color=palette, thickness=cfg["ellipse_thickness"])
        self.label = sv.LabelAnnotator(
            color=palette,
            text_color=sv.Color.from_hex(cfg["label_text_color"]),
            text_scale=cfg["label_text_scale"],
            text_padding=4,
            text_position=sv.Position.BOTTOM_CENTER,
        )
        self.triangle = sv.TriangleAnnotator(
            color=sv.Color.from_hex(cfg["ball_color"]),
            base=cfg["ball_triangle_size"],
            height=cfg["ball_triangle_size"],
            outline_thickness=1,
        )

    def draw(
        self,
        frame: np.ndarray,
        people: sv.Detections,
        teams: np.ndarray,
        ball_xy: np.ndarray | None,
    ) -> np.ndarray:
        scene = frame.copy()
        if len(people):
            slots = color_slots(teams)
            scene = self.ellipse.annotate(scene, people, custom_color_lookup=slots)
            labels = [str(t) for t in people.tracker_id] if people.tracker_id is not None else None
            scene = self.label.annotate(scene, people, labels=labels, custom_color_lookup=slots)
        if ball_xy is not None and not np.isnan(ball_xy).any():
            x, y = ball_xy
            ball = sv.Detections(
                xyxy=np.array([[x - 5, y - 5, x + 5, y + 5]], dtype=float),
                class_id=np.array([0]),
            )
            scene = self.triangle.annotate(scene, ball)
        return scene
