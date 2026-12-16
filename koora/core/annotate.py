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
        self.holder_color = _bgr(cfg["holder_color"])
        self.trail_color = _bgr(cfg["trail_color"])
        self.trail_width = int(cfg["trail_width"])
        self.team_bgr = [_bgr(tc["team_0"]), _bgr(tc["team_1"])]

    def draw(
        self,
        frame: np.ndarray,
        people: sv.Detections,
        teams: np.ndarray,
        ball_xy: np.ndarray | None,
        labels: list[str] | None = None,
        holder_id: int | None = None,
        possession: np.ndarray | None = None,
        trail: np.ndarray | None = None,
        trail_alpha: float = 1.0,
    ) -> np.ndarray:
        """Ellipses + labels, ball triangle, holder marker, live possession bar (team 0/1 %),
        and the ball's trail while a pass travels."""
        scene = frame.copy()
        if trail is not None and len(trail) >= 2:
            draw_trail(scene, trail, self.trail_color, trail_alpha, self.trail_width)
        if len(people):
            slots = color_slots(teams)
            scene = self.ellipse.annotate(scene, people, custom_color_lookup=slots)
            if labels is None and people.tracker_id is not None:
                labels = [str(t) for t in people.tracker_id]
            scene = self.label.annotate(scene, people, labels=labels, custom_color_lookup=slots)
            if holder_id is not None and people.tracker_id is not None:
                for i, t in enumerate(people.tracker_id):
                    if int(t) == holder_id:
                        self._holder_marker(scene, people.xyxy[i])
        if ball_xy is not None and not np.isnan(ball_xy).any():
            x, y = ball_xy
            ball = sv.Detections(
                xyxy=np.array([[x - 5, y - 5, x + 5, y + 5]], dtype=float),
                class_id=np.array([0]),
            )
            scene = self.triangle.annotate(scene, ball)
        if possession is not None and not np.isnan(possession).any():
            self._possession_bar(scene, possession)
        return scene

    def _holder_marker(self, scene: np.ndarray, xyxy: np.ndarray) -> None:
        """Downward triangle above the ball holder's head."""
        x = int((xyxy[0] + xyxy[2]) / 2)
        y = int(xyxy[1]) - 6
        pts = np.array([[x - 9, y - 14], [x + 9, y - 14], [x, y]], np.int32)
        cv2.fillPoly(scene, [pts], self.holder_color)
        cv2.polylines(scene, [pts], True, (0, 0, 0), 1)

    def _possession_bar(self, scene: np.ndarray, share: np.ndarray) -> None:
        """Bar at the bottom: team 0 share on the left, team 1 on the right."""
        h, w = scene.shape[:2]
        bw, bh = int(w * 0.36), 26
        x0, y0 = (w - bw) // 2, h - bh - 24
        split = x0 + int(bw * share[0] / 100)
        overlay = scene.copy()
        cv2.rectangle(overlay, (x0 - 4, y0 - 22), (x0 + bw + 4, y0 + bh + 4), (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.45, scene, 0.55, 0, scene)
        cv2.rectangle(scene, (x0, y0), (split, y0 + bh), self.team_bgr[0], -1)
        cv2.rectangle(scene, (split, y0), (x0 + bw, y0 + bh), self.team_bgr[1], -1)
        cv2.putText(scene, "POSSESSION", (x0 + bw // 2 - 52, y0 - 6), 0, 0.5, (255, 255, 255), 1)
        for text, x in ((f"{share[0]:.0f}%", x0 + 8), (f"{share[1]:.0f}%", x0 + bw - 52)):
            cv2.putText(scene, text, (x, y0 + bh - 7), 0, 0.6, (0, 0, 0), 2)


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

    def _voronoi(self, img: np.ndarray, grid: np.ndarray) -> None:
        """Tint each pitch cell with the colour of the team that controls it."""
        s = self.spec
        x0, y0 = self.px([0, 0])
        x1, y1 = self.px([s.length, s.width])
        colors = np.array(self.slot_colors[:2], np.uint8)
        tint = np.zeros((*grid.shape, 3), np.uint8)
        owned = grid >= 0
        tint[owned] = colors[grid[owned]]
        tint = cv2.resize(tint, (x1 - x0, y1 - y0), interpolation=cv2.INTER_NEAREST)
        mask = cv2.resize(
            owned.astype(np.uint8), (x1 - x0, y1 - y0), interpolation=cv2.INTER_NEAREST
        )
        roi = img[y0:y1, x0:x1]
        blended = cv2.addWeighted(roi, 0.65, tint, 0.35, 0)
        roi[mask > 0] = blended[mask > 0]
        lines = cv2.inRange(self.base[y0:y1, x0:x1], (250, 250, 250), (255, 255, 255)) > 0
        roi[lines] = self.base[y0:y1, x0:x1][lines]

    def draw(
        self,
        people_m: np.ndarray,
        teams: np.ndarray,
        ball_m: np.ndarray | None,
        labels: list[str] | None = None,
        voronoi: np.ndarray | None = None,
        arrow: tuple[np.ndarray, np.ndarray] | None = None,
        trail_m: np.ndarray | None = None,
        trail_alpha: float = 1.0,
    ) -> np.ndarray:
        """Players + ball; optional space-control overlay, best-pass arrow and ball trail (m)."""
        img = self.base.copy()
        if voronoi is not None:
            self._voronoi(img, voronoi)
        if trail_m is not None and len(trail_m) >= 2:
            pts = np.asarray(trail_m, float).reshape(-1, 2)
            px = np.array([self.px(p) if not np.isnan(p).any() else (np.nan, np.nan) for p in pts])
            draw_trail(img, px, _bgr(self.cfg["ball_color"]), trail_alpha, 4)
        if arrow is not None and not (np.isnan(arrow[0]).any() or np.isnan(arrow[1]).any()):
            cv2.arrowedLine(
                img,
                tuple(self.px(arrow[0])),
                tuple(self.px(arrow[1])),
                (255, 255, 255),
                3,
                tipLength=0.12,
            )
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


def render_heatmap(radar: RadarRenderer, hm: np.ndarray, title: str) -> np.ndarray:
    """Heatmap (rows = width, cols = length, values 0..1) drawn over the radar pitch."""
    img = radar.base.copy()
    s = radar.spec
    x0, y0 = radar.px([0, 0])
    x1, y1 = radar.px([s.length, s.width])
    if hm.max() > 0:
        resized = cv2.resize(
            hm.astype(np.float32), (x1 - x0, y1 - y0), interpolation=cv2.INTER_CUBIC
        )
        resized = np.clip(resized, 0, 1)
        colored = cv2.applyColorMap((resized * 255).astype(np.uint8), cv2.COLORMAP_JET)
        alpha = (np.clip(resized * 1.5, 0, 0.85))[..., None]
        roi = img[y0:y1, x0:x1].astype(np.float32)
        img[y0:y1, x0:x1] = (roi * (1 - alpha) + colored.astype(np.float32) * alpha).astype(
            np.uint8
        )
        # redraw the white lines on top so the pitch stays readable
        lines = cv2.inRange(radar.base, (250, 250, 250), (255, 255, 255)) > 0
        img[lines] = radar.base[lines]
    cv2.putText(img, title, (radar.pad, radar.pad - 12), 0, 0.7, (255, 255, 255), 2)
    return img


def render_network(
    radar: RadarRenderer,
    avg_xy: dict[int, np.ndarray],
    edges: dict[tuple[int, int], int],
    team_color: str,
    title: str,
) -> np.ndarray:
    """Passing network: nodes at average positions, edge width = completed passes."""
    img = radar.base.copy()
    color = _bgr(team_color)
    top = max(edges.values()) if edges else 1
    for (a, b), count in edges.items():
        if a in avg_xy and b in avg_xy:
            thickness = 1 + int(6 * count / top)
            cv2.line(
                img,
                tuple(radar.px(avg_xy[a])),
                tuple(radar.px(avg_xy[b])),
                (255, 255, 255),
                thickness,
            )
    involved = {p for e in edges for p in e} or set(avg_xy)
    for pid in involved:
        if pid in avg_xy and not np.isnan(avg_xy[pid]).any():
            p = tuple(radar.px(avg_xy[pid]))
            cv2.circle(img, p, 13, color, -1)
            cv2.circle(img, p, 13, (0, 0, 0), 1)
            cv2.putText(img, str(pid), (p[0] - 9, p[1] + 5), 0, 0.45, (0, 0, 0), 1)
    cv2.putText(img, title, (radar.pad, radar.pad - 12), 0, 0.7, (255, 255, 255), 2)
    return img


def render_offside(
    radar: RadarRenderer,
    people_m: np.ndarray,
    teams: np.ndarray,
    line_x: float,
    offside_rows: list[int],
    title: str,
) -> np.ndarray:
    """One frame on the radar with the offside line and offside-position players circled red."""
    img = radar.draw(people_m, teams, None)
    s = radar.spec
    cv2.line(
        img, tuple(radar.px([line_x, 0])), tuple(radar.px([line_x, s.width])), (0, 255, 255), 2
    )
    for i in offside_rows:
        cv2.circle(img, tuple(radar.px(people_m[i])), 16, (0, 0, 255), 3)
    cv2.putText(img, title, (radar.pad, radar.pad - 12), 0, 0.7, (255, 255, 255), 2)
    return img


def draw_trail(
    img: np.ndarray, pts: np.ndarray, color: tuple[int, int, int], alpha: float, width: int
) -> None:
    """Comet-like ball trail: thin and faint at the tail, thick and bright at the ball.

    pts are (N, 2) pixel points from oldest to newest; drawn in place with transparency `alpha`.
    """
    pts = np.asarray(pts, dtype=float).reshape(-1, 2)
    pts = pts[~np.isnan(pts).any(axis=1)]
    if len(pts) < 2 or alpha <= 0:
        return
    overlay = img.copy()
    n = len(pts) - 1
    for i in range(n):
        t = (i + 1) / n  # 0 at the tail, 1 at the ball
        p, q = tuple(pts[i].astype(int)), tuple(pts[i + 1].astype(int))
        thick = max(1, int(round(width * (0.3 + 0.7 * t))))
        cv2.line(overlay, p, q, (0, 0, 0), thick + 2, cv2.LINE_AA)  # dark outline
        cv2.line(overlay, p, q, color, thick, cv2.LINE_AA)
    cv2.addWeighted(overlay, alpha, img, 1 - alpha, 0, img)
