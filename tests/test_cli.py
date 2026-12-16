from pathlib import Path

import cv2
import numpy as np
from typer.testing import CliRunner

from cli import app

runner = CliRunner()


def _make_video(path: Path, frames: int = 10, size: tuple[int, int] = (64, 48)) -> None:
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 25.0, size)
    for _ in range(frames):
        writer.write(np.zeros((size[1], size[0], 3), dtype=np.uint8))
    writer.release()


def test_analyze_stub_reads_video(tmp_path: Path):
    video = tmp_path / "clip.mp4"
    _make_video(video)
    out = tmp_path / "out"
    result = runner.invoke(
        app, ["analyze", str(video), "--out", str(out), "--pitch", "five_a_side", "--dry-run"]
    )
    assert result.exit_code == 0, result.output
    assert "64x48" in result.output
    assert "five_a_side" in result.output
    assert out.is_dir()


def test_analyze_missing_file_fails(tmp_path: Path):
    result = runner.invoke(app, ["analyze", str(tmp_path / "nope.mp4")])
    assert result.exit_code != 0
