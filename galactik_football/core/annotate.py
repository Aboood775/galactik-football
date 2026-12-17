"""Drawing for annotated.mp4: ellipses + IDs under people in team colours, triangle on the ball."""

from __future__ import annotations

from typing import Any

import cv2
import numpy as np
import supervision as sv

from galactik_football.core.pitch import PitchSpec
from galactik_football.core.teams import REFEREE, UNKNOWN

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
            text_thickness=int(cfg["label_text_thickness"]),
            text_padding=int(cfg["label_padding"]),
            border_radius=int(cfg["label_border_radius"]),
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
        self.trail_glow = _bgr(cfg["trail_glow_color"])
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
        trail_team: int | None = None,
        pass_counts: tuple[int, int] | None = None,
        best_receiver: int | None = None,
    ) -> np.ndarray:
        """Ellipses + labels, ball triangle, holder marker, best-pass target highlight,
        live possession bar (team 0/1 %) with completed-pass counters, and the ball's trail
        while a pass travels."""
        scene = frame.copy()
        if trail is not None and len(trail) >= 2:
            glow = self.team_bgr[trail_team] if trail_team in (0, 1) else self.trail_glow
            draw_trail(scene, trail, self.trail_color, trail_alpha, self.trail_width, glow)
        if len(people):
            slots = color_slots(teams)
            if best_receiver is not None and people.tracker_id is not None:
                for i, t in enumerate(people.tracker_id):
                    if int(t) == best_receiver and slots[i] in (0, 1):
                        self._best_pass_target(scene, people.xyxy[i], self.team_bgr[slots[i]])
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
            self._possession_bar(scene, possession, pass_counts)
        return scene

    def _holder_marker(self, scene: np.ndarray, xyxy: np.ndarray) -> None:
        """Downward triangle above the ball holder's head."""
        x = int((xyxy[0] + xyxy[2]) / 2)
        y = int(xyxy[1]) - 6
        pts = np.array([[x - 9, y - 14], [x + 9, y - 14], [x, y]], np.int32)
        cv2.fillPoly(scene, [pts], self.holder_color)
        cv2.polylines(scene, [pts], True, (0, 0, 0), 1)

    def _best_pass_target(
        self, scene: np.ndarray, xyxy: np.ndarray, color: tuple[int, int, int]
    ) -> None:
        """Soft light column over the best pass option: bright above the head, fading
        towards the feet, plus thin corner brackets. Stays inside the box so it never
        covers the ID/speed label under the player."""
        h, w = scene.shape[:2]
        x0, y0, x1, y1 = (int(v) for v in xyxy)
        pad = max(10, (x1 - x0) // 2)
        top = y0 - int((y1 - y0) * 0.9)
        bx0, bx1 = max(0, x0 - pad), min(w, x1 + pad)
        by0, by1 = max(0, top), min(h, y1)
        if bx1 <= bx0 or by1 <= by0:
            return
        roi = scene[by0:by1, bx0:bx1].astype(np.float32)
        rows = np.linspace(1.0, 0.0, by1 - by0, dtype=np.float32) ** 1.6
        cols = np.linspace(-1.0, 1.0, bx1 - bx0, dtype=np.float32)
        cols = np.clip(1.0 - cols**2, 0.0, 1.0)
        a = (rows[:, None] * cols[None, :] * 0.6)[..., None]
        tint = np.array(color, np.float32) * 0.35 + 165.0
        scene[by0:by1, bx0:bx1] = np.clip(roi * (1 - a) + tint * a, 0, 255).astype(np.uint8)
        arm = max(8, (x1 - x0) // 2)
        for cx, cy, dx, dy in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
            cv2.line(scene, (cx, cy), (cx + dx * arm, cy), (255, 255, 255), 3, cv2.LINE_AA)
            cv2.line(scene, (cx, cy), (cx, cy + dy * arm), (255, 255, 255), 3, cv2.LINE_AA)
        # small chevron over the head
        mx, my = (x0 + x1) // 2, max(14, top + 4)
        pts = np.array([[mx - 12, my - 12], [mx, my], [mx + 12, my - 12]], np.int32)
        cv2.polylines(scene, [pts], False, (30, 30, 30), 6, cv2.LINE_AA)
        cv2.polylines(scene, [pts], False, color, 3, cv2.LINE_AA)

    def _possession_bar(
        self, scene: np.ndarray, share: np.ndarray, passes: tuple[int, int] | None = None
    ) -> None:
        """Broadcast-style scoreboard at the bottom: rounded dark glass panel, team colour
        chips with possession %, a slim two-tone pill bar and completed-pass counters."""
        h, w = scene.shape[:2]
        k = h / 1080.0
        pw, ph = int(560 * k), int(92 if passes is not None else 70) * k
        ph = int(ph)
        x0, y0 = (w - pw) // 2, h - ph - int(22 * k)
        _glass_panel(scene, x0, y0, pw, ph, int(18 * k))
        font = cv2.FONT_HERSHEY_DUPLEX
        white, grey = (245, 245, 245), (175, 180, 178)

        # title
        _text_center(scene, "POSSESSION", (x0 + pw // 2, y0 + int(24 * k)), font, 0.5 * k, grey, 1)

        # pill bar
        bx0, bx1 = x0 + int(150 * k), x0 + pw - int(150 * k)
        by, bh = y0 + int(38 * k), max(8, int(12 * k))
        split = bx0 + int((bx1 - bx0) * float(share[0]) / 100.0)
        _pill(scene, bx0, by, bx1, by + bh, (70, 70, 70))
        if split - bx0 > 2:
            _pill(scene, bx0, by, max(split, bx0 + bh), by + bh, self.team_bgr[0])
        if bx1 - split > 2:
            _pill(scene, min(split, bx1 - bh), by, bx1, by + bh, self.team_bgr[1])
        cv2.line(scene, (split, by - 3), (split, by + bh + 3), white, 2, cv2.LINE_AA)

        # team chips + percentages
        cy = by + bh // 2
        r = int(7 * k)
        for t, (cx, anchor) in enumerate(
            ((x0 + int(28 * k), "left"), (x0 + pw - int(28 * k), "right"))
        ):
            cv2.circle(scene, (cx, cy), r, self.team_bgr[t], -1, cv2.LINE_AA)
            cv2.circle(scene, (cx, cy), r, white, 1, cv2.LINE_AA)
            txt = f"{float(share[t]):.0f}%"
            (tw, th), _ = cv2.getTextSize(txt, font, 0.9 * k, 2)
            tx = cx + int(16 * k) if anchor == "left" else cx - int(16 * k) - tw
            cv2.putText(scene, txt, (tx, cy + th // 2), font, 0.9 * k, white, 2, cv2.LINE_AA)

        # completed passes
        if passes is not None:
            py = y0 + ph - int(16 * k)
            ly = py - int(22 * k)
            cv2.line(scene, (x0 + int(20 * k), ly), (x0 + pw - int(20 * k), ly), (90, 90, 90), 1)
            _text_center(scene, "PASSES", (x0 + pw // 2, py), font, 0.45 * k, grey, 1)
            for t, x in enumerate((x0 + int(70 * k), x0 + pw - int(70 * k))):
                _text_center(scene, str(int(passes[t])), (x, py), font, 0.8 * k, white, 2)


def _glass_panel(img: np.ndarray, x: int, y: int, w: int, h: int, r: int) -> None:
    """Rounded, semi-transparent dark panel with a faint light edge."""
    H, W = img.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0:
        return
    mask = np.zeros((y1 - y0, x1 - x0), np.uint8)
    _rounded_rect(mask, x - x0, y - y0, x - x0 + w, y - y0 + h, r, 255)
    m = (cv2.GaussianBlur(mask, (0, 0), 0.8).astype(np.float32) / 255.0)[..., None]
    roi = img[y0:y1, x0:x1].astype(np.float32)
    dark = np.array((22, 20, 16), np.float32)
    img[y0:y1, x0:x1] = np.clip(roi * (1 - 0.86 * m) + dark * 0.86 * m, 0, 255).astype(np.uint8)
    edge = np.zeros_like(mask)
    _rounded_rect(edge, x - x0, y - y0, x - x0 + w - 1, y - y0 + h - 1, r, 255, 1)
    e = (edge.astype(np.float32) / 255.0 * 0.25)[..., None]
    sub = img[y0:y1, x0:x1].astype(np.float32)
    img[y0:y1, x0:x1] = np.clip(sub * (1 - e) + 255 * e, 0, 255).astype(np.uint8)


def _rounded_rect(
    img: np.ndarray, x0: int, y0: int, x1: int, y1: int, r: int, color: Any, thickness: int = -1
) -> None:
    r = max(1, min(r, (x1 - x0) // 2, (y1 - y0) // 2))
    if thickness < 0:
        cv2.rectangle(img, (x0 + r, y0), (x1 - r, y1), color, -1)
        cv2.rectangle(img, (x0, y0 + r), (x1, y1 - r), color, -1)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r), (x0 + r, y1 - r), (x1 - r, y1 - r)):
            cv2.circle(img, (cx, cy), r, color, -1, cv2.LINE_AA)
        return
    cv2.line(img, (x0 + r, y0), (x1 - r, y0), color, thickness, cv2.LINE_AA)
    cv2.line(img, (x0 + r, y1), (x1 - r, y1), color, thickness, cv2.LINE_AA)
    cv2.line(img, (x0, y0 + r), (x0, y1 - r), color, thickness, cv2.LINE_AA)
    cv2.line(img, (x1, y0 + r), (x1, y1 - r), color, thickness, cv2.LINE_AA)
    for (cx, cy), a in (((x0 + r, y0 + r), 180), ((x1 - r, y0 + r), 270),
                        ((x1 - r, y1 - r), 0), ((x0 + r, y1 - r), 90)):  # fmt: skip
        cv2.ellipse(img, (cx, cy), (r, r), a, 0, 90, color, thickness, cv2.LINE_AA)


def _pill(img: np.ndarray, x0: int, y0: int, x1: int, y1: int, color: tuple[int, int, int]) -> None:
    _rounded_rect(img, x0, y0, x1, y1, (y1 - y0) // 2, color)


def _text_center(
    img: np.ndarray, text: str, center: tuple[int, int], font: int, scale: float,
    color: tuple[int, int, int], thickness: int,
) -> None:  # fmt: skip
    (tw, th), _ = cv2.getTextSize(text, font, scale, thickness)
    org = (int(center[0] - tw / 2), int(center[1] + th / 2))
    cv2.putText(img, text, org, font, scale, color, thickness, cv2.LINE_AA)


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
        trail_team: int | None = None,
    ) -> np.ndarray:
        """Players + ball; optional space-control overlay, best-pass arrow and ball trail (m)."""
        img = self.base.copy()
        if voronoi is not None:
            self._voronoi(img, voronoi)
        if trail_m is not None and len(trail_m) >= 2:
            pts = np.asarray(trail_m, float).reshape(-1, 2)
            px = np.array([self.px(p) if not np.isnan(p).any() else (np.nan, np.nan) for p in pts])
            glow = self.slot_colors[trail_team] if trail_team in (0, 1) else None
            draw_trail(img, px, (255, 255, 255), trail_alpha, 3, glow)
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


def smooth_path(pts: np.ndarray, iterations: int = 2) -> np.ndarray:
    """Chaikin corner cutting: rounds a jittery polyline, keeps both end points."""
    p = np.asarray(pts, dtype=float)
    for _ in range(iterations):
        if len(p) < 3:
            break
        q = 0.75 * p[:-1] + 0.25 * p[1:]
        r = 0.25 * p[:-1] + 0.75 * p[1:]
        p = np.vstack([p[:1], np.column_stack([q, r]).reshape(-1, 2), p[-1:]])
    return p


def _monotonic_to_head(pts: np.ndarray, tol: float = 2.0) -> np.ndarray:
    """Drop points where the path doubles back (ball jiggling at the passer's feet).

    Walking from the head (ball) to the tail, keep a point only if it is at least as far from
    the head as the previously kept one, so the trail always runs away from the ball.
    """
    head = pts[-1]
    kept = [len(pts) - 1]
    best = 0.0
    for i in range(len(pts) - 2, -1, -1):
        d = float(np.linalg.norm(pts[i] - head))
        if d >= best - tol:
            kept.append(i)
            best = max(best, d)
    return pts[sorted(kept)]


def draw_trail(
    img: np.ndarray,
    pts: np.ndarray,
    color: tuple[int, int, int],
    alpha: float,
    width: int,
    glow: tuple[int, int, int] | None = None,
) -> None:
    """Glowing comet trail of the ball, drawn in place.

    - soft halo in `glow` colour (e.g. the passing team's colour) around the whole path
    - `color` core that grows from thin at the tail to thick at the ball
    - glowing ring around the ball at the head
    pts are (N, 2) pixel points from oldest to newest; `alpha` fades the whole trail.
    """
    pts = np.asarray(pts, dtype=float).reshape(-1, 2)
    pts = pts[~np.isnan(pts).any(axis=1)]
    if len(pts) < 2 or alpha <= 0:
        return
    pts = _monotonic_to_head(pts)
    if len(pts) < 2:
        return
    pts = smooth_path(pts)
    glow = glow or color
    h, w = img.shape[:2]
    pad = 4 * width + 30
    x0, y0 = (np.floor(pts.min(axis=0)) - pad).astype(int)
    x1, y1 = (np.ceil(pts.max(axis=0)) + pad).astype(int)
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(w, x1), min(h, y1)
    if x1 <= x0 or y1 <= y0:
        return
    roi = img[y0:y1, x0:x1]
    local = (pts - [x0, y0]).astype(np.float32)
    n = len(local) - 1

    # 1) halo: thick coloured path, brighter towards the ball, blurred, added on top
    halo = np.zeros_like(roi, dtype=np.float32)
    for i in range(n):
        t = (i + 1) / n
        p, q = tuple(local[i].astype(int)), tuple(local[i + 1].astype(int))
        c = tuple(float(v) * (0.25 + 0.75 * t) for v in glow)
        cv2.line(halo, p, q, c, int(width * 2.2), cv2.LINE_AA)
    head = tuple(local[-1].astype(int))
    cv2.circle(halo, head, int(width * 1.6), tuple(float(v) * 0.6 for v in glow), -1, cv2.LINE_AA)
    halo = cv2.GaussianBlur(halo, (0, 0), sigmaX=width * 1.0)
    out = roi.astype(np.float32) + halo * (0.38 * alpha)

    # 2) core: crisp line, thin tail -> thick head, with a thin dark edge for contrast.
    #    All edges first, then all fills, so segments do not stripe each other.
    core = roi.copy()
    segs = []
    for i in range(n):
        t = (i + 1) / n
        p, q = tuple(local[i].astype(int)), tuple(local[i + 1].astype(int))
        segs.append((p, q, max(1, int(round(width * (0.25 + 0.75 * t))))))
    for p, q, thick in segs:
        cv2.line(core, p, q, (20, 20, 20), thick + 2, cv2.LINE_AA)
    for p, q, thick in segs:
        cv2.line(core, p, q, color, thick, cv2.LINE_AA)
    cv2.circle(core, head, int(width * 1.3), color, 1, cv2.LINE_AA)  # thin ring around the ball
    mask = np.any(core != roi, axis=2)
    out[mask] = out[mask] * (1 - alpha) + core[mask].astype(np.float32) * alpha
    img[y0:y1, x0:x1] = np.clip(out, 0, 255).astype(np.uint8)
