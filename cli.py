"""Koora AI command line.

Usage:
    uv run python cli.py analyze data/videos/0bfacc_0.mp4 --out data/outputs/
"""

from __future__ import annotations

from pathlib import Path

import cv2
import typer

from koora.core.config import load_config, pitch_dimensions

app = typer.Typer(help="Koora AI: football match analytics.", no_args_is_help=True)


@app.callback()
def main() -> None:
    """Koora AI: football match analytics."""


@app.command()
def analyze(
    input: Path = typer.Argument(..., exists=True, dir_okay=False, help="Input match video."),
    out: Path = typer.Option(Path("data/outputs"), "--out", "-o", help="Output folder."),
    config: Path | None = typer.Option(None, "--config", "-c", help="Extra YAML config."),
    pitch: str | None = typer.Option(None, "--pitch", help="Pitch preset: full | five_a_side."),
) -> None:
    """Analyze a match video (stub: reads the video and config, real pipeline comes next)."""
    overrides = {"pitch": {"preset": pitch}} if pitch else None
    cfg = load_config(config, overrides)
    length_m, width_m = pitch_dimensions(cfg)

    cap = cv2.VideoCapture(str(input))
    if not cap.isOpened():
        raise typer.BadParameter(f"cannot open video: {input}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 0.0
    frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cap.release()

    out.mkdir(parents=True, exist_ok=True)
    duration = frames / fps if fps else 0.0
    typer.echo(
        f"video : {input} ({width}x{height}, {fps:.2f} fps, {frames} frames, {duration:.1f}s)"
    )
    typer.echo(f"pitch : {cfg['pitch']['preset']} ({length_m} x {width_m} m)")
    typer.echo(f"output: {out.resolve()}")
    typer.echo("pipeline not implemented yet (Phase 2).")


if __name__ == "__main__":
    app()
