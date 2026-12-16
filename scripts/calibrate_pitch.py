"""Manual pitch calibration for a FIXED camera (e.g. a 5-a-side match filmed from a balcony).

Opens one frame of the video. Click the 4 pitch corners in this order:
    1. corner at pitch (0, 0)        -> the near-left corner as YOU define it
    2. corner at pitch (length, 0)
    3. corner at pitch (length, width)
    4. corner at pitch (0, width)
(i.e. go round the pitch; the first touchline you follow is "length").
Keys: Backspace = undo last click, Enter = save, Esc = quit without saving.

    uv run python scripts/calibrate_pitch.py my_match.mp4 --pitch five_a_side
    uv run python cli.py analyze my_match.mp4 --pitch five_a_side \
        --calibration configs/calibration/my_match.json
"""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np
import typer

from galactik_football.core.config import PROJECT_ROOT, load_config
from galactik_football.core.pitch import PitchSpec, homography_from_points

CORNER_NAMES = ["(0, 0)", "(length, 0)", "(length, width)", "(0, width)"]


def pitch_corners(spec: PitchSpec) -> np.ndarray:
    return np.array([[0, 0], [spec.length, 0], [spec.length, spec.width], [0, spec.width]], float)


def main(
    video: Path = typer.Argument(..., exists=True, dir_okay=False),
    pitch: str = typer.Option("five_a_side", help="Pitch preset from configs/default.yaml."),
    frame: int = typer.Option(0, help="Frame index to show."),
    out: Path | None = typer.Option(
        None, help="Output JSON (default configs/calibration/<video>.json)"
    ),
) -> None:
    cfg = load_config(overrides={"pitch": {"preset": pitch}})
    spec = PitchSpec.from_config(cfg["pitch"])
    cap = cv2.VideoCapture(str(video))
    cap.set(cv2.CAP_PROP_POS_FRAMES, frame)
    ok, img = cap.read()
    cap.release()
    if not ok:
        raise typer.BadParameter(f"cannot read frame {frame} of {video}")

    clicks: list[tuple[int, int]] = []
    win = "calibrate: click corners, Enter=save, Backspace=undo, Esc=quit"

    def on_mouse(event: int, x: int, y: int, *_: object) -> None:
        if event == cv2.EVENT_LBUTTONDOWN and len(clicks) < 4:
            clicks.append((x, y))

    cv2.namedWindow(win, cv2.WINDOW_NORMAL)
    cv2.setMouseCallback(win, on_mouse)
    while True:
        view = img.copy()
        for i, (x, y) in enumerate(clicks):
            cv2.circle(view, (x, y), 8, (0, 0, 255), -1)
            cv2.putText(
                view, f"{i + 1} {CORNER_NAMES[i]}", (x + 10, y - 10), 0, 0.8, (0, 0, 255), 2
            )
        if len(clicks) > 1:
            cv2.polylines(view, [np.array(clicks)], len(clicks) == 4, (0, 255, 255), 2)
        hint = (
            f"click corner {len(clicks) + 1}: pitch {CORNER_NAMES[len(clicks)]}"
            if len(clicks) < 4
            else "Enter to save"
        )
        cv2.putText(view, hint, (20, 40), 0, 1.0, (255, 255, 255), 3)
        cv2.imshow(win, view)
        key = cv2.waitKey(30) & 0xFF
        if key == 27:
            cv2.destroyAllWindows()
            raise typer.Exit(1)
        if key == 8 and clicks:
            clicks.pop()
        if key == 13 and len(clicks) == 4:
            break
    cv2.destroyAllWindows()

    image_points = np.array(clicks, float)
    pitch_points = pitch_corners(spec)
    if homography_from_points(image_points, pitch_points) is None:
        raise typer.BadParameter("degenerate clicks (3 points on a line?): try again")
    out = out or PROJECT_ROOT / "configs" / "calibration" / f"{video.stem}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(
            {
                "video": video.name,
                "frame": frame,
                "pitch": pitch,
                "image_points": image_points.tolist(),
                "pitch_points": pitch_points.tolist(),
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    typer.echo(f"saved {out}")


if __name__ == "__main__":
    typer.run(main)
