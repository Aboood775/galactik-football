"""Drawing for annotated.mp4: ellipses + IDs under people, triangle on the ball."""

from __future__ import annotations

from typing import Any

import numpy as np
import supervision as sv


def _palette(hex_colors: list[str]) -> sv.ColorPalette:
    return sv.ColorPalette.from_hex(hex_colors)


class FrameAnnotator:
    def __init__(self, classes: list[str], cfg: dict[str, Any]) -> None:
        self.classes = classes
        colors = cfg["class_colors"]
        # palette indexed by our class id
        palette = _palette([colors[name] for name in classes])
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
        self, frame: np.ndarray, people: sv.Detections, ball_xy: np.ndarray | None
    ) -> np.ndarray:
        scene = frame.copy()
        if len(people):
            scene = self.ellipse.annotate(scene, people)
            labels = [str(t) for t in people.tracker_id] if people.tracker_id is not None else None
            scene = self.label.annotate(scene, people, labels=labels)
        if ball_xy is not None and not np.isnan(ball_xy).any():
            x, y = ball_xy
            ball = sv.Detections(
                xyxy=np.array([[x - 5, y - 5, x + 5, y + 5]], dtype=float),
                class_id=np.array([0]),
            )
            scene = self.triangle.annotate(scene, ball)
        return scene
