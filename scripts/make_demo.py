"""Build demo.mp4 from a pipeline output folder.

Annotated video + tactical radar picture-in-picture, a legend, and a closing card with the key
numbers from stats.json.

    uv run python scripts/make_demo.py data/outputs/demo_v1
    uv run python scripts/make_demo.py data/outputs/a data/outputs/b --out data/outputs/demo.mp4
"""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np
import typer

from galactik_football.core.config import load_config


def _bgr(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return int(h[4:6], 16), int(h[2:4], 16), int(h[0:2], 16)


def _text(img: np.ndarray, s: str, org: tuple[int, int], scale: float = 0.7, color=(255, 255, 255)):
    cv2.putText(img, s, org, cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), 4, cv2.LINE_AA)
    cv2.putText(img, s, org, cv2.FONT_HERSHEY_SIMPLEX, scale, color, 2, cv2.LINE_AA)


def _legend(img: np.ndarray, colors: dict[str, str]) -> None:
    box = img[20:200, 20:380]
    box[:] = (box * 0.35).astype(np.uint8)
    rows = [
        ("team 0", _bgr(colors["team_0"])),
        ("team 1", _bgr(colors["team_1"])),
        ("referee", _bgr(colors["referee"])),
        ("ball holder", (48, 59, 255)),
    ]
    for i, (name, c) in enumerate(rows):
        y = 50 + i * 36
        cv2.circle(img, (45, y - 6), 10, c, -1)
        _text(img, name, (65, y), 0.65)
    _text(img, "label = track ID  speed", (30, 192), 0.5, (220, 220, 220))


def _summary_card(size: tuple[int, int], stats: dict, colors: dict[str, str]) -> np.ndarray:
    w, h = size
    img = np.full((h, w, 3), 25, np.uint8)
    _text(img, "Galactik Football - match summary (auto-generated)", (60, 90), 1.3)
    meta = stats["meta"]
    _text(
        img,
        f"{meta['video']} | {meta['duration_analyzed_s']} s analyzed | "
        f"pitch: {meta['pitch']['source']}",
        (60, 140),
        0.7,
        (200, 200, 200),
    )
    y = 230
    for t in (0, 1):
        team = stats["teams"][f"team_{t}"]
        c = _bgr(colors[f"team_{t}"])
        cv2.rectangle(img, (60, y - 30), (90, y), c, -1)
        passes = team.get("passes") or {}
        form = (team.get("formation") or {}).get("label", "-")
        dist = team.get("total_distance_m")
        _text(
            img,
            f"team {t}:  possession {team['possession_pct']}%   passes "
            f"{passes.get('completed', 0)}/{passes.get('attempted', 0)}   "
            f"distance {dist if dist is not None else '-'} m   formation {form}",
            (110, y),
            0.8,
        )
        y += 60
    players = sorted(
        (p for p in stats["players"] if p.get("distance_m")), key=lambda p: -p["distance_m"]
    )[:5]
    _text(img, "top distance (visible time only):", (60, y + 40), 0.8, (200, 200, 200))
    for i, p in enumerate(players):
        _text(
            img,
            f"#{p['id']} (team {p['team']}): {p['distance_m']} m, top "
            f"{p['top_speed_kmh']} km/h, {p['sprints']} sprints, {p['touches']} touches",
            (90, y + 90 + i * 44),
            0.75,
        )
    _text(
        img,
        "IDs are tracking IDs, not shirt numbers. Physical stats depend on the pitch model.",
        (60, h - 60),
        0.6,
        (170, 170, 170),
    )
    return img


def black_box_mask(
    frame: np.ndarray, min_area: int = 1500, top_fraction: float = 0.35
) -> np.ndarray:
    """Mask of solid black rectangles in the top part of the frame (e.g. a blacked-out
    scoreboard in the source footage). Empty mask if there is none."""
    h = frame.shape[0]
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    dark = (gray < 12).astype(np.uint8)
    dark[int(h * top_fraction) :] = 0
    n, labels, stats, _ = cv2.connectedComponentsWithStats(dark, connectivity=4)
    mask = np.zeros_like(dark)
    for i in range(1, n):
        x, y, bw, bh, area = stats[i]
        if area >= min_area and area >= 0.9 * bw * bh and bw > 3 * bh:  # wide solid rectangle
            mask[labels == i] = 255
    return cv2.dilate(mask, np.ones((7, 7), np.uint8)) if mask.any() else mask


def _clip_frames(out_dir: Path, pip_width: int, colors: dict[str, str]):
    """Yield composed frames (annotated + tactical inset + legend) of one pipeline output."""
    ann = cv2.VideoCapture(str(out_dir / "annotated.mp4"))
    tac_path = out_dir / "tactical.mp4"
    tac = cv2.VideoCapture(str(tac_path)) if tac_path.exists() else None
    mask: np.ndarray | None = None
    while True:
        ok, frame = ann.read()
        if not ok:
            break
        if mask is None:
            mask = black_box_mask(frame)
        if mask.any():  # hide the source's blacked-out box with the surrounding stadium
            frame = cv2.inpaint(frame, mask, 7, cv2.INPAINT_TELEA)
        w = frame.shape[1]
        if tac is not None:
            ok_t, radar = tac.read()
            if ok_t:
                ph = int(radar.shape[0] * pip_width / radar.shape[1])
                small = cv2.resize(radar, (pip_width, ph), interpolation=cv2.INTER_AREA)
                x0, y0 = w - pip_width - 20, 20
                frame[y0 - 2 : y0 + ph + 2, x0 - 2 : x0 + pip_width + 2] = (255, 255, 255)
                frame[y0 : y0 + ph, x0 : x0 + pip_width] = small
                _text(frame, "tactical view", (x0 + 6, y0 + ph + 24), 0.55)
        _legend(frame, colors)
        yield frame


def main(
    out_dirs: list[Path] = typer.Argument(..., help="One or more pipeline output folders."),
    out: Path | None = typer.Option(None, help="Output video (default <first dir>/demo.mp4)."),
    pip_width: int = typer.Option(420, help="Width of the tactical inset in pixels."),
    summary_seconds: float = typer.Option(
        0.0, help="Closing summary card per clip (0 = match footage only)."
    ),
) -> None:
    colors = load_config()["annotate"]["team_colors"]
    first = cv2.VideoCapture(str(out_dirs[0] / "annotated.mp4"))
    fps = first.get(cv2.CAP_PROP_FPS) or 12.5
    w, h = int(first.get(cv2.CAP_PROP_FRAME_WIDTH)), int(first.get(cv2.CAP_PROP_FRAME_HEIGHT))
    first.release()
    out_path = out or out_dirs[0] / "demo.mp4"
    writer = cv2.VideoWriter(str(out_path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
    n = 0
    for out_dir in out_dirs:
        for frame in _clip_frames(out_dir, pip_width, colors):
            if frame.shape[:2] != (h, w):
                frame = cv2.resize(frame, (w, h))
            writer.write(frame)
            n += 1
        stats_path = out_dir / "stats.json"
        if summary_seconds > 0 and stats_path.exists():
            stats = json.loads(stats_path.read_text(encoding="utf-8"))
            card = _summary_card((w, h), stats, colors)
            for _ in range(int(summary_seconds * fps)):
                writer.write(card)
    writer.release()
    typer.echo(f"saved {out_path} ({n} frames, {n / fps:.1f} s, {len(out_dirs)} clip(s))")


if __name__ == "__main__":
    typer.run(main)
