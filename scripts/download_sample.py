"""Download short public football test clips into data/videos/.

The clips are ~30 s excerpts from the DFL - Bundesliga Data Shootout (Kaggle competition data),
as mirrored by the Roboflow `sports` project. Use them for local development and evaluation only:
do NOT publish them (README / LinkedIn demos must use our own recordings).

Usage:
    uv run python scripts/download_sample.py            # default clip
    uv run python scripts/download_sample.py --all      # all clips
    uv run python scripts/download_sample.py 2e57b9_0   # a specific clip
"""

from __future__ import annotations

from pathlib import Path

import gdown
import typer

VIDEOS_DIR = Path(__file__).resolve().parents[1] / "data" / "videos"

# name -> Google Drive file id (from github.com/roboflow/sports examples/soccer/setup.sh)
CLIPS: dict[str, str] = {
    "0bfacc_0": "12TqauVZ9tLAv8kWxTTBFWtgt2hNQ4_ZF",
    "2e57b9_0": "19PGw55V8aA6GZu5-Aac5_9mCy3fNxmEf",
    "08fd33_0": "1OG8K6wqUw9t7lp9ms1M48DxRhwTYciK-",
    "573e61_0": "1yYPKuXbHsCxqjA9G-S6aeR2Kcnos8RPU",
    "121364_0": "1vVwjW1dE1drIdd4ZSILfbCGPD4weoNiu",
}
DEFAULT_CLIP = "0bfacc_0"
NAMES_HELP = f"Clip names. Known: {', '.join(CLIPS)}"


def download(name: str, force: bool = False) -> Path:
    target = VIDEOS_DIR / f"{name}.mp4"
    if target.exists() and not force:
        typer.echo(f"already there: {target}")
        return target
    VIDEOS_DIR.mkdir(parents=True, exist_ok=True)
    url = f"https://drive.google.com/uc?id={CLIPS[name]}"
    result = gdown.download(url, str(target), quiet=False)
    if result is None or not target.exists():
        raise typer.Exit(code=1)
    typer.echo(f"saved: {target} ({target.stat().st_size / 1e6:.1f} MB)")
    return target


def main(
    names: list[str] = typer.Argument(None, help=NAMES_HELP),
    all_clips: bool = typer.Option(False, "--all", help="Download every clip."),
    force: bool = typer.Option(False, "--force", help="Re-download even if present."),
) -> None:
    selected = list(CLIPS) if all_clips else (names or [DEFAULT_CLIP])
    unknown = [n for n in selected if n not in CLIPS]
    if unknown:
        raise typer.BadParameter(f"unknown clip(s): {unknown}. Known: {list(CLIPS)}")
    for name in selected:
        download(name, force=force)


if __name__ == "__main__":
    typer.run(main)
