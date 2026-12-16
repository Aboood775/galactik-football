"""Drawing for annotated.mp4: ellipses + IDs under people in team colours, triangle on the ball."""

from __future__ import annotations

from typing import Any

import cv2
import numpy as np
import supervision as sv

from koora.core.pitch import PitchSpec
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


# ----------------------------------------------------------------------------- tactical radar


def _bgr(hex_color: str) -> tuple[int, int, int]:
    c = sv.Color.from_hex(hex_color)
    return (c.b, c.g, c.r)


class RadarRenderer:
    """Top-down 2D pitch (tactical.mp4) with players in team colours and the ball."""

    def __init__(self, spec: PitchSpec, cfg: dict[str, Any], team_colors: dict[str, str]) -> None:
        self.spec = spec
        self.scale = float(cfg["scale_px_per_m"])
        self.pad = int(cfg["padding_px"])
        self.cfg = cfg
        self.slot_colors = [
            _bgr(team_colors["team_0"]),
            _bgr(team_colors["team_1"]),
            _bgr(team_colors["referee"]),
            _bgr(team_colors["unknown"]),
        ]
        self.size = (
            int(spec.length * self.scale) + 2 * self.pad,
            int(spec.width * self.scale) + 2 * self.pad,
        )
        self.base = self._draw_pitch()

    def px(self, xy_m: np.ndarray) -> np.ndarray:
        return (np.asarray(xy_m, float) * self.scale + self.pad).astype(int)

    def _draw_pitch(self) -> np.ndarray:
        s, cfg = self.spec, self.cfg
        w, h = self.size
        img = np.zeros((h, w, 3), np.uint8)
        img[:] = _bgr(cfg["grass_color"])
        line, t = _bgr(cfg["line_color"]), 2

        def rect(x0: float, y0: float, x1: float, y1: float) -> None:
            cv2.rectangle(img, tuple(self.px([x0, y0])), tuple(self.px([x1, y1])), line, t)

        rect(0, 0, s.length, s.width)
        cv2.line(
            img, tuple(self.px([s.length / 2, 0])), tuple(self.px([s.length / 2, s.width])), line, t
        )
        r = s.centre_circle_radius or min(s.length, s.width) * 0.1
        cv2.circle(img, tuple(self.px([s.length / 2, s.width / 2])), int(r * self.scale), line, t)
        cv2.circle(img, tuple(self.px([s.length / 2, s.width / 2])), 3, line, -1)
        if s.has_markings:
            pbl, pbw = s.penalty_box_length, s.penalty_box_width
            gbl, gbw = s.goal_box_length, s.goal_box_width
            for x0, x1 in ((0, pbl), (s.length - pbl, s.length)):
                rect(x0, (s.width - pbw) / 2, x1, (s.width + pbw) / 2)
            for x0, x1 in ((0, gbl), (s.length - gbl, s.length)):
                rect(x0, (s.width - gbw) / 2, x1, (s.width + gbw) / 2)
            for x in (s.penalty_spot_distance, s.length - s.penalty_spot_distance):
                cv2.circle(img, tuple(self.px([x, s.width / 2])), 3, line, -1)
        return img

    def draw(
        self,
        people_m: np.ndarray,
        teams: np.ndarray,
        ball_m: np.ndarray | None,
        labels: list[str] | None = None,
    ) -> np.ndarray:
        img = self.base.copy()
        slots = color_slots(teams) if len(teams) else np.empty(0, int)
        radius = int(self.cfg["player_radius_px"])
        for i, xy in enumerate(np.asarray(people_m, float).reshape(-1, 2)):
            if np.isnan(xy).any():
                continue
            p = tuple(self.px(xy))
            cv2.circle(img, p, radius, self.slot_colors[slots[i]], -1)
            cv2.circle(img, p, radius, (0, 0, 0), 1)
            if labels:
                cv2.putText(img, labels[i], (p[0] - radius, p[1] + 4), 0, 0.4, (0, 0, 0), 1)
        if ball_m is not None and not np.isnan(ball_m).any():
            p = tuple(self.px(ball_m))
            cv2.circle(img, p, radius // 2 + 2, _bgr(self.cfg["ball_color"]), -1)
            cv2.circle(img, p, radius // 2 + 2, (0, 0, 0), 1)
        return img
