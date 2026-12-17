"""Galactik Football command line.

Usage:
    uv run python cli.py analyze data/videos/0bfacc_0.mp4 --out data/outputs/
    uv run python cli.py analyze data/videos/0bfacc_0.mp4 --max-frames 100 --stride 2
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import typer

from galactik_football.core.config import load_config, pitch_dimensions
from galactik_football.core.video import read_video_info

app = typer.Typer(help="Galactik Football: football match analytics.", no_args_is_help=True)


@app.callback()
def main() -> None:
    """Galactik Football: football match analytics."""


def _overrides(
    pitch: str | None,
    max_frames: int | None,
    stride: int | None,
    device: str | None,
    teams: str | None = None,
    calibration: Path | None = None,
) -> dict[str, Any]:
    o: dict[str, Any] = {}
    if teams:
        o["teams"] = {"method": teams}
    pitch_o: dict[str, Any] = {}
    if pitch:
        pitch_o["preset"] = pitch
    if calibration:
        pitch_o["calibration"] = str(calibration.resolve())
    if pitch_o:
        o["pitch"] = pitch_o
    video: dict[str, Any] = {}
    if max_frames is not None:
        video["max_frames"] = max_frames
    if stride is not None:
        video["frame_stride"] = stride
    if video:
        o["video"] = video
    if device:
        o["detection"] = {"device": device}
    return o


@app.command()
def analyze(
    input: Path = typer.Argument(..., exists=True, dir_okay=False, help="Input match video."),
    out: Path = typer.Option(Path("data/outputs"), "--out", "-o", help="Output folder."),
    config: Path | None = typer.Option(None, "--config", "-c", help="Extra YAML config."),
    pitch: str | None = typer.Option(None, "--pitch", help="Pitch preset: full | five_a_side."),
    max_frames: int | None = typer.Option(None, "--max-frames", help="Process at most N frames."),
    stride: int | None = typer.Option(None, "--stride", help="Process every Nth frame."),
    device: str | None = typer.Option(None, "--device", help="cpu | cuda | mps"),
    teams: str | None = typer.Option(None, "--teams", help="Team method: auto | siglip | color"),
    calibration: Path | None = typer.Option(
        None, "--calibration", exists=True, help="Pitch calibration JSON (fixed camera)."
    ),
    dry_run: bool = typer.Option(False, "--dry-run", help="Only print video and config info."),
) -> None:
    """Analyze a match video and write the outputs to --out."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    cfg = load_config(config, _overrides(pitch, max_frames, stride, device, teams, calibration))
    length_m, width_m = pitch_dimensions(cfg)
    info = read_video_info(input)

    typer.echo(
        f"video : {input} ({info.width}x{info.height}, {info.fps:.2f} fps, "
        f"{info.total_frames} frames, {info.duration_s:.1f}s)"
    )
    typer.echo(f"pitch : {cfg['pitch']['preset']} ({length_m} x {width_m} m)")
    typer.echo(f"output: {out.resolve()}")
    if dry_run:
        out.mkdir(parents=True, exist_ok=True)
        return

    from galactik_football.core import pipeline  # heavy imports (torch) only when really running

    with typer.progressbar(length=1, label="processing") as bar:
        state = {"stage": ""}

        def progress(stage: str, done: int, total: int) -> None:
            if stage != state["stage"]:
                state["stage"] = stage
                bar.length = total
                bar.pos = 0
                bar.label = stage
            bar.update(1)

        result = pipeline.run(input, out, cfg, progress=progress)

    typer.echo(
        f"model : {result.weights}"
        + ("  (generic fallback!)" if result.used_fallback_model else "")
    )
    typer.echo(
        f"frames: {result.frames_processed} in {result.seconds:.1f}s "
        f"({result.fps:.2f} FPS detect+track+teams)"
    )
    typer.echo(
        f"teams : {result.extra['team_method']} on {result.extra['crops_sampled']} crops -> "
        + ", ".join(f"{k}={v}" for k, v in result.extra["team_counts"].items())
        + " tracks"
    )
    typer.echo(
        f"ball  : seen in {result.ball_raw_ratio:.0%} of frames, "
        f"{result.ball_clean_ratio:.0%} after cleaning"
    )
    typer.echo(
        f"pitch : {result.extra['pitch_source']}, homography in "
        f"{result.extra['homography_ratio']:.0%} of frames"
    )
    pos = result.extra["possession"]
    typer.echo(f"poss. : team_0 {pos['team_0']}% / team_1 {pos['team_1']}%")
    if "passes" in result.extra:
        p = result.extra["passes"]
        typer.echo(
            f"passes: team_0 {p['team_0']['completed']}/{p['team_0']['attempted']}, "
            f"team_1 {p['team_1']['completed']}/{p['team_1']['attempted']} | "
            f"formation {result.extra['formations']}"
        )
    typer.echo(f"saved : {result.annotated_path}")
    typer.echo(f"saved : {result.out_dir / 'stats.json'}")
    if result.extra["tactical_path"]:
        typer.echo(f"saved : {result.extra['tactical_path']}")


@app.command()
def report(
    out_dir: Path = typer.Argument(
        ..., exists=True, file_okay=False, help="Analyze output folder."
    ),
    provider: str | None = typer.Option(
        None, "--provider", help="template | groq | gemini | openrouter | ollama"
    ),
    config: Path | None = typer.Option(None, "--config", "-c", help="Extra YAML config."),
) -> None:
    """Write report_ar.md and report_en.md from <out_dir>/stats.json (free providers only)."""
    import json

    from galactik_football.core.report import generate_report

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    cfg = load_config(config, {"report": {"provider": provider}} if provider else None)
    stats = json.loads((out_dir / "stats.json").read_text(encoding="utf-8"))
    for lang in cfg["report"]["languages"]:
        text, info = generate_report(stats, lang, cfg["report"])
        path = out_dir / f"report_{lang}.md"
        path.write_text(text, encoding="utf-8")
        extra = f", {info['attempts']} attempt(s)" if info["attempts"] else ""
        typer.echo(f"saved {path} ({info['provider']}{extra})")


@app.command()
def serve(
    host: str | None = typer.Option(None, help="Default from config (127.0.0.1)."),
    port: int | None = typer.Option(None, help="Default from config (8000)."),
    lan: bool = typer.Option(
        False, "--lan", help="Reachable from phones on the same Wi-Fi (binds 0.0.0.0) + discovery."
    ),
) -> None:
    """Run the HTTP API: upload matches, follow progress, download results (/docs)."""
    import uvicorn

    from galactik_football.api.app import create_app
    from galactik_football.api.discovery import lan_addresses, start_responder

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    cfg = load_config()["api"]
    port = port or cfg["port"]
    if lan:
        host = host or "0.0.0.0"
        start_responder(port, int(cfg["discovery_port"]))
        ips = lan_addresses()
        typer.echo("Wi-Fi mode: the app finds this laptop by itself (Account > Find on Wi-Fi).")
        for ip in ips:
            typer.echo(f"  or type: http://{ip}:{port}")
        if not ips:
            typer.echo("  no Wi-Fi address found: is the laptop connected?")
    uvicorn.run(create_app(), host=host or cfg["host"], port=port)


if __name__ == "__main__":
    app()
